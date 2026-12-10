#!/usr/bin/env python3
"""SessionStart (compact, resume): remind the chief where the factory run stands.

After Claude Code compacts or resumes a long session, the chief can lose its place.
This reads `.pirate/state.md` (kept current after every step) and injects a short
reminder as additional context. Silent when there is no state or the run is done.
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import read_hook_input, read_state, state_field, ticket_rows  # noqa: E402

MAX_OPEN_TICKETS = 5
STAGES = {"0": "setup", "1": "grill", "2": "data", "3": "architecture", "4": "plan",
          "5": "build", "6": "review+learn"}


def open_tickets(text):
    """Ticket rows whose status is not merged, as 'ticket (status)'."""
    return [f"{t} ({s})" if s else t for t, s in ticket_rows(text) if s != "merged"]


def reminder(text):
    stage = state_field(text, "stage")
    if not stage or stage == "done":
        return ""
    feature = state_field(text, "feature") or "<unknown feature>"
    name = STAGES.get(stage, "")
    parts = [f"pirate-factory run in progress: feature {feature}, stage {stage}"
             + (f" ({name})" if name else "") + "."]
    branch = state_field(text, "branch")
    if branch:
        parts.append(f"Branch {branch}.")
    tickets = open_tickets(text)
    if tickets:
        more = f" and {len(tickets) - MAX_OPEN_TICKETS} more" if len(tickets) > MAX_OPEN_TICKETS else ""
        parts.append("Open tickets: " + ", ".join(tickets[:MAX_OPEN_TICKETS]) + more + ".")
    parts.append("Read .pirate/state.md and .pirate/decisions.tsv before acting; "
                 "do not repeat finished steps or pass a gate without the user.")
    return " ".join(parts)


def main():
    data = read_hook_input()
    _, text = read_state(data.get("cwd") or os.getcwd())
    if text is None:
        return
    text = reminder(text)
    if text:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart",
                                                 "additionalContext": text}}))


main()
sys.exit(0)
