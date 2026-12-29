#!/usr/bin/env python3
"""PreToolUse: keep secret files (.env, keys, credentials) out of context and out of git.

- Read/Edit/Write/MultiEdit/NotebookEdit/Grep on a secret path, or a Grep glob that
  would match a secret file name: blocked.
- Bash commands that read a file (cat, head, grep, cp, `< file` ...) with a secret
  path argument: blocked. Quotes, comments, `sudo -u x`, `$(...)` and backticks (also
  inside double quotes and heredocs), heredoc bodies and globs are resolved; a grep
  pattern and a cp/mv target are not reads. Unparseable commands that name a secret
  file are blocked.
- Bash `git add ...`: checked via `git add --dry-run <same args>` (redirects dropped; if
  that fails, `git add -A --dry-run`); `git commit`: files already staged, with -a/--all
  also tracked modified files. Pieces of a command that cannot be parsed are checked
  the same conservative way, so a stray quote never switches the check off.

Limitations: a `cd other/dir && git add .` chain is checked against the session cwd;
a program that opens the file itself (python, a test run) is not seen; a Grep over a
whole folder relies on the search skipping hidden and gitignored files. Blocks with
exit 2 and a reason on stderr.
"""

import fnmatch
import glob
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
# Names a Grep glob is tried against: one example per secret pattern.
SAMPLES = [".env", ".env.local", "server.pem", "server.key", "cert.p12", "cert.pfx", "app.keystore",
           "app.jks", "id_rsa", "id_ed25519", "secrets.json", "secrets.yaml", "credentials.json",
           "service-account.json", "terraform.tfstate", ".npmrc", ".pypirc", "creds.md"]
FILE_TOOLS = {"Read", "Edit", "Write", "MultiEdit", "NotebookEdit", "Grep"}
READERS = {
    "cat", "tac", "nl", "less", "more", "head", "tail", "bat", "grep", "egrep", "fgrep", "rg",
    "ag", "sed", "awk", "cut", "sort", "uniq", "strings", "xxd", "od", "hexdump", "base64",
    "jq", "yq", "diff", "cp", "mv", "ln", "scp", "rsync", "tar", "zip", "open", "code",
}
PATTERN_FIRST = {"grep", "egrep", "fgrep", "rg", "ag", "sed", "awk"}  # 1st positional is not a file
PATTERN_OPTS = {"-e", "--regexp", "-f", "--file", "--expression"}     # pattern given by option instead
OPTS_WITH_ARG = {"-e", "--regexp", "-f", "--file", "--expression", "-m", "-A", "-B", "-C", "-d", "-D",
                 "-g", "--glob", "-t", "--type"}
SOURCES_ONLY = {"cp", "mv", "ln", "scp", "rsync"}                     # the last positional is the target
# Options that take a separate argument, per wrapper (`time -p` and `command -p` take none).
WRAPPER_OPTS_WITH_ARG = {
    "sudo": {"-u", "-g", "-h", "-p", "-C", "-U", "-D", "-r", "-t", "-T"}, "doas": {"-u", "-C"},
    "env": {"-u", "-C", "-S", "-P", "--unset", "--chdir", "--split-string"}, "nice": {"-n", "--adjustment"},
    "xargs": {"-I", "-L", "-P", "-s", "-n", "-d", "-E", "-a", "--arg-file", "--delimiter"},
    "time": {"-f", "-o", "--format", "--output"}, "command": set(), "nohup": set(),
}
WRAPPERS = set(WRAPPER_OPTS_WITH_ARG)
TARGET_OPT = {"cp", "mv", "ln"}                                      # take -t DIR / --target-directory
OPERATOR = re.compile(r"^[();|&]+$")
REDIRECT = re.compile(r"^(\d*|&)[<>]+&?$")
HEREDOC = re.compile(r"<<(-?)[ \t]*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\2")
ASK = ("Secret values must not enter the conversation. Ask the user how to proceed; they can "
       "share the non-secret part themselves. Do not rename, copy or encode the file to get "
       "around this check.")


def is_secret(path):
    name = os.path.basename(path.strip().strip('"'))
    if any(fnmatch.fnmatch(name, a) for a in ALLOWED):
        return False
    return any(fnmatch.fnmatch(name, p) for p in SECRET_PATTERNS)


def git(args, cwd, on_error=()):
    """stdout lines of a git command; `on_error` (default: no lines) if it fails."""
    try:
        out = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return list(on_error) if on_error is not None else None
    if out.returncode != 0:
        return list(on_error) if on_error is not None else None
    return out.stdout.splitlines()


