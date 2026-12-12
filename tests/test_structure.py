"""Structure, link, and budget checks for the plugin and its core skill.

Run: python3 -m unittest discover -s tests -v
"""

from __future__ import annotations

import re
import subprocess
import sys
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "data-engineering"
SKILL_MD = SKILL_DIR / "SKILL.md"
REFERENCES = SKILL_DIR / "references"
EVALS = ROOT / "evals"

# Files that SKILL.md or references point at but later milestones create. The ratchet test
# fails when a listed file appears, so entries must be removed as the build progresses.
PENDING: set[str] = set()

PROMPT_FIELDS = {
    "schema_version", "name", "description", "tags", "plugins", "runs", "expected_outcome", "model",
    "max_turns", "timeout_seconds", "allowed_tools", "append_system_prompt", "env",
}
GRADER_TYPES = {"regex", "tool_used", "tool_order", "file_exists", "llm", "baseline"}
LINK = re.compile(r"\[[^\]]*\]\(([^)#\s]+)(?:#[^)]*)?\)")
SKILL_PATHS = re.compile(r"`((?:scripts|assets|references)/[\w./-]+\.(?:py|md|yaml|json))")


def frontmatter(path: Path) -> tuple[dict, str]:
    text = path.read_text(encoding="utf-8")
    match = re.match(r"^---\n(.*?)\n---\n?(.*)$", text, re.S)
    if not match:
        return {}, text
    return yaml.safe_load(match.group(1)) or {}, match.group(2)


def skill_markdown_files() -> list[Path]:
    return [SKILL_MD] + sorted(REFERENCES.rglob("*.md"))


def referenced_paths() -> set[str]:
    """Skill-relative paths referenced by links or inline code across SKILL.md and references."""
    found = set()
    for md in skill_markdown_files():
        text = md.read_text(encoding="utf-8")
        for target in LINK.findall(text):
            if "://" in target or target.startswith("mailto:"):
                continue
            resolved = (md.parent / target).resolve()
            found.add(str(resolved.relative_to(SKILL_DIR.resolve())))
        if md == SKILL_MD or md.parent.name == "modes":
            for target in SKILL_PATHS.findall(text):
                found.add(target)
    return found


class SkillContractTest(unittest.TestCase):
    def test_frontmatter_follows_agent_skills_spec(self) -> None:
        meta, _ = frontmatter(SKILL_MD)
        self.assertEqual(meta.get("name"), SKILL_DIR.name, "name must match the directory")
        self.assertRegex(meta["name"], r"^[a-z0-9]+(-[a-z0-9]+)*$")
        self.assertLessEqual(len(meta["description"]), 1024, "Agent Skills spec caps description at 1024 chars")
        self.assertGreater(len(meta["description"]), 200)
        self.assertEqual(meta.get("license"), "Apache-2.0")
        self.assertIn("version", meta.get("metadata", {}))

    def test_skill_md_fits_the_compaction_budget(self) -> None:
        text = SKILL_MD.read_text(encoding="utf-8")
        self.assertLessEqual(len(text.splitlines()), 500)
        # Claude Code re-attaches the first 5,000 tokens of a skill after compaction; chars/4 approximates tokens.
        self.assertLessEqual(len(text) / 4, 4_800, "SKILL.md would be truncated after compaction")

    def test_versions_agree(self) -> None:
        meta, _ = frontmatter(SKILL_MD)
        plugin = yaml.safe_load((ROOT / ".claude-plugin" / "plugin.json").read_text())
        self.assertEqual(meta["metadata"]["version"], plugin["version"])

    def test_links_resolve_except_pending(self) -> None:
        missing = {p for p in referenced_paths() if not (SKILL_DIR / p).exists()}
        unexpected = missing - PENDING
        self.assertFalse(unexpected, f"broken references: {sorted(unexpected)}")

    def test_pending_ratchet(self) -> None:
        created = {p for p in PENDING if (SKILL_DIR / p).exists()}
        self.assertFalse(created, f"remove from PENDING now that they exist: {sorted(created)}")

    def test_knowledge_files_carry_verification_dates(self) -> None:
        for path in sorted((REFERENCES / "tech").rglob("*.md")) + sorted((REFERENCES / "topics").glob("*.md")):
            head = "\n".join(path.read_text(encoding="utf-8").splitlines()[:5])
            self.assertRegex(head, r"Last verified: \d{4}-\d{2}-\d{2}", f"{path.name} lacks a Last verified line")

    def test_long_references_have_contents(self) -> None:
        for path in sorted(REFERENCES.rglob("*.md")):
            lines = path.read_text(encoding="utf-8").splitlines()
            if len(lines) > 300:
                self.assertIn("## Contents", lines, f"{path.name} is over 300 lines without a Contents section")

    def test_no_placeholders_in_skill_content(self) -> None:
        for path in skill_markdown_files():
            text = path.read_text(encoding="utf-8")
            self.assertNotRegex(text, r"\b(TODO|TBD|FIXME|XXX)\b", f"placeholder left in {path.name}")


