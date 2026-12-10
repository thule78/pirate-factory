#!/usr/bin/env python3
"""Warn before merging a big diff: a reviewer can't hold more than a few hundred lines.

Usage: python3 diff_size.py <base> [--head <branch>] [repo_root]
       exit 0 = within the cap, 1 = over it, 2 = could not measure

Counts added + deleted lines in `git diff --numstat <base>...<branch>` (default HEAD; binary
files count 0). Cap: PIRATE_DIFF_CAP env, default 400; 0 or less turns the check off.
Over the cap, the chief sends the branch back through the lazy skill (delete, reuse,
split) before asking to merge.
"""

import os
import subprocess
import sys

DEFAULT_CAP = 400


def cap():
    try:
        return int(os.environ.get("PIRATE_DIFF_CAP", DEFAULT_CAP))
    except ValueError:
        return DEFAULT_CAP


def changed(base, head, root):
    """[(lines, path)] largest first, or None when git can't diff base...head."""
    try:
        out = subprocess.run(["git", "diff", "--numstat", f"{base}...{head}"], cwd=root,
                             capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if out.returncode != 0:
        return None
    rows = []
    for line in out.stdout.splitlines():
        added, deleted, path = line.split("\t", 2)
        n = (int(added) if added.isdigit() else 0) + (int(deleted) if deleted.isdigit() else 0)
        rows.append((n, path))
    return sorted(rows, reverse=True)


def main(argv):
    head = "HEAD"
    if "--head" in argv:
        i = argv.index("--head")
        if i + 1 >= len(argv):
            print("diff_size: --head needs a branch name")
            return 2
        head, argv = argv[i + 1], argv[:i] + argv[i + 2:]
    if not argv:
        print(__doc__.strip().splitlines()[2])
        return 2
    base, root = argv[0], os.path.abspath(argv[1] if len(argv) > 1 else ".")
    rows = changed(base, head, root)
    if rows is None:
        print(f"diff_size: cannot diff {base}...{head} in {root} -> check the branch names")
        return 2
    total, limit = sum(n for n, _ in rows), max(cap(), 0)
    if limit and total > limit:
        print(f"diff_size: {total} changed lines in {len(rows)} files, over the cap of {limit}.")
        for n, path in rows[:5]:
            print(f"  {n:>6}  {path}")
        print("-> run the lazy skill on this branch (delete, reuse, split into another branch), "
              "or the user raises PIRATE_DIFF_CAP.")
        return 1
    print(f"diff_size: ok, {total} changed lines" + (f" (cap {limit})" if limit else " (cap off)"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
