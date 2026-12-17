"""What the says-who tests share: an isolated environment and the ways to run a hook."""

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

# Each test finishes within ten seconds, so a launch that outlasts this fails
# the test with room to report it.
HOOK_TIMEOUT = 8

# What a test never inherits: the variables that could point a hook at a real
# session's state or at the developer's own git and XDG configuration.
_SCRUBBED = ("CLAUDE_PLUGIN_DATA", "CLAUDE_PLUGIN_OPTION_ENFORCE")
_SCRUBBED_PREFIXES = ("XDG_", "GIT_")


def isolated_environment(
    home: Path,
    *,
    path_dirs: Sequence[str] | None = None,
    plugin_data: Path | None = None,
) -> dict[str, str]:
    """A child process's environment: a throwaway HOME, XDG directories and git config.

    Without `path_dirs` the rest of the caller's environment carries over,
    minus the variables a hook could be pointed at real state through. With
    `path_dirs` the environment is only what this function sets, PATH being
    those directories. CLAUDE_PLUGIN_DATA is set where `plugin_data` is given,
    as the harness sets it for a hook and as it is absent outside the harness.
    """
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
    """Drive a hook script's entry the way the harness does, as (exit code, stdout, stderr).

    The script runs in a child process under `env` and HOOK_TIMEOUT. With
    `cannot_write_files` the child's file-size limit is 0, so every write to a
    file fails the way a full disk fails it, which `chmod` cannot imitate for
    a process running as root.
    """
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
    """The command string and the time limit in seconds hooks.json gives the hook running `script`."""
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
    """Run the command hooks.json gives the hook running `script`, as Claude Code does.

    The command goes through `/bin/sh -c` in `cwd`, with CLAUDE_PLUGIN_ROOT
    exported to the plugin's folder and `stdin` as the payload. Without
    `timeout`, the hook's own time limit from hooks.json applies.
    """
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
    """A hook's JSON output, or None where it printed nothing."""
    return json.loads(stdout) if stdout.strip() else None


def required(output: dict | None) -> dict:
    """The hook's output, failing the test where the hook stayed silent."""
    if output is None:
        message = "the hook printed no output, and this test needs it"
        raise AssertionError(message)
    return output


def write_program(path: Path, body: str) -> None:
    """An executable `/bin/sh` script at `path`."""
    path.write_text(f"#!/bin/sh\n{body}\n")
    path.chmod(path.stat().st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)


class HookCase(unittest.TestCase):
    """A test that drives hook scripts against a throwaway home and plugin data folder."""

    def setUp(self) -> None:
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.env = isolated_environment(self.root / "home", plugin_data=self.root / "data")

    def transcript(self, *lines, name="session.jsonl") -> str:
        return write_transcript(self.root / name, *lines)

    def run_pass(self, script, payload, *, env=None, cannot_write_files=False) -> dict | None:
        """The output of a hook that exits 0, or None where it printed nothing."""
        code, stdout, stderr = run_hook(
            payload,
            env=self.env if env is None else env,
            script=script,
            cannot_write_files=cannot_write_files,
        )
        assert code == 0, f"exit {code}: {stderr}"
        return hook_output(stdout)