def strip_heredocs(command):
    """Drop heredoc bodies (data, not commands). Returns (command, substitutions found in
    bodies of unquoted heredocs, which the shell does run)."""
    lines, out, subs, pending = command.split("\n"), [], [], []
    for line in lines:
        if pending:
            dash, quoted, word = pending[0]
            if (line.lstrip("\t") if dash else line) == word:
                pending.pop(0)
            elif not quoted:
                subs += substitutions(line)
            continue
        out.append(line)
        pending = [(m.group(1), m.group(2), m.group(3)) for m in HEREDOC.finditer(line)]
    return "\n".join(out), subs


def substitutions(text):
    """Bodies of $(...) and `...` anywhere in text, quoted or not (nested ones included)."""
    found, i = [], 0
    while i < len(text):
        if text.startswith("$(", i):
            depth, j = 1, i + 2
            while j < len(text) and depth:
                depth += {"(": 1, ")": -1}.get(text[j], 0)
                j += 1
            found.append(text[i + 2:j - 1] if not depth else text[i + 2:])
            i += 2
        elif text[i] == "`":
            j = text.find("`", i + 1)
            found.append(text[i + 1:] if j < 0 else text[i + 1:j])
            i = len(text) if j < 0 else j + 1
        else:
            i += 1
    return found