AGENTS = ROOT / "agents"
ENTRY_POINTS = sorted(p for p in (ROOT / "skills").glob("*/SKILL.md") if p.parent != SKILL_DIR)
PLUGIN_PATH = re.compile(r"\$\{CLAUDE_PLUGIN_ROOT\}/([\w./-]+)")
AGENT_NAME = re.compile(r"`(de-[a-z-]+)`")


class ClaudeCodeExtrasTest(unittest.TestCase):
    """Agents and user-invoked entry points: frontmatter contract and plugin paths that resolve."""

    def assert_plugin_paths_exist(self, path: Path) -> None:
        for target in PLUGIN_PATH.findall(path.read_text(encoding="utf-8")):
            self.assertTrue((ROOT / target.rstrip(".")).exists(), f"{path.relative_to(ROOT)}: missing {target}")

    def test_agents_follow_the_contract(self) -> None:
        agents = sorted(AGENTS.glob("*.md"))
        self.assertEqual(len(agents), 6)
        for agent in agents:
            meta, body = frontmatter(agent)
            self.assertEqual(meta.get("name"), agent.stem, f"{agent.name}: name must match the file")
            self.assertIn("Dispatched by the data-engineering skill", meta.get("description", ""), agent.name)
            self.assertEqual(meta.get("model"), "inherit", agent.name)
            self.assertTrue(meta.get("tools"), f"{agent.name}: list tools explicitly")
            self.assertNotRegex(meta["tools"], r"\b(Write|Edit)\b", f"{agent.name}: specialists are read-only")
            self.assertIn("## Return", body, f"{agent.name}: needs a return format")
            self.assert_plugin_paths_exist(agent)

    def test_entry_points_are_user_invoked_and_load_the_core_skill(self) -> None:
        self.assertEqual({p.parent.name for p in ENTRY_POINTS}, {"incident", "review", "health-check", "learn"})
        for entry in ENTRY_POINTS:
            meta, body = frontmatter(entry)
            name = entry.parent.name
            self.assertIs(meta.get("disable-model-invocation"), True, f"{name}: keep it out of the model's skill list")
            self.assertTrue(meta.get("argument-hint"), f"{name}: add an argument hint")
            self.assertIn("$ARGUMENTS", body, name)
            self.assertIn("data-engineering:data-engineering", body, f"{name}: load the core skill first")
            self.assert_plugin_paths_exist(entry)

    def test_dispatched_agents_exist(self) -> None:
        defined = {p.stem for p in AGENTS.glob("*.md")}
        for source in [SKILL_MD, *ENTRY_POINTS]:
            unknown = set(AGENT_NAME.findall(source.read_text(encoding="utf-8"))) - defined
            self.assertFalse(unknown, f"{source.relative_to(ROOT)} names unknown agents: {sorted(unknown)}")


class ScriptsTest(unittest.TestCase):
    def test_scripts_have_shebang_and_help(self) -> None:
        for script in sorted((SKILL_DIR / "scripts").glob("*.py")):
            self.assertTrue(script.read_text(encoding="utf-8").startswith("#!/usr/bin/env python3"), script.name)
            result = subprocess.run([sys.executable, str(script), "--help"], capture_output=True, text=True,
                                    timeout=60)
            self.assertEqual(result.returncode, 0, f"{script.name} --help failed: {result.stderr}")


class EvalSuiteTest(unittest.TestCase):
    def cases(self) -> list[Path]:
        return sorted(p.parent for p in EVALS.rglob("prompt.md") if "results" not in p.parts)

    def test_cases_are_well_formed(self) -> None:
        cases = self.cases()
        self.assertGreaterEqual(len(cases), 3)
        names = set()
        for case in cases:
            meta, body = frontmatter(case / "prompt.md")
            unknown = set(meta) - PROMPT_FIELDS
            self.assertFalse(unknown, f"{case.name}: unknown prompt.md fields {unknown}")
            self.assertTrue(body.strip(), f"{case.name}: empty prompt")
            self.assertIn("Skill", meta.get("allowed_tools", []), f"{case.name}: the skill must be invocable")
            self.assertNotIn(case.name, names, f"duplicate case name {case.name}")
            names.add(case.name)
            graders = sorted((case / "graders").glob("*.md"))
            self.assertTrue(graders, f"{case.name}: no graders")
            for grader in graders:
                gmeta, gbody = frontmatter(grader)
                self.assertIn(gmeta.get("type"), GRADER_TYPES, f"{case.name}/{grader.name}: bad type")
                if gmeta["type"] == "llm":
                    self.assertIn("PASS", gbody, f"{case.name}/{grader.name}: rubric needs PASS conditions")
                    self.assertIn("FAIL", gbody, f"{case.name}/{grader.name}: rubric needs FAIL conditions")
                if gmeta["type"] == "regex":
                    re.compile(gmeta["pattern"].replace("(?<![\\w.$/-])", ""))  # Python can parse the rest

    def test_every_case_checks_that_the_skill_fired(self) -> None:
        for case in self.cases():
            if "trigger" in case.parts:
                continue
            types = [frontmatter(g)[0].get("tool") for g in (case / "graders").glob("*.md")]
            self.assertIn("Skill", types, f"{case.name}: add a tool_used Skill indicator")


if __name__ == "__main__":
    unittest.main()
