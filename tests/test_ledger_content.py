import unittest

from fixtures import (
    LEDGER_CLAIM,
    LEDGER_QUESTION,
    LEDGER_WORDS,
    assistant_text,
    post_tool_batch,
    user_text,
)
from support import POST_TOOL_BATCH, HookCase, required


class TheRecordHoldsNoTextOfAReportedLine(HookCase):
    def test_a_reported_line_leaves_no_word_of_itself_in_the_record(self) -> None:
        transcript = self.transcript(user_text(LEDGER_QUESTION), assistant_text(LEDGER_CLAIM))
        payload = post_tool_batch(session_id="disclosure-case", transcript_path=transcript)
        output = required(self.run_pass(POST_TOOL_BATCH, payload))
        assert LEDGER_CLAIM in output["hookSpecificOutput"]["additionalContext"], (
            "the report itself must still carry the line"
        )
        files = sorted(path for path in (self.root / "data").rglob("*") if path.is_file())
        assert files, "the batch pass must have written a record to check"
        for path in files:
            written = path.read_text()
            for fragment in (LEDGER_CLAIM, *LEDGER_WORDS):
                assert fragment not in written, (
                    f"{path.name} holds {fragment!r} from the reported line, "
                    "so the record discloses conversation text"
                )


if __name__ == "__main__":
    unittest.main()
