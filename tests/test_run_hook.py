from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from collections.abc import Callable
from pathlib import Path

from fixtures import payload_text
from support import (
    ENFORCE_VARIABLE,
    HOOK_TIMEOUT,
    HOOKS,
    hook_output,
    isolated_environment,
    required,
    scratch_directory,
    working_folder,
    write_program,
)

GUARD = HOOKS / "run-hook.sh"

STOP_EVENTS = ("Stop", "SubagentStop")
ALL_EVENTS = ("SessionStart", "SubagentStart", "PostToolBatch", "PreToolUse", *STOP_EVENTS)
ENFORCEMENT_EVENTS = ("PostToolBatch", "PreToolUse", *STOP_EVENTS)

HOOK_SCRIPT = "import sys\nsys.stdout.write('HOOK-SAW:' + sys.stdin.read())\n"

SHARED_BODIES = {
    "python3": (
        'echo "$*" >> "${SW_PYTHON_RUNS:?}"\n'
        'if [ "$1" = --version ]; then echo "${SW_PYTHON_VERSION:?}"; exit 0; fi\n'
        'exec "${SW_REAL_PYTHON:?}" "$@"\n'
    ),
    "uname": 'echo "${SW_KERNEL:?}"\n',
    "xcode-select": 'exit "${SW_XCODE_EXIT:?}"\n',
}
_shared: Path


def setUpModule() -> None:
    global _shared
    holder = tempfile.TemporaryDirectory()
    unittest.addModuleCleanup(holder.cleanup)
    _shared = Path(holder.name)
    for name, body in SHARED_BODIES.items():
        write_program(_shared / name, body)


class World:
    def __init__(self, root: Path, records: Path) -> None:
        self.root = root
        self.stubs = root / "stubs"
        self.stubs.mkdir()
        self.python_runs = records / "python3-runs.txt"
        self.hook = root / "hook.py"
        self.hook.write_text(HOOK_SCRIPT)
        self.apple_python3: str | None = None
        self.settings = {"SW_PYTHON_RUNS": str(self.python_runs), "SW_REAL_PYTHON": sys.executable}
        self.uname("Linux")
        self.xcode_select(0)

    def link_shared(self, name: str) -> None:
        program = self.stubs / name
        if not program.exists():
            os.link(_shared / name, program)

    def python3(self, version_line: str) -> None:
        self.link_shared("python3")
        self.settings["SW_PYTHON_VERSION"] = version_line

    def uname(self, kernel: str) -> None:
        self.link_shared("uname")
        self.settings["SW_KERNEL"] = kernel

    def xcode_select(self, exit_code: int) -> None:
        self.link_shared("xcode-select")
        self.settings["SW_XCODE_EXIT"] = str(exit_code)

    def run_guard(self, stdin: str) -> subprocess.CompletedProcess[str]:
        environment = isolated_environment(
            self.root, path=str(self.stubs), named=self.settings
        )
        if self.apple_python3 is not None:
            environment["SAYS_WHO_APPLE_PYTHON3"] = self.apple_python3
        return subprocess.run(
            ["/bin/bash", "-p", str(GUARD), str(self.hook)],
            input=stdin,
            capture_output=True,
            encoding="utf-8",
            check=False,
            env=environment,
            cwd=working_folder(self.root),
            timeout=HOOK_TIMEOUT,
        )


Situation = Callable[[World], None]


def no_python3_on_the_path(world: World) -> None:
    del world


def python3_older_than_3_9(world: World) -> None:
    world.python3("Python 3.8.18")


def apple_stub_without_developer_tools(world: World) -> None:
    world.python3("Python 3.9.6")
    world.uname("Darwin")
    world.xcode_select(1)
    world.apple_python3 = str(world.stubs / "python3")


NOT_FOUND = (
    ("no python3 on PATH", no_python3_on_the_path, False),
    ("python3 older than 3.9", python3_older_than_3_9, False),
    ("Apple's python3 without the developer tools", apple_stub_without_developer_tools, True),
)


class WorldTestCase(unittest.TestCase):
    def new_world(self, situation: Situation) -> World:
        world = World(scratch_directory(self), scratch_directory(self))
        situation(world)
        return world


class WithAUsablePython3TheGuardRunsTheHook(WorldTestCase):
    def test_the_hook_gets_the_payload_and_its_output_comes_back_untouched(self) -> None:
        payload = payload_text("SessionStart", note="two  spaces")

        def linux_with(version_line: str) -> Situation:
            return lambda world: world.python3(version_line)

        def apple_with_developer_tools(world: World) -> None:
            world.python3("Python 3.9.6")
            world.uname("Darwin")
            world.xcode_select(0)
            world.apple_python3 = str(world.stubs / "python3")

        def another_python3_on_a_mac_without_developer_tools(world: World) -> None:
            world.python3("Python 3.9.6")
            world.uname("Darwin")
            world.xcode_select(1)

        usable = (
            ("python3 3.9.0", linux_with("Python 3.9.0")),
            ("python3 3.10.2", linux_with("Python 3.10.2")),
            ("Apple's python3 with the developer tools", apple_with_developer_tools),
            (
                "a python3 at another path on a Mac without the tools",
                another_python3_on_a_mac_without_developer_tools,
            ),
        )
        for label, situation in usable:
            with self.subTest(situation=label):
                world = self.new_world(situation)

                result = world.run_guard(payload)

                assert result.returncode == 0, f"exit {result.returncode}: {result.stderr}"
                assert result.stdout == "HOOK-SAW:" + payload, (
                    "the hook must see the payload and the guard must add nothing to its output"
                )


