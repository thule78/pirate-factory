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
    blocks, current, order = {}, None, []
    text = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
    for line in text.splitlines():
        h = re.match(r"^##\s+(\S.*?)\s*$", line)
        if h:
            current = h.group(1).strip("` ")
            order.append(current)
            blocks.setdefault(current, {})
            continue
        f = current and re.match(r"^\s*-\s*([a-z][a-z ]*?)\s*:\s*(.*)$", line, flags=re.IGNORECASE)
        if f:
            blocks[current][f.group(1).lower()] = f.group(2).strip()
    return blocks, order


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
                    for m in re.finditer(r"__tablename__\s*=\s*['\"]([^'\"]+)['\"]", f.read()):
                        found.setdefault(m.group(1), os.path.relpath(path, root))
            except (OSError, UnicodeDecodeError):
                continue
    return found


def check(root):
    try:
        with open(os.path.join(root, "DATABASE.md"), encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return ["DATABASE.md not found at repo root"]
    blocks, order = parse_blocks(text)
    problems = [f"'{n}' has two blocks; one name, one meaning" for n in sorted({n for n in order if order.count(n) > 1})]

    for name, b in blocks.items():
        p = f"[{name}]"
        missing = [k for k in REQUIRED if not b.get(k) or "<" in b.get(k, "")]
        problems += [f"{p} missing '{k}'" for k in missing]
        kind, cls, hist = b.get("kind", "").lower(), b.get("classification", "").lower(), b.get("history", "").lower()
        if kind and kind not in KINDS:
            problems.append(f"{p} kind '{kind}' is not one of {', '.join(KINDS)}")
        if cls and cls not in CLASSES:
            problems.append(f"{p} classification '{cls}' is not one of {', '.join(CLASSES)}")
        if hist and not (hist == "scd2" or re.match(r"^none\s*[:—-]\s*\S", hist)):
            problems.append(f"{p} history must be 'scd2' or 'none: <reason>'")
        if b.get("on the day") and not DATE.search(b["on the day"]):
            problems.append(f"{p} 'on the day' needs a dated example (YYYY-MM-DD)")
        if "contract" not in missing and not ref_exists(root, b["contract"]):
            problems.append(f"{p} contract {b['contract']} not found (want path::Name)")
        if hist == "scd2" and "contract" not in missing:
            src = read_ref_file(root, b["contract"])
            gaps = [f for f in SCD2_FIELDS if f not in src]
            if gaps:
                problems.append(f"{p} history is scd2 but contract lacks {', '.join(gaps)}")
        if kind == "metric" and not ref_exists(root, b.get("metric", "")):
            problems.append(f"{p} metric needs 'metric: path::function', the one definition in code")
        if cls and cls != "public" and not ref_exists(root, b.get("access", "")):
            problems.append(f"{p} {cls} data needs 'access: path::NAME', the policy kept with the data")

    for table, where in sorted(tablenames(root).items()):
        if table not in blocks:
            problems.append(f"table '{table}' ({where}) has no block in DATABASE.md")
    return problems


if __name__ == "__main__":
    root = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
    found = check(root)
    for line in found:
        print(line)
    print(f"check_database: {'FAIL, ' + str(len(found)) + ' problem(s)' if found else 'ok'}")
    sys.exit(1 if found else 0)
