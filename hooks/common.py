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
            if not value or "<" in value:
                continue
            if m.group(1) == "paths":
                cfg["paths"] = [p.strip().rstrip("/") for p in value.split(",") if p.strip()]
            else:
                cfg[m.group(1)] = value
    return cfg or {}
