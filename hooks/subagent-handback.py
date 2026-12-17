#!/usr/bin/env python3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from says_who.hookio import read_payload
from says_who.mode import enforcing
from says_who.output import deny
from says_who.passes import open_turn, record, send_back_or_report_limit
from says_who.scan import marked_lines


def run_handback(payload) -> None:
    tool_input = payload.get("tool_input")
    message = tool_input.get("message") if isinstance(tool_input, dict) else None
    if not isinstance(message, str):
        sys.exit(0)
    turn = open_turn(payload, None)
    found = marked_lines([message])
    counted = record(turn, found)

    if found:
        send_back_or_report_limit(
            found,
            blocking=not turn.capped and counted,
            issued=turn.issued,
            delegate=True,
            refuse=deny,
        )
    sys.exit(0)


def main() -> None:
    if not enforcing():
        sys.exit(0)
    run_handback(read_payload())


if __name__ == "__main__":
    main()