def tokenize(command):
    """Shell-like tokens with quotes respected and comments dropped; operators are own tokens.
    Backticks and $( ) become separators, so the commands inside are checked like any other."""
    command = strip_heredocs(command)[0]
    lexer = shlex.shlex(command.replace("`", " ; ").replace("\n", " ; "), posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    return list(lexer)


def segments(command):
    """Simple commands: token lists split on ; | || && & ( ). Raises ValueError if unparseable."""
    current = []
    for tok in tokenize(command):
        if OPERATOR.match(tok):
            if current:
                yield current
            current = []
        else:
            current.append(tok)
    if current:
        yield current


def strip_prefix(tokens):
    """Drop env assignments (FOO=1) and wrappers with their options (sudo -u me, env -i, nice -n 5)."""
    while tokens:
        if re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", tokens[0]):
            tokens = tokens[1:]
        elif os.path.basename(tokens[0]) in WRAPPERS:
            with_arg = WRAPPER_OPTS_WITH_ARG[os.path.basename(tokens[0])]
            tokens = tokens[1:]
            while tokens and tokens[0].startswith("-"):
                if tokens[0] == "--":
                    tokens = tokens[1:]
                    break
                tokens = tokens[2:] if tokens[0] in with_arg else tokens[1:]
        else:
            return tokens
    return tokens


def expand(token, cwd):
    """The paths a word can stand for: itself, plus what a glob matches on disk (like the shell)."""
    word = os.path.expanduser(token)
    if any(c in word for c in "*?["):
        return [word] + glob.glob(os.path.join(cwd, word))
    return [word]


def read_targets(tokens):
    """Arguments the command reads as files, by what each reader does with its arguments."""
    name, args = os.path.basename(tokens[0]), tokens[1:]
    reads, positional, skip_next, after_redirect, pattern_by_opt = [], [], False, False, False
    target_by_opt = False
    for i, tok in enumerate(args):
        if skip_next:
            skip_next = False
            if args[i - 1] in ("-f", "--file"):
                reads.append(tok)
        elif after_redirect:
            after_redirect = False
        elif REDIRECT.match(tok):
            after_redirect = True
        elif name in TARGET_OPT and (tok in ("-t", "--target-directory")
                                     or tok.startswith("--target-directory=")
                                     or (tok.startswith("-t") and not tok.startswith("--"))):
            target_by_opt = True
            skip_next = tok in ("-t", "--target-directory")
        elif tok.startswith("-") and tok != "-":
            opt = tok.split("=", 1)[0]
            pattern_by_opt |= opt in PATTERN_OPTS or (opt.startswith("-e") and not opt.startswith("--"))
            skip_next = name in PATTERN_FIRST and tok in OPTS_WITH_ARG
        else:
            positional.append(tok)
    if name not in READERS:
        return []
    if name in PATTERN_FIRST and not pattern_by_opt:
        positional = positional[1:]
    if name in SOURCES_ONLY and not target_by_opt:
        positional = positional[:-1]
    return reads + positional


def redirect_reads(tokens):
    """Files fed in with `< file` anywhere in a simple command."""
    return [tokens[i + 1] for i, tok in enumerate(tokens[:-1])
            if REDIRECT.match(tok) and "<" in tok and tok.lstrip("0123456789") not in ("<<", "<<<")]


def check_reads(command, cwd, depth=0):
    if depth < 5:  # commands run by $(...) / `...`, even inside double quotes or heredocs
        stripped, in_heredocs = strip_heredocs(command)
        for inner in substitutions(stripped) + in_heredocs:
            check_reads(inner, cwd, depth + 1)
    try:
        parsed = list(segments(command))
    except ValueError:  # unbalanced quotes: be safe, look at every word
        words = re.split(r"[\s;&|()<>`'\"$]+", command)
        hits = {w for w in words if w and is_secret(w)}
        if hits:
            block("this command names secret files and could not be parsed safely:\n  "
                  + "\n  ".join(sorted(hits)) + f"\n{ASK}")
        return
    hits = set()
    for tokens in parsed:
        targets = redirect_reads(tokens)
        tokens = strip_prefix(tokens)
        if tokens and not REDIRECT.match(tokens[0]):
            targets += read_targets(tokens)
        for target in targets:
            hits.update(p for p in expand(target, cwd) if is_secret(p))
    if hits:
        block("this command would read secret files:\n  " + "\n  ".join(sorted(hits)) + f"\n{ASK}")


def block(message):
    print("BLOCKED by pirate-factory: " + message, file=sys.stderr)
    sys.exit(2)


def check_file_tool(tool_input):
    path = tool_input.get("file_path") or tool_input.get("notebook_path") or tool_input.get("path") or ""
    if path and is_secret(path):
        block(f"{path} is a secret file.\n{ASK}")
    pattern = os.path.basename((tool_input.get("glob") or "").rstrip("/"))
    if pattern:
        hits = [s for s in SAMPLES for p in braces(pattern) if fnmatch.fnmatch(s, p) and is_secret(s)]
        if hits:
            block(f"the glob {tool_input['glob']} would search secret files (e.g. {hits[0]}).\n{ASK}")


def braces(pattern):
    """Expand {a,b} groups the way ripgrep globs do: *.{json,key} -> *.json, *.key."""
    m = re.search(r"\{([^{}]*)\}", pattern)
    if not m:
        return [pattern]
    return [x for alt in m.group(1).split(",") for x in braces(pattern[:m.start()] + alt + pattern[m.end():])]


def check_git(command, cwd):
    candidates = set()
    try:
        parsed = list(segments(command))
    except ValueError:  # check each piece alone; a git piece that still fails is checked broadly
        parsed = []
        for piece in re.split(r"\n|&&|\|\||[;|&]", strip_heredocs(command)[0]):
            try:
                parsed += list(segments(piece))
            except ValueError:
                m = re.search(r"\bgit\b.*?\b(add|commit)\b(.*)", piece)
                if m:
                    candidates.update(staged_by(["git", m.group(1)] + (
                        ["-A"] if m.group(1) == "add" else re.findall(r"(?<!\S)-\S+", m.group(2))), cwd))
    for tokens in parsed:
        tokens = strip_prefix(tokens)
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
        args = drop_redirects(args)
        lines = git(["add", "--dry-run", *args], cwd, on_error=None)
        if lines is None:  # the dry run failed: check what `git add -A` would stage instead
            lines = git(["add", "--dry-run", "-A"], cwd)
        for line in lines:
            m = re.match(r"^add '(.+)'$", line)
            if m:
                candidates.add(m.group(1))
    elif sub == "commit":
        candidates.update(git(["diff", "--cached", "--name-only"], cwd))
        if any(a in ("-a", "--all") or (a.startswith("-") and not a.startswith("--") and "a" in a)
               for a in args):
            candidates.update(git(["diff", "--name-only"], cwd))
    return candidates


def drop_redirects(args):
    """Arguments without redirects (`2>&1`, `> /dev/null`), which are not pathspecs."""
    out, i = [], 0
    while i < len(args):
        if REDIRECT.match(args[i]):
            if out and out[-1].isdigit():
                out.pop()
            i += 2  # the operator and its target (a file, or a descriptor like 1)
            continue
        out.append(args[i])
        i += 1
    return out


def main():
    data = read_hook_input()
    tool_input = data.get("tool_input") or {}
    if data.get("tool_name") in FILE_TOOLS:
        check_file_tool(tool_input)
    else:
        command = tool_input.get("command") or ""
        cwd = data.get("cwd") or os.getcwd()
        check_reads(command, cwd)
        if "git" in command:
            check_git(command, cwd)


if __name__ == "__main__":
    main()
    sys.exit(0)
