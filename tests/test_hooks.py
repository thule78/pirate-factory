"""Run each hook as Claude Code would: JSON on stdin, check exit code and output."""

import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOKS = os.path.join(ROOT, "hooks")


def run_hook(name, payload, **env):
    p = subprocess.run([sys.executable, os.path.join(HOOKS, name)], input=json.dumps(payload),
                       capture_output=True, text=True, timeout=60, env=dict(os.environ, **env))
    return p.returncode, p.stdout, p.stderr


def git_repo(files):
    d = tempfile.mkdtemp()
    subprocess.run(["git", "init", "-q", d], check=True)
    for rel, text in files.items():
        path = os.path.join(d, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
    return d


def lines(n):
    return "".join(f"line {i}\n" for i in range(n))


class GuardWrites(unittest.TestCase):
    def test_write_over_cap_blocked(self):
        code, _, err = run_hook("guard_writes.py", {"tool_name": "Write",
                                "tool_input": {"file_path": "/x/CLAUDE.md", "content": lines(101)}})
        self.assertEqual(code, 2)
        self.assertIn("101 lines", err)

    def test_write_at_cap_allowed(self):
        code, _, _ = run_hook("guard_writes.py", {"tool_name": "Write",
                              "tool_input": {"file_path": "/x/AGENTS.md", "content": lines(100)}})
        self.assertEqual(code, 0)

    def test_edit_growing_past_cap_blocked(self):
        d = git_repo({"CLAUDE.md": lines(99)})
        code, _, _ = run_hook("guard_writes.py", {"tool_name": "Edit", "tool_input": {
            "file_path": os.path.join(d, "CLAUDE.md"), "old_string": "line 0\n", "new_string": "a\nb\nc\n"}})
        self.assertEqual(code, 2)

    def test_cap_switch(self):
        big = {"tool_name": "Write", "tool_input": {"file_path": "/x/CLAUDE.md", "content": lines(150)}}
        self.assertEqual(run_hook("guard_writes.py", big, PIRATE_LINE_CAP="0")[0], 0)
        self.assertEqual(run_hook("guard_writes.py", big, PIRATE_LINE_CAP="200")[0], 0)
        self.assertEqual(run_hook("guard_writes.py", big, PIRATE_LINE_CAP="120")[0], 2)
        d = git_repo({"CLAUDE.md": lines(150)})
        bash = {"tool_name": "Bash", "cwd": d, "tool_input": {"command": "echo"}}
        self.assertEqual(run_hook("guard_writes.py", bash, PIRATE_LINE_CAP="0")[0], 0)

    def test_other_files_not_capped(self):
        code, _, _ = run_hook("guard_writes.py", {"tool_name": "Write",
                              "tool_input": {"file_path": "/x/README.md", "content": lines(500)}})
        self.assertEqual(code, 0)

    def test_read_only_roles_blocked(self):
        for role in ("pirate-factory:validator", "researcher"):
            code, _, err = run_hook("guard_writes.py", {"tool_name": "Write", "agent_type": role,
                                    "tool_input": {"file_path": "/x/a.py", "content": "x"}})
            self.assertEqual(code, 2, role)
            self.assertIn("read-only", err)

    def test_bash_postcheck_catches_oversize(self):
        d = git_repo({"CLAUDE.md": lines(10), "sub/AGENTS.md": lines(120)})
        code, _, err = run_hook("guard_writes.py", {"tool_name": "Bash", "cwd": d, "tool_input": {"command": "echo"}})
        self.assertEqual(code, 2)
        self.assertIn("sub/AGENTS.md has 120 lines", err)

    def test_bash_postcheck_clean(self):
        d = git_repo({"CLAUDE.md": lines(10)})
        code, _, _ = run_hook("guard_writes.py", {"tool_name": "Bash", "cwd": d, "tool_input": {"command": "echo"}})
        self.assertEqual(code, 0)


class StopGate(unittest.TestCase):
    def repo(self, test_cmd):
        return git_repo({"CLAUDE.md": f"# Demo\n\n## Factory\n- paths: src\n- test: {test_cmd}\n- typecheck: <mypy src>\n"})

    def payload(self, d, msg="done", agent="pirate-factory:builder"):
        return {"agent_type": agent, "agent_id": f"t{os.getpid()}{id(d)}", "cwd": d, "last_assistant_message": msg}

    def test_failing_tests_block_builder(self):
        d = self.repo("false")
        code, out, _ = run_hook("stop_gate.py", self.payload(d))
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["decision"], "block")

    def test_passing_tests_let_builder_stop(self):
        d = self.repo("true")
        self.assertEqual(run_hook("stop_gate.py", self.payload(d))[1], "")

    def test_command_in_backticks_runs_as_the_command(self):
        # bad: `echo Success: ok` ran as shell command substitution, then "Success:" as a command (exit 127)
        d = self.repo("`echo Success: ok`")
        self.assertEqual(run_hook("stop_gate.py", self.payload(d))[1], "")

    def test_blocked_status_skips_gate(self):
        d = self.repo("false")
        self.assertEqual(run_hook("stop_gate.py", self.payload(d, "STATUS: BLOCKED need a decision"))[1], "")
        self.assertEqual(run_hook("stop_gate.py", self.payload(d, "STATUS: NEEDS_CONTEXT no ticket"))[1], "")

    def test_other_agents_ignored(self):
        d = self.repo("false")
        self.assertEqual(run_hook("stop_gate.py", self.payload(d, agent="pirate-factory:writer"))[1], "")


