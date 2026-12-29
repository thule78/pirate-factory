#!/usr/bin/env python3
"""Mistake ledger: the same mistake twice becomes a rule.

Project ledger: <repo>/docs/mistakes.md   (committed: it is the project's memory)
Global ledger:  $PIRATE_HOME/mistakes.md  (default ~/.pirate-factory), counts projects

  mistakes.py add KEY "what happened" [--root DIR]   +1; prints PROMOTE lines when due
  mistakes.py ruled KEY "where the rule lives" [--root DIR] [--global]
  mistakes.py defer KEY "why" [--root DIR]           the user decided: no rule until it happens again
  mistakes.py merge OLD NEW [--root DIR]             two keys, one root cause: add OLD's count to NEW
  mistakes.py due [--root DIR]                       repeated mistakes with no rule; exit 1 if any
  mistakes.py list [--open] [--root DIR] [--global]

A mistake that comes back after `ruled` or `defer` is open again.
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
NOTE = "A mistake seen twice becomes a rule. Status: open, ruled: <where the rule lives>, or deferred: <why>."


def ledger_path(scope, root):
    if scope == "global":
        home = os.environ.get("PIRATE_HOME") or os.path.expanduser("~/.pirate-factory")
        return os.path.join(home, "mistakes.md")
    return os.path.join(root, "docs", "mistakes.md")


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            return parse(f.read().splitlines())
    except OSError:
        return []


def parse(lines):
    rows = []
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


def slug(text):
    return re.sub(r"[^a-z0-9-]+", "-", text.lower()).strip("-")


def is_due(row):
    return row[1].isdigit() and int(row[1]) >= 2 and row[2] == "open"


def due_rows(rows):
    """Repeated mistakes with no rule, most frequent first."""
    return sorted((r for r in rows if is_due(r)), key=lambda r: -int(r[1]))


def similar(rows, key):
    """Other open rows sharing a word of 4+ letters with this key, most shared words first."""
    words = {w for w in key.split("-") if len(w) > 3}
    hits = [(len(words & set(r[0].split("-"))), r) for r in rows if r[0] != key and r[2] == "open"]
    return [r for n, r in sorted(hits, key=lambda h: -h[0]) if n][:5]


def cmd_add(args):
    key, what, today = args.key, clean(args.what), datetime.date.today().isoformat()
    project = os.path.basename(os.path.abspath(args.root))

    ppath = ledger_path("project", args.root)
    rows = load(ppath)
    row = find(rows, key)
    is_new, before = row is None, row[2] if row else "open"
    if row:
        row[1], row[2], row[3], row[4] = str(int(row[1]) + 1), "open", today, what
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
    if before != "open":
        print(f"REOPENED: '{key}' came back after being {before}. A rule that failed needs a stronger one.")
    if is_new:
        for r in similar(rows, key):
            print(f"SIMILAR: {r[0]} ({r[1]}x): {r[4]}")
        if similar(rows, key):
            print(f"-> same root cause as one of these? mistakes.py merge {key} <that key>")
    if is_due(row):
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


def cmd_defer(args):
    path = ledger_path("project", args.root)
    rows = load(path)
    row = find(rows, args.key)
    if not row:
        sys.exit(f"no mistake '{args.key}' in {path}")
    row[2] = "deferred: " + clean(args.why)
    save(path, "project", rows)
    print(f"{args.key}: {row[2]}")


def cmd_merge(args):
    if args.old == args.new:
        sys.exit("merge needs two different keys")
    path = ledger_path("project", args.root)
    rows = load(path)
    old, new = find(rows, args.old), find(rows, args.new)
    for key, row in ((args.old, old), (args.new, new)):
        if not row:
            sys.exit(f"no mistake '{key}' in {path}")
    new[1] = str(int(new[1]) + int(old[1]))
    if old[2] == "open":
        new[2] = "open"
    if old[3] > new[3]:
        new[3], new[4] = old[3], old[4]
    rows.remove(old)
    save(path, "project", rows)

    gpath = ledger_path("global", args.root)
    grows = load(gpath)
    gold, gnew = find(grows, args.old), find(grows, args.new)
    if gold and gnew:
        names = gnew[1].split(",")
        gnew[1] = ",".join(names + [n for n in gold[1].split(",") if n not in names])
        grows.remove(gold)
        save(gpath, "global", grows)
    print(f"{args.new}: count={new[1]}, {new[2]} (merged {args.old})")


def cmd_due(args):
    rows = load(ledger_path("project", args.root))
    due = due_rows(rows)
    once = sum(r[2] == "open" for r in rows) - len(due)
    if once:
        print(f"note: {once} open mistakes seen once (mistakes.py list --open). "
              "Same root cause under different keys? merge them, then run this again.")
    if not due:
        print("mistakes: ok, no repeated mistake without a rule")
        return 0
    print(f"mistakes: {len(due)} repeated without a rule:")
    for r in due:
        print(f"  {r[1]:>3}x  {r[0]}: {r[4]}")
    print("-> for each: brief the learner to make a rule, or ask the user to defer it "
          '(mistakes.py defer KEY "why")')
    return 1


def cmd_list(args):
    scope = "global" if args.glob else "project"
    for r in load(ledger_path(scope, args.root)):
        if not args.open or r[2] == "open":
            print(" | ".join(r))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add")
    a.add_argument("key", type=slug)
    a.add_argument("what")
    r = sub.add_parser("ruled")
    r.add_argument("key")
    r.add_argument("where")
    r.add_argument("--global", dest="glob", action="store_true")
    ls = sub.add_parser("list")
    ls.add_argument("--open", action="store_true")
    ls.add_argument("--global", dest="glob", action="store_true")
    d = sub.add_parser("defer")
    d.add_argument("key", type=slug)
    d.add_argument("why")
    m = sub.add_parser("merge")
    m.add_argument("old", type=slug)
    m.add_argument("new", type=slug)
    due = sub.add_parser("due")
    for s in (a, r, ls, d, m, due):
        s.add_argument("--root", default=".")
    args = p.parse_args(argv)
    return {"add": cmd_add, "ruled": cmd_ruled, "list": cmd_list, "defer": cmd_defer,
            "merge": cmd_merge, "due": cmd_due}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
