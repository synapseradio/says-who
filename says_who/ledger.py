from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from .hookio import parse_json

PLUGIN_DATA_ENV = "CLAUDE_PLUGIN_DATA"
STATE_DIR_NAME = "verify-marks"
SCAN_STATE_SUFFIX = ".scan-offset.json"
STALE_SECONDS = 24 * 60 * 60
DIR_MODE = 0o700


def fingerprint(text) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="surrogatepass")).hexdigest()


def state_dir() -> Path | None:
    plugin_data = os.environ.get(PLUGIN_DATA_ENV)
    return Path(plugin_data) / STATE_DIR_NAME if plugin_data else None


def state_path(directory, key) -> Path | None:
    if directory is None:
        return None
    safe = "".join(c for c in key if c.isalnum() or c in "-_")
    return directory / f"{safe or 'session'}.json"


def state_key(payload) -> str:
    return payload.get("agent_id") or payload.get("session_id") or "session"


def reported_path(directory, payload) -> Path | None:
    return state_path(directory, state_key(payload))


def turn_path(directory, payload) -> Path | None:
    return state_path(directory, f"{state_key(payload)}-stop-sent")


def offset_path(directory, transcript_path) -> Path:
    resolved = str(Path(transcript_path).resolve())
    return directory / f"{fingerprint(resolved)}{SCAN_STATE_SUFFIX}"


def prepare(directory) -> bool:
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
    if path is None:
        return None
    try:
        text = path.read_text()
    except (OSError, ValueError):
        return None
    return parse_json(text)


def write_json(path, value) -> bool:
    try:
        path.write_text(json.dumps(value))
    except OSError:
        return False
    return True


def unrecorded(groups, seen) -> dict[str, list[str]]:
    fresh = {}
    for key, lines in groups.items():
        kept = [line for line in lines if fingerprint(line) not in seen]
        if kept:
            fresh[key] = kept
    return fresh


def read_reported(path) -> list:
    reported = read_json(path)
    return reported if isinstance(reported, list) else []


def read_turn(path) -> tuple[list, int]:
    record = read_json(path)
    if not isinstance(record, dict):
        return [], 0
    sent, blocks = record.get("sent"), record.get("blocks")
    return (
        sent if isinstance(sent, list) else [],
        blocks if isinstance(blocks, int) and blocks > 0 else 0,
    )


def write_turn(path, sent, blocks) -> bool:
    return write_json(path, {"sent": sent, "blocks": blocks})


def forget_turn(path) -> None:
    if path is None:
        return
    try:
        path.unlink(missing_ok=True)
    except OSError:
        return
