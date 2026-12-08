"""How a hook reads its payload and prints its answer."""

import json
import sys
from typing import Any, NoReturn


def read_payload() -> Any:
    """The JSON value on stdin. On invalid JSON, exit 0 with nothing printed."""
    try:
        return json.load(sys.stdin)
    except ValueError:
        sys.exit(0)


def emit(output: dict) -> NoReturn:
    """Print one hook output as JSON on stdout and exit 0."""
    json.dump(output, sys.stdout)
    sys.exit(0)
