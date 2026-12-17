#!/usr/bin/env python3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from says_who.delivery import deliver
from says_who.hookio import read_payload
from says_who.ledger import forget_turn, state_dir, turn_path
from says_who.mode import enforcing


def main() -> None:
    payload = read_payload()
    if enforcing() and payload.get("agent_id"):
        forget_turn(turn_path(state_dir(), payload))
    deliver("SubagentStart")


if __name__ == "__main__":
    main()
