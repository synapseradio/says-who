import json
import shutil
import tempfile
import unittest
from pathlib import Path

from fixtures import session_start, subagent_start
from support import PLUGIN_ROOT, SESSION_START, SUBAGENT_START, isolated_environment, run_hook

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


class TheHookDeliversTheShippedRuleOnEveryStart(unittest.TestCase):
    shipped: Path

    @classmethod
    def setUpClass(cls) -> None:
        shipping = tempfile.TemporaryDirectory()
        cls.addClassCleanup(shipping.cleanup)
        cls.shipped = Path(shipping.name) / "plugin"
        plugin_shipping(cls.shipped, FIXTURE_RULE)

    def test_each_start_delivers_the_rule_body_into_the_models_context_only(self) -> None:
        starts = (
            ("a session start", SESSION_START, session_start(source="startup")),
            ("a start after a compaction", SESSION_START, session_start(source="compact")),
            ("a subagent start", SUBAGENT_START, subagent_start()),
        )
        for label, script, payload in starts:
            with self.subTest(start=label), tempfile.TemporaryDirectory() as scratch:
                env = isolated_environment(Path(scratch) / "home")
                code, out, err = run_hook(
                    payload, env=env, script=self.shipped / script.relative_to(PLUGIN_ROOT)
                )
                assert code == 0, err
                output = json.loads(out)
                specific = output["hookSpecificOutput"]
                assert specific["hookEventName"] == payload["hook_event_name"]
                assert specific["additionalContext"] == BELOW_DIVIDER, (
                    f"{label} delivers something other than the shipped rule body"
                )
                assert ABOVE_DIVIDER not in specific["additionalContext"]
                assert "systemMessage" not in output, (
                    "a systemMessage prints the whole rule text into the user's transcript"
                )


class TheWiringDeliversOnBothStarts(unittest.TestCase):
    def test_the_wiring_delivers_on_session_start_and_subagent_start(self) -> None:
        events = {
            event
            for event, matchers in WIRING.items()
            for matcher in matchers
            for hook in matcher["hooks"]
            if any(script.name in hook["command"] for script in (SESSION_START, SUBAGENT_START))
        }
        assert events == {"SessionStart", "SubagentStart"}, (
            "delivery dropped on one start leaves that agent untaught"
        )


class TheWiringRunsLocalCommandsOnly(unittest.TestCase):
    def test_every_hook_is_a_local_command_and_no_hook_calls_a_model(self) -> None:
        for event, matchers in WIRING.items():
            for matcher in matchers:
                for hook in matcher["hooks"]:
                    with self.subTest(event=event):
                        assert hook["type"] == "command"


if __name__ == "__main__":
    unittest.main()
