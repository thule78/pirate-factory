#!/usr/bin/env python3
"""Check ARCHITECTURE.md so the customer signs a picture that matches its words.

Usage: python3 check_architecture.py [repo_root]           exit 0 = clean, 1 = problems listed
       python3 check_architecture.py --write [repo_root]   redraw the diagram from the parts table

- Parts table (`## The parts`, columns Id | Part | What it does | Used by | Reads | Writes): the
  only place the agent edits. The `## How data moves` diagram is drawn from it by this script
  (one box per part, a rounded box per user, a cylinder per data item) and must match it.
  Every box shows its id, so a customer's correction can name the box it means.
  Reads/Writes names must be `## <name>` blocks in DATABASE.md when that file exists.
- Walk-through: every numbered step under `## Walk-through` names the diagram boxes it
  touches as `boxes: id, id`; each id must be a box in the `## How data moves` diagram.
- Limits a reader can take in at once: at most MAX_PARTS parts and MAX_BOXES boxes in all,
  part names of at most MAX_WORDS words (a bracketed technical name is free), STEPS walk-through steps.
Problems print as `ARCHITECTURE.md:<line>: <problem> -> <what to do>`.
"""

import os
import re
import sys

FILE = "ARCHITECTURE.md"
NODE = re.compile(r"\b([A-Za-z_][\w-]*)\s*(?=[\[({>])")
EDGE_END = re.compile(r"(?:<?-->|---|-\.->|==>|--\s[^-]*-->)\s*(?:\|[^|]*\|\s*)?([A-Za-z_][\w-]*)")
EDGE_START = re.compile(r"^\s*([A-Za-z_][\w-]*)\s*(?:<?-->|---|-\.->|==>|--\s)")
MAX_PARTS, MAX_BOXES, MAX_WORDS, STEPS = 8, 12, 4, (3, 7)
KEYWORDS = {"flowchart", "graph", "subgraph", "end", "classDef", "class", "click", "style",
            "linkStyle", "direction"}
KEYWORDS_LOWER = {k.lower() for k in KEYWORDS}


def sections(lines):
    """{heading: [(line_no, text), ...]} for each `## heading`, comments blanked."""
    out, current, in_comment = {}, None, False
    for no, line in enumerate(lines, 1):
        if "<!--" in line:
            in_comment = "-->" not in line.split("<!--", 1)[1]
            line = line.split("<!--", 1)[0]
        elif in_comment:
            in_comment = "-->" not in line
            continue
        h = re.match(r"^##\s+(.+?)\s*$", line)
        if h:
            current = h.group(1).strip().lower()
            out[current] = []
        elif current:
            out[current].append((no, line))
    return out


def diagram(section):
    """(opening fence line, [(line_no, text)]) of the first mermaid block in a section; (0, [])
    when there is none. Other fenced blocks are skipped whole."""
    fence, body = None, []
    for no, line in section:
        if line.strip().startswith("```"):
            if fence == "mermaid":
                return start, body
            if fence == "other":
                fence = None
            elif line.strip() == "```mermaid":
                fence, start = "mermaid", no
            else:
                fence = "other"
        elif fence == "mermaid":
            body.append((no, line))
    return 0, []


def boxes(body):
    """Ids of every box drawn in a mermaid flowchart body."""
    found = set()
    for _, line in body:
        text = re.sub(r"%%.*", "", line)
        text = re.sub(r"\[[^\]]*\]|\([^)]*\)|\{[^}]*\}|\"[^\"]*\"", lambda m: m.group(0)[0], text)
        found.update(NODE.findall(text))
        found.update(EDGE_END.findall(text))
        found.update(EDGE_START.findall(text))
    return found - KEYWORDS


def slug(name):
    """A Mermaid-safe id for a user or data name; keywords like 'class' or 'end' get a trailing _."""
    s = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") or "x"
    return s + "_" if s in KEYWORDS_LOWER else s


def cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def names(cell):
    return [n.strip(" `") for n in cell.split(",") if n.strip(" `") and n.strip(" `") not in ("-", "—")]


def parts_table(section):
    """[(line_no, {"id", "part", "used by", "reads", "writes"})] from the parts table."""
    rows, header = [], None
    for no, line in section:
        if not line.strip().startswith("|"):
            continue
        row = cells(line)
        if header is None:
            header = [h.lower() for h in row]
        elif not all(set(c) <= set("-: ") for c in row):
            rows.append((no, {h: (row[i] if i < len(row) else "") for i, h in enumerate(header)}))
    return rows


def label(box_id, name):
    """Show the id on the box when the name doesn't already spell it, so corrections can cite it."""
    return name if slug(name) == box_id else f"{box_id} · {name}"


def draw(rows):
    """Mermaid lines for the parts table: users, parts, data, then arrows."""
    users, data, out, edges = {}, {}, ["flowchart LR"], []
    for _, r in rows:
        pid = r.get("id", "")
        for u in names(r.get("used by", "")):
            users.setdefault(slug(u), u)
            edges.append(f"  {slug(u)} --> {pid}")
        reads, writes = names(r.get("reads", "")), names(r.get("writes", ""))
        for d in reads + [w for w in writes if w not in reads]:
            data.setdefault(slug(d), d)
            if d in reads and d in writes:
                edges.append(f"  {pid} <--> {slug(d)}")
            else:
                edges.append(f"  {pid} --> {slug(d)}" if d in writes else f"  {slug(d)} --> {pid}")
    out += [f'  {i}(["{u}"])' for i, u in users.items()]
    out += [f'  {r["id"]}["{label(r["id"], r.get("part", ""))}"]' for _, r in rows]
    out += [f'  {i}[("{d}")]' for i, d in data.items()]
    return out + edges


