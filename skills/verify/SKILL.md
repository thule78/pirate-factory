---
name: verify
description: Prove a change works on the real thing, not a proxy - acceptance criteria with evidence, the data-audit checks, the one safety fact with a confidence level, and honest numbers for any speed or count claim. Used by the validator; also /verify on any change.
disable-model-invocation: true
---

# Verify

"It compiles", "the builder said so" and "tests are green" are proxies. Look at the real thing: run
the feature, read the actual value, inspect the diff. When a check fails, suspect the observation
first (wrong env, stale cache, wrong branch), then the code.

## 1. Scope
`git diff <BASE>...HEAD` and `git log <BASE>..HEAD --oneline` in the worktree. That diff is the
whole scope. Read the ticket, CLAUDE.md, DATABASE.md items it names.

## 2. Each acceptance criterion
**met / partly / not met**, with evidence: the code (file:line) and the test or command that proves
it. Run that test yourself. No proof → at most "partly".

Edge-case criteria are criteria: prove each with its own test on the named input. A skipped
category whose reason is wrong (it can happen in this slice) is an important finding.

**Risky tickets: walk all six edge-case groups yourself**, not only the ones the ticket lists:
**Empty** (no earlier row or version, first run), **Limits**, **Time and order**, **Permissions**,
**Bad data**, **History** (a record added or changed after the one being compared). For each that
can happen in this slice, run one concrete input through the changed code (a scratch test written
with Bash under /tmp, never in the repo). Wrong result or crash → a finding with that input. List the groups you ran
in the report, and the ones that can't happen with why.

**Each `Always true` rule** needs a property test you have seen fail. In a full scratch copy under /tmp
(`pyproject.toml` included, `PYTHONDONTWRITEBYTECODE=1`, `PYTHONPATH` on the copy's own source):
run it unbroken first, it must pass; then break the rule's guard, it must fail. Still passes →
important finding. Read its inputs too: awkward variants missing (spacing, accents, encoding), or
narrowed without a reason → finding, with a concrete input that gets through if you find one. A
risky ticket with no `Always true` line → name the rule you would have expected.

## 3. Run everything
The `test` and `typecheck` commands from CLAUDE.md `## Factory`, `python3 tools/check_database.py`,
and `python3 tools/check_architecture.py` when ARCHITECTURE.md changed.
Paste failing output, trimmed.

## 4. Drive the real app
Follow `docs/drive.md` for the features this diff touches, no others:
1. Start it on a throwaway data folder under /tmp, never the user's own data. Check it is ready.
2. Do what the user does, through the command, page or route they use, on the map's sample data.
   Invented tidy data hides bugs: use real shapes and spellings.
3. Look at what the user sees **and** what changed (file, row, message). Exit code 0 is not proof.
4. Stop only what you started. No paid calls, no messages to outsiders: use the map's stand-in, and
   say which part that left unproven.
Steps that no longer match the app → important finding (stale map). No map but the app can be run →
drive it from the README and say the map is missing. Nothing a user can run → `not needed: <why>`.

## 5. Data rules (when the diff touches data)
- Contract: a renamed or missing field is rejected at the edge with a clear error.
- History: rows are closed and re-inserted, never overwritten; "as of day D" uses **arrival time**.
- One meaning: the metric is computed in one function only (grep for a second copy).
- Access: each role gets only its fields; restricted data never reaches logs or error messages.

## 6. The one safety fact
Ask: what single fact makes this change safe (e.g. "nothing else writes this column")? Push its
proof as high as is cheap and say where you stopped:
1 asserted → 2 pointed at file:line → 3 walked the failure path → 4 a script or test against the real
code shows it → 5 reproduced in the running app. Look past grep: DB columns, JSON shapes, background
jobs, other services reading the same data.

## 7. Numbers
For any speed, size or count claim: write the claim first; run at least 5 times, report median and
range; name what limits it (profile with py-spy or cProfile); check the work actually ran (no
skipped or cached path); a gap smaller than the run-to-run spread is "no difference".

## Severity
- **critical**: criterion not met, tests/typecheck/check_database fail, data rule broken, security
  or data-loss risk. Blocks merge.
- **important**: met but unproven, missing error case, fragile pattern the next ticket will hit.
- **minor**: naming, small duplication tooling misses.
Every finding needs a concrete case: this input → this wrong result. No case, no finding.

**Signed decisions stay signed.** Code that follows a signed decision (DATABASE.md, ARCHITECTURE.md,
an ADR, a row in `.pirate/decisions.tsv`) or behaviour a passing test pins on purpose is not a
finding because another design looks better. Only new evidence (a failing case, a fact nobody knew
at signing) counts, and then it goes under SIGNED CONFLICTS, never critical: the user decides.

## Report (validator's final message, under 50 lines)
```
VERDICT: PASS | FAIL        (FAIL if and only if any critical)
TICKET: <id>
CRITERIA:
- <criterion> → met | partly | not met - <file:line, test name>
CHECKS: test <pass|fail> · typecheck <pass|fail|n/a> · check_database <pass|fail|n/a>
ALWAYS TRUE (risky): <rule → property test → failed when I broke what>, or none: <why>
EDGE CASES (risky): <group → input → result>, can't happen: <group: why>
DROVE: <feature → what you did → what you saw and what changed>, or not needed: <why>
SAFETY FACT: <fact> - level <1-5> - <proof>
FINDINGS:
- critical <file:line> <problem>. <what done looks like>
MISTAKE KEYS: <short-kebab-key per critical finding, for the ledger>
SIGNED CONFLICTS: <decision, signed where - concern + proof - trade-off - options>, or none
```