class BlockSecrets(unittest.TestCase):
    def test_env_file_blocked(self):
        d = git_repo({".env": "KEY=1", "app.py": "x"})
        code, _, err = run_hook("block_secrets.py", {"cwd": d, "tool_input": {"command": "git add ."}})
        self.assertEqual(code, 2)
        self.assertIn(".env", err)

    def test_normal_add_allowed(self):
        d = git_repo({"app.py": "x", ".env.example": "KEY="})
        code, _, _ = run_hook("block_secrets.py", {"cwd": d, "tool_input": {"command": "git add ."}})
        self.assertEqual(code, 0)

    def tool(self, name, **tool_input):
        return run_hook("block_secrets.py", {"tool_name": name, "tool_input": tool_input})

    def test_read_of_secret_blocked(self):
        code, _, err = self.tool("Read", file_path="/app/.env")
        self.assertEqual(code, 2)
        self.assertIn("Ask the user", err)
        for name, args in (("Edit", {"file_path": "/app/config/secrets.yaml"}),
                           ("Write", {"file_path": "/home/u/.ssh/id_ed25519"}),
                           ("Grep", {"pattern": "KEY", "path": "/app/.env.local"})):
            self.assertEqual(self.tool(name, **args)[0], 2, name)

    def test_allowed_and_normal_files_pass(self):
        for path in ("/app/.env.example", "/home/u/.ssh/id_rsa.pub", "/app/src/settings.py"):
            self.assertEqual(self.tool("Read", file_path=path)[0], 0, path)
        self.assertEqual(self.tool("Grep", pattern="x")[0], 0)

    def test_shell_reads_of_secret_blocked(self):
        for cmd in ("cat .env", "head -n 3 config/.env", "grep -r KEY .env | sort",
                    "sudo cat ~/.ssh/id_rsa", "python app.py < .env", "cp .env backup.txt",
                    "echo hi && tail -f creds.md"):
            code, _, err = self.tool("Bash", command=cmd)
            self.assertEqual(code, 2, cmd)
            self.assertIn("read secret files", err)

    def test_shell_tricks_still_blocked(self):
        d = git_repo({".env": "KEY=1", "app.py": "x"})
        for cmd in ("cat .env # it's", 'grep "KEY|TOKEN" .env', "sudo -u me cat .env",
                    "echo $(cat .env)", "echo `cat .env`", "cat .e*", "cat $(echo x) < .env",
                    "cat '.env", "tail -f creds.md", "diff <(cat .env) x", "grep -f .env app.py"):
            code, _, _ = run_hook("block_secrets.py", {"tool_name": "Bash", "cwd": d,
                                                       "tool_input": {"command": cmd}})
            self.assertEqual(code, 2, cmd)

    def test_setup_steps_pass(self):
        d = git_repo({".env.example": "KEY=", "app.py": "x"})
        for cmd in ("cp .env.example .env", "grep -qxF .env .gitignore || echo .env >> .gitignore",
                    "rm -f .env", "grep -e .env -r src", "cat README.md # .env", "cat *.py"):
            code, _, _ = run_hook("block_secrets.py", {"tool_name": "Bash", "cwd": d,
                                                       "tool_input": {"command": cmd}})
            self.assertEqual(code, 0, cmd)

    def test_grep_glob_on_secrets_blocked(self):
        self.assertEqual(self.tool("Grep", pattern="KEY", glob=".env*")[0], 2)
        self.assertEqual(self.tool("Grep", pattern="KEY", glob="**/*.pem")[0], 2)
        self.assertEqual(self.tool("Grep", pattern="KEY", glob="*.py")[0], 0)
        self.assertEqual(self.tool("Grep", pattern="KEY", glob=".env.example")[0], 0)

    def bash(self, d, cmd):
        return run_hook("block_secrets.py", {"tool_name": "Bash", "cwd": d, "tool_input": {"command": cmd}})[0]

    def test_review_bypasses_blocked(self):
        d = git_repo({".env": "KEY=1", "app.py": "x"})
        for cmd in ("git add -A && git commit -F - <<EOF\nit's done\nEOF",   # heredoc with apostrophe
                    'echo "$(cat .env)"', 'printf %s "$(< .env)"', 'echo "`cat .env`"',
                    "cat <<EOF\n$(cat .env)\nEOF",                           # unquoted heredoc runs $()
                    "time -p cat .env", "command -p cat .env", "env -u X cat .env",
                    "cp -t /tmp .env", "mv --target-directory=/tmp .env",
                    "git add -A 2>&1", "git add -A > /dev/null"):
            self.assertEqual(self.bash(d, cmd), 2, cmd)
        self.assertEqual(self.tool("Grep", pattern=".", glob="*.{json,key}")[0], 2)
        self.assertEqual(self.tool("Grep", pattern=".", glob="src/*.{py,txt}")[0], 0)

    def test_review_lookalikes_pass(self):
        d = git_repo({".env": "KEY=1", "app.py": "x"})
        for cmd in ("cat x &>.env", "time -p ls", "cp -t /tmp app.py", "git add app.py 2>&1",
                    "git add app.py && git commit -F - <<EOF\nit's done\nEOF",
                    "cat <<'EOF' > notes.txt\nit's about .env and $(cat .env)\nEOF"):
            self.assertEqual(self.bash(d, cmd), 0, cmd)

    def test_shell_without_secret_read_passes(self):
        for cmd in ("cat .env.example", "ls -la .env", "cat README.md", "pytest -q",
                    "cat id_rsa.pub", "echo KEY= > .env.sample"):
            self.assertEqual(self.tool("Bash", command=cmd)[0], 0, cmd)


