---
name: review
description: Review a branch on two axes kept separate - does it match the spec and tickets, and is it correct, safe and lean - where every finding must come with a command that shows it failing. Pirate-factory stage 6; also /review on any branch.
disable-model-invocation: true
---

# Review

## 1. Pin the scope
Fixed point = the base branch (ask if unclear). Check `git rev-parse <base>` resolves and
`git diff <base>...HEAD` is not empty before anything else. Restate the change's intent in your own
words from the spec, tickets and commit messages.

## 2. Two reviewers, in parallel, never merged
Brief two fresh `researcher` agents with the diff range and this file:

**Spec axis** (needs `docs/specs/<slug>.md` and the tickets): (a) requirements missing or partial,
(b) behaviour nobody asked for, (c) built but looks wrong. Quote the spec line for each.

**Quality axis**, in this priority order: correct > safe > holds under expected load > tested > fast
> lean. Look for:
1. **Bug**: wrong result, crash, edge cases (empty, zero, last item, rounding, time zones), a caller
   left broken, the same rule computed two ways (one meaning, one function).
2. **Risk**: SQL or command injection, secrets, unchecked input at an edge, swallowed errors, writes
   without a transaction, access rules from DATABASE.md bypassed.
3. **Load**: a query per item, check-then-write races, lists that grow forever, per-process state
   that must be shared.
4. **Untested risk**: risky logic without one test that fails when it breaks.
5. **Lean**: dead code, unused flags, one-caller wrappers, near-copies to merge, a hand-rolled thing
   the repo or stdlib already has. Marked `# shortcut:` lines are decisions, not findings.
6. Smells worth a line: unclear name, duplicated shape, data clumps that want a dataclass, the same
   if/elif in several places, one change that needs edits in many files.

Both reviewers: **every finding needs proof** (a failing test, a script, command output). No run, no
finding. No taste, no "consider". "No findings" is a valid answer. Under 400 words each.

## 3. Verify the findings
Rerun every finding's command yourself. Keep it only if the output shows the failure and it breaks
the intent. Merge findings with one root cause.

**Signed decisions stay signed.** A signed decision is a gate the user passed, a signed DATABASE.md
or ARCHITECTURE.md, an ADR, a row in `.pirate/decisions.tsv`, or behaviour a passing test pins on
purpose. A finding that would reverse one is never a fix on its own:
- No new evidence (only "a better design would...", taste, a risk already weighed when it was
  signed) → drop it.
- New evidence (its proof shows a failure, or a fact nobody knew at signing) → move it to
  **Signed conflicts** with: the decision and where it was signed, the concern and its proof, the
  trade-off, and the options (keep / change / defer). The chief takes it to the user; no builder
  touches it before they answer.

## 4. Report
```
## Intent
<two sentences>
## Spec
1. <finding> - <spec line> - <proof command + output>
## Quality
Must fix: 2. ...   Should fix: 3. ...   Nice to have: 4. ...
(numbered across groups so "fix 2 and 4" works; each: file:lines, problem, fix, if we skip it)
## Signed conflicts
5. <decision, signed where> - <concern + proof> - <trade-off> - options: keep | change | defer
Not checked: <what you didn't read>
```
Must-fix findings are fixed as `FIX:` (one round) by the chief, or by a builder for a risky one,
then checked again by the validator that already knows the branch. Record each
must-fix with `mistakes.py add`.
