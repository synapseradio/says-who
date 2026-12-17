from pathlib import Path

from says_who.hookio import emit
from says_who.output import model_only_context

DIVIDER = "---"

RULE_BODY = Path(__file__).resolve().parent.parent / "rule-text" / "says-who.md"


def after_divider(raw) -> str:
    lines = raw.splitlines()
    for number, line in enumerate(lines):
        if line.strip() == DIVIDER:
            return "\n".join(lines[number + 1 :])
    return raw


def rule_text(path=None) -> str:
    try:
        raw = (path or RULE_BODY).read_text()
    except OSError:
        return ""
    return after_divider(raw).strip()


def deliver(event: str) -> None:
    text = rule_text()
    if not text:
        raise SystemExit(0)
    emit(model_only_context(event, text))
