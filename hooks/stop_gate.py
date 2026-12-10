#!/usr/bin/env python3
"""SubagentStop: the builder may not finish while the project's tests or typecheck fail.

- Runs only for the builder agent, in the worktree named by a `WORKTREE: <path>`
  line in its last message (falls back to the hook's cwd).
- Skipped when the builder stops on purpose (STATUS: BLOCKED or NEEDS_CONTEXT).
- Blocks at most MAX_BLOCKS times per agent so a stuck builder cannot loop;
  the validator re-runs everything anyway.
"""

import json
import os
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import BUILDER_ROLES, agent_role, git_toplevel, load_factory_config, read_hook_input  # noqa: E402

MAX_BLOCKS = 3
TIMEOUT_S = 600
TAIL_CHARS = 3000

data = read_hook_input()
if agent_role(data) not in BUILDER_ROLES:
    sys.exit(0)

message = data.get("last_assistant_message") or ""
if re.search(r"STATUS:\s*(BLOCKED|NEEDS_CONTEXT|OUT_OF_SCOPE)", message):
    sys.exit(0)

m = re.search(r"^\s*WORKTREE:\s*(\S+)\s*$", message, flags=re.MULTILINE)
root = git_toplevel(m.group(1) if m else (data.get("cwd") or os.getcwd()))
cfg = load_factory_config(root) if root else {}
if not cfg:
    sys.exit(0)

failures = []
for kind in ("typecheck", "test"):
    cmd = cfg.get(kind)
    if not cmd:
        continue
    try:
        run = subprocess.run(cmd, shell=True, cwd=root, capture_output=True, text=True, timeout=TIMEOUT_S)
        if run.returncode != 0:
            failures.append(f"$ {cmd}  (exit {run.returncode})\n{(run.stdout + run.stderr)[-TAIL_CHARS:]}")
    except subprocess.TimeoutExpired:
        failures.append(f"$ {cmd}  timed out after {TIMEOUT_S}s")

if not failures:
    sys.exit(0)

agent_id = re.sub(r"[^A-Za-z0-9_-]", "_", data.get("agent_id") or "unknown")
counter = os.path.join(tempfile.gettempdir(), f"pirate-factory-stopgate-{agent_id}")
try:
    with open(counter, encoding="utf-8") as f:
        blocks = int(f.read().strip() or 0)
except (OSError, ValueError):
    blocks = 0
if blocks >= MAX_BLOCKS:
    sys.exit(0)
with open(counter, "w", encoding="utf-8") as f:
    f.write(str(blocks + 1))

print(json.dumps({
    "decision": "block",
    "reason": (f"pirate-factory stop gate ({blocks + 1}/{MAX_BLOCKS}): checks fail in {root}. "
               "Fix them before finishing, or report STATUS: BLOCKED with the reason.\n\n"
               + "\n\n".join(failures)),
}))
sys.exit(0)
