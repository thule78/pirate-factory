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

    def test_agents_end_with_status_block(self):
        """Every agent reports STATUS / SUMMARY / CONCERNS so the chief can react by status."""
        status = "STATUS: DONE | DONE_WITH_CONCERNS | BLOCKED | NEEDS_CONTEXT"
        for name in EXPECTED_AGENTS:
            text = read(os.path.join(AGENTS, name + ".md"))
            for want in (status, "SUMMARY:", "CONCERNS:"):
                self.assertIn(want, text, f"{name}.md is missing {want}")
        chief = read(os.path.join(SKILLS, "chief", "SKILL.md"))
        for state in ("DONE_WITH_CONCERNS:", "NEEDS_CONTEXT:", "BLOCKED:"):
            self.assertIn("- " + state, chief)

    def test_signed_decisions_stay_signed(self):
        """Review, verify and the chief all route a conflict with a signed decision to the user."""
        for name in ("review", "verify", "chief"):
            text = read(os.path.join(SKILLS, name, "SKILL.md"))
            self.assertIn("igned stays signed" if name == "chief" else "Signed decisions stay signed", text, name)
            self.assertIn("new evidence", text, name)
        self.assertIn("## Signed conflicts", read(os.path.join(SKILLS, "review", "SKILL.md")))
        self.assertIn("SIGNED CONFLICTS:", read(os.path.join(SKILLS, "verify", "SKILL.md")))

    def test_explanation_patterns_named(self):
        """Architecture and writer pick one of the same four patterns per picture."""
        for path in (os.path.join(SKILLS, "architecture", "SKILL.md"), os.path.join(AGENTS, "writer.md")):
            text = read(path).lower()
            for pattern in ("structure", "flow", "comparison", "metaphor"):
                self.assertIn(pattern, text, f"{path} lacks the {pattern} pattern")

    def test_edge_case_categories_in_plan(self):
        text = read(os.path.join(SKILLS, "plan", "SKILL.md"))
        for cat in ("Empty", "Limits", "Time and order", "Permissions", "Bad data", "History"):
            self.assertIn(f"**{cat}**", text)
        self.assertIn("Edge cases skipped", read(os.path.join(ROOT, "templates", "ticket.md")))

    def test_swimlanes_feed_owners(self):
        grill = read(os.path.join(SKILLS, "grill", "SKILL.md"))
        self.assertIn("## Process", grill)
        self.assertIn("subgraph", grill)
        self.assertIn("lane", read(os.path.join(SKILLS, "data-foundation", "SKILL.md")))

    def test_corrections_point_at_named_boxes(self):
        self.assertIn("Which box or step is wrong", read(os.path.join(ROOT, "templates", "questionnaire.md")))
        self.assertIn("box or step is wrong", read(os.path.join(AGENTS, "writer.md")))
        self.assertIn("box id or a step number", read(os.path.join(SKILLS, "architecture", "SKILL.md")))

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


class LeanRun(unittest.TestCase):
    """Rules borrowed for speed: risk tiers, modes, one agent per fix, builder method in its own file."""

    def test_chief_has_modes_and_risk_tiers(self):
        chief = read(os.path.join(SKILLS, "chief", "SKILL.md"))
        for want in ("--fast", "--auto", "--interactive", "## Risk tiers", "`light`", "`standard`", "`risky`",
                     "SendMessage"):
            self.assertIn(want, chief)
        # the hooks read ticket status from the second column of the state table
        self.assertRegex(chief, r"\| ticket \| status \(")

    def test_tickets_carry_a_risk_tier(self):
        self.assertIn("**Risk:**", read(os.path.join(ROOT, "templates", "ticket.md")))
        self.assertIn("[UNVERIFIED]", read(os.path.join(SKILLS, "plan", "SKILL.md")))

    def test_builder_holds_its_method(self):
        builder = read(os.path.join(AGENTS, "builder.md"))
        for want in ("## The loop", "Reuse ladder", "WORKTREE: <path>"):
            self.assertIn(want, builder)
        self.assertNotIn("Read those skill files in full", builder)

    def test_validator_walks_all_edge_case_groups_on_risky_tickets(self):
        verify = read(os.path.join(SKILLS, "verify", "SKILL.md"))
        self.assertIn("Risky tickets: walk all six edge-case groups yourself", verify)
        for cat in ("Empty", "Limits", "Time and order", "Permissions", "Bad data", "History"):
            self.assertIn(f"**{cat}**", verify)

    def test_drive_map_is_made_used_and_reported(self):
        self.assertIn("- run:", read(os.path.join(ROOT, "templates", "CLAUDE.md")))
        for path in ("plan/SKILL.md", "verify/SKILL.md"):
            self.assertIn("docs/drive.md", read(os.path.join(SKILLS, path)))
        self.assertIn("docs/drive.md", read(os.path.join(AGENTS, "builder.md")))
        verify = read(os.path.join(SKILLS, "verify", "SKILL.md"))
        self.assertIn("\nDROVE:", verify)
        # build/SKILL.md sends the chief to this section by number
        self.assertIn("## 4. Drive the real app", verify)
        self.assertIn("section 4", read(os.path.join(SKILLS, "build", "SKILL.md")))

    def test_always_true_rules_become_property_tests(self):
        self.assertIn("**Always true (risky):**", read(os.path.join(ROOT, "templates", "ticket.md")))
        self.assertIn("**Always true (risky tickets).**", read(os.path.join(SKILLS, "plan", "SKILL.md")))
        builder = read(os.path.join(AGENTS, "builder.md"))
        for want in ("Hypothesis property test", "derandomize=True"):
            self.assertIn(want, builder)
        self.assertIn("\nALWAYS TRUE (risky):", read(os.path.join(SKILLS, "verify", "SKILL.md")))
