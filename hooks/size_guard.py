#!/usr/bin/env python3
"""PreToolUse (Read, Bash): stop a whole-file read that would flood the context.

A Read with no offset/limit, or a bare `cat <file>`, of a text file over the cap is blocked with
a way to read less: a line range, tail, or a grep first. Binary files (images, PDFs) pass.
PIRATE_READ_CAP_KB=<n> changes the cap (default 256); 0 turns the guard off.
"""

import os
import re
import shlex
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import read_hook_input  # noqa: E402

try:
    CAP_KB = int(os.environ.get("PIRATE_READ_CAP_KB", "256"))
except ValueError:
    CAP_KB = 256
BINARY = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".pdf", ".ipynb", ".sqlite", ".db", ".xlsx", ".zip"}


def too_big(path, cwd):
    """Size in KB when `path` is a text file over the cap, else None."""
    full = path if os.path.isabs(path) else os.path.join(cwd, path)
    if os.path.splitext(full)[1].lower() in BINARY or not os.path.isfile(full):
        return None
    kb = os.path.getsize(full) // 1024
    return kb if kb > CAP_KB else None


def bare_cat_target(command):
    """The file of a plain `cat FILE` with nothing piped or chained after it, else None."""
    if re.search(r"[|;&<>`$]", command):
        return None
    try:
        parts = shlex.split(command)
    except ValueError:
        return None
    return parts[1] if len(parts) == 2 and parts[0] == "cat" else None


def main():
    if CAP_KB <= 0:
        return 0
    data = read_hook_input()
    tool, args = data.get("tool_name"), data.get("tool_input") or {}
    cwd = data.get("cwd") or os.getcwd()
    if tool == "Read" and not args.get("offset") and not args.get("limit"):
        path = args.get("file_path") or ""
    elif tool == "Bash":
        path = bare_cat_target(args.get("command") or "") or ""
    else:
        return 0
    kb = too_big(path, cwd) if path else None
    if kb is None:
        return 0
    print(f"pirate-factory: {path} is {kb} KB, over the {CAP_KB} KB read cap. Read only what you need: "
          f"grep for the part first, then Read with offset/limit, or `tail -n 200` / `sed -n 'A,Bp'`. "
          f"(PIRATE_READ_CAP_KB changes the cap.)", file=sys.stderr)
    return 2


sys.exit(main())
