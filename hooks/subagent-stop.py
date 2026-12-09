#!/usr/bin/env python3
"""SubagentStop hook: checks the report a delegate ends with.

Blocks on a pass that finds a line still owed an act, up to BLOCK_CAP blocks
in a turn. Reads the model's own text for marks alone, and stays silent about
lines the model was already sent.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from says_who.hookio import read_payload
from says_who.mode import enforcing
from says_who.passes import stop_pass


def main() -> None:
    if not enforcing():
        sys.exit(0)
    stop_pass(read_payload(), event="SubagentStop", delegate=True)


if __name__ == "__main__":
    main()
