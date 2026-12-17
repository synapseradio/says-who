import json
import os
import re
from pathlib import Path

from .ledger import fingerprint, prepare, read_json, state_dir, write_json
from .marks import MARK_NAMES, MARKS

SCAN_STATE_SUFFIX = ".scan-offset.json"

INLINE_CODE = re.compile(r"(?<!`)(`+)(?!`).+?(?<!`)\1(?!`)")

BLANK = "\x00"
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
BLOCKQUOTE = re.compile(r"^ {0,3}>")

QUOTED = re.compile(
    r'"[^"]{0,600}"'
    r"|“[^”]{0,600}”"
    r"|\u2018[^\u2019\n]{0,600}\u2019"
    r"|(?<!\w)'[^'\n]*'(?!\w)"
)
NOT_A_LINE_END = re.compile(r"[^\n]")

LEADING_MARKERS = re.compile(r"^(?:[-*+]\s+)+")

MESSAGE_SENDERS = ("human", "coordinator", "peer")


def claim_text(line) -> str:
    return LEADING_MARKERS.sub("", line.strip())


def text_blocks(message) -> list[str]:
    content = message.get("content")
    if isinstance(content, str):
        return [content]
    if isinstance(content, list):
        return [
            block["text"]
            for block in content
            if isinstance(block, dict)
            and block.get("type") == "text"
            and isinstance(block.get("text"), str)
        ]
    return []


def _is_sent_message(entry) -> bool:
    origin = entry.get("origin")
    return isinstance(origin, dict) and origin.get("kind") in MESSAGE_SENDERS


def is_real_user_entry(entry) -> bool:
    if entry.get("type") != "user":
        return False
    if entry.get("isMeta") and not _is_sent_message(entry):
        return False
    content = entry.get("message", {}).get("content")
    if isinstance(content, str):
        return True
    if isinstance(content, list):
        return any(isinstance(block, dict) and block.get("type") == "text" for block in content)
    return False


def _turn_state_path(directory, transcript_path) -> Path:
    resolved = str(Path(transcript_path).resolve())
    return directory / f"{fingerprint(resolved)}{SCAN_STATE_SUFFIX}"


def _load_turn_start(path) -> int:
    data = read_json(path)
    offset = data.get("turn_start_offset") if isinstance(data, dict) else None
    return offset if isinstance(offset, int) and offset >= 0 else 0


def last_turn_text(transcript_path) -> list[str]:
    return [
        text
        for entry in last_turn_entries(transcript_path)
        if entry.get("type") == "assistant"
        for text in text_blocks(entry.get("message", {}))
    ]


def last_turn_entries(transcript_path) -> list[dict]:
    try:
        size = os.path.getsize(transcript_path)
    except (OSError, ValueError):
        return []

    directory = state_dir()
    state_path = _turn_state_path(directory, transcript_path) if prepare(directory) else None
    start = _load_turn_start(state_path)
    if start > size:
        start = 0

    turn = []
    boundary = start
    try:
        with open(transcript_path, "rb") as f:
            f.seek(start)
            position = start
            for raw_line in f:
                position += len(raw_line)
                line = raw_line.decode("utf-8", errors="replace").strip()
                if not line:
                    continue
                try:
                    entry = json.loads(line)
                except (ValueError, RecursionError):
                    continue
                if not isinstance(entry, dict) or not isinstance(entry.get("message", {}), dict):
                    continue
                if is_real_user_entry(entry):
                    turn = []
                    boundary = position
                elif entry.get("type") in ("assistant", "user"):
                    turn.append(entry)
    except OSError:
        return []

    if state_path is not None and boundary != start:
        write_json(state_path, {"turn_start_offset": boundary})
    return turn


def fenced_line_numbers(lines) -> set[int]:
    fenced = set()
    opened_at = None
    opener = ""
    for number, line in enumerate(lines):
        match = FENCE.match(line)
        if not match:
            continue
        run, rest = match.group(1), match.group(2)
        if opened_at is None:
            if run.startswith("`") and "`" in rest:
                continue
            opened_at, opener = number, run
        elif run[0] == opener[0] and len(run) >= len(opener) and not rest.strip():
            fenced.update(range(opened_at, number + 1))
            opened_at = None
    return fenced


def names_in_words(line, mark) -> bool:
    return MARK_NAMES[mark].lower() in line.lower()


def _mention_forms(mark) -> tuple[re.Pattern[str], re.Pattern[str]]:
    glyph = re.escape(mark)
    name = re.escape(MARK_NAMES[mark])
    return (
        re.compile(rf"""["“'\u2018](?P<glyph>{glyph})["”'\u2019]"""),
        re.compile(rf"{name}[\s,:;(—\u2013-]{{0,3}}(?P<glyph>{glyph})", re.IGNORECASE),
    )


MENTION_FORMS = {mark: _mention_forms(mark) for mark in MARKS}


def _read_line(line) -> str:
    named = {mark for mark in MARKS if names_in_words(line, mark)}
    chars = list(line)

    def blank(start, end) -> None:
        chars[start:end] = BLANK * (end - start)

    for span in INLINE_CODE.finditer(line):
        blank(*span.span())
    outside_code = "".join(chars)
    for mark in named:
        for form in MENTION_FORMS[mark]:
            for match in form.finditer(outside_code):
                blank(*match.span("glyph"))
    return "".join(chars)


def _blank_quotation(match: re.Match[str]) -> str:
    quoted = match.group(0)
    if quoted[1:-1].strip() in MARKS:
        return quoted
    return NOT_A_LINE_END.sub(BLANK, quoted)


def blank_quotations(prose) -> list[str]:
    blanked = list(prose)
    number = 0
    while number < len(blanked):
        end = number
        while end < len(blanked) and blanked[end]:
            end += 1
        if end > number:
            paragraph = QUOTED.sub(_blank_quotation, "\n".join(blanked[number:end]))
            blanked[number:end] = paragraph.split("\n")
        number = end + 1
    return blanked


def claim_lines(lines) -> list[str]:
    fenced = fenced_line_numbers(lines)
    return blank_quotations(
        [
            ""
            if number in fenced or BLOCKQUOTE.match(line) or not line.strip()
            else _read_line(line)
            for number, line in enumerate(lines)
        ]
    )


def marked_lines(blocks) -> dict[str, list[str]]:
    lines = [line for block in blocks for line in block.splitlines()]
    found = {mark: [] for mark in MARKS}
    for line, prose in zip(lines, claim_lines(lines)):
        stripped = claim_text(line)
        for mark in MARKS:
            if mark in prose and stripped not in found[mark]:
                found[mark].append(stripped)
    return {mark: hits for mark, hits in found.items() if hits}


def batch_transcript(payload) -> str:
    session = payload.get("transcript_path", "")
    agent = payload.get("agent_id")
    if not agent:
        return session
    if not session:
        return ""
    stem = session[: -len(".jsonl")] if session.endswith(".jsonl") else session
    try:
        for found in sorted(Path(stem, "subagents").rglob(f"agent-{agent}.jsonl")):
            return str(found)
    except OSError:
        return ""
    return ""
