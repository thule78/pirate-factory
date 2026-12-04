"""Structural rules for the plugin itself: self-contained, small, consistent."""

import json
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILLS = os.path.join(ROOT, "skills")
AGENTS = os.path.join(ROOT, "agents")
EXPECTED_SKILLS = {"chief", "grill", "delusional", "data-foundation", "architecture", "plan",
                   "lazy", "build", "verify", "debug", "review", "learn"}
EXPECTED_AGENTS = {"builder", "validator", "researcher", "writer", "learner"}
# Names of skills from other packs this plugin was learned from. It must never call them.
OUTSIDE = ["grilling", "grill-me", "to-prd", "to-issues", "to-spec", "to-tickets", "domain-modeling",
           "codebase-design", "diagnosing-bugs", "code-review", "implement-spec", "ponytail",
           "poteto-mode", "pstack", "be-delusional", "chief-of-staff", "writing-for-agents",
           "software-factory"]


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def frontmatter(path):
    text = read(path)
    m = re.match(r"^---\n(.*?)\n---\n", text, flags=re.DOTALL)
    assert m, f"{path}: no frontmatter"
    return dict(re.findall(r"^([a-z-]+):\s*(.*)$", m.group(1), flags=re.MULTILINE)), text


def prompt_files():
    for d in os.listdir(SKILLS):
        yield os.path.join(SKILLS, d, "SKILL.md")
    for f in os.listdir(AGENTS):
        yield os.path.join(AGENTS, f)


class Plugin(unittest.TestCase):
    def test_manifest(self):
        meta = json.loads(read(os.path.join(ROOT, ".claude-plugin", "plugin.json")))
        self.assertEqual(meta["name"], "pirate-factory")
        json.loads(read(os.path.join(ROOT, "hooks", "hooks.json")))

    def test_skills_and_agents_present(self):
        self.assertEqual(set(os.listdir(SKILLS)), EXPECTED_SKILLS)
        self.assertEqual({f[:-3] for f in os.listdir(AGENTS)}, EXPECTED_AGENTS)

    def test_frontmatter_names_match_and_size(self):
        for path in prompt_files():
            fm, text = frontmatter(path)
            want = os.path.basename(os.path.dirname(path)) if path.endswith("SKILL.md") else os.path.basename(path)[:-3]
            self.assertEqual(fm.get("name"), want, path)
            self.assertTrue(fm.get("description"), path)
            self.assertLessEqual(len(text.splitlines()), 150, f"{path} is too long")

    def test_self_contained(self):
        """No skill or agent calls or names a skill from another pack."""
        for path in prompt_files():
            text = read(path)
            self.assertNotIn("Skill tool", text, path)
            for name in OUTSIDE:
                # an invocation looks like /name, `name`, :name or name/SKILL.md; plain English words are fine
                pat = rf"[/`:]{re.escape(name)}(?![\w-])|(?<![\w-]){re.escape(name)}/SKILL"
                self.assertNotRegex(text, pat, f"{path} calls {name}")

    def test_sibling_skill_links_resolve(self):
        for path in prompt_files():
            for name in re.findall(r"\.\./([a-z-]+)(?:/SKILL\.md)?", read(path)):
                self.assertIn(name, EXPECTED_SKILLS, f"{path} links ../{name}")

    def test_referenced_plugin_files_exist(self):
        for path in prompt_files():
            for rel in re.findall(r"\$\{CLAUDE_PLUGIN_ROOT\}/([\w./-]+)", read(path)):
                self.assertTrue(os.path.exists(os.path.join(ROOT, rel)), f"{path} -> {rel}")

    def test_capped_files_in_repo(self):
        for dirpath, _, files in os.walk(ROOT):
            if ".git" in dirpath:
                continue
            for f in files:
                if f in ("CLAUDE.md", "AGENTS.md"):
                    n = len(read(os.path.join(dirpath, f)).splitlines())
                    self.assertLessEqual(n, 100, os.path.join(dirpath, f))


if __name__ == "__main__":
    unittest.main()
