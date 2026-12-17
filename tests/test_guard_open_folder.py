from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

from fixtures import session_start
from support import (
    HOOK_TIMEOUT,
    SESSION_START,
    isolated_environment,
    run_hook_command,
    write_program,
)

from says_who.delivery import rule_text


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
        write_program(self.system / "bash", 'exec /bin/bash "$@"')
        write_program(self.system / "python3", f'exec "{sys.executable}" "$@"')
        self.plant()

    def plant(self) -> None:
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
