"""Tests for hooks/run-hook.sh, the guard every hook command runs through.

Run from the plugin root:

    uv run --no-project --python 3.9 python -m unittest discover -s tests -p 'test_run_hook.py' -v

Each test builds a world in a temporary directory: a directory of stand-in
programs that becomes the child's whole PATH, and a HOME, TMPDIR and working
directory beside it. Stand-ins for python3, uname and xcode-select cover every
branch without a real interpreter or Apple's real stub. A stand-in python3
logs each run to a second temporary directory.

The three stand-ins are written once per module and hard-linked into each
world, because a freshly written executable is slow on its first run on macOS.
What differs between worlds reaches them through environment variables.
"""

from __future__ import annotations

import json
import os
import shlex
import stat
import subprocess
import sys
import tempfile
import unittest
from collections.abc import Callable
from pathlib import Path

from support import HOOK_TIMEOUT, HOOKS, hook_output, isolated_environment, required

GUARD = HOOKS / "run-hook.sh"

CONTEXT_EVENTS = ("SessionStart", "SubagentStart", "PostToolBatch")
STOP_EVENTS = ("Stop", "SubagentStop")
ALL_EVENTS = (*CONTEXT_EVENTS, "PreToolUse", *STOP_EVENTS)
ENFORCEMENT_EVENTS = ("PostToolBatch", "PreToolUse", *STOP_EVENTS)
DELIVERY_EVENTS = ("SessionStart", "SubagentStart")

ENFORCE_VARIABLE = "CLAUDE_PLUGIN_OPTION_ENFORCE"
OFF_SPELLINGS = ("false", "0", "No", "  OFF  ", "\tFalse\n")
ON_READINGS = ("", "   ", "on", "true", "1", "maybe", "disabled", "offf")

UNRECOGNIZED_PAYLOADS = (
    ("an unknown event", json.dumps({"hook_event_name": "UserPromptSubmit"})),
    ("no event name", json.dumps({"session_id": "abc"})),
    ("text that is not JSON", "this is not json"),
    ("a truncated payload", '{"hook_event_name": "Stop", '),
    ("no payload", ""),
)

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


def write_executable(program: Path, body: str) -> None:
    program.write_text("#!/bin/bash\n" + body)
    program.chmod(program.stat().st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)


def setUpModule() -> None:
    global _shared
    holder = tempfile.TemporaryDirectory()
    unittest.addModuleCleanup(holder.cleanup)
    _shared = Path(holder.name)
    for name, body in SHARED_BODIES.items():
        write_executable(_shared / name, body)


class World:
    """One child's machine: stand-in programs, a HOME, a TMPDIR, and a working directory."""

    def __init__(self, root: Path, records: Path) -> None:
        self.root = root
        self.stubs = root / "stubs"
        self.home = root / "home"
        self.tmp = root / "tmp"
        self.work = root / "work"
        for directory in (self.stubs, self.home, self.tmp, self.work):
            directory.mkdir()
        self.records = records
        self.python_runs = records / "python3-runs.txt"
        self.hook = root / "hook.py"
        self.hook.write_text(HOOK_SCRIPT)
        self.apple_python3: str | None = None
        self.settings = {"SW_PYTHON_RUNS": str(self.python_runs), "SW_REAL_PYTHON": sys.executable}
        self.uname("Linux")
        self.xcode_select(0)

    def install(self, name: str, body: str) -> None:
        write_executable(self.stubs / name, body)

    def link_shared(self, name: str) -> None:
        program = self.stubs / name
        if not program.exists():
            os.link(_shared / name, program)

    def python3(self, version_line: str) -> None:
        """A python3 that reports `version_line`, logs each run, and otherwise is the real interpreter."""
        self.link_shared("python3")
        self.settings["SW_PYTHON_VERSION"] = version_line

    def uname(self, kernel: str) -> None:
        self.link_shared("uname")
        self.settings["SW_KERNEL"] = kernel

    def xcode_select(self, exit_code: int) -> None:
        self.link_shared("xcode-select")
        self.settings["SW_XCODE_EXIT"] = str(exit_code)

    def install_downloaders(self) -> Path:
        """Stand-ins for the programs that fetch or install software, logging each call."""
        calls = self.records / "downloader-calls.txt"
        for name in ("curl", "wget", "uv", "brew", "pip"):
            self.install(name, f'echo "{name} $*" >> {shlex.quote(str(calls))}\n')
        return calls

    def run_guard(self, stdin: str) -> subprocess.CompletedProcess[str]:
        environment = isolated_environment(self.home, path_dirs=[str(self.stubs)])
        environment["TMPDIR"] = str(self.tmp)
        environment.update(self.settings)
        if self.apple_python3 is not None:
            environment["SAYS_WHO_APPLE_PYTHON3"] = self.apple_python3
        return subprocess.run(
            ["/bin/bash", str(GUARD), str(self.hook)],
            input=stdin,
            capture_output=True,
            text=True,
            check=False,
            env=environment,
            cwd=self.work,
            timeout=HOOK_TIMEOUT,
        )

    def snapshot(self) -> list[tuple[str, int, int]]:
        """Every path under the world with its size and modification time."""
        entries = []
        for path in [self.root, *sorted(self.root.rglob("*"))]:
            status = path.lstat()
            entries.append((str(path.relative_to(self.root)), status.st_size, status.st_mtime_ns))
        return entries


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
    ("no python3 on PATH", no_python3_on_the_path),
    ("python3 older than 3.9", python3_older_than_3_9),
    ("Apple's python3 without the developer tools", apple_stub_without_developer_tools),
)