class GuardReportCase(WorldTestCase):
    def assert_one_line_on_stderr_and_exit_0(
        self, result: subprocess.CompletedProcess[str]
    ) -> None:
        assert result.returncode == 0, f"exit {result.returncode}: {result.stderr}"
        assert len(result.stderr.splitlines()) == 1, f"stderr was {result.stderr!r}"

    def reported_text(self, result: subprocess.CompletedProcess[str]) -> tuple[dict, str]:
        self.assert_one_line_on_stderr_and_exit_0(result)
        output = required(hook_output(result.stdout))
        text = output["systemMessage"]
        assert "python3" in text, "the text must name python3"
        assert "3.9" in text, "the text must name version 3.9"
        return output, text

    def assert_form_for(self, result: subprocess.CompletedProcess[str], event: str) -> None:
        if event in STOP_EVENTS:
            self.assert_blocked(result)
            return
        output, text = self.reported_text(result)
        assert "decision" not in output, f"{event}: only a stop event is answered with a decision"
        specific = output["hookSpecificOutput"]
        assert specific["hookEventName"] == event
        assert specific["additionalContext"] == text, (
            f"{event}: the model must be sent what the user is shown"
        )
        if event == "PreToolUse":
            assert specific["permissionDecision"] == "allow"

    def assert_blocked(self, result: subprocess.CompletedProcess[str]) -> None:
        output, text = self.reported_text(result)
        assert output.get("decision") == "block"
        assert output["reason"] == text
        assert "hookSpecificOutput" not in output

    def assert_silent(self, result: subprocess.CompletedProcess[str], what: str) -> None:
        assert result.returncode == 0, f"{what}: exit {result.returncode}: {result.stderr}"
        assert result.stdout == "", f"{what}: stdout was {result.stdout!r}"
        assert result.stderr == "", f"{what}: stderr was {result.stderr!r}"

    def run_with_enforce(
        self, situation: Situation, value: str, payload: str
    ) -> subprocess.CompletedProcess[str]:
        world = self.new_world(situation)
        world.settings[ENFORCE_VARIABLE] = value
        return world.run_guard(payload)


class WithoutAUsablePython3TheGuardReportsInsteadOfRunningTheHook(GuardReportCase):
    def test_each_event_gets_the_failure_in_the_form_it_reads(self) -> None:
        for event in ALL_EVENTS:
            with self.subTest(event=event):
                world = self.new_world(no_python3_on_the_path)

                result = world.run_guard(payload_text(event))

                self.assert_form_for(result, event)

    def test_each_way_of_finding_no_usable_python3_gets_the_failure_at_a_session_start(
        self,
    ) -> None:
        for label, situation, never_run in NOT_FOUND:
            with self.subTest(situation=label):
                world = self.new_world(situation)

                result = world.run_guard(payload_text("SessionStart"))

                self.assert_form_for(result, "SessionStart")
                if never_run:
                    assert not world.python_runs.exists(), "the Apple python3 was run"

    def test_a_stop_already_continued_gets_no_output(self) -> None:
        for event in STOP_EVENTS:
            with self.subTest(event=event):
                world = self.new_world(no_python3_on_the_path)

                result = world.run_guard(payload_text(event, stop_hook_active=True))

                self.assert_one_line_on_stderr_and_exit_0(result)
                assert result.stdout == "", "a second block would loop the stop hook"


class WithoutAUsablePython3TheGuardFollowsTheEnforceSetting(GuardReportCase):
    def test_with_enforce_off_the_enforcement_events_are_silent_and_the_starts_still_get_the_failure(
        self,
    ) -> None:
        for event in ALL_EVENTS:
            with self.subTest(event=event):
                result = self.run_with_enforce(no_python3_on_the_path, "false", payload_text(event))

                if event in ENFORCEMENT_EVENTS:
                    self.assert_silent(result, event)
                else:
                    self.assert_form_for(result, event)

    def test_a_stop_is_silent_for_every_off_spelling_and_answered_for_every_other_value(
        self,
    ) -> None:
        rows = (
            ("0", False),
            ("No", False),
            ("OFF", False),
            ("true", True),
            ("", True),
        )
        for value, answered in rows:
            with self.subTest(enforce=value):
                result = self.run_with_enforce(no_python3_on_the_path, value, payload_text("Stop"))

                if answered:
                    self.assert_form_for(result, "Stop")
                else:
                    self.assert_silent(result, "Stop")


if __name__ == "__main__":
    unittest.main()
