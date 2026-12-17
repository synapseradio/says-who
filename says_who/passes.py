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
    reported_path,
    state_dir,
    turn_path,
    write_turn,
)
from says_who.messages import at_limit_line, build_block, sent_back_line, unsourced_line
from says_who.output import block, person_only
from says_who.scan import last_turn_text, marked_lines

BLOCK_CAP = 2

UNRECORDED_CAP = 1


def flat(group) -> list[str]:
    return [line for lines in group.values() for line in lines]


@dataclass(frozen=True)
class Turn:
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
    directory = state_dir()
    path = turn_path(directory, payload)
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
    count = len(flat(found))
    if blocking:
        emit(refuse(build_block(found, delegate), sent_back_line(count)))
    if issued >= BLOCK_CAP:
        emit(person_only(at_limit_line(count, BLOCK_CAP)))
    emit(person_only(unsourced_line(count)))


def stop_pass(payload, *, delegate: bool) -> None:
    reply = payload.get("last_assistant_message") or ""
    texts = [reply]
    transcript = payload.get("agent_transcript_path") or payload.get("transcript_path", "")
    again = bool(payload.get("stop_hook_active"))
    handed_back = frozenset()
    if not again:
        texts = last_turn_text(transcript) + texts
        handed_back = frozenset(read_reported(reported_path(state_dir(), payload)))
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
