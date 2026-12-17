"""How a hook reads its payload and prints its answer."""

import json
import sys
from typing import Any, NoReturn


def read_payload() -> Any:
    """The JSON object on stdin. On any other input, exit 0 with nothing printed."""
    try:
        payload = json.load(sys.stdin)
    except (ValueError, RecursionError):
        sys.exit(0)
    if not isinstance(payload, dict):
        sys.exit(0)
    return payload


def emit(output: dict) -> NoReturn:
    """Print one hook output as JSON on stdout and exit 0."""
    json.dump(output, sys.stdout)
    sys.exit(0)
