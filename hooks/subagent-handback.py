#!/usr/bin/env python3
"""PreToolUse hook matched on SubagentHandback: denies a report that still carries a mark.

Reads the report a subagent in auto mode delivers through that tool and
denies it in place of a SubagentStop block, up to BLOCK_CAP denials in a
turn. Reads the model's own text for marks alone.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from says_who.hookio import emit, read_payload
from says_who.messages import at_limit_line, build_block, sent_back_line
from says_who.mode import enforcing
from says_who.output import deny, person_only
from says_who.passes import BLOCK_CAP, findings_for, flat, open_turn, record


def run_handback(payload) -> None:
    """Check the report a subagent delivers through SubagentHandback, before it is delivered.

    A PreToolUse hook matched on SubagentHandback receives the report as
    `tool_input.message`, and a `deny` makes Claude Code tell the subagent
    up to three times that its report was not delivered, after which the
    subagent ends with no report, per
    https://code.claude.com/docs/en/hooks. A deny therefore counts against
    the turn's block cap like a SubagentStop block, and a pass at the cap, or
    one that cannot record its denial, allows the handback and shows the user
    one line, so a report is delivered on the third try at the latest.
    """
    tool_input = payload.get("tool_input")
    message = tool_input.get("message") if isinstance(tool_input, dict) else None
    if not isinstance(message, str):
        sys.exit(0)
    turn = open_turn(payload, None)
    found = findings_for(message)
    counted = record(turn, found)

    if found:
        count = len(flat(found))
        if not turn.capped and counted:
            emit(deny(build_block(found, delegate=True), sent_back_line(count)))
        emit(person_only(at_limit_line(count, BLOCK_CAP)))
    sys.exit(0)


def main() -> None:
    if not enforcing():
        sys.exit(0)
    run_handback(read_payload())


if __name__ == "__main__":
    main()