class WorldTestCase(unittest.TestCase):
    def new_world(self, situation: Situation) -> World:
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        records = tempfile.TemporaryDirectory()
        self.addCleanup(records.cleanup)
        world = World(Path(root.name), Path(records.name))
        situation(world)
        return world


class WithAUsablePython3TheGuardRunsTheHook(WorldTestCase):
    def test_the_hook_gets_the_payload_and_its_output_comes_back_untouched(self) -> None:
        payload = json.dumps({"hook_event_name": "SessionStart", "note": "two  spaces"})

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
    def assert_one_line_on_stderr_and_exit_0(self, result: subprocess.CompletedProcess[str]) -> None:
        assert result.returncode == 0, f"exit {result.returncode}: {result.stderr}"
        assert len(result.stderr.splitlines()) == 1, f"stderr was {result.stderr!r}"

    def reported_text(self, result: subprocess.CompletedProcess[str]) -> tuple[dict, str]:
        """The stdout JSON and the text the user is shown, checked to name python3 3.9."""
        self.assert_one_line_on_stderr_and_exit_0(result)
        output = required(hook_output(result.stdout))
        text = output["systemMessage"]
        assert "python3" in text, "the text must name python3"
        assert "3.9" in text, "the text must name version 3.9"
        return output, text

    def assert_form_for(self, result: subprocess.CompletedProcess[str], event: str) -> None:
        output, text = self.reported_text(result)
        if event in STOP_EVENTS:
            assert output.get("decision") == "block", f"{event}: a stop must be blocked"
            assert output["reason"] == text, f"{event}: the model must be sent what the user is shown"
            assert "hookSpecificOutput" not in output
            return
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

    def run_with_enforce(self, situation: Situation, value: str, payload: str) -> subprocess.CompletedProcess[str]:
        world = self.new_world(situation)
        world.settings[ENFORCE_VARIABLE] = value
        return world.run_guard(payload)


class WithoutAUsablePython3TheGuardReportsInsteadOfRunningTheHook(GuardReportCase):
    def test_each_event_gets_the_failure_in_the_form_it_reads(self) -> None:
        for label, situation in NOT_FOUND:
            for event in ALL_EVENTS:
                with self.subTest(situation=label, event=event):
                    world = self.new_world(situation)

                    result = world.run_guard(json.dumps({"hook_event_name": event}))

                    self.assert_form_for(result, event)

    def test_a_stop_already_continued_gets_no_output(self) -> None:
        for label, situation in NOT_FOUND:
            for event in STOP_EVENTS:
                with self.subTest(situation=label, event=event):
                    world = self.new_world(situation)
                    payload = json.dumps({"hook_event_name": event, "stop_hook_active": True})

                    result = world.run_guard(payload)

                    self.assert_one_line_on_stderr_and_exit_0(result)
                    assert result.stdout == "", "a second block would loop the stop hook"

    def test_an_unknown_event_and_an_unreadable_payload_are_blocked(self) -> None:
        for label, payload in UNRECOGNIZED_PAYLOADS:
            with self.subTest(payload=label):
                world = self.new_world(no_python3_on_the_path)

                result = world.run_guard(payload)

                self.assert_blocked(result)

    def test_apple_python3_is_never_run_without_the_developer_tools(self) -> None:
        """The python3 at the Apple path is not run when `xcode-select -p` fails.

        `SAYS_WHO_APPLE_PYTHON3` stands in for the fixed path `/usr/bin/python3`,
        which a test cannot replace. It names the stand-in python3, whose log
        records every run, `--version` included.
        """
        world = self.new_world(apple_stub_without_developer_tools)

        result = world.run_guard(json.dumps({"hook_event_name": "SessionStart"}))

        self.reported_text(result)
        assert not world.python_runs.exists(), "the Apple python3 was run"

    def test_nothing_is_written_downloaded_or_installed(self) -> None:
        payloads = (
            json.dumps({"hook_event_name": "SessionStart"}),
            json.dumps({"hook_event_name": "Stop"}),
            json.dumps({"hook_event_name": "Stop", "stop_hook_active": True}),
            "this is not json",
        )
        for label, situation in NOT_FOUND:
            for payload in payloads:
                with self.subTest(situation=label, payload=payload):
                    world = self.new_world(situation)
                    calls = world.install_downloaders()
                    before = world.snapshot()

                    result = world.run_guard(payload)

                    self.assert_one_line_on_stderr_and_exit_0(result)
                    assert world.snapshot() == before, "the guard wrote or removed a file"
                    assert not calls.exists(), "the guard ran a downloader or installer"


