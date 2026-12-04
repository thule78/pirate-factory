#!/usr/bin/env python3
"""Keep writes honest.

PreToolUse (Edit|Write|MultiEdit|NotebookEdit):
- researcher and validator are read-only: any write is blocked.
- CLAUDE.md / AGENTS.md may not grow past LINE_CAP lines: the edit is applied
  in memory first and blocked if the result is too long.
PostToolUse (Bash): a shell command can write files the Pre hook never sees, so
  after each one every CLAUDE.md / AGENTS.md in the repo is measured; an
  oversized file is reported back to Claude (exit 2) to fix right away.
"""

import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import CAPPED_FILES, LINE_CAP, READ_ONLY_ROLES, agent_role, git_toplevel, read_hook_input  # noqa: E402

FIX = (f"Keep it under {LINE_CAP} lines: move detail into a skill or docs file it links to, "
       "or turn a rule into a test/lint/hook (see the learn skill).")


def count_lines(text):
    return len(text.splitlines())


def read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


def apply_edit(text, old, new, replace_all):
    if not old:
        return text
    return text.replace(old, new) if replace_all else text.replace(old, new, 1)


def content_after(tool, tool_input):
    path = tool_input.get("file_path") or ""
    if tool == "Write":
        return tool_input.get("content") or ""
    text = read(path)
    if tool == "Edit":
        return apply_edit(text, tool_input.get("old_string"), tool_input.get("new_string") or "",
                          tool_input.get("replace_all"))
    if tool == "MultiEdit":
        for e in tool_input.get("edits") or []:
            text = apply_edit(text, e.get("old_string"), e.get("new_string") or "", e.get("replace_all"))
        return text
    return text


def block(message):
    print(f"BLOCKED by pirate-factory: {message}", file=sys.stderr)
    sys.exit(2)


data = read_hook_input()
tool = data.get("tool_name") or ""
tool_input = data.get("tool_input") or {}

if tool == "Bash":
    if LINE_CAP <= 0:
        sys.exit(0)
    root = git_toplevel(data.get("cwd") or os.getcwd())
    if not root:
        sys.exit(0)
    out = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=root,
                         capture_output=True, text=True, timeout=20).stdout.splitlines()
    over = [(p, n) for p in out if os.path.basename(p) in CAPPED_FILES
            for n in [count_lines(read(os.path.join(root, p)))] if n > LINE_CAP]
    if over:
        block("; ".join(f"{p} has {n} lines (cap {LINE_CAP})" for p, n in over) + ". " + FIX)
    sys.exit(0)

if agent_role(data) in READ_ONLY_ROLES:
    block(f"the {agent_role(data)} agent is read-only. Report what should change instead.")

path = tool_input.get("file_path") or tool_input.get("notebook_path") or ""
if LINE_CAP > 0 and os.path.basename(path) in CAPPED_FILES and tool in ("Write", "Edit", "MultiEdit"):
    n = count_lines(content_after(tool, tool_input))
    if n > LINE_CAP:
        block(f"{os.path.basename(path)} would have {n} lines (cap {LINE_CAP}). {FIX}")
sys.exit(0)
