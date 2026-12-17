"""The messages the hooks hand back when they find a mark, assembled from the parts in `templates`."""

from .marks import MARK_NAMES
from .templates import (
    BLOCK_MESSAGE,
    LINE_BREAK,
    MARK_LISTING,
    MARKED_LINE,
    MID_TURN_NOTICE,
    PART_BREAK,
    PERSON_AT_LIMIT,
    PERSON_MANY_LINES,
    PERSON_MID_TURN,
    PERSON_ONE_LINE,
    PERSON_SENT_BACK,
    PERSON_UNSOURCED,
    SUBAGENT_RESPONSE,
    TOP_LEVEL_RESPONSE,
)


def _listings(lines_by_mark) -> str:
    """One listing per detected mark: the token, its name, then its lines."""
    return PART_BREAK.join(
        MARK_LISTING.format(
            token=mark,
            mark_name=MARK_NAMES[mark],
            marked_lines=LINE_BREAK.join(MARKED_LINE.format(marked_line=line) for line in lines),
        )
        for mark, lines in lines_by_mark.items()
    )


def _message(parts, lines_by_mark, delegate) -> str:
    """`parts` joined in order, each placeholder filled. `delegate` picks the noun for what the writer sends next."""
    return PART_BREAK.join(parts).format(
        response=SUBAGENT_RESPONSE if delegate else TOP_LEVEL_RESPONSE,
        mark_listings=_listings(lines_by_mark),
    )


def _person_line(template, count, **fields) -> str:
    lines = PERSON_ONE_LINE if count == 1 else PERSON_MANY_LINES
    return template.format(count=count, lines=lines, **fields)


def sent_back_line(count) -> str:
    """The line the user sees when a pass blocks or denies on `count` marked lines."""
    return _person_line(PERSON_SENT_BACK, count)


def at_limit_line(count, cap) -> str:
    """The line the user sees when a pass finds `count` marked lines after `cap` blocks."""
    return _person_line(PERSON_AT_LIMIT, count, cap=cap)


def unsourced_line(count) -> str:
    """The line the user sees when a pass lets `count` marked lines stand with fewer blocks on record than the cap."""
    return _person_line(PERSON_UNSOURCED, count)


def mid_turn_line(count) -> str:
    """The line the user sees when the batch pass notes `count` marked lines."""
    return _person_line(PERSON_MID_TURN, count)


def build_block(lines_by_mark, delegate=False) -> str:
    """The message a Stop, SubagentStop or handback pass blocks with, listing `lines_by_mark` by mark."""
    return _message(BLOCK_MESSAGE, lines_by_mark, delegate)


def build_context(lines_by_mark, delegate=False) -> str:
    """The additionalContext the batch pass hands back mid-turn.

    MID_TURN_NOTICE opens on a finding and follows it with its act, since
    additionalContext framed as an out-of-band command can read as an
    injection, per https://code.claude.com/docs/en/hooks
    """
    return _message(MID_TURN_NOTICE, lines_by_mark, delegate)
