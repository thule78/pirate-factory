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

    def test_blocked_status_skips_gate(self):
        d = self.repo("false")
        self.assertEqual(run_hook("stop_gate.py", self.payload(d, "STATUS: BLOCKED need a decision"))[1], "")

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


if __name__ == "__main__":
    unittest.main()
