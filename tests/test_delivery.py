import json
import shutil
import tempfile
import unittest
from pathlib import Path

from fixtures import session_start, subagent_start
from support import PLUGIN_ROOT, HookCase, required

from says_who.delivery import RULE_BODY

WIRING = json.loads((PLUGIN_ROOT / "hooks" / "hooks.json").read_text())["hooks"]

ABOVE_DIVIDER = "Notes for whoever maintains the plugin."
BELOW_DIVIDER = "## a-sample-rule\n\nEnd each unchecked claim with its mark."
FIXTURE_RULE = f"# Sample\n\n{ABOVE_DIVIDER}\n\n---\n\n{BELOW_DIVIDER}\n"


def plugin_shipping(root: Path, rule: str) -> None:
    ignore = shutil.ignore_patterns("__pycache__")
    for part in ("hooks", "says_who"):
        shutil.copytree(PLUGIN_ROOT / part, root / part, ignore=ignore)
    shipped = root / RULE_BODY.relative_to(PLUGIN_ROOT)
    shipped.parent.mkdir()
    shipped.write_text(rule)


class TheHookDeliversTheShippedRuleOnEveryStart(HookCase):
    shipped: Path

    @classmethod
    def setUpClass(cls) -> None:
        shipping = tempfile.TemporaryDirectory()
        cls.addClassCleanup(shipping.cleanup)
        cls.shipped = Path(shipping.name) / "plugin"
        plugin_shipping(cls.shipped, FIXTURE_RULE)

    def test_each_start_delivers_the_rule_body_into_the_models_context_only(self) -> None:
        starts = (
            ("a session start", session_start()),
            ("a subagent start", subagent_start()),
        )
        for label, payload in starts:
            with self.subTest(start=label):
                output = required(self.fire(payload, plugin_root=self.shipped))
                specific = output["hookSpecificOutput"]
                assert specific["hookEventName"] == payload["hook_event_name"]
                assert specific["additionalContext"] == BELOW_DIVIDER, (
                    f"{label} delivers something other than the shipped rule body"
                )
                assert ABOVE_DIVIDER not in specific["additionalContext"]
                assert "systemMessage" not in output, (
                    "a systemMessage prints the whole rule text into the user's transcript"
                )


class TheRuleReturnsAfterACompaction(unittest.TestCase):
    def test_the_session_start_entry_has_no_matcher_so_every_kind_of_start_runs_it(self) -> None:
        entries = WIRING["SessionStart"]
        assert entries, "no hook is wired to a session start"
        for entry in entries:
            assert "matcher" not in entry, "a matcher would skip the start after a compaction"


class TheWiringRunsLocalCommandsOnly(unittest.TestCase):
    def test_every_hook_is_a_local_command_and_no_hook_calls_a_model(self) -> None:
        for event, matchers in WIRING.items():
            for matcher in matchers:
                for hook in matcher["hooks"]:
                    with self.subTest(event=event):
                        assert hook["type"] == "command"


if __name__ == "__main__":
    unittest.main()
