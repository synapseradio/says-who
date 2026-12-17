from __future__ import annotations

import json
import re
import resource
import stat
import subprocess
import sys
import tempfile
import unittest
from collections.abc import Mapping
from pathlib import Path

from fixtures import write_transcript

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
HOOKS = PLUGIN_ROOT / "hooks"

HOOK_TIMEOUT = 8

ENFORCE_VARIABLE = "CLAUDE_PLUGIN_OPTION_ENFORCE"
PLUGIN_DATA_VARIABLE = "CLAUDE_PLUGIN_DATA"

DEFAULT_PATH = "/usr/bin:/bin"

PLUGIN_FILE_IN_COMMAND = re.compile(r'"\$\{CLAUDE_PLUGIN_ROOT\}/([^"]+)"')


def isolated_environment(
    root: Path,
    *,
    path: str = DEFAULT_PATH,
    plugin_data: Path | None = None,
    named: Mapping[str, str] | None = None,
) -> dict[str, str]:
    home, temporary = root / "home", root / "tmp"
    for folder in (home, temporary, working_folder(root)):
        folder.mkdir(exist_ok=True)
    environment = {"HOME": str(home), "TMPDIR": str(temporary), "PATH": path}
    if plugin_data is not None:
        environment[PLUGIN_DATA_VARIABLE] = str(plugin_data)
    return {**environment, **(named or {})}


def working_folder(root: Path) -> Path:
    return root / "work"


def _limit_file_size() -> None:
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))


def wired_hook(
    event: str, tool_name: str | None = None, plugin_root: Path = PLUGIN_ROOT
) -> str:
    wiring = json.loads((plugin_root / "hooks" / "hooks.json").read_text())["hooks"]
    found = [
        hook
        for entry in wiring.get(event, [])
        if "matcher" not in entry or entry["matcher"] == tool_name
        for hook in entry["hooks"]
    ]
    if len(found) != 1:
        message = f"hooks.json wires {len(found)} hooks to {event} for tool {tool_name!r}"
        raise LookupError(message)
    return found[0]["command"]


def run_wired_command(
    event: str,
    stdin: str,
    *,
    env: dict[str, str],
    cwd: Path,
) -> subprocess.CompletedProcess[str]:
    command = wired_hook(event)
    return subprocess.run(
        ["/bin/sh", "-c", command],
        input=stdin,
        capture_output=True,
        encoding="utf-8",
        check=False,
        env={**env, "CLAUDE_PLUGIN_ROOT": str(PLUGIN_ROOT)},
        cwd=cwd,
        timeout=HOOK_TIMEOUT,
    )


def hook_output(stdout: str) -> dict | None:
    return json.loads(stdout) if stdout.strip() else None


def required(output: dict | None) -> dict:
    if output is None:
        message = "the hook printed no output, and this test needs it"
        raise AssertionError(message)
    return output


def write_program(path: Path, body: str) -> None:
    path.write_text(f"#!/bin/sh\n{body}\n")
    path.chmod(path.stat().st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)


def scratch_directory(case: unittest.TestCase) -> Path:
    scratch = tempfile.TemporaryDirectory()
    case.addCleanup(scratch.cleanup)
    return Path(scratch.name)


class HookCase(unittest.TestCase):
    def setUp(self) -> None:
        self.root = scratch_directory(self)
        self.data = self.root / "data"
        self.env = isolated_environment(self.root, plugin_data=self.data)

    def transcript(self, *lines, name="session.jsonl") -> str:
        return write_transcript(self.root / name, *lines)

    def enforce_set_to(self, value: str) -> dict[str, str]:
        return {**self.env, ENFORCE_VARIABLE: value}

    def assert_person_line_alone(self, result, line) -> None:
        assert result == {"systemMessage": line}, (
            f"expected the person line {line!r} alone: {result}"
        )

    def fire(
        self,
        payload: dict,
        *,
        env: dict[str, str] | None = None,
        plugin_root: Path = PLUGIN_ROOT,
        cannot_write_files: bool = False,
    ) -> dict | None:
        command = wired_hook(payload["hook_event_name"], payload.get("tool_name"), plugin_root)
        script = plugin_root / PLUGIN_FILE_IN_COMMAND.findall(command)[-1]
        try:
            completed = subprocess.run(
                [sys.executable, "-B", str(script)],
                input=json.dumps(payload),
                capture_output=True,
                encoding="utf-8",
                check=False,
                env=self.env if env is None else env,
                cwd=working_folder(self.root),
                timeout=HOOK_TIMEOUT,
                preexec_fn=_limit_file_size if cannot_write_files else None,
            )
        except subprocess.TimeoutExpired:
            self.fail(f"the hook took longer than {HOOK_TIMEOUT} seconds")
        assert completed.returncode == 0, f"exit {completed.returncode}: {completed.stderr}"
        return hook_output(completed.stdout)
