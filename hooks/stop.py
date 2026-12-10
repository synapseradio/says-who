#!/usr/bin/env python3
"""Stop hook: blocks a reply that still carries a marked line.

Blocks on a pass that finds a marked line, up to BLOCK_CAP blocks in a turn;
past the cap it shows the user one line and sends the model nothing. Reads
the model's own text for marks alone.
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
    stop_pass(read_payload(), event="Stop", delegate=False)


if __name__ == "__main__":
    main()