STATE = """feature: invoices   base: main   branch: pirate/invoices   stage: 5
spec: docs/specs/invoices.md   tickets: docs/tickets/invoices/
| ticket | status (todo|building|validating|merged|stuck) | rounds | notes |
|---|---|---|---|
| 01-model | merged | 1 | |
| 02-import | validating | 2 | flaky date parse |
| 03-report | todo | 0 | |
"""


class ResumeState(unittest.TestCase):
    def context(self, state):
        d = git_repo({".pirate/state.md": state} if state is not None else {"README.md": "x\n"})
        code, out, _ = run_hook("resume_state.py", {"hook_event_name": "SessionStart",
                                                    "source": "compact", "cwd": d})
        self.assertEqual(code, 0)
        return out

    def test_injects_feature_stage_and_open_tickets(self):
        ctx = json.loads(self.context(STATE))["hookSpecificOutput"]
        self.assertEqual(ctx["hookEventName"], "SessionStart")
        text = ctx["additionalContext"]
        for want in ("feature invoices", "stage 5 (build)", "pirate/invoices",
                     "02-import (validating)", "03-report (todo)", ".pirate/state.md"):
            self.assertIn(want, text)
        self.assertNotIn("01-model", text)
        self.assertNotIn("ticket (status", text)

    def test_fields_with_spaces_or_empty(self):
        state = STATE.replace("feature: invoices", "feature: new login").replace("branch: pirate/invoices", "branch:")
        state = state.replace("   stage: 5\n", "\nstage: 5\n")
        text = json.loads(self.context(state))["hookSpecificOutput"]["additionalContext"]
        self.assertIn("feature new login, stage 5", text)
        self.assertNotIn("Branch", text)

    def test_silent_without_state(self):
        self.assertEqual(self.context(None), "")

    def test_silent_when_done(self):
        self.assertEqual(self.context(STATE.replace("stage: 5", "stage: done")), "")


