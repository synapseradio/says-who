"""The records of what the passes have reported, and of what a turn has blocked."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

PLUGIN_DATA_ENV = "CLAUDE_PLUGIN_DATA"
STATE_DIR_NAME = "verify-marks"
STALE_SECONDS = 24 * 60 * 60
DIR_MODE = 0o700


def fingerprint(text) -> str:
    """An identity for a text, carrying none of it."""
    return hashlib.sha256(text.encode("utf-8", errors="surrogatepass")).hexdigest()


def state_dir() -> Path | None:
    """The records' directory inside the plugin's data directory, or None where none is named.

    The harness sets PLUGIN_DATA_ENV to a directory that outlives a plugin
    update, per
    https://code.claude.com/docs/en/plugins-reference
    """
    plugin_data = os.environ.get(PLUGIN_DATA_ENV)
    return Path(plugin_data) / STATE_DIR_NAME if plugin_data else None


def state_path(directory, key) -> Path | None:
    """The record file for `key`, or None where `directory` is None."""
    if directory is None:
        return None
    safe = "".join(c for c in key if c.isalnum() or c in "-_")
    return directory / f"{safe or 'session'}.json"


def state_key(payload) -> str:
    """The identity whose reported lines this payload's record holds.

    The harness sends agent_id from within a subagent alone, per
    https://docs.claude.com/en/docs/claude-code/hooks
    """
    return payload.get("agent_id") or payload.get("session_id") or "session"


def reported_path(directory, payload) -> Path | None:
    """The record of the lines a PostToolBatch pass has reported to this payload's agent."""
    return state_path(directory, state_key(payload))


def turn_path(directory, payload) -> Path | None:
    """The record of what the open turn of this payload's agent has sent back."""
    return state_path(directory, f"{state_key(payload)}-stop-sent")


def prepare(directory) -> bool:
    """Make the directory, reporting whether there is one to write in."""
    if directory is None:
        return False
    try:
        directory.mkdir(parents=True, exist_ok=True, mode=DIR_MODE)
    except OSError:
        return False
    return True


def prune(directory, now) -> None:
    for path in (*directory.glob("*.json"), *directory.glob("*.jsonl")):
        try:
            if now - path.stat().st_mtime > STALE_SECONDS:
                path.unlink()
        except OSError:
            continue


def read_json(path) -> object:
    """The value stored at `path`, or None where it is missing or unreadable."""
    if path is None:
        return None
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError, RecursionError):
        return None


def write_json(path, value) -> bool:
    """Store `value` at `path`, reporting whether it was written."""
    try:
        path.write_text(json.dumps(value))
    except OSError:
        return False
    return True


def unrecorded(groups, seen) -> dict[str, list[str]]:
    """The lines of each group whose fingerprint is not in `seen`, empty groups dropped."""
    fresh = {}
    for key, lines in groups.items():
        kept = [line for line in lines if fingerprint(line) not in seen]
        if kept:
            fresh[key] = kept
    return fresh


def read_reported(path) -> list:
    reported = read_json(path)
    return reported if isinstance(reported, list) else []


def write_reported(path, reported) -> bool:
    """Store the reported lines' fingerprints, reporting whether they were written."""
    return write_json(path, reported)


def read_turn(path) -> tuple[list, int]:
    """The lines a turn has sent the model and the blocks it has drawn, as (list, int)."""
    record = read_json(path)
    if not isinstance(record, dict):
        return [], 0
    sent, blocks = record.get("sent"), record.get("blocks")
    return (
        sent if isinstance(sent, list) else [],
        blocks if isinstance(blocks, int) and blocks > 0 else 0,
    )


def write_turn(path, sent, blocks) -> bool:
    """Store a turn's record, reporting whether it was written."""
    return write_json(path, {"sent": sent, "blocks": blocks})


def forget_turn(path) -> None:
    """Remove a turn's record, so the turn's next pass starts it over."""
    if path is None:
        return
    try:
        path.unlink(missing_ok=True)
    except OSError:
        return
