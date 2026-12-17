from dataclasses import dataclass


@dataclass(frozen=True)
class Mark:
    token: str
    name: str


VOCABULARY = (
    Mark(token="[?]", name="the unsourced mark"),
    Mark(token="[.?]", name="the secondhand mark"),
)

MARKS = tuple(mark.token for mark in VOCABULARY)

MARK_NAMES = {mark.token: mark.name for mark in VOCABULARY}