MISTAKES = """# Mistakes (project)

| key | count | status | last_seen | what happened |
|---|---|---|---|---|
| naive-datetime | 3 | open | 2026-12-01 | stored local time without zone |
| float-money | 2 | ruled: tests/test_money.py | 2026-11-20 | money as float |
| n-plus-one | 1 | open | 2026-12-02 | a query per invoice line |
"""


class BriefStaff(unittest.TestCase):
    def run_for(self, agent, files):
        d = git_repo(files)
        code, out, _ = run_hook("brief_staff.py", {"hook_event_name": "SubagentStart",
                                                   "agent_type": agent, "cwd": d})
        self.assertEqual(code, 0)
        return json.loads(out)["hookSpecificOutput"]["additionalContext"] if out else ""

    def test_builder_gets_ticket_rules_and_open_mistakes(self):
        state = STATE.replace("| 03-report | todo |", "| 03-report | building |")
        text = self.run_for("pirate-factory:builder", {
            ".pirate/state.md": state, "docs/mistakes.md": MISTAKES,
            "docs/tickets/invoices/03-report-monthly.md": "# 03\n"})
        self.assertIn("03-report (docs/tickets/invoices/03-report-monthly.md)", text)
        self.assertNotIn("02-import", text)
        self.assertIn("arrival time", text)
        self.assertLess(text.index("naive-datetime"), text.index("n-plus-one"))
        self.assertNotIn("float-money", text)
        self.assertLess(len(text.split()), 200)

    def test_validator_gets_validating_ticket(self):
        text = self.run_for("pirate-factory:validator", {".pirate/state.md": STATE})
        self.assertIn("now validating: 02-import", text)

    def test_short_ticket_id_never_matches_another_file(self):
        state = STATE.replace("| 03-report | todo |", "| 1 | building |")
        text = self.run_for("pirate-factory:builder", {
            ".pirate/state.md": state, "docs/tickets/invoices/10-export.md": "# 10\n"})
        self.assertIn("building: 1.", text)
        self.assertNotIn("10-export", text)

    def test_silent_for_other_agents_and_without_run(self):
        self.assertEqual(self.run_for("pirate-factory:writer", {".pirate/state.md": STATE}), "")
        self.assertEqual(self.run_for("pirate-factory:builder", {"README.md": "x"}), "")
        done = STATE.replace("stage: 5", "stage: done")
        self.assertEqual(self.run_for("pirate-factory:builder", {".pirate/state.md": done}), "")


if __name__ == "__main__":
    unittest.main()


