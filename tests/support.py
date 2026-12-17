from __future__ import annotations

import json
import os
import resource
import stat
import subprocess
import sys
import tempfile
import unittest
from collections.abc import Sequence
from pathlib import Path

from fixtures import write_transcript

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
HOOKS = PLUGIN_ROOT / "hooks"
SESSION_START = HOOKS / "session-start.py"
SUBAGENT_START = HOOKS / "subagent-start.py"
POST_TOOL_BATCH = HOOKS / "post-tool-batch.py"
SUBAGENT_HANDBACK = HOOKS / "subagent-handback.py"
STOP = HOOKS / "stop.py"
SUBAGENT_STOP = HOOKS / "subagent-stop.py"

HOOK_TIMEOUT = 8

ENFORCE_VARIABLE = "CLAUDE_PLUGIN_OPTION_ENFORCE"

_SCRUBBED = ("CLAUDE_PLUGIN_DATA", ENFORCE_VARIABLE)
_SCRUBBED_PREFIXES = ("XDG_", "GIT_")


def isolated_environment(
    home: Path,
    *,
    path_dirs: Sequence[str] | None = None,
    plugin_data: Path | None = None,
) -> dict[str, str]:
    inherited = (
        {}
        if path_dirs is not None
        else {
            key: value
            for key, value in os.environ.items()
            if key not in _SCRUBBED and not key.startswith(_SCRUBBED_PREFIXES)
        }
    )
    environment = {
        **inherited,
        "HOME": str(home),
        "XDG_CONFIG_HOME": str(home / ".config"),
        "XDG_DATA_HOME": str(home / ".local" / "share"),
        "XDG_STATE_HOME": str(home / ".local" / "state"),
        "XDG_CACHE_HOME": str(home / ".cache"),
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
    }
    if path_dirs is not None:
        environment["PATH"] = os.pathsep.join(path_dirs)
    if plugin_data is not None:
        environment["CLAUDE_PLUGIN_DATA"] = str(plugin_data)
    return environment


def _limit_file_size() -> None:
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))


def run_hook(
    payload,
    *,
    env: dict[str, str],
    script: Path,
    cannot_write_files: bool = False,
) -> tuple[int, str, str]:
    completed = subprocess.run(
        [sys.executable, str(script)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        check=False,
        env=env,
        timeout=HOOK_TIMEOUT,
        preexec_fn=_limit_file_size if cannot_write_files else None,
    )
    return completed.returncode, completed.stdout, completed.stderr


def hook_command(script: Path) -> tuple[str, int]:
    for matchers in json.loads((HOOKS / "hooks.json").read_text())["hooks"].values():
        for matcher in matchers:
            for hook in matcher["hooks"]:
                if hook["command"].endswith(f'/hooks/{script.name}"'):
                    return hook["command"], hook["timeout"]
    message = f"hooks.json wires no hook to {script.name}"
    raise LookupError(message)


def run_hook_command(
    script: Path,
    stdin: str,
    *,
    env: dict[str, str],
    cwd: Path,
    timeout: float | None = None,
) -> subprocess.CompletedProcess[str]:
    command, hook_limit = hook_command(script)
    return subprocess.run(
        ["/bin/sh", "-c", command],
        input=stdin,
        capture_output=True,
        text=True,
        check=False,
        env={**env, "CLAUDE_PLUGIN_ROOT": str(PLUGIN_ROOT)},
        cwd=cwd,
        timeout=hook_limit if timeout is None else timeout,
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
        self.env = isolated_environment(self.root / "home", plugin_data=self.root / "data")

    def transcript(self, *lines, name="session.jsonl") -> str:
        return write_transcript(self.root / name, *lines)

    def run_pass(self, script, payload, *, env=None, cannot_write_files=False) -> dict | None:
        try:
            code, stdout, stderr = run_hook(
                payload,
                env=self.env if env is None else env,
                script=script,
                cannot_write_files=cannot_write_files,
            )
        except subprocess.TimeoutExpired:
            self.fail(f"the hook took longer than {HOOK_TIMEOUT} seconds")
        assert code == 0, f"exit {code}: {stderr}"
        return hook_output(stdout)
