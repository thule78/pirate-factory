#!/usr/bin/env python3
"""PreToolUse (Bash): no merge of the factory's feature branch while a repeated mistake has no rule.

Looks at `git merge` and `gh pr merge` of the `branch:` in .pirate/state.md into a branch that is not
a `pirate/` one (ticket merges and syncs pass). Follows `cd`, `git -C` and `git checkout|switch` earlier
in the same command. The ledger is read as committed on the feature branch, because that is what gets
merged: a rule or deferral must be committed there to count.
Silent when there is no factory run, no ledger, or nothing is due (see scripts/mistakes.py `due`).
Not seen: a merge on the GitHub site, `git pull`/`rebase`/`push` onto the base, a branch named by a variable.
"""

import os
import subprocess
import sys

HOOKS = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HOOKS, os.path.join(os.path.dirname(HOOKS), "scripts")]
from block_secrets import drop_redirects, git, segments, strip_prefix  # noqa: E402
from common import read_hook_input, read_state, state_field  # noqa: E402
from mistakes import due_rows, parse  # noqa: E402

GIT_OPTS_WITH_ARG = {"-C", "-c", "--git-dir", "--work-tree", "--namespace"}
MERGE_OPTS_WITH_ARG = {"-m", "--message", "-F", "--file", "-s", "--strategy", "-X", "--strategy-option"}
PR_OPTS_WITH_ARG = {"-b", "--body", "-F", "--body-file", "-t", "--subject", "-A", "--author-email",
                    "--match-head-commit", "-R", "--repo"}


def first(lines):
    return lines[0] if lines else ""


def positional(args, with_arg):
    out, skip = [], False
    for a in drop_redirects(args):
        if skip:
            skip = False
        elif a.startswith("-") and a != "-":
            skip = a in with_arg
        else:
            out.append(a)
    return out


def split_git(tokens, cwd):
    """(directory, subcommand, its arguments) of a `git ...` command."""
    i = 1
    while i < len(tokens) and tokens[i].startswith("-"):
        if tokens[i] == "-C" and i + 1 < len(tokens):
            cwd = os.path.join(cwd, os.path.expanduser(tokens[i + 1]))
        i += 2 if tokens[i] in GIT_OPTS_WITH_ARG else 1
    return cwd, (tokens[i] if i < len(tokens) else ""), tokens[i + 1:]


def switched_to(args, cwd):
    """The branch a checkout/switch lands on, or "" when it only restores files."""
    names = positional(args, set())
    if not names or "--" in args:
        return ""
    if names[0] == "-":
        return first(git(["rev-parse", "--abbrev-ref", "@{-1}"], cwd))
    creates = any(a in ("-b", "-B", "-c", "-C", "--create") for a in args)
    return names[0] if creates or git(["rev-parse", "--verify", "-q", "refs/heads/" + names[0]], cwd) else ""


def run_state(cwd):
    """State text of the run this directory belongs to; a worktree uses its main checkout's state."""
    text = read_state(cwd)[1]
    if text is None:
        common = first(git(["rev-parse", "--path-format=absolute", "--git-common-dir"], cwd))
        text = read_state(os.path.dirname(common))[1] if common else None
    return text or ""


def is_feature(ref, feature, cwd):
    if ref in (feature, "origin/" + feature, "refs/heads/" + feature):
        return True
    sha = git(["rev-parse", "--verify", "-q", ref + "^{commit}"], cwd)
    return bool(sha) and sha == git(["rev-parse", "--verify", "-q", feature + "^{commit}"], cwd)


def pr_head(args, cwd):
    """Head branch of the pull request `gh pr merge` names; None when GitHub can't be asked."""
    if not positional(args, PR_OPTS_WITH_ARG):
        return first(git(["branch", "--show-current"], cwd))
    cmd = ["gh", "pr", "view", positional(args, PR_OPTS_WITH_ARG)[0], "--json", "headRefName", "-q", ".headRefName"]
    for i, a in enumerate(args[:-1]):
        if a in ("-R", "--repo"):
            cmd += ["-R", args[i + 1]]
    try:
        out = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return out.stdout.strip() if out.returncode == 0 else None


def merged_feature(command, cwd):
    """(directory, feature branch) when the command merges the run's feature branch into its base."""
    branch = {}  # directory -> branch checked out earlier in this same command
    for tokens in segments(command):
        tokens = strip_prefix(tokens)
        name = os.path.basename(tokens[0]) if tokens else ""
        if name == "cd" and len(tokens) > 1:
            cwd = os.path.normpath(os.path.join(cwd, os.path.expanduser(tokens[1])))
        elif name == "git":
            where, sub, args = split_git(tokens, cwd)
            where = os.path.normpath(where)
            if sub in ("checkout", "switch"):
                branch[where] = switched_to(args, where) or branch.get(where, "")
            elif sub == "merge":
                feature = state_field(run_state(where), "branch")
                into = branch.get(where) or first(git(["branch", "--show-current"], where))
                if feature and not into.startswith("pirate/") and any(
                        is_feature(r, feature, where) for r in positional(args, MERGE_OPTS_WITH_ARG)):
                    return where, feature
        elif name == "gh" and tokens[1:3] == ["pr", "merge"]:
            feature = state_field(run_state(cwd), "branch")
            if feature and pr_head(tokens[3:], cwd) in (feature, None):
                return cwd, feature
    return None


def main():
    data = read_hook_input()
    command = (data.get("tool_input") or {}).get("command") or ""
    if "merge" not in command:
        return 0
    try:
        found = merged_feature(command, data.get("cwd") or os.getcwd())
    except ValueError:  # not parseable as shell
        return 0
    if not found:
        return 0
    cwd, feature = found
    due = due_rows(parse(git(["show", f"{feature}:docs/mistakes.md"], cwd)))
    if not due:
        return 0
    print(f"pirate-factory merge gate: {feature} has {len(due)} repeated mistake(s) with no rule: "
          + ", ".join(f"{r[0]} ({r[1]}x)" for r in due)
          + ". For each, brief the learner to make a rule (`mistakes.py ruled`), or ask the user whether to "
          f"defer it (`mistakes.py defer`; never decide that yourself). Commit docs/mistakes.md on {feature}, "
          "then merge again.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
