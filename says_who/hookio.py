import json
import sys
from typing import Any, NoReturn


def parse_json(text) -> Any:
    try:
        return json.loads(text)
    except (ValueError, RecursionError):
        return None


def read_payload() -> Any:
    try:
        text = sys.stdin.read()
    except ValueError:
        sys.exit(0)
    payload = parse_json(text)
    if not isinstance(payload, dict):
        sys.exit(0)
    return payload


def emit(output: dict) -> NoReturn:
    json.dump(output, sys.stdout)
    sys.exit(0)
