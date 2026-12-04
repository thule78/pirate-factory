"""check_database.py and mistakes.py on small fixture repos."""

import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "scripts")
sys.path.insert(0, SCRIPTS)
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

    def run_cli(self, *args):
        p = subprocess.run([sys.executable, os.path.join(SCRIPTS, "mistakes.py"), *args],
                           capture_output=True, text=True, env=self.env)
        self.assertEqual(p.returncode, 0, p.stderr)
        return p.stdout

    def test_second_time_promotes_project_rule(self):
        proj = os.path.join(tempfile.mkdtemp(), "shop")
        os.makedirs(proj)
        self.assertNotIn("PROMOTE", self.run_cli("add", "Mocked DB", "mocked the db", "--root", proj))
        out = self.run_cli("add", "mocked-db", "mocked it again", "--root", proj)
        self.assertIn("count=2", out)
        self.assertIn("PROMOTE project", out)
        self.run_cli("ruled", "mocked-db", "tests/test_no_db_mocks.py", "--root", proj)
        self.assertNotIn("PROMOTE project", self.run_cli("add", "mocked-db", "third", "--root", proj))
        self.assertIn("ruled: tests/test_no_db_mocks.py", self.run_cli("list", "--root", proj))

    def test_two_projects_promote_factory_rule(self):
        base = tempfile.mkdtemp()
        a, b = os.path.join(base, "a"), os.path.join(base, "b")
        os.makedirs(a), os.makedirs(b)
        self.run_cli("add", "skipped-migration", "x", "--root", a)
        out = self.run_cli("add", "skipped-migration", "y | with pipe", "--root", b)
        self.assertIn("PROMOTE factory", out)
        self.assertIn("projects=a,b", out)
        self.assertIn("y / with pipe", self.run_cli("list", "--global", "--root", b))


if __name__ == "__main__":
    unittest.main()
