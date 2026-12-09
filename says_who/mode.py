"""Whether the plugin's enforcement hooks act, read from the `enforce` plugin option."""

import os
from collections.abc import Mapping

OPTION_ENV = "CLAUDE_PLUGIN_OPTION_ENFORCE"
OFF_VALUES = frozenset({"false", "0", "no", "off"})


def enforcing(environ: Mapping[str, str] = os.environ) -> bool:
    """False only where OPTION_ENV, stripped and lowercased, is in OFF_VALUES."""
    return environ.get(OPTION_ENV, "").strip().lower() not in OFF_VALUES
