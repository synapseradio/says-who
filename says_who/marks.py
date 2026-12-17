"""The epistemic-mark vocabulary these hooks enforce.

Every other module reads the vocabulary from here and writes no mark token as
a literal.

A mark's meaning lives in the rule text and nowhere here.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Mark:
    """A mark and the name a message lists it under."""

    token: str
    name: str


VOCABULARY = (
    Mark(token="[?]", name="the unsourced mark"),
    Mark(token="[.?]", name="the secondhand mark"),
)

MARKS = tuple(mark.token for mark in VOCABULARY)

MARK_NAMES = {mark.token: mark.name for mark in VOCABULARY}
