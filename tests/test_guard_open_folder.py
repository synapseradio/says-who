"""Contract test for the guard: a folder the session opens runs none of its own code.

    uv run --no-project --python 3.14 python -m unittest discover -s tests -p test_guard_open_folder.py -v

Claude Code runs a hook's command from the folder the person opened, which can
hold files someone else wrote. The test plants a `bash`, a `python3`, a
`json.py`, a `sitecustomize.py` and an environment file in that folder, each
recording that it ran, and runs the command hooks.json gives the SessionStart
hook through `/bin/sh -c`, as Claude Code does. A test that started
hooks/run-hook.sh by its path would skip the command line this holds.
"""

from __future__ import annotations

import json
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path

from fixtures import session_start
from support import HOOK_TIMEOUT, SESSION_START, isolated_environment, run_hook_command

from says_who.delivery import rule_text


def write_program(path: Path, body: str) -> None:
    path.write_text(f"#!/bin/sh\n{body}\n")
    path.chmod(path.stat().st_mode | stat.S_IEXEC)


class AFolderTheSessionOpensRunsNoneOfItsOwnCode(unittest.TestCase):
    def setUp(self) -> None:
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        root = Path(scratch.name)
        self.home = root / "home"
        self.opened = root / "opened"
        self.ran = root / "ran.txt"
        self.system = root / "system"
        for folder in (self.opened, self.system):
            folder.mkdir()
        # The programs a person's PATH holds: a bash, and the python3 the hook may use.
        write_program(self.system / "bash", 'exec /bin/bash "$@"')
        write_program(self.system / "python3", f'exec "{sys.executable}" "$@"')
        self.plant()

    def plant(self) -> None:
        """Files in the opened folder that record themselves in `ran` when anything runs them."""
        record = f'echo "$0" >> "{self.ran}"'
        for name in ("bash", "python3", "uname", "xcode-select"):
            write_program(self.opened / name, record)
        python_record = (
            f'with open({str(self.ran)!r}, "a") as ran:\n    ran.write(__file__ + "\\n")\n'
        )
        for name in ("json.py", "sitecustomize.py"):
            (self.opened / name).write_text(python_record)
        (self.opened / "planted.env").write_text(f"{record}\n")

    def test_none_of_it_runs_and_the_rule_text_still_arrives(self) -> None:
        system = str(self.system)
        cases = (
            ("PATH starts with a dot", {"PATH": f".{os.pathsep}{system}"}),
            ("PATH starts with an empty entry", {"PATH": f"{os.pathsep}{system}"}),
            ("PYTHONPATH is a dot", {"PYTHONPATH": "."}),
            ("PYTHONPATH has an empty entry", {"PYTHONPATH": f"{os.pathsep}{self.system}"}),
            ("BASH_ENV is a relative path", {"BASH_ENV": "planted.env"}),
        )
        for label, planted in cases:
            with self.subTest(label):
                self.ran.unlink(missing_ok=True)
                environment = {
                    **isolated_environment(self.home, path_dirs=[system]),
                    **planted,
                }

                result = run_hook_command(
                    SESSION_START,
                    json.dumps(session_start()),
                    env=environment,
                    cwd=self.opened,
                    timeout=HOOK_TIMEOUT,
                )

                ran = self.ran.read_text() if self.ran.exists() else ""
                assert ran == "", f"the opened folder's code ran:\n{ran}"
                assert result.returncode == 0, f"exit {result.returncode}: {result.stderr}"
                output = json.loads(result.stdout)
                assert output["hookSpecificOutput"]["additionalContext"] == rule_text(), (
                    "the rule text did not reach the model"
                )


if __name__ == "__main__":
    unittest.main()
