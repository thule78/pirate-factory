#!/usr/bin/env python3
"""Stop and SubagentStop: name the context-wasting habits this transcript shows. Never blocks.

Four patterns, each counted from tool calls in the transcript:
- reread: the same file range read again with no edit to it in between.
- retry: a command that just failed run again, word for word, with no edit in between.
- broad: a search whose result was over BROAD_CHARS (search narrower first).
- docs-suite: the test suite run when every edit since the last run was to *.md files.
Only findings new since the last report are shown. When the project has a .pirate/ folder, one
tab-separated line per report goes to .pirate/waste.tsv so runs can be compared.
"""

import hashlib
import json
import os
import re
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import agent_role, git_toplevel, load_factory_config, read_hook_input  # noqa: E402

BROAD_CHARS = 30000
EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
SEARCH_TOOLS = {"Grep", "Glob"}


def tool_events(path):
    """[(name, input, result_text, is_error)] in order, from a Claude Code JSONL transcript."""
    calls, results, seen_ids = [], {}, set()
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                content = (entry.get("message") or {}).get("content")
                if not isinstance(content, list):
                    continue
                for c in content:
                    if not isinstance(c, dict):
                        continue
                    if c.get("type") == "tool_use" and c.get("id") not in seen_ids:
                        seen_ids.add(c.get("id"))  # resumed sessions repeat earlier entries
                        calls.append((c.get("id"), c.get("name"), c.get("input") or {}))
                    elif c.get("type") == "tool_result":
                        body = c.get("content")
                        text = body if isinstance(body, str) else json.dumps(body or "")
                        results[c.get("tool_use_id")] = (text, bool(c.get("is_error")))
    except OSError:
        return []
    return [(name, args) + results.get(cid, ("", False)) for cid, name, args in calls]


def is_test_command(command, test_cmd):
    return bool(command) and ((test_cmd and test_cmd in command) or re.search(r"\b(pytest|unittest)\b", command))


def findings(events, test_cmd):
    """[(index, kind, detail)] where index is the event that showed the waste."""
    out, last_read, edited_since_test, docs_only = [], {}, False, True
    for i, (name, args, result, failed) in enumerate(events):
        if name in EDIT_TOOLS:
            path = args.get("file_path") or args.get("notebook_path") or ""
            last_read = {k: v for k, v in last_read.items() if k[0] != path}
            edited_since_test = True
            docs_only = docs_only and path.endswith(".md")
        elif name == "Read":
            key = (args.get("file_path") or "", args.get("offset"), args.get("limit"))
            if key in last_read:
                out.append((i, "reread", os.path.basename(key[0])))
            last_read[key] = i
        elif name == "Bash":
            command = (args.get("command") or "").strip()
            prev = events[i - 1] if i else None
            if prev and prev[0] == "Bash" and prev[3] and (prev[1].get("command") or "").strip() == command:
                out.append((i, "retry", command[:60]))
            if is_test_command(command, test_cmd):
                if edited_since_test and docs_only:
                    out.append((i, "docs-suite", command[:60]))
                edited_since_test, docs_only = False, True
            elif re.match(r"\s*(grep|rg)\b.*\s-\w*r", command) and len(result) > BROAD_CHARS:
                out.append((i, "broad", command[:60]))
        if name in SEARCH_TOOLS and len(result) > BROAD_CHARS:
            out.append((i, "broad", str(args.get("pattern") or "")[:60]))
    return out


ADVICE = {
    "reread": "a file read twice unchanged: keep what you learned instead of reading it again",
    "retry": "a failed command re-run as-is: change something first",
    "broad": "a search that returned a flood: narrow the path or pattern",
    "docs-suite": "the test suite run after docs-only edits: no test run needed",
}


def main():
    data = read_hook_input()
    transcript = data.get("agent_transcript_path") or data.get("transcript_path")
    if not transcript:
        return
    cwd = data.get("cwd") or os.getcwd()
    root = git_toplevel(cwd) or cwd
    events = tool_events(transcript)
    seen_file = os.path.join(tempfile.gettempdir(),
                             "pirate-waste-" + hashlib.sha256(transcript.encode()).hexdigest()[:16])
    try:
        with open(seen_file, encoding="utf-8") as f:
            seen = int(f.read().strip() or 0)
    except (OSError, ValueError):
        seen = 0
    new = [f for f in findings(events, load_factory_config(root).get("test", "")) if f[0] >= seen]
    with open(seen_file, "w", encoding="utf-8") as f:
        f.write(str(len(events)))
    if not new:
        return
    counts = {k: sum(1 for f in new if f[1] == k) for k in ADVICE}
    who = agent_role(data) or "main"
    if os.path.isdir(os.path.join(root, ".pirate")):
        with open(os.path.join(root, ".pirate", "waste.tsv"), "a", encoding="utf-8") as f:
            f.write("\t".join([time.strftime("%Y-%m-%d %H:%M"), who, str(len(events))]
                              + [f"{k}={v}" for k, v in counts.items()]) + "\n")
    lines = [f"{v}x {ADVICE[k]}" for k, v in counts.items() if v]
    examples = "; ".join(f"{kind}: {detail}" for _, kind, detail in new[:3])
    print(json.dumps({"systemMessage": f"pirate-factory waste report ({who}): " + "; ".join(lines)
                      + f". e.g. {examples}"}))


main()
sys.exit(0)
