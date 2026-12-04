#!/usr/bin/env python3
"""Mistake ledger: the same mistake twice becomes a rule.

Project ledger: <repo>/docs/mistakes.md   (committed: it is the project's memory)
Global ledger:  $PIRATE_HOME/mistakes.md  (default ~/.pirate-factory), counts projects

  mistakes.py add KEY "what happened" [--root DIR]   +1; prints PROMOTE lines when due
  mistakes.py ruled KEY "where the rule lives" [--root DIR] [--global]
  mistakes.py list [--open] [--root DIR] [--global]

PROMOTE project: count reached 2 in this project and no rule exists yet.
PROMOTE factory: the key was seen in 2 or more projects and no factory rule exists yet.
"""

import argparse
import datetime
import os
import re
import sys

HEAD = {
    "project": ("key", "count", "status", "last_seen", "what happened"),
    "global": ("key", "projects", "status", "last_seen", "what happened"),
}
TITLE = {"project": "# Mistakes (project)", "global": "# Mistakes (all projects)"}
NOTE = "A mistake seen twice becomes a rule. Status: open, or ruled: <where the rule lives>."


def ledger_path(scope, root):
    if scope == "global":
        home = os.environ.get("PIRATE_HOME") or os.path.expanduser("~/.pirate-factory")
        return os.path.join(home, "mistakes.md")
    return os.path.join(root, "docs", "mistakes.md")


def load(path):
    rows = []
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError:
        return rows
    for line in lines:
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 5 and cells[0] not in ("key", "") and not set(cells[0]) <= set("-: "):
            rows.append(cells)
    return rows


def save(path, scope, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    out = [TITLE[scope], "", NOTE, "", "| " + " | ".join(HEAD[scope]) + " |",
           "|" + "|".join("---" for _ in HEAD[scope]) + "|"]
    out += ["| " + " | ".join(r) + " |" for r in rows]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")


def clean(text):
    return re.sub(r"\s+", " ", text.replace("|", "/")).strip()


def find(rows, key):
    return next((r for r in rows if r[0] == key), None)


def cmd_add(args):
    key, what, today = args.key, clean(args.what), datetime.date.today().isoformat()
    project = os.path.basename(os.path.abspath(args.root))

    ppath = ledger_path("project", args.root)
    rows = load(ppath)
    row = find(rows, key)
    if row:
        row[1], row[3], row[4] = str(int(row[1]) + 1), today, what
    else:
        row = [key, "1", "open", today, what]
        rows.append(row)
    save(ppath, "project", rows)

    gpath = ledger_path("global", args.root)
    grows = load(gpath)
    grow = find(grows, key)
    if grow:
        names = [n for n in grow[1].split(",") if n]
        if project not in names:
            names.append(project)
        grow[1], grow[3], grow[4] = ",".join(names), today, what
    else:
        grow = [key, project, "open", today, what]
        grows.append(grow)
    save(gpath, "global", grows)

    print(f"{key}: count={row[1]} in {project}; projects={grow[1]}")
    if int(row[1]) >= 2 and row[2] == "open":
        print(f"PROMOTE project: '{key}' happened {row[1]} times here. Make it a rule (check first, text last).")
    if len(grow[1].split(",")) >= 2 and grow[2] == "open":
        print(f"PROMOTE factory: '{key}' happened in {grow[1]}. Propose a pirate-factory rule.")


def cmd_ruled(args):
    scope = "global" if args.glob else "project"
    path = ledger_path(scope, args.root)
    rows = load(path)
    row = find(rows, args.key)
    if not row:
        sys.exit(f"no mistake '{args.key}' in {path}")
    row[2] = "ruled: " + clean(args.where)
    save(path, scope, rows)
    print(f"{args.key}: {row[2]}")


def cmd_list(args):
    scope = "global" if args.glob else "project"
    for r in load(ledger_path(scope, args.root)):
        if not args.open or r[2] == "open":
            print(" | ".join(r))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add")
    a.add_argument("key", type=lambda s: re.sub(r"[^a-z0-9-]+", "-", s.lower()).strip("-"))
    a.add_argument("what")
    r = sub.add_parser("ruled")
    r.add_argument("key")
    r.add_argument("where")
    r.add_argument("--global", dest="glob", action="store_true")
    ls = sub.add_parser("list")
    ls.add_argument("--open", action="store_true")
    ls.add_argument("--global", dest="glob", action="store_true")
    for s in (a, r, ls):
        s.add_argument("--root", default=".")
    args = p.parse_args(argv)
    {"add": cmd_add, "ruled": cmd_ruled, "list": cmd_list}[args.cmd](args)


if __name__ == "__main__":
    main()
