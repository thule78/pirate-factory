#!/usr/bin/env python3
"""SubagentStart (builder, validator): add the facts every brief needs, so none is left out.

Injects, in under ~200 words: the ticket(s) being built or validated with their file paths
(from .pirate/state.md), the four data rules, and the open mistakes from docs/mistakes.md
(most frequent first). Silent for other agents and when no factory run is in progress.
"""

import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import BUILDER_ROLES, agent_role, read_hook_input, read_state, state_field, ticket_rows  # noqa: E402

ROLES = BUILDER_ROLES | {"validator"}
WORKING = {"builder": ("building",), "validator": ("validating",)}
MAX_MISTAKES = 3
DATA_RULES = ("Data rules, never cut: contracts check data at the edge; history is kept by arrival "
              "time, never overwritten; each metric has one function; each role sees only its fields.")


def ticket_path(root, tickets_dir, ticket):
    if not tickets_dir:
        return ""
    base = glob.escape(os.path.join(root, tickets_dir, ticket))
    hits = sorted(glob.glob(base + ".md") + glob.glob(base + "-*.md"))
    return os.path.relpath(hits[0], root) if hits else ""


def open_mistakes(root):
    """[(count, key, what)] of open rows in docs/mistakes.md, most frequent first."""
    try:
        with open(os.path.join(root, "docs", "mistakes.md"), encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError:
        return []
    rows = []
    for line in lines:
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 5 and cells[2] == "open" and cells[1].isdigit():
            rows.append((int(cells[1]), cells[0], cells[4]))
    return sorted(rows, key=lambda r: -r[0])[:MAX_MISTAKES]


def briefing(role, root, text):
    if state_field(text, "stage") in ("", "done"):
        return ""
    working = [t for t, s in ticket_rows(text) if s in WORKING.get(role, ())]
    tickets = []
    for t in working:
        path = ticket_path(root, state_field(text, "tickets"), t)
        tickets.append(f"{t} ({path})" if path else t)
    parts = [f"pirate-factory facts for the {role}: feature {state_field(text, 'feature') or '?'}."]
    if tickets:
        parts.append("Ticket(s) now " + WORKING[role][0] + ": " + ", ".join(tickets)
                     + ". Your brief names which one is yours.")
    parts.append(DATA_RULES)
    mistakes = open_mistakes(root)
    if mistakes:
        parts.append("Mistakes this project keeps making, avoid them: "
                     + "; ".join(f"{key} ({n}x): {what}" for n, key, what in mistakes) + ".")
    return " ".join(parts)


def main():
    data = read_hook_input()
    role = agent_role(data)
    if role not in ROLES:
        return
    root, text = read_state(data.get("cwd") or os.getcwd())
    if text is None:
        return
    text = briefing(role, root, text)
    if text:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SubagentStart",
                                                 "additionalContext": text}}))


main()
sys.exit(0)