class SizeGuard(unittest.TestCase):
    def setUp(self):
        self.d = git_repo({"big.log": "x" * (300 * 1024), "small.txt": "hi\n", "pic.png": "x" * (300 * 1024)})

    def call(self, tool, args, **env):
        return run_hook("size_guard.py", {"tool_name": tool, "cwd": self.d, "tool_input": args}, **env)

    def test_whole_read_of_big_text_file_blocked(self):
        code, _, err = self.call("Read", {"file_path": os.path.join(self.d, "big.log")})
        self.assertEqual(code, 2)
        self.assertIn("300 KB", err)

    def test_ranged_read_small_file_and_binary_allowed(self):
        self.assertEqual(self.call("Read", {"file_path": os.path.join(self.d, "big.log"), "limit": 50})[0], 0)
        self.assertEqual(self.call("Read", {"file_path": os.path.join(self.d, "small.txt")})[0], 0)
        self.assertEqual(self.call("Read", {"file_path": os.path.join(self.d, "pic.png")})[0], 0)

    def test_bare_cat_blocked_but_piped_cat_allowed(self):
        self.assertEqual(self.call("Bash", {"command": "cat big.log"})[0], 2)
        self.assertEqual(self.call("Bash", {"command": "cat big.log | tail -n 5"})[0], 0)

    def test_cap_switch(self):
        whole = {"file_path": os.path.join(self.d, "big.log")}
        self.assertEqual(self.call("Read", whole, PIRATE_READ_CAP_KB="0")[0], 0)
        self.assertEqual(self.call("Read", whole, PIRATE_READ_CAP_KB="512")[0], 0)


