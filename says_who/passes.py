"""The verification passes for epistemic marks, shared by the Stop, SubagentStop, handback and batch hooks.

Every pass reads the model's own text for marks alone.

A Stop, SubagentStop or handback pass that finds a marked line blocks while
the turn holds fewer than BLOCK_CAP blocks, a subagent's handback denials and
SubagentStop blocks counted together. Past that it shows the user one
line and sends the model nothing, which keeps the hook under the harness's
override after eight consecutive continuations. Without a writable state
directory the cap is one block: the first pass blocks, and any pass the
harness reports as continued does not. A handback pass cannot tell a retry
from a first call without that record, so it never denies there.
"""

from __future__ import annotations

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
    write_turn,
)
from says_who.messages import at_limit_line, build_block, sent_back_line, unsourced_line
from says_who.output import block, person_only
from says_who.scan import (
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


def flat(group) -> list[str]:
    """Every line of the group, in order."""
    return [line for lines in group.values() for line in lines]


@dataclass(frozen=True)
class Turn:
    """What a turn's record holds when a pass opens it."""

    directory: Path | None
    path: Path | None
    recordable: bool
    again: bool
    sent: frozenset[str]
    issued: int
    cap: int

    @property
    def capped(self) -> bool:
        return self.issued >= self.cap


def open_turn(payload, again) -> Turn:
    """Read the turn's record, which holds every line a pass sent the model and the blocks drawn.

    A main session's record starts a turn over at its first pass, which the
    harness marks by leaving stop_hook_active unset: that field is set only
    while it is "already continuing as a result of a stop hook", per
    https://code.claude.com/docs/en/hooks. A subagent's passes, whose
    payload holds an agent_id, read the record on the first pass too, since
    a handback denial can come before it and hooks/subagent-start.py removes
    the record at each start. Where no record can be kept, UNRECORDED_CAP
    sets the block count of a later pass.

    `again` is None for a pass the harness gives no such field, a handback:
    the pass is a later one where a record of the turn exists, and where
    none can be kept it counts as one past the cap.
    """
    directory = state_dir()
    path = state_path(directory, f"{state_key(payload)}-stop-sent")
    recordable = False
    recorded, issued, cap = [], 0, BLOCK_CAP
    if again is not False or payload.get("agent_id"):
        recordable = prepare(directory)
        if recordable:
            recorded, issued = read_turn(path)
        elif again is not False:
            issued, cap = 1, UNRECORDED_CAP
    if again is None:
        again = bool(recorded or issued) or not recordable
    return Turn(directory, path, recordable, again, frozenset(recorded), issued, cap)


def record(turn, lines_by_mark) -> bool:
    """Write the turn's record after a pass, reporting whether it holds the pass's blocks."""
    if lines_by_mark:
        if turn.recordable or prepare(turn.directory):
            return write_turn(
                turn.path,
                sorted(turn.sent | {fingerprint(line) for line in flat(lines_by_mark)}),
                turn.issued + int(not turn.capped),
            )
        return False
    if not turn.again and not turn.issued:
        forget_turn(turn.path)
    return True


def findings_for(reply, texts, handed_back) -> dict[str, list[str]]:
    """The marked lines a Stop or SubagentStop pass found, keyed by mark.

    `texts` holds every message the marks are read from. `handed_back` holds
    the fingerprints of lines a PostToolBatch pass already sent the model;
    such a line counts only where the final text `reply` carries it.
    """
    lines_by_mark = marked_lines(texts)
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
    return lines_by_mark


def send_back_or_report_limit(found, *, blocking, issued, delegate, refuse) -> None:
    """Print the output for the marked lines `found`, then exit.

    Where `blocking` holds, `refuse` (`block` or `deny`) builds the output that
    sends the text back with the block message. Otherwise the model is sent
    nothing, and the user is shown a line that gives the number of redos only
    where `issued`, the blocks on record, has reached BLOCK_CAP.
    """
    count = len(flat(found))
    if blocking:
        emit(refuse(build_block(found, delegate), sent_back_line(count)))
    if issued >= BLOCK_CAP:
        emit(person_only(at_limit_line(count, BLOCK_CAP)))
    emit(person_only(unsourced_line(count)))


def stop_pass(payload, *, delegate: bool) -> None:
    """The Stop or SubagentStop pass. Prints at most one output, then exits 0."""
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
    found = findings_for(reply, texts, handed_back)
    counted = record(turn, found)

    if found:
        send_back_or_report_limit(
            found,
            blocking=not turn.capped and (counted or not again),
            issued=turn.issued,
            delegate=delegate,
            refuse=block,
        )
    sys.exit(0)
