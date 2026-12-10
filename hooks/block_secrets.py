#!/usr/bin/env python3
"""PreToolUse: keep secret files (.env, keys, credentials) out of context and out of git.

- Read/Edit/Write/MultiEdit/NotebookEdit/Grep on a secret path: blocked.
- Bash commands that read a file (cat, head, grep, cp, `< file` ...) with a secret
  path argument: blocked.
- Bash `git add ...`: checked via `git add --dry-run <same args>`; `git commit`:
  files already staged, with -a/--all also tracked modified files.

Limitations: a `cd other/dir && git add .` chain is checked against the session cwd;
a program that opens the file itself (python, a test run) is not seen. Blocks with
exit 2 and a reason on stderr.
"""

import fnmatch
import os
import re
import shlex
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import read_hook_input  # noqa: E402

SECRET_PATTERNS = [
    ".env", ".env.*", "*.pem", "*.key", "*.p12", "*.pfx", "*.keystore", "*.jks",
    "id_rsa*", "id_ed25519*", "secrets.json", "secrets.y*ml", "credentials.json",
    "service-account*.json", "*.tfstate", ".npmrc", ".pypirc", "creds.md",
]
ALLOWED = [".env.example", ".env.sample", ".env.template", "*.pub"]
FILE_TOOLS = {"Read", "Edit", "Write", "MultiEdit", "NotebookEdit", "Grep"}
READERS = {
    "cat", "tac", "nl", "less", "more", "head", "tail", "bat", "grep", "egrep", "fgrep", "rg",
    "ag", "sed", "awk", "cut", "sort", "uniq", "strings", "xxd", "od", "hexdump", "base64",
    "jq", "yq", "diff", "cp", "mv", "ln", "scp", "rsync", "tar", "zip", "open", "code",
}
WRAPPERS = {"sudo", "command", "env", "xargs", "time", "nice"}
ASK = ("Secret values must not enter the conversation. Ask the user how to proceed; they can "
       "share the non-secret part themselves. Do not rename, copy or encode the file to get "
       "around this check.")


def is_secret(path):
    name = os.path.basename(path.strip().strip('"'))
    if any(fnmatch.fnmatch(name, a) for a in ALLOWED):
        return False
    return any(fnmatch.fnmatch(name, p) for p in SECRET_PATTERNS)


def git(args, cwd):
    try:
        out = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return []
    return out.stdout.splitlines() if out.returncode == 0 else []


def segments(command):
    """Split a shell command line on && || ; | and newlines; tokenise each piece."""
    for piece in re.split(r"&&|\|\||;|\||\n", command):
        try:
            tokens = shlex.split(piece)
        except ValueError:
            continue
        # skip leading env assignments like FOO=1 git ...
        while tokens and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", tokens[0]):
            tokens.pop(0)
        if tokens:
            yield tokens


def block(message):
    print("BLOCKED by pirate-factory: " + message, file=sys.stderr)
    sys.exit(2)


def check_file_tool(tool_input):
    path = tool_input.get("file_path") or tool_input.get("notebook_path") or tool_input.get("path") or ""
    if path and is_secret(path):
        block(f"{path} is a secret file.\n{ASK}")


def check_reads(command):
    hits = set()
    for tokens in segments(command):
        while tokens and tokens[0] in WRAPPERS:
            tokens = tokens[1:]
        for i, tok in enumerate(tokens):
            redirected = tok.startswith("<") and tok not in ("<", "<<", "<<<")
            if (redirected or (i > 0 and tokens[i - 1] == "<")) and is_secret(tok.lstrip("<")):
                hits.add(tok.lstrip("<"))
        if tokens and os.path.basename(tokens[0]) in READERS:
            hits.update(t for t in tokens[1:] if not t.startswith("-") and is_secret(t))
    if hits:
        block("this command would read secret files:\n  " + "\n  ".join(sorted(hits)) + f"\n{ASK}")


def check_git(command, cwd):
    candidates = set()
    for tokens in segments(command):
        if len(tokens) >= 2 and tokens[0] == "git":
            candidates.update(staged_by(tokens, cwd))
    hits = sorted(p for p in candidates if is_secret(p))
    if hits:
        block(
            "this would stage or commit secret files:\n  " + "\n  ".join(hits)
            + "\nUnstage them (git restore --staged <file>) and add them to .gitignore. "
              "Do not rename or move the files to get around this check."
        )


def staged_by(tokens, cwd):
    candidates = set()
    # drop global options such as `git -C dir` / `git -c k=v`
    i = 1
    while i < len(tokens) and tokens[i].startswith("-"):
        i += 2 if tokens[i] in ("-C", "-c") else 1
    if i >= len(tokens):
        return candidates
    sub, args = tokens[i], tokens[i + 1:]
    if sub == "add":
        for line in git(["add", "--dry-run", *args], cwd):
            m = re.match(r"^add '(.+)'$", line)
            if m:
                candidates.add(m.group(1))
    elif sub == "commit":
        candidates.update(git(["diff", "--cached", "--name-only"], cwd))
        if any(a in ("-a", "--all") or (a.startswith("-") and not a.startswith("--") and "a" in a)
               for a in args):
            candidates.update(git(["diff", "--name-only"], cwd))
    return candidates


data = read_hook_input()
tool_input = data.get("tool_input") or {}
if data.get("tool_name") in FILE_TOOLS:
    check_file_tool(tool_input)
else:
    command = tool_input.get("command") or ""
    check_reads(command)
    if "git" in command:
        check_git(command, data.get("cwd") or os.getcwd())
sys.exit(0)
