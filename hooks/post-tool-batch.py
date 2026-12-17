#!/usr/bin/env python3
"""PostToolBatch hook: reports each marked line of the open turn once per session.

Never blocks. Speaks only after a batch holding a write call, and skips a
line the turn's record shows a Stop, SubagentStop or handback pass already
sent. Reads the model's own text for marks alone.
"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from says_who.hookio import emit, read_payload
from says_who.ledger import (
    fingerprint,
    prepare,
    prune,
    read_reported,
    read_turn,
    state_dir,
    state_key,
    state_path,
    unrecorded,
    write_reported,
)
from says_who.messages import build_context, mid_turn_line
from says_who.mode import enforcing
from says_who.output import context
from says_who.passes import flat
from says_who.scan import batch_transcript, last_turn_text, marked_lines

# The tools whose calls can carry a claim out of the agent's hands. Bash and
# MCP tools stay out, since their side effects cannot be told from the name.
WRITE_TOOLS = frozenset({"Edit", "Write", "NotebookEdit", "Agent", "SendMessage"})


def holds_write_call(payload) -> bool:
    """Whether the batch holds a write call, true where the payload lists no calls."""
    calls = payload.get("tool_calls")
    if not isinstance(calls, list):
        return True
    return any(isinstance(call, dict) and call.get("tool_name") in WRITE_TOOLS for call in calls)


def run_batch(payload) -> None:
    if not holds_write_call(payload):
        sys.exit(0)
    transcript = batch_transcript(payload)
    if not transcript or not Path(transcript).exists():
        sys.exit(0)
    lines_by_mark = marked_lines(last_turn_text(transcript))
    directory = state_dir()
    if not prepare(directory):
        sys.exit(0)
    prune(directory, time.time())
    path = state_path(directory, state_key(payload))
    reported = read_reported(path)
    sent, _ = read_turn(state_path(directory, f"{state_key(payload)}-stop-sent"))
    seen = set(reported) | set(sent)
    fresh = unrecorded(lines_by_mark, seen)
    if not fresh:
        sys.exit(0)
    lines = flat(fresh)
    for line in lines:
        fp = fingerprint(line)
        if fp not in seen:
            seen.add(fp)
            reported.append(fp)
    if not write_reported(path, reported):
        sys.exit(0)
    emit(
        context(
            "PostToolBatch",
            build_context(fresh, delegate=bool(payload.get("agent_id"))),
            mid_turn_line(len(lines)),
        )
    )


def main() -> None:
    if not enforcing():
        sys.exit(0)
    run_batch(read_payload())


if __name__ == "__main__":
    main()
