#!/usr/bin/env python3
"""SubagentStart hook: teaches the marks the other hooks enforce.

The rule text and the verification hooks are one unit, and delivery is the
half that produces the signal. The verification hooks match literal tokens, so
an agent that was never taught the vocabulary writes no mark, the scan comes
back empty, and the verification pass is inert.
A spawned agent needs the text for the same reason a session does.

Claude Code fires SubagentStart again when it resumes a finished subagent, so
the hook also removes that subagent's turn record, and the resumed turn's
blocks count from zero, per
https://code.claude.com/docs/en/hooks#subagentstart

Runs on every SubagentStart spawn, since additionalContext does not outlive a
compaction and each firing re-delivers the text, per
https://code.claude.com/docs/en/hooks
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from says_who.delivery import deliver
from says_who.hookio import read_payload
from says_who.ledger import forget_turn, state_dir, state_key, state_path
from says_who.mode import enforcing


def main() -> None:
    payload = read_payload()
    # Without an agent_id, state_key names the session's own record.
    if enforcing() and payload.get("agent_id"):
        forget_turn(state_path(state_dir(), f"{state_key(payload)}-stop-sent"))
    deliver("SubagentStart")


if __name__ == "__main__":
    main()
