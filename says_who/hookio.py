import json
import sys
from typing import Any, NoReturn


def read_payload() -> Any:
    try:
        payload = json.load(sys.stdin)
    except (ValueError, RecursionError):
        sys.exit(0)
    if not isinstance(payload, dict):
        sys.exit(0)
    return payload


def emit(output: dict) -> NoReturn:
    json.dump(output, sys.stdout)
    sys.exit(0)
