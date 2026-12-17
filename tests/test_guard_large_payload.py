"""Contract tests for the guard's answer to a large payload where no usable python3 exists and `enforce` is off.

    uv run --no-project --python 3.14 python -m unittest discover -s tests -p test_guard_large_payload.py -v

With the option off, the guard stays silent for a payload that is one JSON
object, and it must finish inside the time limit hooks.json gives the hook. A
payload longer than 250,000 bytes is judged by its outer braces alone, since
reading it all would outlast that limit; a shorter one that is not JSON is
still reported to the model. Each test runs the command hooks.json gives the
Stop hook through `/bin/sh -c`, with a PATH that holds no python3.
"""

from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from fixtures import SOURCED_REPLY, stop
from support import STOP, hook_command, isolated_environment, run_hook_command

ENFORCE_OFF = {"CLAUDE_PLUGIN_OPTION_ENFORCE": "false"}
LIMIT_BYTES = 250_000


def array_of_numbers(characters: int) -> str:
    """A JSON array of single-digit numbers, `characters` long at the least."""
    count = characters // 2 + 1
    return "[" + ",".join(["7"] * count) + "]"


class GuardCase(unittest.TestCase):
    def setUp(self) -> None:
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        root = Path(scratch.name)
        self.opened = root / "opened"
        self.opened.mkdir()
        empty = root / "no-python"
        empty.mkdir()
        self.env = {
            **isolated_environment(root / "home", path_dirs=[str(empty)]),
            **ENFORCE_OFF,
        }

    def run_guard(self, payload: str) -> subprocess.CompletedProcess[str]:
        """The Stop hook's command on `payload`, failing the test where it outlasts its time limit."""
        _, limit = hook_command(STOP)
        try:
            return run_hook_command(STOP, payload, env=self.env, cwd=self.opened)
        except subprocess.TimeoutExpired:
            self.fail(f"the guard took longer than the hook's {limit} seconds")

    def assert_silent(self, result: subprocess.CompletedProcess[str]) -> None:
        assert result.returncode == 0, f"exit {result.returncode}: {result.stderr}"
        assert result.stdout == "", f"stdout was {result.stdout[:200]!r}"
        assert result.stderr == "", f"stderr was {result.stderr[:200]!r}"


class AnArrayOfNumbersIsAnsweredInTime(GuardCase):
    def test_a_long_valid_payload_is_answered_silently_and_a_long_invalid_one_is_not(self) -> None:
        def payload(characters: int, ending: str) -> str:
            head = json.dumps(stop(SOURCED_REPLY))[:-1]
            return f'{head},"numbers":{array_of_numbers(characters)}{ending}'

        valid = payload(100_000, "}")
        below = payload(LIMIT_BYTES - 10_000, ",garbage}")
        above = payload(LIMIT_BYTES + 10_000, ",garbage}")
        assert len(below.encode()) < LIMIT_BYTES < len(above.encode())

        self.assert_silent(self.run_guard(valid))

        reported = self.run_guard(below)
        assert reported.returncode == 0, reported.stderr
        output = json.loads(reported.stdout)
        assert output["decision"] == "block", "a payload that is not JSON went unreported"

        self.assert_silent(self.run_guard(above))


class WhitespaceAroundAPayloadIsAnsweredInTime(GuardCase):
    def test_a_payload_with_a_long_run_of_spaces_before_or_after_it_is_answered_silently(
        self,
    ) -> None:
        body = json.dumps(stop(SOURCED_REPLY))
        spaces = " " * 125_000
        for label, payload in (("before", spaces + body), ("after", body + spaces)):
            with self.subTest(spaces=label):
                self.assert_silent(self.run_guard(payload))


if __name__ == "__main__":
    unittest.main()
