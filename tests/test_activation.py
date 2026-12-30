"""Offline tests for evals/activation.py. No client is started."""

import unittest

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
