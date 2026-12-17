#!/usr/bin/env python3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from says_who.hookio import read_payload
from says_who.mode import enforcing
from says_who.passes import stop_pass


def main() -> None:
    if not enforcing():
        sys.exit(0)
    stop_pass(read_payload(), delegate=False)


if __name__ == "__main__":
    main()
