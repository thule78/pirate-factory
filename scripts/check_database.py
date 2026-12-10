#!/usr/bin/env python3
"""Check DATABASE.md against the four data-audit questions and against the code.

Usage: python3 check_database.py [repo_root]      exit 0 = clean, 1 = problems listed

Each `## <name>` block in DATABASE.md must answer:
  1 owner          - owner: <named person>          contract: <path>::<Name>
  2 on the day     - history: scd2 | none: <reason>  on the day: <dated example>
  3 one meaning    - means: <one sentence>           metric: <path>::<func>  (kind: metric only)
  4 who can see    - classification: public|internal|confidential|restricted
                   - who can see: <roles>            access: <path>::<NAME>  (unless public)
Code side: every SQLAlchemy `__tablename__` needs a block, every `path::name`
reference must exist, and an scd2 contract must carry valid_from, valid_to, arrived_at.
Problems print as `<file>:<line>: [<block>] <problem> -> <what to do>`.
"""

import os
import re
import sys

REQUIRED = ("kind", "owner", "contract", "history", "on the day", "means", "classification", "who can see")
KINDS = ("table", "document", "metric")
CLASSES = ("public", "internal", "confidential", "restricted")
SCD2_FIELDS = ("valid_from", "valid_to", "arrived_at")
SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", ".pirate", "build", "dist"}
DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")


def parse_blocks(text):
    """({name: {field: value}}, [(name, heading line)], {name: {field: line, "": heading line}})."""
    blocks, current, order, lines = {}, None, [], {}
    text = re.sub(r"<!--.*?-->", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.DOTALL)
    for no, line in enumerate(text.splitlines(), 1):
        h = re.match(r"^##\s+(\S.*?)\s*$", line)
        if h:
            current = h.group(1).strip("` ")
            order.append((current, no))
            blocks.setdefault(current, {})
            lines.setdefault(current, {"": no})
            continue
        f = current and re.match(r"^\s*-\s*([a-z][a-z ]*?)\s*:\s*(.*)$", line, flags=re.IGNORECASE)
        if f:
            blocks[current][f.group(1).lower()] = f.group(2).strip()
            lines[current][f.group(1).lower()] = no
    return blocks, order, lines


def ref_exists(root, ref):
    """`path/to/file.py::Name` -> file exists and defines or assigns Name."""
    if "::" not in ref:
        return False
    path, name = ref.split("::", 1)
    try:
        with open(os.path.join(root, path.strip()), encoding="utf-8") as f:
            src = f.read()
    except OSError:
        return False
    name = re.escape(name.strip())
    return re.search(rf"^\s*(def|class)\s+{name}\b|^\s*{name}\s*[:=]", src, flags=re.MULTILINE) is not None


def read_ref_file(root, ref):
    try:
        with open(os.path.join(root, ref.split("::", 1)[0].strip()), encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


def tablenames(root):
    found = {}
    for dirpath, dirnames, files in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in files:
            if not name.endswith(".py"):
                continue
            path = os.path.join(dirpath, name)
            try:
                with open(path, encoding="utf-8") as f:
                    src = f.read()
                for m in re.finditer(r"__tablename__\s*=\s*['\"]([^'\"]+)['\"]", src):
                    where = f"{os.path.relpath(path, root)}:{src.count(chr(10), 0, m.start()) + 1}"
                    found.setdefault(m.group(1), where)
            except (OSError, UnicodeDecodeError):
                continue
    return found


def check(root):
    try:
        with open(os.path.join(root, "DATABASE.md"), encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return ["DATABASE.md: not found at repo root -> write it in the data stage from the template"]
    blocks, order, at = parse_blocks(text)
    problems, seen = [], set()

    def problem(name, field, what, fix):
        no = at[name].get(field, at[name][""])
        problems.append(f"DATABASE.md:{no}: [{name}] {what} -> {fix}")

    for name, no in order:
        if name in seen:
            problems.append(f"DATABASE.md:{no}: [{name}] has two blocks; one name, one meaning "
                            "-> merge them, or rename one if they mean different things")
        seen.add(name)

    for name, b in blocks.items():
        missing = [k for k in REQUIRED if not b.get(k) or "<" in b.get(k, "")]
        for k in missing:
            problem(name, k, f"missing '{k}'", f"fill '- {k}: ...' (see the template comment)")
        kind, cls, hist = b.get("kind", "").lower(), b.get("classification", "").lower(), b.get("history", "").lower()
        if kind and kind not in KINDS:
            problem(name, "kind", f"kind '{kind}' is not one of {', '.join(KINDS)}", "pick one")
        if cls and cls not in CLASSES:
            problem(name, "classification", f"classification '{cls}' is not one of {', '.join(CLASSES)}", "pick one")
        if hist and not (hist == "scd2" or re.match(r"^none\s*[:—-]\s*\S", hist)):
            problem(name, "history", "history must be 'scd2' or 'none: <reason>'",
                    "write 'scd2' if anyone will ask what it looked like on an earlier day")
        if b.get("on the day") and not DATE.search(b["on the day"]):
            problem(name, "on the day", "'on the day' needs a dated example (YYYY-MM-DD)",
                    "add a real date and the value it had then")
        if "contract" not in missing and not ref_exists(root, b["contract"]):
            problem(name, "contract", f"contract {b['contract']} not found",
                    "point at path/to/file.py::ClassName that exists")
        if hist == "scd2" and "contract" not in missing:
            src = read_ref_file(root, b["contract"])
            gaps = [f for f in SCD2_FIELDS if f not in src]
            if gaps:
                problem(name, "contract", f"history is scd2 but contract lacks {', '.join(gaps)}",
                        "add those fields to the contract")
        if kind == "metric" and not ref_exists(root, b.get("metric", "")):
            problem(name, "metric", "metric needs 'metric: path::function', the one definition in code",
                    "write the function, then point at it")
        if cls and cls != "public" and not ref_exists(root, b.get("access", "")):
            problem(name, "access", f"{cls} data needs 'access: path::NAME', the policy kept with the data",
                    "add an ACCESS constant next to the contract and point at it")

    for table, where in sorted(tablenames(root).items()):
        if table not in blocks:
            problems.append(f"{where}: table '{table}' has no block in DATABASE.md "
                            f"-> add '## {table}' answering the four questions")
    return problems


if __name__ == "__main__":
    root = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
    found = check(root)
    for line in found:
        print(line)
    print(f"check_database: {'FAIL, ' + str(len(found)) + ' problem(s)' if found else 'ok'}")
    sys.exit(1 if found else 0)