def database_names(root):
    try:
        with open(os.path.join(root, "DATABASE.md"), encoding="utf-8") as f:
            text = re.sub(r"<!--.*?-->", "", f.read(), flags=re.DOTALL)
    except OSError:
        return None
    return {h.strip("` ") for h in re.findall(r"^##\s+(\S.*?)\s*$", text, flags=re.MULTILINE)}


def walk_steps(section):
    """[(line_no, text, [box ids])] for each numbered step."""
    steps = []
    for no, line in section:
        m = re.match(r"^\s*\d+[.)]\s+(.*)$", line)
        if m:
            ids = re.search(r"boxes:\s*(.+?)\s*$", m.group(1))
            steps.append((no, m.group(1), [i.strip(" `.") for i in ids.group(1).split(",")] if ids else []))
    return steps


def read_lines(root):
    try:
        with open(os.path.join(root, FILE), encoding="utf-8") as f:
            return f.read().splitlines()
    except OSError:
        return None


def check(root):
    lines = read_lines(root)
    if lines is None:
        return [f"{FILE}: not found at repo root -> write it in the architecture stage"]
    secs = sections(lines)
    problems = []

    def problem(no, what, fix):
        problems.append(f"{FILE}:{no}: {what} -> {fix}")

    rows = parts_table(secs.get("the parts", []))
    if not rows:
        problem(1, "no rows in the '## The parts' table", "add one row per part")
    known, ids = database_names(root), set()
    for no, r in rows:
        pid = r.get("id", "")
        if not re.fullmatch(r"[a-z][a-z0-9_]*", pid):
            problem(no, f"part id '{pid}' is not a short lowercase id", "use letters, digits and _ like 'web'")
        elif pid in KEYWORDS_LOWER:
            problem(no, f"part id '{pid}' is a Mermaid keyword", f"use another id, e.g. '{pid}_part'")
        elif pid in ids:
            problem(no, f"part id '{pid}' is used twice", "give each part its own id")
        ids.add(pid)
        words = len(re.sub(r"\([^)]*\)", "", r.get("part", "")).split())
        if words > MAX_WORDS:
            problem(no, f"part name has {words} words", f"use at most {MAX_WORDS}; put detail in 'What it does'")
        for d in names(r.get("reads", "")) + names(r.get("writes", "")):
            if known is not None and d not in known:
                problem(no, f"'{d}' is not a block in DATABASE.md", "use the exact DATABASE.md name")
    if len(rows) > MAX_PARTS:
        problem(rows[MAX_PARTS][0], f"{len(rows)} parts", f"merge parts until at most {MAX_PARTS} remain")
    users = {slug(u): u for _, r in rows for u in names(r.get("used by", ""))}
    for no, r in rows:
        for n in names(r.get("used by", "")) + names(r.get("reads", "")) + names(r.get("writes", "")):
            if slug(n) in ids:
                problem(no, f"'{n}' gets the same id as a part ('{slug(n)}')", "rename the part's id")
        for d in names(r.get("reads", "")) + names(r.get("writes", "")):
            if slug(d) in users:
                problem(no, f"user '{users[slug(d)]}' and data item '{d}' would share one box ('{slug(d)}')",
                        "name the user by role, e.g. 'Customer contact'")

    start, body = diagram(secs.get("how data moves", []))
    drawn = boxes(body)
    if not body:
        problem(1, "no mermaid diagram under '## How data moves'",
                "add an empty ```mermaid block there, then run check_architecture.py --write")
    elif rows and [t.rstrip() for _, t in body if t.strip()] != draw(rows):
        problem(start, "the diagram does not match the parts table",
                "edit the table, then run python3 tools/check_architecture.py --write")

    if len(drawn) > MAX_BOXES:
        problem(start, f"the diagram has {len(drawn)} boxes",
                f"at most {MAX_BOXES}: merge parts, or group data items under one name")

    steps = walk_steps(secs.get("walk-through", []))
    if "walk-through" in secs and not STEPS[0] <= len(steps) <= STEPS[1]:
        at = steps[-1][0] if steps else secs["walk-through"][0][0] - 1 if secs["walk-through"] else len(lines)
        problem(at, f"walk-through has {len(steps)} steps", f"use {STEPS[0]}-{STEPS[1]}, one sentence each")
    if "walk-through" not in secs:
        problem(len(lines), "no '## Walk-through' section",
                "add 3-7 numbered steps following one record, each ending 'boxes: <ids>'")
    for no, _, named in steps:
        if not named:
            problem(no, "step names no boxes", "end it with 'boxes: <diagram ids>'")
        for i in named:
            if i not in drawn:
                problem(no, f"step names box '{i}', which the diagram does not draw",
                        f"use one of: {', '.join(sorted(drawn)) or 'none drawn'}")
    return problems


def write(root):
    """Replace the diagram under '## How data moves' with one drawn from the parts table."""
    lines = read_lines(root)
    if lines is None:
        return False
    secs = sections(lines)
    rows = parts_table(secs.get("the parts", []))
    start, body = diagram(secs.get("how data moves", []))
    if not rows or not start:
        return False
    end = body[-1][0] if body else start
    lines[start:end] = draw(rows)
    with open(os.path.join(root, FILE), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return True


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["--write"]:
        root = os.path.abspath(args[1] if len(args) > 1 else ".")
        if not write(root):
            print("check_architecture: need a parts table and a ```mermaid block under '## How data moves'")
            sys.exit(1)
        args = args[1:]
    root = os.path.abspath(args[0] if args else ".")
    found = check(root)
    for line in found:
        print(line)
    print(f"check_architecture: {'FAIL, ' + str(len(found)) + ' problem(s)' if found else 'ok'}")
    sys.exit(1 if found else 0)
