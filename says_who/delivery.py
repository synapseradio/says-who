"""The rule text this plugin teaches a session."""

from pathlib import Path

from says_who.hookio import emit
from says_who.output import model_only_context

DIVIDER = "---"

RULE_BODY = Path(__file__).resolve().parent.parent / "rule-text" / "says-who.md"


def after_divider(raw) -> str:
    """Everything past the first divider line, or all of it without one."""
    lines = raw.splitlines()
    for number, line in enumerate(lines):
        if line.strip() == DIVIDER:
            return "\n".join(lines[number + 1 :])
    return raw


def rule_text(path=None) -> str:
    """The teaching half of the rule file, empty where it cannot be read."""
    try:
        raw = (path or RULE_BODY).read_text()
    except OSError:
        return ""
    return after_divider(raw).strip()


def deliver(event: str) -> None:
    """Print the rule text as `event`'s model-only context and exit 0; print nothing where it is empty."""
    text = rule_text()
    if not text:
        raise SystemExit(0)
    emit(model_only_context(event, text))
