"""The epistemic-mark vocabulary these hooks enforce.

Every other module reads the vocabulary from here and writes no mark token as
a literal.

A mark's meaning lives in the rule text and nowhere here. What lives here is
what to do about a mark, which is the plugin's half of the pair.
"""

from dataclasses import dataclass

from .templates import (
    SECONDHAND_CARRY,
    SECONDHAND_RESOLVE,
    UNSOURCED_CARRY,
    UNSOURCED_RESOLVE,
)

# A label names what the mark asks for. It is the class: nothing groups the
# marks above this, since each one carries its own two acts.
NEEDS_SOURCE = "needs_source"
NEEDS_VERIFICATION = "needs_verification"


@dataclass(frozen=True)
class Mark:
    """A mark, its label, and the two acts that close it.

    `resolve` is the act that checks the marked claim. `carry` is the act for
    a claim whose check is out of reach, where the marked line stands. Each
    is a template holding a `{mark_name}` placeholder.
    """

    token: str
    label: str
    name: str
    resolve: str
    carry: str


VOCABULARY = (
    Mark(
        token="[?]",
        label=NEEDS_SOURCE,
        name="the unsourced mark",
        resolve=UNSOURCED_RESOLVE,
        carry=UNSOURCED_CARRY,
    ),
    Mark(
        token="[.?]",
        label=NEEDS_VERIFICATION,
        name="the secondhand mark",
        resolve=SECONDHAND_RESOLVE,
        carry=SECONDHAND_CARRY,
    ),
)

MARKS = tuple(mark.token for mark in VOCABULARY)

MARK_NAMES = {mark.token: mark.name for mark in VOCABULARY}

MARK_RESOLVE = {mark.token: mark.resolve for mark in VOCABULARY}

MARK_CARRY = {mark.token: mark.carry for mark in VOCABULARY}
