"""Offline tests for evals/activation.py. A small stand-in script plays the client."""

import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from evals import activation


def claude(name, args, *, error=False):
    return [{"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "a", "name": name, "input": args}]}},
            {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "a", "is_error": error}]}}]


def codex(command, output, code=0):
    return [{"type": "item.completed", "item": {"type": "command_execution", "command": command,
                                                "aggregated_output": output, "exit_code": code}}]


class LoadedTest(unittest.TestCase):
    def test_claude_needs_a_successful_call(self):
        self.assertTrue(activation.loaded("claude", claude("Skill", {"skill": "data-engineering"})))
        self.assertTrue(activation.loaded("claude", claude("Read", {"file_path": "/x/data-engineering/SKILL.md"})))
        self.assertFalse(activation.loaded("claude", claude("Skill", {"skill": "data-engineering"}, error=True)))
        self.assertFalse(activation.loaded("claude", claude("Skill", {"skill": "other"})))
        talk = [{"type": "assistant", "message": {"content": [{"type": "text", "text": "I used data-engineering"}]}}]
        self.assertFalse(activation.loaded("claude", talk))

    def test_codex_needs_the_file_contents(self):
        read = "sed -n 1,200p .agents/skills/data-engineering/SKILL.md"
        self.assertTrue(activation.loaded("codex", codex(read, "---\nname: data-engineering\n")))
        self.assertFalse(activation.loaded("codex", codex(read, "No such file", 1)))
        self.assertFalse(activation.loaded("codex", codex("ls", "name: data-engineering")))


class CommandTest(unittest.TestCase):
    def test_codex_descriptions_are_shown_only_on_request(self):
        self.assertNotIn("omit_skill_descriptions", activation.command("codex", "m", "codex"))
        shown = activation.command("codex", "m", "codex", descriptions=True)
        self.assertEqual(shown[-3:], ["--disable", "omit_skill_descriptions", "-"])


class ProbeTest(unittest.TestCase):
    def play(self, client, events, *, hang=False, code=0, limit=20):
        with tempfile.TemporaryDirectory() as folder:
            script = Path(folder) / "client.py"
            script.write_text("import sys,time\nsys.stdin.read()\n"
                              + "".join(f"print({json.dumps(json.dumps(e))},flush=True)\n" for e in events)
                              + ("time.sleep(60)\n" if hang else "") + f"sys.exit({code})\n")
            with mock.patch.object(activation, "command", return_value=[sys.executable, str(script)]):
                started = time.monotonic()
                result = activation.probe(client, "m", "question", "unused", limit)
        self.assertLess(time.monotonic() - started, 30)
        return result

    def test_a_load_counts_even_when_the_session_never_finishes(self):
        read = codex("cat .agents/skills/data-engineering/SKILL.md", "name: data-engineering")
        self.assertIs(self.play("codex", read, hang=True)["loaded"], True)
        listed = [{"subtype": "init", "skills": ["data-engineering"]}]
        opened = listed + claude("Skill", {"skill": "data-engineering"})
        self.assertIs(self.play("claude", opened, hang=True, limit=2)["loaded"], True)

    def test_an_unfinished_session_without_a_load_is_unknown(self):
        self.assertEqual(self.play("codex", [], hang=True, limit=1), {"loaded": None, "error": "timed out", "usd": None})
        self.assertIsNone(self.play("codex", [], code=1)["loaded"])
        self.assertIs(self.play("codex", [])["loaded"], False)

    def test_claude_reports_its_own_error(self):
        events = [{"subtype": "init", "skills": ["data-engineering"]},
                  {"type": "result", "is_error": True, "result": "Sign in again", "total_cost_usd": 0}]
        self.assertIn("Sign in again", self.play("claude", events, code=1)["error"])


class SummaryTest(unittest.TestCase):
    def test_rates_count_every_run(self):
        result = activation.summarize({"trig-pos-a": [True, True, False], "trig-pos-b": [True] * 3,
                                       "trig-neg-c": [False] * 3, "trig-neg-d": [True, False, False]})
        self.assertAlmostEqual(result["recall"], 5 / 6)
        self.assertAlmostEqual(result["precision"], 5 / 6)
        self.assertEqual(result["missed"], {"trig-pos-a": "1/3"})
        self.assertEqual(result["false_loads"], {"trig-neg-d": "1/3"})

    def test_prompt_sets_are_balanced_and_separate(self):
        old, new = activation.prompts("trigger"), activation.prompts("holdout")
        self.assertEqual(len(new), 40)
        self.assertEqual(sum(name.startswith("trig-pos-") for name in new), 20)
        self.assertFalse(set(old) & set(new) or set(old.values()) & set(new.values()))


if __name__ == "__main__":
    unittest.main()
