"""check_database.py and mistakes.py on small fixture repos."""

import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "scripts")
sys.path.insert(0, SCRIPTS)
import check_architecture  # noqa: E402
import check_database  # noqa: E402

GOOD_DB = """# DATABASE

## customer
- kind: table
- owner: Anna (Sales ops)
- contract: app/contracts.py::Customer
- history: scd2
- on the day: as of 2026-12-04 {id: 1042, name: "Pho 24", status: active}
- means: a company that paid at least once in the last 90 days.
- classification: internal
- who can see: Sales, Finance all fields; Support name and city
- access: app/contracts.py::CUSTOMER_ACCESS

## active_customers
- kind: metric
- owner: Binh (Finance)
- contract: app/contracts.py::Customer
- history: none: computed on read from customer history
- on the day: 2026-12-04 = 312
- means: customers with status active on the given day.
- metric: app/metrics.py::active_customers
- classification: public
- who can see: everyone
"""

CODE = {
    "app/contracts.py": ("class Customer:\n    __tablename__ = 'customer'\n"
                         "    valid_from = None\n    valid_to = None\n    arrived_at = None\n"
                         "CUSTOMER_ACCESS = {'sales': '*', 'support': ['name', 'city']}\n"),
    "app/metrics.py": "def active_customers(day):\n    return 0\n",
}


def make(files):
    d = tempfile.mkdtemp()
    for rel, text in files.items():
        os.makedirs(os.path.dirname(os.path.join(d, rel)) or d, exist_ok=True)
        with open(os.path.join(d, rel), "w", encoding="utf-8") as f:
            f.write(text)
    return d


class CheckDatabase(unittest.TestCase):
    def test_good_sample_passes(self):
        self.assertEqual(check_database.check(make({"DATABASE.md": GOOD_DB, **CODE})), [])

    def test_each_audit_question_fails_when_unanswered(self):
        cases = {
            "- owner: Anna (Sales ops)\n": "missing 'owner'",
            "- history: scd2\n": "missing 'history'",
            "as of 2026-12-04 ": "",  # removes the date
            "- means: a company that paid at least once in the last 90 days.\n": "missing 'means'",
            "- access: app/contracts.py::CUSTOMER_ACCESS\n": "needs 'access",
        }
        for cut, expect in cases.items():
            probs = check_database.check(make({"DATABASE.md": GOOD_DB.replace(cut, "", 1), **CODE}))
            want = expect or "dated example"
            self.assertTrue(any(want in p for p in probs), f"{cut!r}: {probs}")

    def test_scd2_contract_needs_arrival_time(self):
        code = dict(CODE, **{"app/contracts.py": CODE["app/contracts.py"].replace("    arrived_at = None\n", "")})
        probs = check_database.check(make({"DATABASE.md": GOOD_DB, **code}))
        self.assertTrue(any("lacks arrived_at" in p for p in probs), probs)

    def test_undocumented_table_fails(self):
        code = dict(CODE, **{"app/orders.py": "class Order:\n    __tablename__ = 'orders'\n"})
        probs = check_database.check(make({"DATABASE.md": GOOD_DB, **code}))
        self.assertTrue(any("'orders'" in p for p in probs), probs)

    def test_metric_without_code_fails(self):
        probs = check_database.check(make({"DATABASE.md": GOOD_DB, "app/contracts.py": CODE["app/contracts.py"]}))
        self.assertTrue(any("one definition in code" in p for p in probs), probs)

    def test_duplicate_names_fail(self):
        probs = check_database.check(make({"DATABASE.md": GOOD_DB + GOOD_DB.split("# DATABASE")[1], **CODE}))
        self.assertTrue(any("two blocks" in p for p in probs), probs)

    def test_problems_name_file_line_and_fix(self):
        probs = check_database.check(make({"DATABASE.md": GOOD_DB.replace("- owner: Anna (Sales ops)\n", ""), **CODE}))
        self.assertEqual(probs, ["DATABASE.md:3: [customer] missing 'owner' -> fill '- owner: ...' (see the template comment)"])
        commented = "# DATABASE\n<!--\nnotes\n-->\n" + GOOD_DB.split("# DATABASE\n", 1)[1].replace("as of 2026-12-04 ", "", 1)
        probs = check_database.check(make({"DATABASE.md": commented, **CODE}))
        self.assertEqual(len(probs), 1, probs)
        self.assertTrue(probs[0].startswith("DATABASE.md:11: [customer] 'on the day' needs a dated example"), probs)
        self.assertIn(" -> add a real date", probs[0])
        code = dict(CODE, **{"app/orders.py": "import x\n\nclass Order:\n    __tablename__ = 'orders'\n"})
        probs = check_database.check(make({"DATABASE.md": GOOD_DB, **code}))
        self.assertEqual(probs, ["app/orders.py:4: table 'orders' has no block in DATABASE.md "
                                 "-> add '## orders' answering the four questions"])

    def test_every_problem_has_line_and_fix(self):
        probs = check_database.check(make({"DATABASE.md": "## thing\n- kind: blob\n- history: maybe\n"}))
        self.assertTrue(probs)
        for p in probs:
            self.assertRegex(p, r"^DATABASE\.md:\d+: \[thing\] .+ -> .+")

    def test_cli_exit_codes(self):
        good = make({"DATABASE.md": GOOD_DB, **CODE})
        run = lambda d: subprocess.run([sys.executable, os.path.join(SCRIPTS, "check_database.py"), d],
                                       capture_output=True, text=True).returncode
        self.assertEqual(run(good), 0)
        self.assertEqual(run(make({})), 1)


