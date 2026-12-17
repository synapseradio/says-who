#!/usr/bin/env python3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from says_who.delivery import deliver
from says_who.hookio import read_payload


def main() -> None:
    read_payload()
    deliver("SessionStart")


if __name__ == "__main__":
    main()
