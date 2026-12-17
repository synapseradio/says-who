from dataclasses import dataclass


@dataclass(frozen=True)
class Mark:
    token: str
    name: str


VOCABULARY = (
    Mark(token="[?]", name="unsourced"),
    Mark(token="[.?]", name="secondhand"),
)

MARKS = tuple(mark.token for mark in VOCABULARY)

MARK_NAMES = {mark.token: mark.name for mark in VOCABULARY}
