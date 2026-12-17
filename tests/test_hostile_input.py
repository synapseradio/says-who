from __future__ import annotations

import unittest

from fixtures import (
    DONE_REPLY,
    UNSOURCED_CLAIM,
    USER_REQUEST,
    assistant_text,
    stop,
    user_text,
)
from support import STOP, HookCase, required

LONE_SURROGATE = "\ud800"


class AReplyOfUnclosedQuotesIsStillChecked(HookCase):
    def test_a_marked_line_after_200000_unclosed_quotes_and_a_blank_line_is_blocked_in_time(
        self,
    ) -> None:
        reply = "\u2018" * 200_000 + "\n\n" + UNSOURCED_CLAIM

        output = required(self.run_pass(STOP, stop(reply)))

        assert output["decision"] == "block"
        assert UNSOURCED_CLAIM in output["reason"]


class AnUnreadableTranscriptLineDoesNotStopTheCheck(HookCase):
    def test_each_kind_of_unreadable_line_still_leads_to_a_block(self) -> None:
        claim_with_surrogate = UNSOURCED_CLAIM.replace("widget", f"widget{LONE_SURROGATE}")
        rows = (
            (
                "a line that is a number",
                [user_text(USER_REQUEST), assistant_text(UNSOURCED_CLAIM), "5"],
                UNSOURCED_CLAIM,
            ),
            (
                "a line of 100,000 opening brackets",
                [user_text(USER_REQUEST), assistant_text(UNSOURCED_CLAIM), "[" * 100_000],
                UNSOURCED_CLAIM,
            ),
            (
                "a lone surrogate in the marked line",
                [user_text(USER_REQUEST), assistant_text(claim_with_surrogate)],
                claim_with_surrogate,
            ),
        )
        for index, (label, lines, claim) in enumerate(rows):
            with self.subTest(label):
                transcript = self.transcript(*lines, name=f"session-{index}.jsonl")

                output = required(
                    self.run_pass(STOP, stop(DONE_REPLY, transcript_path=transcript))
                )

                assert output["decision"] == "block", "the marked claim went unchecked"
                assert claim in output["reason"]

    def test_a_payload_that_is_not_an_object_exits_silently(self) -> None:
        result = self.run_pass(STOP, [])

        assert result is None, f"the hook printed {result}"


class ATranscriptPathNoFileCanHaveDoesNotStopTheCheck(HookCase):
    def test_a_marked_reply_beside_such_a_path_is_blocked(self) -> None:
        for name, path in (("null character", "a\0b"), ("lone surrogate", LONE_SURROGATE)):
            with self.subTest(path=name):
                result = self.run_pass(STOP, stop(UNSOURCED_CLAIM, transcript_path=path))

                assert required(result)["decision"] == "block"


if __name__ == "__main__":
    unittest.main()
