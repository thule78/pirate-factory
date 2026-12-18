"""Shared helpers for pirate-factory hooks and scripts.

A project opts in with a `## Factory` section in its CLAUDE.md:

    ## Factory
    - paths: src, tests
    - test: pytest -q
    - typecheck: mypy src

Values still holding a template placeholder (`<...>`) count as empty.
"""

import json
import os
import re
import subprocess
import sys

try:  # PIRATE_LINE_CAP=<n> changes the cap; 0 turns it off
    LINE_CAP = int(os.environ.get("PIRATE_LINE_CAP", "100"))
except ValueError:
    LINE_CAP = 100
CAPPED_FILES = ("CLAUDE.md", "AGENTS.md")
READ_ONLY_ROLES = {"validator", "researcher"}
BUILDER_ROLES = {"builder"}


def read_hook_input():
    try:
        return json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        return {}


def agent_role(hook_input):
    """Plugin agents arrive as `pirate-factory:builder`; take the last segment."""
    return (hook_input.get("agent_type") or "").split(":")[-1] or None


def git_toplevel(start):
    try:
        out = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=start,
                             capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return out.stdout.strip() if out.returncode == 0 else None


def load_factory_config(repo_root):
    """Return {"paths": [...], "test": str, "typecheck": str} from CLAUDE.md, or {} if absent."""
    try:
        with open(os.path.join(repo_root, "CLAUDE.md"), encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return {}
    text = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
    cfg, inside = None, False
    for line in text.splitlines():
        heading = re.match(r"^##\s+(.+?)\s*$", line)
        if heading:
            inside = heading.group(1).strip().lower() == "factory"
            if inside:
                cfg = {"paths": [], "test": "", "typecheck": ""}
            continue
        m = inside and re.match(r"^\s*-\s*(paths|test|typecheck)\s*:\s*(.*)$", line)
        if m:
            value = m.group(2).strip()
            if len(value) > 1 and value[0] == value[-1] == "`":  # markdown code span: the command inside it
                value = value[1:-1].strip()
            if not value or "<" in value:
                continue
            if m.group(1) == "paths":
                cfg["paths"] = [p.strip().rstrip("/") for p in value.split(",") if p.strip()]
            else:
                cfg[m.group(1)] = value
    return cfg or {}


def read_state(start):
    """(repo_root, text of .pirate/state.md) or (root, None) when there is no run state."""
    root = git_toplevel(start) or start
    try:
        with open(os.path.join(root, ".pirate", "state.md"), encoding="utf-8") as f:
            return root, f.read()
    except OSError:
        return root, None


def state_field(text, name):
    """Value of `name:` on its line, up to the next `   key:` field or the line end; "" if empty."""
    m = re.search(rf"(?:^|[ \t]){name}:[ \t]*(.*?)[ \t]*(?=[ \t]{{2,}}[a-z]+:|$)", text, flags=re.MULTILINE)
    return m.group(1) if m else ""


def ticket_rows(text):
    """[(ticket, status)] from the ticket table in .pirate/state.md, header rows skipped."""
    rows = []
    for line in text.splitlines():
        if not line.lstrip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 2 or cells[0].lower() == "ticket" or set(cells[0]) <= set("-: "):
            continue
        rows.append((cells[0], cells[1].lower()))
    return rows
