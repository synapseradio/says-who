"""The verification passes for epistemic marks, shared by the Stop, SubagentStop, handback and batch hooks.

Every pass reads the model's own text for marks alone, and stays silent
about lines the model was already sent.

Once a turn holds BLOCK_CAP blocks, a Stop, SubagentStop or handback pass
that would block returns the same findings as `additionalContext` and never
blocks again that turn, which keeps the hook under the harness's override
after eight consecutive continuations. Without a writable state directory
the cap is one block: the first pass blocks, and any pass the harness reports
as continued carries its findings as context. A handback pass cannot tell a
retry from a first call without that record, so it never denies there.
"""

import sys
from dataclasses import dataclass
from pathlib import Path

from says_who.hookio import emit
from says_who.ledger import (
    fingerprint,
    forget_turn,
    prepare,
    read_reported,
    read_turn,
    state_dir,
    state_key,
    state_path,
    unrecorded,
    write_turn,
)
from says_who.marks import RELAY_MARKS
from says_who.messages import Mode, build_findings
from says_who.output import block, context
from says_who.scan import (
    claim_text,
    last_turn_entries,
    marked_lines,
    text_blocks,
)

# The most blocks one turn draws from this hook. The harness overrides the
# next block after eight consecutive continuations, per
# https://code.claude.com/docs/en/hooks, so the hook stops blocking well short.
# A handback denial counts as a block, and Claude Code ends a subagent whose
# report is denied a fourth time with no report delivered, per
# https://code.claude.com/docs/en/hooks, so the cap also keeps every report
# within that limit.
BLOCK_CAP = 2

# Without a state directory no count survives a pass. The first pass blocks,
# and a pass arriving with stop_hook_active set counts as following that block.
UNRECORDED_CAP = 1


def flat(*groups) -> list[str]:
    """Every line of every group, in order."""
    return [line for group in groups for lines in group.values() for line in lines]


def opens_on(reply, standing_lines, marked) -> bool:
    """Whether the reply puts every line in `standing_lines` ahead of every line with no mark.

    `marked` holds every line the scan found carrying a mark, any of which
    may sit in the opening. Blank lines, headings and labels ending in a
    colon are passed over.
    """
    wanted = set(standing_lines)
    for raw in reply.splitlines():
        if not wanted:
            break
        line = claim_text(raw)
        if not line or line.startswith("#") or line.rstrip("*_ ").endswith(":"):
            continue
        if line not in marked:
            return False
        wanted.discard(line)
    return not wanted


@dataclass(frozen=True)
class Turn:
    """What a turn's record holds when a pass opens it."""

    directory: Path
    path: Path
    recordable: bool
    again: bool
    sent: frozenset[str]
    issued: int
    cap: int

    @property
    def capped(self) -> bool:
        return self.issued >= self.cap


@dataclass(frozen=True)
class Findings:
    """What a pass owes the model, split by the act each part asks."""

    fresh: dict[str, list[str]]
    relay: dict[str, list[str]]
    standing: dict[str, list[str]]

    @property
    def owed(self) -> bool:
        return bool(self.fresh or self.standing)

    @property
    def newly(self) -> list[str]:
        return flat(self.fresh, self.relay)


def open_turn(payload, again) -> Turn:
    """Read the turn's record, which holds every line a pass sent the model and the blocks drawn.

    The record starts a turn over at its first pass, which the harness
    marks by leaving stop_hook_active unset: that field is set only while
    it is "already continuing as a result of a stop hook", per
    https://code.claude.com/docs/en/hooks. It says some hook continued the
    turn, not that this one sent the model every line, so a line first
    written after a block, or in a turn another plugin's Stop hook
    continued, still goes out. Where no record can be kept, no line counts
    as sent, so every pass sends every line, and UNRECORDED_CAP sets the
    block count. A first pass has no record to read and draws no block yet,
    so only a later pass asks whether the directory can be written.

    `again` is None for a pass the harness gives no such field, a handback:
    the pass is a later one where a record of the turn exists, and where
    none can be kept it counts as one past the cap.
    """
    directory = state_dir()
    path = state_path(directory, f"{state_key(payload)}-stop-sent")
    recordable = False
    recorded, issued, cap = [], 0, BLOCK_CAP
    if again is not False:
        recordable = prepare(directory)
        if recordable:
            recorded, issued = read_turn(path)
        else:
            issued, cap = 1, UNRECORDED_CAP
    if again is None:
        again = bool(recorded or issued) or not recordable
    return Turn(directory, path, recordable, again, frozenset(recorded), issued, cap)