class Mistakes(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.env = dict(os.environ, PIRATE_HOME=self.home)

    def run_cli(self, *args, code=0):
        p = subprocess.run([sys.executable, os.path.join(SCRIPTS, "mistakes.py"), *args],
                           capture_output=True, text=True, env=self.env)
        self.assertEqual(p.returncode, code, p.stdout + p.stderr)
        return p.stdout

    def test_second_time_promotes_project_rule(self):
        proj = os.path.join(tempfile.mkdtemp(), "shop")
        os.makedirs(proj)
        self.assertNotIn("PROMOTE", self.run_cli("add", "Mocked DB", "mocked the db", "--root", proj))
        out = self.run_cli("add", "mocked-db", "mocked it again", "--root", proj)
        self.assertIn("count=2", out)
        self.assertIn("PROMOTE project", out)
        self.run_cli("ruled", "mocked-db", "tests/test_no_db_mocks.py", "--root", proj)
        self.assertIn("ruled: tests/test_no_db_mocks.py", self.run_cli("list", "--root", proj))
        self.run_cli("due", "--root", proj)

    def test_mistake_after_its_rule_or_deferral_is_open_again(self):
        proj = tempfile.mkdtemp()
        for settle in ("ruled", "defer"):
            self.run_cli("add", "mocked-db", "again", "--root", proj)
            self.run_cli("add", "mocked-db", "again", "--root", proj)
            self.run_cli(settle, "mocked-db", "tests/test_x.py", "--root", proj)
            self.run_cli("due", "--root", proj)
            out = self.run_cli("add", "mocked-db", "came back", "--root", proj)
            self.assertIn("REOPENED", out)
            self.assertIn("tests/test_x.py", out)
            self.assertIn("PROMOTE project", out)
            self.run_cli("due", "--root", proj, code=1)

    def test_due_lists_only_repeated_open_mistakes(self):
        proj = tempfile.mkdtemp()
        self.assertIn("ok", self.run_cli("due", "--root", proj))  # no ledger yet
        self.run_cli("add", "seen-once", "x", "--root", proj)
        self.assertIn("1 open mistakes seen once", self.run_cli("due", "--root", proj))
        for _ in range(2):
            self.run_cli("add", "seen-twice", "y", "--root", proj)
        out = self.run_cli("due", "--root", proj, code=1)
        self.assertIn("2x  seen-twice", out)
        self.assertNotIn("x  seen-once", out)

    def test_new_key_shows_similar_ones_and_merge_adds_up(self):
        proj = tempfile.mkdtemp()
        self.run_cli("add", "name-spacing-leaks-outbound", "nbsp", "--root", proj)
        out = self.run_cli("add", "accent-leaks-outbound", "accent", "--root", proj)
        self.assertIn("SIMILAR: name-spacing-leaks-outbound", out)
        self.assertNotIn("SIMILAR", self.run_cli("add", "red-commit", "z", "--root", proj))
        self.assertIn("count=2, open", self.run_cli(
            "merge", "accent-leaks-outbound", "name-spacing-leaks-outbound", "--root", proj))
        out = self.run_cli("due", "--root", proj, code=1)
        self.assertIn("2x  name-spacing-leaks-outbound", out)
        for scope in ([], ["--global"]):
            self.assertNotIn("accent-leaks-outbound", self.run_cli("list", "--root", proj, *scope))
        self.run_cli("merge", "red-commit", "red-commit", "--root", proj, code=1)
        self.run_cli("merge", "red-commit", "no-such-key", "--root", proj, code=1)

    def test_two_projects_promote_factory_rule(self):
        base = tempfile.mkdtemp()
        a, b = os.path.join(base, "a"), os.path.join(base, "b")
        os.makedirs(a), os.makedirs(b)
        self.run_cli("add", "skipped-migration", "x", "--root", a)
        out = self.run_cli("add", "skipped-migration", "y | with pipe", "--root", b)
        self.assertIn("PROMOTE factory", out)
        self.assertIn("projects=a,b", out)
        self.assertIn("y / with pipe", self.run_cli("list", "--global", "--root", b))


ARCH = """# ARCHITECTURE

## The parts
| Id | Part | What it does | Used by | Reads | Writes |
|---|---|---|---|---|---|
| web | Web page | takes new customers | Sales person | customer | customer |
| import | Nightly import | copies old customers | - | - | customer |

## How data moves
```mermaid
flowchart LR
  sales_person(["Sales person"])
  web["web · Web page"]
  import["import · Nightly import"]
  customer[("customer")]
  sales_person --> web
  web <--> customer
  import --> customer
```

## Walk-through
<!-- 1. ignored example boxes: nowhere -->
1. A sales person types a new customer. boxes: sales_person, web
2. The web page saves it. boxes: web, customer
3. The import adds old customers each night. boxes: import, customer
"""


def arch_repo(text, database=None):
    d = tempfile.mkdtemp()
    files = {"ARCHITECTURE.md": text, "DATABASE.md": database}
    for name, body in files.items():
        if body is not None:
            with open(os.path.join(d, name), "w", encoding="utf-8") as f:
                f.write(body)
    return d


class CheckArchitecture(unittest.TestCase):
    def test_good_sample_passes(self):
        self.assertEqual(check_architecture.check(arch_repo(ARCH)), [])

    def test_step_naming_unknown_box_fails_with_line(self):
        found = check_architecture.check(arch_repo(ARCH.replace("boxes: web, customer", "boxes: web, crm")))
        self.assertEqual(len(found), 1, found)
        self.assertIn("ARCHITECTURE.md:24:", found[0])
        self.assertIn("'crm'", found[0])
        self.assertIn("customer, import, sales_person, web", found[0])

    def test_step_without_boxes_and_missing_section_fail(self):
        found = check_architecture.check(arch_repo(ARCH.replace(" boxes: sales_person, web", "")))
        self.assertIn("names no boxes", found[0])
        found = check_architecture.check(arch_repo(ARCH.split("## Walk-through")[0]))
        self.assertIn("no '## Walk-through' section", found[0])

    def test_hand_edited_diagram_fails_and_write_redraws_it(self):
        drifted = ARCH.replace("  import --> customer\n", "  import --> customer\n  web --> crm[(CRM)]\n")
        d = arch_repo(drifted)
        found = check_architecture.check(d)
        self.assertEqual(len(found), 1, found)
        self.assertIn("ARCHITECTURE.md:10: the diagram does not match the parts table", found[0])
        self.assertIn("--write", found[0])
        self.assertTrue(check_architecture.write(d))
        with open(os.path.join(d, "ARCHITECTURE.md"), encoding="utf-8") as f:
            self.assertEqual(f.read(), ARCH)

    def test_table_change_makes_diagram_stale(self):
        found = check_architecture.check(arch_repo(ARCH.replace("| - | customer |", "| customer | customer |")))
        self.assertIn("does not match the parts table", found[0])

    def test_reads_and_writes_use_database_names(self):
        self.assertEqual(check_architecture.check(arch_repo(ARCH, "## customer\n- kind: table\n")), [])
        found = check_architecture.check(arch_repo(ARCH, "## clients\n- kind: table\n"))
        self.assertTrue(found and all("'customer' is not a block in DATABASE.md" in f for f in found), found)

    def test_bad_and_clashing_ids_fail(self):
        found = check_architecture.check(arch_repo(ARCH.replace("| web |", "| Web Page |", 1)))
        self.assertTrue(any("not a short lowercase id" in f for f in found), found)
        found = check_architecture.check(arch_repo(ARCH.replace("| import |", "| customer |", 1)))
        self.assertTrue(any("same id as a part" in f for f in found), found)

    def test_boxes_show_their_id(self):
        lines = check_architecture.draw([(1, {"id": "web", "part": "Web page", "used by": "Sales person",
                                              "reads": "customer", "writes": "-"})])
        self.assertIn('  web["web · Web page"]', lines)
        self.assertIn('  sales_person(["Sales person"])', lines)
        self.assertIn('  customer[("customer")]', lines)

    def test_user_and_data_with_one_name_fail(self):
        clash = ARCH.replace("| Sales person | customer | customer |", "| Customer | customer | customer |")
        found = check_architecture.check(arch_repo(clash))
        self.assertTrue(any("would share one box ('customer')" in f for f in found), found)

    def test_mermaid_keywords_never_become_ids(self):
        self.assertEqual(check_architecture.slug("class"), "class_")
        self.assertEqual(check_architecture.slug("End"), "end_")
        found = check_architecture.check(arch_repo(ARCH.replace("| import |", "| end |", 1)))
        self.assertTrue(any("'end' is a Mermaid keyword" in f for f in found), found)
        lines = check_architecture.draw([(1, {"id": "web", "part": "Web", "reads": "class"})])
        self.assertIn('  class_[("class")]', lines)
        self.assertIn("class_", check_architecture.boxes([(1, l) for l in lines]))

    def test_write_never_touches_other_code_blocks(self):
        text = ARCH.split("```mermaid")[0] + "```text\nold\n```\n"
        d = arch_repo(text)
        self.assertFalse(check_architecture.write(d))
        with open(os.path.join(d, "ARCHITECTURE.md"), encoding="utf-8") as f:
            self.assertEqual(f.read(), text)
        self.assertTrue(any("no mermaid diagram" in p for p in check_architecture.check(d)))

    def test_limits(self):
        long_name = ARCH.replace("| Web page |", "| Web page for the sales team |")
        found = check_architecture.check(arch_repo(long_name))
        self.assertTrue(any("ARCHITECTURE.md:6: part name has 6 words" in f for f in found), found)
        bracketed = check_architecture.check(arch_repo(ARCH.replace("| Web page |", "| Web page (FastAPI app) |")))
        self.assertFalse(any("words" in f for f in bracketed), bracketed)
        rows = "".join(f"| p{i} | Part {i} | x | - | - | d{i} |\n" for i in range(9))
        many = ARCH.replace("| import | Nightly import | copies old customers | - | - | customer |\n", rows)
        d = arch_repo(many)
        check_architecture.write(d)
        found = check_architecture.check(d)
        self.assertTrue(any("10 parts" in f and "at most 8" in f for f in found), found)
        self.assertTrue(any("boxes" in f and "at most 12" in f for f in found), found)
        two = ARCH.replace("3. The import adds old customers each night. boxes: import, customer\n", "")
        found = check_architecture.check(arch_repo(two))
        self.assertEqual(len(found), 1, found)
        self.assertIn("walk-through has 2 steps -> use 3-7", found[0])

    def test_template_passes(self):
        with open(os.path.join(ROOT, "templates", "ARCHITECTURE.md"), encoding="utf-8") as f:
            self.assertEqual(check_architecture.check(arch_repo(f.read())), [])

    def test_cli_exit_codes(self):
        script = os.path.join(SCRIPTS, "check_architecture.py")
        ok = subprocess.run([sys.executable, script, arch_repo(ARCH)], capture_output=True, text=True)
        self.assertEqual((ok.returncode, ok.stdout.strip()), (0, "check_architecture: ok"))
        bad = subprocess.run([sys.executable, script, tempfile.mkdtemp()], capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1)


class DiffSize(unittest.TestCase):
    def repo(self, added):
        d = tempfile.mkdtemp()
        git = lambda *a: subprocess.run(["git", "-C", d, *a], check=True, capture_output=True)
        git("init", "-q", "-b", "main")
        git("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "base")
        git("checkout", "-q", "-b", "feature")
        with open(os.path.join(d, "big.py"), "w", encoding="utf-8") as f:
            f.write("x = 1\n" * added)
        git("add", ".")
        git("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "work")
        return d

    def run_size(self, d, base="main", *extra, **env):
        p = subprocess.run([sys.executable, os.path.join(SCRIPTS, "diff_size.py"), base, *extra, d],
                           capture_output=True, text=True, env=dict(os.environ, **env))
        return p.returncode, p.stdout

    def test_head_names_the_branch_from_anywhere(self):
        d = self.repo(450)
        subprocess.run(["git", "-C", d, "checkout", "-q", "main"], check=True)
        self.assertIn("0 changed lines", self.run_size(d)[1])
        code, out = self.run_size(d, "main", "--head", "feature")
        self.assertEqual(code, 1)
        self.assertIn("450 changed lines", out)

    def test_small_diff_passes(self):
        code, out = self.run_size(self.repo(50))
        self.assertEqual(code, 0)
        self.assertIn("50 changed lines", out)

    def test_big_diff_sends_back_to_lazy(self):
        code, out = self.run_size(self.repo(450))
        self.assertEqual(code, 1)
        self.assertIn("450 changed lines", out)
        self.assertIn("big.py", out)
        self.assertIn("lazy", out)

    def test_cap_switch_and_bad_base(self):
        d = self.repo(450)
        self.assertEqual(self.run_size(d, PIRATE_DIFF_CAP="500")[0], 0)
        self.assertEqual(self.run_size(d, PIRATE_DIFF_CAP="0")[0], 0)
        self.assertEqual(self.run_size(d, PIRATE_DIFF_CAP="-1")[0], 0)
        self.assertEqual(self.run_size(d, PIRATE_DIFF_CAP="100")[0], 1)
        self.assertEqual(self.run_size(d, base="nope")[0], 2)


if __name__ == "__main__":
    unittest.main()