def is_valid_json(text: str) -> bool:
    try:
        json.loads(text)
    except ValueError:
        return False
    return True


class WithoutAUsablePython3TheGuardFollowsTheEnforceSetting(GuardReportCase):
    def test_enforcement_events_with_a_valid_json_payload_draw_no_output(self) -> None:
        def event_only(event: str) -> str:
            return json.dumps({"hook_event_name": event})

        def every_kind_of_value(event: str) -> str:
            return json.dumps(
                {
                    "hook_event_name": event,
                    "tool_input": {"command": 'echo "} {" \\ done', "nested": {"deep": [1, -2.5e3, {"k": []}]}},
                    "flags": [True, False, None],
                    "text": "a } brace, a { brace, and a \"quote\"",
                },
                indent=2,
            )

        shapes = (("only the event name", event_only), ("every kind of value, nested", every_kind_of_value))
        settings = [(label, situation, "off") for label, situation in NOT_FOUND]
        settings += [("no python3 on PATH", no_python3_on_the_path, value) for value in OFF_SPELLINGS]
        for label, situation, value in settings:
            for event in ENFORCEMENT_EVENTS:
                for shape, build in shapes:
                    with self.subTest(situation=label, enforce=value, event=event, payload=shape):
                        result = self.run_with_enforce(situation, value, build(event))

                        self.assert_silent(result, event)

    def test_session_and_subagent_starts_still_get_the_failure(self) -> None:
        for label, situation in NOT_FOUND:
            for value in ("off", *OFF_SPELLINGS):
                for event in DELIVERY_EVENTS:
                    with self.subTest(situation=label, enforce=value, event=event):
                        result = self.run_with_enforce(situation, value, json.dumps({"hook_event_name": event}))

                        self.assert_form_for(result, event)

    def test_an_unknown_event_or_unreadable_payload_still_gets_the_failure(self) -> None:
        # (label, payload, the event whose form the failure takes, or None for a stop-style block)
        rows = [(label, payload, None) for label, payload in UNRECOGNIZED_PAYLOADS]
        rows += [
            ("a bare word where a member belongs", '{"hook_event_name":"Stop", garbage}', "Stop"),
            ("a missing colon", '{"hook_event_name":"PreToolUse", "session_id" "abc"}', "PreToolUse"),
            ("a missing comma", '{"hook_event_name":"SubagentStop" "session_id":"abc"}', "SubagentStop"),
            ("an unclosed string", '{"hook_event_name":"PostToolBatch", "session_id":"abc}', "PostToolBatch"),
            ("an unclosed inner object", '{"hook_event_name":"Stop", "tool_input":{"a":1}', "Stop"),
            ("an array closed by a brace", '{"hook_event_name":"PreToolUse", "list":[1, 2}', "PreToolUse"),
        ]
        for label, payload, event in rows:
            with self.subTest(label):
                result = self.run_with_enforce(no_python3_on_the_path, "off", payload)

                if event is None:
                    self.assert_blocked(result)
                else:
                    self.assert_form_for(result, event)

    def test_any_other_value_gets_the_failure_for_every_event(self) -> None:
        for value in ON_READINGS:
            for event in ALL_EVENTS:
                with self.subTest(enforce=value, event=event):
                    result = self.run_with_enforce(
                        no_python3_on_the_path, value, json.dumps({"hook_event_name": event})
                    )

                    self.assert_form_for(result, event)

    def test_strings_are_read_by_the_rules_of_json(self) -> None:
        # RFC 8259 section 7 sets which strings are valid; `json.loads` judges each payload here.
        # (label, text between the quotes), written raw so no escape changes before the guard sees it
        accepted = (
            ("an escaped quote", r"\""),
            ("an escaped backslash", r"\\"),
            ("an escaped slash", r"\/"),
            ("an escaped backspace", r"\b"),
            ("an escaped form feed", r"\f"),
            ("an escaped newline", r"\n"),
            ("an escaped carriage return", r"\r"),
            ("an escaped tab", r"\t"),
            ("a unicode escape", r"caf\u00e9 \u20AC"),
            ("an escaped quote straight before an escaped backslash", r'\"\\'),
            ("a string ending in an escaped backslash", r"ends here\\"),
            ("non-ASCII text", "caf\u00e9 \u2603 \u65e5\u672c\u8a9e"),
        )
        rejected = (
            ("an invalid escape", r"\x41"),
            ("a raw tab", "a\tb"),
            ("a raw newline", "a\nb"),
            ("a unicode escape with fewer than four hex digits", r"\u123"),
        )
        for readable, rows in ((True, accepted), (False, rejected)):
            for label, content in rows:
                payload = '{"hook_event_name":"PreToolUse","text":"' + content + '"}'
                with self.subTest(label):
                    assert is_valid_json(payload) is readable, "json.loads disagrees with the row's group"

                    result = self.run_with_enforce(no_python3_on_the_path, "off", payload)

                    if readable:
                        self.assert_silent(result, label)
                    else:
                        self.assert_form_for(result, "PreToolUse")


if __name__ == "__main__":
    unittest.main()
