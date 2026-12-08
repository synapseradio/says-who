#!/usr/bin/env python3
"""SubagentStart hook: teaches the marks the other hooks enforce.

The rule text and the verification hooks are one unit, and delivery is the
half that produces the signal. The verification hooks match literal tokens, so
an agent that was never taught the vocabulary writes no mark, the scan comes
back empty, and the verification pass is inert.
A spawned agent needs the text for the same reason a session does.

Runs on every SubagentStart spawn, since additionalContext does not outlive a
compaction and each firing re-delivers the text, per
https://code.claude.com/docs/en/hooks
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from says_who.delivery import deliver
from says_who.hookio import read_payload


def main() -> None:
    read_payload()
    deliver("SubagentStart")


if __name__ == "__main__":
    main()
