#!/usr/bin/env python3
"""PreToolUse hook matched on SubagentHandback: denies a report that still carries a mark.

Reads the report a subagent in auto mode delivers through that tool and
denies it in place of a SubagentStop block, up to BLOCK_CAP denials in a
turn. Reads the model's own text for marks alone, and stays silent about
lines the model was already sent.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from says_who.hookio import emit, read_payload
from says_who.messages import Mode, build_findings
from says_who.output import context, deny
from says_who.passes import findings_for, message_for, open_turn, record


def run_handback(payload) -> None:
    """Check the report a subagent delivers through SubagentHandback, before it is delivered.

    A PreToolUse hook matched on SubagentHandback receives the report as
    `tool_input.message`, and a `deny` makes Claude Code tell the subagent
    up to three times that its report was not delivered, after which the
    subagent ends with no report, per
    https://code.claude.com/docs/en/hooks. A deny therefore counts against
    the turn's block cap like a SubagentStop block, and a pass at the cap, or
    one that cannot record its denial, allows the handback with its findings
    as context, so a report is delivered on the third try at the latest.
    """
    tool_input = payload.get("tool_input")
    message = tool_input.get("message") if isinstance(tool_input, dict) else None
    if not isinstance(message, str):
        sys.exit(0)
    turn = open_turn(payload, None)
    found = findings_for(message, turn, delegate=True)
    counted = record(turn, found)

    event = "PreToolUse"
    if found.owed:
        denying = not turn.capped and counted
        text = message_for(Mode.BLOCK if denying else Mode.CAPPED, found, True)
        if denying:
            emit(deny(text))
        emit(context(event, text))
    if found.relay:
        emit(context(event, build_findings(Mode.NOTICE, {}, found.relay, True)))
    sys.exit(0)


def main() -> None:
    run_handback(read_payload())


if __name__ == "__main__":
    main()
