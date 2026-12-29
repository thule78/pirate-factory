#!/usr/bin/env python3
"""SubagentStop (validator): a risky ticket's report must account for all six edge-case groups
and, when the project has docs/drive.md, for running the real app.

The verify skill asks the validator to walk Empty, Limits, Time and order, Permissions, Bad data
and History on every risky ticket and to report them on an `EDGE CASES` line. This gate sends the
validator back when the line is missing or leaves a group out, and when a project with a drive map
gets no `DROVE:` line (`not needed: <why>` counts; a bare `none` does not). A ticket counts as risky when its
row in the .pirate/state.md table says `risky`, or its file (found from `TICKET:` in the report and
`tickets:` in state) has `**Risk:** risky`. `TICKET: 15` matches `15` and `15-<title>`.
Skipped when the validator stops on purpose (STATUS: BLOCKED or NEEDS_CONTEXT). Blocks at most
MAX_BLOCKS times per agent.
"""

import glob
import json
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import agent_role, final_report, read_hook_input, read_state, state_field, ticket_cells  # noqa: E402

MAX_BLOCKS = 2
GROUPS = ("Empty", "Limits", "Time and order", "Permissions", "Bad data", "History")


def same_ticket(name, ticket):
    return name == ticket or name.startswith(ticket + "-")


def ticket_is_risky(root, state_text, ticket):
    ticket = os.path.splitext(os.path.basename(ticket))[0]
    if not ticket:
        return False
    if any(same_ticket(cells[0], ticket) and "risky" in (c.lower() for c in cells[1:])
           for cells in ticket_cells(state_text)):
        return True
    tickets_dir = state_field(state_text, "tickets")
    if not tickets_dir:
        return False
    base = glob.escape(os.path.join(root, tickets_dir, ticket))
    for path in sorted(glob.glob(base + ".md") + glob.glob(base + "-*.md")):
        with open(path, encoding="utf-8") as f:
            return bool(re.search(r"\*\*Risk:\*\*\s*risky\b", f.read(), flags=re.IGNORECASE))
    return False


def missing_groups(message):
    """Groups the EDGE CASES part of the report doesn't name; all of them when there is no such part."""
    m = re.search(r"^\s*EDGE CASES\b(.*?)(?=^\s*[A-Z][A-Z ]+:|\Z)", message, flags=re.MULTILINE | re.DOTALL)
    if not m:
        return list(GROUPS)
    part = m.group(1).lower()
    return [g for g in GROUPS if g.lower() not in part]


def drove(message):
    """True when the report says what was run in the real app, or why nothing had to be."""
    m = re.search(r"^\s*DROVE:[ \t]*(.*)$", message, flags=re.MULTILINE)
    said = m.group(1).strip().rstrip(".:").lower() if m else ""
    return said not in ("", "-", "none", "no", "n/a", "not needed") and not said.startswith("<")


def problems(root, message):
    out = []
    missing = missing_groups(message)
    if missing:
        out.append(f"the report's EDGE CASES line does not cover: {', '.join(missing)}. For each, run one "
                   "concrete input through the changed code (scratch test under /tmp) or say why it can't "
                   "happen in this slice, then report again with `EDGE CASES (risky): <group → input → "
                   "result>, can't happen: <group: why>`.")
    if os.path.exists(os.path.join(root, "docs", "drive.md")) and not drove(message):
        out.append("the report has no DROVE line. Follow docs/drive.md for the features this ticket touches, "
                   "on throwaway data, then add `DROVE: <feature → what you did → what you saw and what "
                   "changed>`, or `DROVE: not needed: <why>`.")
    return out


def main():
    data = read_hook_input()
    if agent_role(data) != "validator":
        return
    message = final_report(data)
    if re.search(r"STATUS:\s*(BLOCKED|NEEDS_CONTEXT)", message):
        return
    root, state_text = read_state(data.get("cwd") or os.getcwd())
    ticket = re.search(r"^\s*TICKET:\s*(\S+)", message, flags=re.MULTILINE)
    if state_text is None or not ticket_is_risky(root, state_text, ticket.group(1) if ticket else ""):
        return
    found = problems(root, message)
    if not found:
        return
    agent_id = re.sub(r"[^A-Za-z0-9_-]", "_", data.get("agent_id") or "unknown")
    counter = os.path.join(tempfile.gettempdir(), f"pirate-factory-edgegate-{agent_id}")
    try:
        with open(counter, encoding="utf-8") as f:
            blocks = int(f.read().strip() or 0)
    except (OSError, ValueError):
        blocks = 0
    if blocks >= MAX_BLOCKS:
        return
    with open(counter, "w", encoding="utf-8") as f:
        f.write(str(blocks + 1))
    print(json.dumps({"decision": "block", "reason": (
        f"pirate-factory edge gate ({blocks + 1}/{MAX_BLOCKS}): this ticket is risky, and " + " Also, ".join(found))}))


main()
sys.exit(0)
