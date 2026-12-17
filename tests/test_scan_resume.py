import os
import unittest
from pathlib import Path
from unittest import mock

from fixtures import EARLIER_REQUEST, USER_REQUEST, assistant_text, tool_result, user_text
from support import isolated_environment, scratch_directory

from says_who.scan import last_turn_text


class AResumedScanMatchesAFreshRead(unittest.TestCase):
    def setUp(self) -> None:
        self.root = scratch_directory(self)
        self.transcript = self.root / "transcript.jsonl"
        self.written: list[str] = []

    def _scan(self, plugin_data: Path) -> list[str]:
        env = isolated_environment(self.root / "home", plugin_data=plugin_data)
        with mock.patch.dict(os.environ, env, clear=True):
            return last_turn_text(self.transcript)

    def _check(self, expected: list[str], when: str) -> None:
        resumed = self._scan(self.root / "data")
        fresh = self._scan(self.root / f"fresh-{when.replace(' ', '-')}")
        assert fresh == expected, f"a fresh read after {when} is not the turn written"
        assert resumed == fresh, f"the resumed scan after {when} differs from a fresh read"

    def _append(self, *lines: str) -> None:
        self.written.extend(lines)
        with self.transcript.open("a") as f:
            f.writelines(line + "\n" for line in lines)

    def test_every_pass_returns_what_reading_from_the_start_returns(self) -> None:
        question, first, second, third = (
            user_text(USER_REQUEST),
            assistant_text("first answer"),
            assistant_text("second answer"),
            assistant_text("third answer"),
        )
        self._append(question, first, tool_result(), second)
        self._check(["first answer", "second answer"], "the first pass")

        self._append(third)
        self._check(["first answer", "second answer", "third answer"], "the turn continues")

        follow_up, reply = user_text(EARLIER_REQUEST), assistant_text("reply two")
        self._append(follow_up, reply)
        self._check(["reply two"], "a new user message")

        replacement = assistant_text("c")
        self.transcript.write_text(replacement + "\n")
        saved_offset = sum(
            len(line) + 1 for line in self.written[: self.written.index(follow_up) + 1]
        )
        assert self.transcript.stat().st_size < saved_offset, "the replacement must be shorter"
        self._check(["c"], "the file is replaced by a shorter one")


if __name__ == "__main__":
    unittest.main()
