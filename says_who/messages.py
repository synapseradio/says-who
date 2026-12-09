"""The messages the hooks hand back when they find a mark, assembled from the parts in `templates`."""

from enum import Enum

from .marks import MARK_CARRY, MARK_NAMES, MARK_RESOLVE, MARKS
from .templates import (
    BLOCK_LIMIT_NOTICE,
    FIRST_BLOCK,
    LATER_BLOCK,
    LATER_BLOCK_WITH_NEW_LINES,
    LINE_BREAK,
    MARK_LISTING,
    MARKED_LINE,
    MID_TURN_NOTICE,
    PART_BREAK,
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


def _acts(act_by_mark, *groups) -> str:
    """The act of each mark any group lists, in vocabulary order.

    Reading the marks from the groups is what keeps a reply carrying one mark
    from reading an instruction about another.
    """
    return PART_BREAK.join(
        act_by_mark[mark].format(mark_name=MARK_NAMES[mark])
        for mark in MARKS
        if any(mark in group for group in groups)
    )


def _merged(*groups) -> dict:
    """The groups as one, each mark's lines in group order."""
    return {
        mark: lines
        for mark in MARKS
        if (lines := [line for group in groups for line in group.get(mark, [])])
    }


def _message(parts, delegate, *groups, **listings) -> str:
    """`parts` joined in order, each placeholder filled.

    `groups` hold the lines the message lists, keyed by mark, and decide which
    marks' acts it carries. `listings` fills the listing placeholders.
    """
    return PART_BREAK.join(parts).format(
        response=SUBAGENT_RESPONSE if delegate else TOP_LEVEL_RESPONSE,
        check_acts=_acts(MARK_RESOLVE, *groups),
        stay_acts=_acts(MARK_CARRY, *groups),
        **listings,
    )


class Mode(Enum):
    """What a pass does with its findings: block on them, or carry them past the cap."""

    BLOCK = "block"
    CAPPED = "capped"


def build_findings(
    mode,
    lines_by_mark,
    delegate=False,
    standing=None,
) -> str:
    """The message a Stop pass returns for what it found.

    `lines_by_mark` holds the lines found marked for the first time, keyed by
    mark. `standing` holds the lines a block already sent back once, which a
    later pass found still marked and not yet opened on, keyed by mark.
    `delegate` picks the noun for what the writer sends next.

    A capped pass lists both groups as one under BLOCK_LIMIT_NOTICE. A
    blocking pass sends FIRST_BLOCK where nothing stands, and a LATER_BLOCK
    message where lines stand.
    """
    standing = standing or {}
    if mode is Mode.CAPPED:
        return _message(
            BLOCK_LIMIT_NOTICE,
            delegate,
            lines_by_mark,
            standing,
            mark_listings=_listings(_merged(lines_by_mark, standing)),
        )
    if not standing:
        return _message(FIRST_BLOCK, delegate, lines_by_mark, mark_listings=_listings(lines_by_mark))
    return _message(
        LATER_BLOCK_WITH_NEW_LINES if lines_by_mark else LATER_BLOCK,
        delegate,
        lines_by_mark,
        standing,
        standing_listings=_listings(standing),
        new_listings=_listings(lines_by_mark),
    )


def build_context(lines_by_mark, delegate=False) -> str:
    """The additionalContext the batch pass hands back mid-turn.

    MID_TURN_NOTICE opens on a finding and follows it with its act, since
    additionalContext framed as an out-of-band command can read as an
    injection, per https://code.claude.com/docs/en/hooks
    """
    return _message(MID_TURN_NOTICE, delegate, lines_by_mark, mark_listings=_listings(lines_by_mark))