def transcript(calls):
    """A JSONL transcript from [(name, input, result, is_error)]; each call written twice, as resumes do."""
    fd, path = tempfile.mkstemp(suffix=".jsonl")
    with os.fdopen(fd, "w") as f:
        for i, (name, args, result, err) in enumerate(calls):
            use = {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": f"t{i}", "name": name, "input": args}]}}
            res = {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": f"t{i}", "content": result, "is_error": err}]}}
            f.write(json.dumps(use) + "\n" + json.dumps(res) + "\n" + json.dumps(use) + "\n")
    return path


class WasteReport(unittest.TestCase):
    def report(self, calls, root=None):
        root = root or git_repo({"a.py": ""})
        code, out, _ = run_hook("waste_report.py", {"transcript_path": transcript(calls), "cwd": root})
        self.assertEqual(code, 0)
        return json.loads(out)["systemMessage"] if out.strip() else ""

    def test_clean_session_is_silent(self):
        self.assertEqual(self.report([("Read", {"file_path": "/r/a.py"}, "x", False),
                                      ("Edit", {"file_path": "/r/a.py"}, "ok", False),
                                      ("Read", {"file_path": "/r/a.py"}, "x", False)]), "")

    def test_each_pattern_counted_once_despite_duplicate_entries(self):
        msg = self.report([
            ("Read", {"file_path": "/r/a.py"}, "x", False),
            ("Read", {"file_path": "/r/a.py"}, "x", False),
            ("Bash", {"command": "pytest -q"}, "1 failed", True),
            ("Bash", {"command": "pytest -q"}, "1 failed", True),
            ("Edit", {"file_path": "/r/README.md"}, "ok", False),
            ("Bash", {"command": "pytest -q"}, "ok", False),
            ("Grep", {"pattern": "def"}, "y" * 40000, False),
        ])
        for want in ("1x a file read twice", "1x a failed command", "1x the test suite run after docs-only",
                     "1x a search that returned a flood"):
            self.assertIn(want, msg)

    def test_reports_only_new_findings_and_logs_when_factory_runs(self):
        root = git_repo({".pirate/state.md": "feature: x\n"})
        calls = [("Read", {"file_path": "/r/a.py"}, "x", False), ("Read", {"file_path": "/r/a.py"}, "x", False)]
        path = transcript(calls)
        payload = {"transcript_path": path, "cwd": root, "agent_type": "pirate-factory:builder"}
        self.assertIn("(builder)", run_hook("waste_report.py", payload)[1])
        self.assertEqual(run_hook("waste_report.py", payload)[1].strip(), "")
        with open(os.path.join(root, ".pirate", "waste.tsv")) as f:
            self.assertIn("reread=1", f.read())


class MergeGate(unittest.TestCase):
    ROW = "| {} | {} | {} | 2026-12-29 | what |\n"

    def repo(self, status="open", count=2, state="feature: f   base: main   branch: pirate/f   stage: 6\n"):
        """main, pirate/f with a ledger, pirate/f-01 for a ticket; main is checked out."""
        d = git_repo({"a.txt": "a\n", ".gitignore": ".pirate/\n"})
        self.git(d, "symbolic-ref", "HEAD", "refs/heads/main")
        self.commit(d)
        self.git(d, "checkout", "-q", "-b", "pirate/f")
        os.makedirs(os.path.join(d, "docs"))
        self.ledger(d, count, status)
        self.commit(d)
        self.git(d, "checkout", "-q", "-b", "pirate/f-01")
        self.git(d, "commit", "-q", "--allow-empty", "-m", "ticket")
        self.git(d, "checkout", "-q", "main")
        if state:
            os.makedirs(os.path.join(d, ".pirate"))
            with open(os.path.join(d, ".pirate", "state.md"), "w") as f:
                f.write(state)
        return d

    def git(self, d, *args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args], cwd=d, check=True,
                       capture_output=True)

    def commit(self, d):
        self.git(d, "add", "-A")
        self.git(d, "commit", "-q", "-m", "x")

    def ledger(self, d, count, status):
        with open(os.path.join(d, "docs", "mistakes.md"), "w") as f:
            f.write(self.ROW.format("same-bug", count, status) + self.ROW.format("other", 1, "open"))

    def call(self, d, command, **env):
        return run_hook("merge_gate.py", {"tool_name": "Bash", "cwd": d, "tool_input": {"command": command}}, **env)

    def test_merge_into_base_blocked_while_a_mistake_is_due(self):
        d = self.repo()
        sha = subprocess.run(["git", "rev-parse", "pirate/f"], cwd=d, capture_output=True, text=True).stdout.strip()
        for command in ("git merge pirate/f", "git merge --no-ff -m 'merge main' pirate/f", f"git merge {sha}",
                        f"cd / && git -C {d} merge pirate/f", "git status; FOO=1 git merge --squash pirate/f"):
            code, _, err = self.call(d, command)
            self.assertEqual(code, 2, command)
            self.assertIn("same-bug (2x)", err)
            self.assertNotIn("other", err)

    def test_checkout_earlier_in_the_command_counts(self):
        d = self.repo()
        self.git(d, "checkout", "-q", "pirate/f")
        for command in ("git checkout main && git merge pirate/f", "git switch - && git merge pirate/f",
                        "git checkout -b release main\ngit merge pirate/f"):
            self.assertEqual(self.call(d, command)[0], 2, command)
        self.git(d, "checkout", "-q", "main")
        self.assertEqual(self.call(d, "git checkout pirate/f-01 && git merge pirate/f")[0], 0)
        self.assertEqual(self.call(d, "git checkout a.txt && git merge pirate/f")[0], 2)

    def test_ticket_merges_and_other_commands_pass(self):
        d = self.repo()
        self.git(d, "branch", "docs-only", "main")
        for command in ("git merge docs-only", "git merge --abort", "echo git merge pirate/f",
                        "git commit -m 'git merge pirate/f'", "git log --merges", "git merge 'unclosed"):
            self.assertEqual(self.call(d, command)[0], 0, command)
        self.git(d, "checkout", "-q", "pirate/f")
        self.assertEqual(self.call(d, "git merge --no-ff pirate/f-01")[0], 0)

    def test_settled_or_no_run_passes_and_only_committed_settling_counts(self):
        for d in (self.repo("ruled: tests/x.py"), self.repo("deferred: later"), self.repo(count=1), self.repo(state="")):
            self.assertEqual(self.call(d, "git merge pirate/f")[0], 0)
        d = self.repo()
        self.git(d, "checkout", "-q", "pirate/f")
        self.ledger(d, 2, "deferred: user said later")
        self.assertEqual(self.call(d, "git checkout main && git merge pirate/f")[0], 2)
        self.commit(d)
        self.assertEqual(self.call(d, "git checkout main && git merge pirate/f")[0], 0)

    def test_worktree_without_its_own_state_uses_the_main_checkout(self):
        d = self.repo()
        self.git(d, "checkout", "-q", "pirate/f")
        base = os.path.join(tempfile.mkdtemp(), "base")
        self.git(d, "worktree", "add", "-q", base, "main")
        self.assertEqual(self.call(base, "git merge pirate/f")[0], 2)

    def test_pull_request_merge(self):
        d, bin_dir = self.repo(), tempfile.mkdtemp()
        gh = os.path.join(bin_dir, "gh")
        with open(gh, "w") as f:
            f.write('#!/bin/sh\ncase "$3" in 7) echo pirate/f;; 8) echo docs-only;; *) exit 1;; esac\n')
        os.chmod(gh, 0o755)
        path = bin_dir + os.pathsep + os.environ["PATH"]
        for command, want in (("gh pr merge 7 --squash", 2), ("gh pr merge 8", 0), ("gh pr merge 9", 2),
                              ("gh pr merge -t 7 8", 0), ("gh pr merge", 0), ("gh pr merge 2>&1 | tail", 0), ("gh pr view 7 --json mergeable", 0)):
            self.assertEqual(self.call(d, command, PATH=path)[0], want, command)
        self.git(d, "checkout", "-q", "pirate/f")
        self.assertEqual(self.call(d, "gh pr merge --merge", PATH=path)[0], 2)


class EdgeGate(unittest.TestCase):
    FULL = ("VERDICT: PASS\nTICKET: 15\nEDGE CASES (risky): Empty → trip with no earlier version → changed; "
            "Time and order → same-time versions → newest wins; History → edit after write → changed; "
            "can't happen: Limits: no sizes here; Permissions: no roles in write; Bad data: contracts parse first\n"
            "SAFETY FACT: x\nSTATUS: DONE\nSUMMARY: s\nCONCERNS: none\n")

    def repo(self, risk):
        return git_repo({".pirate/state.md": "feature: f   base: main\nspec: s   tickets: docs/tickets/f/\n",
                         "docs/tickets/f/15-thing.md": f"# 15\n**Risk:** {risk} - reason\n"})

    def call(self, root, message, agent="pirate-factory:validator"):
        return run_hook("edge_gate.py", {"agent_type": agent, "cwd": root, "agent_id": f"t{id(message)}{root[-6:]}",
                                         "last_assistant_message": message})

    def test_full_report_on_risky_ticket_passes(self):
        self.assertEqual(self.call(self.repo("risky"), self.FULL)[1].strip(), "")

    def test_missing_line_or_group_sends_validator_back(self):
        root = self.repo("risky")
        out = json.loads(self.call(root, self.FULL.replace("History → edit after write → changed; ", ""))[1])
        self.assertEqual(out["decision"], "block")
        self.assertIn("does not cover: History", out["reason"])
        no_line = "VERDICT: PASS\nTICKET: 15\nSTATUS: DONE\n"
        self.assertIn("Empty, Limits", json.loads(self.call(root, no_line)[1])["reason"])

    def test_project_with_a_drive_map_needs_a_drove_line(self):
        root = self.repo("risky")
        os.makedirs(os.path.join(root, "docs"), exist_ok=True)
        with open(os.path.join(root, "docs", "drive.md"), "w") as f:
            f.write("# Driving\n")
        for line in ("", "DROVE: none\n", "DROVE:\n", "DROVE: not needed:\n", "DROVE: <feature → what>\n"):
            out = json.loads(self.call(root, line + self.FULL)[1])
            self.assertIn("no DROVE line", out["reason"], line)
            self.assertNotIn("EDGE CASES line", out["reason"])
        both = json.loads(self.call(root, "VERDICT: PASS\nTICKET: 15\nSTATUS: DONE\n")[1])["reason"]
        self.assertIn("EDGE CASES line", both)
        self.assertIn("no DROVE line", both)
        for line in ("DROVE: rewrite → ran it on JP-01 → sheet has one row\n", "DROVE: not needed: types only\n"):
            self.assertEqual(self.call(root, line + self.FULL)[1].strip(), "", line)

    def test_other_tiers_roles_and_deliberate_stops_pass(self):
        no_line = "VERDICT: PASS\nTICKET: 15\nSTATUS: DONE\n"
        self.assertEqual(self.call(self.repo("standard"), no_line)[1].strip(), "")
        self.assertEqual(self.call(self.repo("risky"), no_line, agent="pirate-factory:builder")[1].strip(), "")
        self.assertEqual(self.call(self.repo("risky"), "TICKET: 15\nSTATUS: BLOCKED\n")[1].strip(), "")

    def test_tier_only_in_state_table_still_counts(self):
        """Tickets written before the Risk: line existed: the chief keeps the tier in state."""
        root = git_repo({".pirate/state.md": "feature: f\nspec: s   tickets: docs/tickets/f/\n"
                         "| ticket | status | risk | rounds | notes |\n|---|---|---|---|---|\n"
                         "| 15-approve-toggle | validating | risky | 1 | |\n"
                         "| 16-other | validating | standard | 1 | was risky once |\n",
                         "docs/tickets/f/15-approve-toggle.md": "# 15\nno risk line\n",
                         "docs/tickets/f/16-other.md": "# 16\n"})
        out = json.loads(self.call(root, "VERDICT: PASS\nTICKET: 15\nSTATUS: DONE\n")[1])
        self.assertEqual(out["decision"], "block")
        self.assertEqual(self.call(root, "VERDICT: PASS\nTICKET: 16-other\nSTATUS: DONE\n")[1].strip(), "")
        self.assertEqual(self.call(root, self.FULL)[1].strip(), "")

    def test_report_handed_back_by_tool_call_is_read_from_the_agent_transcript(self):
        """Agents can deliver the report through SubagentHandback; the last plain message is then empty."""
        session = tempfile.mkdtemp()
        os.makedirs(os.path.join(session, "s1", "subagents"))
        with open(os.path.join(session, "s1", "subagents", "agent-v1.jsonl"), "w") as f:
            f.write(json.dumps({"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "h",
                    "name": "SubagentHandback", "input": {"message": "VERDICT: PASS\nTICKET: 15\nSTATUS: DONE\n"}}]}}) + "\n")
        root = self.repo("risky")  # the give-up counter outlives a test run, so the agent id must be new each time
        os.rename(os.path.join(session, "s1", "subagents", "agent-v1.jsonl"),
                  os.path.join(session, "s1", "subagents", f"agent-v1{root[-6:]}.jsonl"))
        payload = {"agent_type": "pirate-factory:validator", "cwd": root, "agent_id": "v1" + root[-6:],
                   "transcript_path": os.path.join(session, "s1.jsonl"), "last_assistant_message": ""}
        self.assertEqual(json.loads(run_hook("edge_gate.py", payload)[1])["decision"], "block")

    def test_gives_up_after_two_blocks(self):
        root, msg = self.repo("risky"), "VERDICT: PASS\nTICKET: 15\nSTATUS: DONE\n"
        payload = {"agent_type": "validator", "cwd": root, "agent_id": "same-agent-" + root[-6:],
                   "last_assistant_message": msg}
        outs = [run_hook("edge_gate.py", payload)[1].strip() for _ in range(3)]
        self.assertTrue(outs[0] and outs[1])
        self.assertEqual(outs[2], "")
