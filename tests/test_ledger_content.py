import os
import time
import unittest
from pathlib import Path

from fixtures import (
    LEDGER_CLAIM,
    LEDGER_QUESTION,
    LEDGER_WORDS,
    SOURCED_REPLY,
    assistant_text,
    post_tool_batch,
    stop,
    tool_use,
    user_text,
)
from support import HookCase, required

from says_who.ledger import STATE_DIR_NAME

ONE_DAY = 24 * 60 * 60


class TheHooksKeepOnlyFingerprintsInTheirOwnFolder(HookCase):
    def test_no_file_holds_a_word_of_a_reported_line_and_all_sit_in_the_plugin_data_folder(
        self,
    ) -> None:
        transcript = self.transcript(
            user_text(LEDGER_QUESTION), assistant_text(LEDGER_CLAIM), tool_use()
        )
        batch = required(self.fire(post_tool_batch(transcript_path=transcript)))
        assert LEDGER_CLAIM in batch["hookSpecificOutput"]["additionalContext"], (
            "the notice itself must still carry the line"
        )
        blocked = required(self.fire(stop(LEDGER_CLAIM, transcript_path=transcript)))
        assert blocked["decision"] == "block"

        written = {path for path in self.root.rglob("*") if path.is_file()} - {Path(transcript)}

        assert written, "the hooks must have written a record to check"
        folder = self.data / STATE_DIR_NAME
        for path in written:
            assert path.parent == folder, f"{path} sits outside {folder}"
            content = path.read_text()
            for fragment in (LEDGER_CLAIM, *LEDGER_WORDS):
                assert fragment not in content, (
                    f"{path.name} holds {fragment!r} from the reported line, "
                    "so the record discloses conversation text"
                )


class AWriteBatchDeletesFilesNotChangedForADay(HookCase):
    def test_a_file_changed_more_than_a_day_ago_goes_and_a_recent_one_stays(self) -> None:
        folder = self.data / STATE_DIR_NAME
        folder.mkdir(parents=True)
        now = time.time()
        old, recent = folder / "old-agent-stop-sent.json", folder / "recent-agent-stop-sent.json"
        for path, age in ((old, 2 * ONE_DAY), (recent, 60)):
            path.write_text("{}")
            os.utime(path, (now - age, now - age))
        transcript = self.transcript(user_text(LEDGER_QUESTION), assistant_text(SOURCED_REPLY))

        self.fire(post_tool_batch(transcript_path=transcript))

        assert not old.exists(), "a file unchanged for two days is still kept"
        assert recent.exists(), "a file changed a minute ago was deleted"


if __name__ == "__main__":
    unittest.main()