def assess(turn, reply, lines_by_mark, carried) -> Findings:
    """What `reply` still owes after the lines the turn already sent."""
    fresh = unrecorded(lines_by_mark, turn.sent)
    # A marked line already sent back for its check may stand, since the check
    # it waits on can be out of reach, but only at the head of the reply: the
    # check controls where marked lines sit, ahead of every unmarked line. So
    # the loop ends when the reply does what the block asked; the harness's own
    # end is its override after eight consecutive continuations, per
    # https://code.claude.com/docs/en/hooks
    standing = {}
    if turn.again:
        listed = {
            mark: kept
            for mark, lines in lines_by_mark.items()
            if (kept := [line for line in lines if line not in fresh.get(mark, [])])
        }
        marked = set(flat(lines_by_mark, carried))
        if not opens_on(reply, flat(listed), marked):
            standing = listed
    return Findings(
        fresh,
        unrecorded(carried, turn.sent),
        standing,
    )


def record(turn, found) -> bool:
    """Write the turn's record after a pass, reporting whether it holds the pass's blocks."""
    if found.newly or found.owed:
        if turn.recordable or prepare(turn.directory):
            return write_turn(
                turn.path,
                sorted(turn.sent | {fingerprint(line) for line in found.newly}),
                turn.issued + int(found.owed and not turn.capped),
            )
        return False
    if not turn.again:
        forget_turn(turn.path)
    return True


def findings_for(
    reply,
    turn,
    *,
    delegate,
    texts=None,
    handed_back=frozenset(),
) -> Findings:
    """Everything a pass owes the model for its final text.

    `texts` holds every message the marks are read from, the final text alone
    where it is omitted. `handed_back` holds the fingerprints of lines a
    PostToolBatch pass already sent the model; such a line counts only where
    the final text carries it. Stop, SubagentStop
    and the handback pass all call this, so one cap governs every pass.
    """
    lines_by_mark = marked_lines(texts if texts is not None else [reply])
    if handed_back:
        final_lines = marked_lines([reply])
        lines_by_mark = {
            mark: kept
            for mark, lines in lines_by_mark.items()
            if (
                kept := [
                    line
                    for line in lines
                    if fingerprint(line) not in handed_back or line in final_lines.get(mark, [])
                ]
            )
        }
    carried = split_relay(lines_by_mark, delegate)
    return assess(turn, reply, lines_by_mark, carried)


def message_for(mode, found, delegate) -> str:
    return build_findings(
        mode,
        found.fresh,
        found.relay,
        delegate,
        found.standing,
    )


def split_relay(lines_by_mark, delegate) -> dict[str, list[str]]:
    """The marks a delegate carries upward, taken out of `lines_by_mark`, as a second group."""
    if not delegate:
        return {}
    return {token: lines_by_mark.pop(token) for token in RELAY_MARKS if token in lines_by_mark}


def stop_pass(payload, *, event: str, delegate: bool) -> None:
    """The Stop or SubagentStop pass. `event` is "Stop" or "SubagentStop". Prints at most one output, then exits 0."""
    # The harness flushes the turn's assistant entries after Stop hooks run,
    # so last_assistant_message carries the final reply and the transcript
    # supplies the earlier messages of the same turn.
    reply = payload.get("last_assistant_message") or ""
    texts = [reply]
    # agent_transcript_path names the calling subagent's own transcript;
    # transcript_path names the session-level file every concurrent subagent
    # and the orchestrator write to.
    transcript = payload.get("agent_transcript_path") or payload.get("transcript_path", "")
    again = bool(payload.get("stop_hook_active"))
    handed_back = frozenset()
    # A later pass judges the reply rewritten after the block. The earlier
    # messages of the turn hold the superseded draft, whose lines the rewrite
    # already answered, so only the rewrite is read.
    entries = last_turn_entries(transcript) if transcript and Path(transcript).exists() else []
    if not again:
        drafted = [
            text
            for entry in entries
            if entry.get("type") == "assistant"
            for text in text_blocks(entry.get("message", {}))
        ]
        texts = drafted + texts
        handed_back = frozenset(read_reported(state_path(state_dir(), state_key(payload))))
    turn = open_turn(payload, again)
    found = findings_for(reply, turn, delegate=delegate, texts=texts, handed_back=handed_back)
    record(turn, found)

    if found.owed:
        mode = Mode.CAPPED if turn.capped else Mode.BLOCK
        message = message_for(mode, found, delegate)
        emit(context(event, message) if turn.capped else block(message))
    # A relayed line is the caller's to settle, so it does not block.
    # additionalContext still hands it to the model and continues it, the
    # one way a Stop or SubagentStop hook has to do that without a block, per
    # https://code.claude.com/docs/en/hooks. The record keeps a line it
    # carried from going out twice.
    if found.relay:
        emit(context(event, build_findings(Mode.NOTICE, {}, found.relay, delegate)))
    sys.exit(0)
