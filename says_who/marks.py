"""The epistemic-mark vocabulary these hooks enforce.

Every other module reads the vocabulary from here and writes no mark token as
a literal.

A mark's meaning lives in the rule text and nowhere here.
"""

from dataclasses import dataclass

# A label names what the mark asks for.
NEEDS_SOURCE = "needs_source"
NEEDS_VERIFICATION = "needs_verification"


@dataclass(frozen=True)
class Mark:
    """A mark, its label, and the name a message lists it under."""

    token: str
    label: str
    name: str


VOCABULARY = (
    Mark(token="[?]", label=NEEDS_SOURCE, name="the unsourced mark"),
    Mark(token="[.?]", label=NEEDS_VERIFICATION, name="the secondhand mark"),
)

MARKS = tuple(mark.token for mark in VOCABULARY)

MARK_NAMES = {mark.token: mark.name for mark in VOCABULARY}
