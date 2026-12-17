from __future__ import annotations

import unittest

from fixtures import (
    DRAFT_CLAIM,
    NEW_CLAIM,
    RERUN_QUESTION,
    REWRITTEN_CLAIM,
    SOURCED_REPLY,
    assistant_text,
    hook_feedback,
    sent_message,
    skill_text,
    stop,
    subagent_start,
    subagent_stop,
    user_text,
)
from support import HookCase, required


class SkillTextLoadedMidTurnContinuesTheTurn(HookCase):
    def test_the_stop_after_it_still_lists_the_draft(self) -> None:
        transcript = self.transcript(
            user_text(RERUN_QUESTION),
            assistant_text(DRAFT_CLAIM),
            skill_text(),
            assistant_text(SOURCED_REPLY),
        )

        result = required(self.fire(stop(SOURCED_REPLY, transcript_path=transcript)))

        assert result["decision"] == "block"
        assert DRAFT_CLAIM in result["reason"], "the draft before the skill text was dropped"


class AMessageStartsANewTurn(HookCase):
    def report(self, row, lines, reply, *, again) -> dict | None:
        agent_id = row["agent_id"]
        transcript = self.transcript(*lines, name=f"{row['session_id']}.jsonl")
        if agent_id is None:
            return self.fire(
                stop(
                    reply,
                    stop_hook_active=again,
                    session_id=row["session_id"],
                    transcript_path=transcript,
                )
            )
        return self.fire(
            subagent_stop(
                reply,
                stop_hook_active=again,
                agent_id=agent_id,
                session_id=row["session_id"],
                agent_transcript_path=transcript,
            )
        )

    def test_a_stop_after_it_lists_only_the_new_claim(self) -> None:
        rows = (
            ("main session, human message", None, "human", False),
            ("main session, peer message", None, "peer", True),
            ("subagent, human message", "human-agent", "human", True),
            ("subagent, coordinator message", "coordinator-agent", "coordinator", True),
            ("subagent, peer message", "peer-agent", "peer", True),
            (
                "subagent, background task notification",
                "notification-agent",
                "task-notification",
                True,
            ),
        )
        for number, (label, agent_id, sender, injected) in enumerate(rows):
            with self.subTest(label):
                row = {"session_id": f"session-{number}", "agent_id": agent_id}
                lines = [user_text(RERUN_QUESTION), assistant_text(DRAFT_CLAIM)]

                sent_back = required(self.report(row, lines, DRAFT_CLAIM, again=False))
                assert sent_back["decision"] == "block"
                lines += [hook_feedback(), assistant_text(REWRITTEN_CLAIM)]
                assert self.report(row, lines, REWRITTEN_CLAIM, again=True) is None
                lines += [sent_message(sender, injected=injected), assistant_text(NEW_CLAIM)]
                if agent_id is not None:
                    self.fire(subagent_start(agent_id=agent_id, session_id=row["session_id"]))

                result = required(self.report(row, lines, NEW_CLAIM, again=False))

                assert result["decision"] == "block", result
                assert NEW_CLAIM in result["reason"]
                assert DRAFT_CLAIM not in result["reason"], "an answered line was sent back"


if __name__ == "__main__":
    unittest.main()
