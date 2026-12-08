"""The messages the hooks hand back when they find a mark.

Every string here is read by an agent on a machine whose toolset this plugin
cannot know, so no generated line names a tool. Each line phrases the act to
perform rather than the call to make.
"""

from enum import StrEnum

from .marks import MARK_CARRY, MARK_RESOLVE, RELAY_MARKS

# A group heading the marks cannot carry, since only the hook knows this pass
# is a delegate's and that these lines reach no further from here.
RELAY_HEADING = "Carry each one up in your report:"

# The heading a later pass blocks under when a line already sent back once
# still stands and the reply does not open on it.
STANDING_HEADING = (
    "Still marked after the verification pass. Resolve each line below where "
    "a route to its check remains. Open your {verb} on each line whose every "
    "route has failed: put each one ahead of every line that carries no mark, "
    "with at most a heading or a label ending in a colon above them. Copy each "
    'line without the leading "- " this notice adds to list it.'
)

# The heading a pass carries its findings under once the turn's blocks are
# spent. The pass cannot block, so it states that the findings stand and
# where the next reply starts.
CAPPED_HEADING = (
    "This turn's block limit is reached, so this notice does not block. The "
    "findings below still stand. Open your next reply on them."
)

BLOCK_LEAD = (
    "Your {verb} carries unchecked claims. Act on each group below, then "
    "re-emit the whole {verb}, leaving every other sentence as it was.\n\n"
)

# A notice continues a delegate, and the delegate's last message is the only
# report its caller receives, so the notice asks for the whole report again.
DELEGATE_NOTICE_LEAD = (
    "Act on each group below, then re-emit your whole report, leaving every "
    "other sentence as it was.\n\n"
)


def _sections(lines_by_mark, instruction) -> str:
    """One subsection per detected mark: the glyph, its act, then its lines.

    Iterating the marks found rather than the vocabulary is what keeps a
    reply carrying one mark from reading an instruction about another.
    """
    return "\n\n".join(
        f"{mark}\n{instruction[mark]}\n" + "\n".join(f"- {line}" for line in lines)
        for mark, lines in lines_by_mark.items()
    )


class Mode(StrEnum):
    """What a pass does with its findings: block on them, carry them past the cap, or report them."""

    BLOCK = "block"
    CAPPED = "capped"
    NOTICE = "notice"


def build_findings(
    mode,
    lines_by_mark,
    carried=None,
    delegate=False,
    standing=None,
) -> str:
    """The message a Stop pass returns for what it found.

    `mode` picks the lead and the act each group is read under. A block
    asks the writer to resolve each group and re-emit; the capped mode
    carries that same block message under CAPPED_HEADING; a notice reports
    relayed lines with the carry act, since the pass that could resolve them
    already ran.

    `lines_by_mark` holds the found lines keyed by mark. `carried` holds the
    lines a delegate hands upward, keyed by mark, and is empty at top level,
    where the caller is the user and every mark resolves here. Without it a
    delegate's report whose only mark rides up produces no output at all, and
    the question dies where it was written. `delegate` picks the noun for
    what gets re-emitted. `standing` holds the lines a block already sent back once,
    which a later pass found still marked and not yet opened on, keyed by
    mark.
    """
    verb = "report" if delegate else "reply"
    resolving = lines_by_mark and mode is not Mode.NOTICE
    parts = [_sections(lines_by_mark, MARK_RESOLVE)] if resolving else []
    if standing:
        parts.append(STANDING_HEADING.format(verb=verb) + "\n\n" + _sections(standing, MARK_CARRY))
    if carried:
        parts.append(f"{RELAY_HEADING}\n\n" + _sections(carried, MARK_CARRY))
    lead = {
        Mode.BLOCK: BLOCK_LEAD,
        Mode.CAPPED: f"{CAPPED_HEADING}\n\n{BLOCK_LEAD}",
        Mode.NOTICE: DELEGATE_NOTICE_LEAD if delegate else "",
    }[mode].format(verb=verb)
    return lead + "\n\n".join(parts)


def build_context(lines_by_mark, delegate=False) -> str:
    """The additionalContext the batch pass hands back mid-turn.

    A delegate reaches its caller only through its report, so with `delegate`
    set each relaying mark rides up under RELAY_HEADING with its carry act, as
    at SubagentStop, and every other mark keeps its resolve act.

    Stated as a finding followed by its act, since additionalContext framed as
    an out-of-band command can read as an injection, per
    https://code.claude.com/docs/en/hooks
    """
    carried = {
        mark: lines for mark, lines in lines_by_mark.items() if delegate and mark in RELAY_MARKS
    }
    resolving = {mark: lines for mark, lines in lines_by_mark.items() if mark not in carried}
    parts = [_sections(resolving, MARK_RESOLVE)] if resolving else []
    if carried:
        parts.append(f"{RELAY_HEADING}\n\n" + _sections(carried, MARK_CARRY))
    return (
        "Text written earlier in this turn carries unchecked claims. Act on each "
        "group below before your next step.\n\n" + "\n\n".join(parts)
    )
