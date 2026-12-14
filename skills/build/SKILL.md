---
name: build
description: Build one ticket test-first in Python - red, green, one seam at a time - with behaviour tests that survive refactors, real Postgres instead of mocks, and small green commits; plus how the chief runs the ticket graph with worktrees, validation and fix rounds. Pirate-factory stage 5.
disable-model-invocation: true
---

# Build

## For the chief: the ticket graph
Tickets form a graph; the **frontier** is every `todo` ticket whose blockers are all merged.
1. Create `pirate/<slug>` from the base branch. Integration happens there.
2. For each frontier ticket (max 2 at once): `git worktree add .pirate/wt/<NN> -b pirate/<slug>-<NN>
   pirate/<slug>`. Brief a `builder` with the ticket path, `WORKTREE`, and the paths of
   `../lazy/SKILL.md` and this file.
3. Builder done → read its diff → brief a `validator` with the ticket, `WORKTREE`, the base commit and
   `../verify/SKILL.md`.
4. `PASS` → merge the ticket branch into `pirate/<slug>`, run the full test command there, remove the
   worktree, mark `merged`. Re-check the frontier.
5. `FAIL` → record each critical finding with `mistakes.py add`, then a **fresh** builder gets the
   original brief + the findings (`FIX:`). Max 2 fix rounds, then mark `stuck` and ask the user.
6. Same ticket failing twice for the same reason → brief yourself with `../debug/SKILL.md` section
   "Attack the premise" before another fix round.

## For the builder: one ticket

### Before code
Read the ticket, CLAUDE.md, DATABASE.md items the ticket names, CONTEXT.md. Run the lazy scope and
reuse ladder. Agree with yourself which **seam** the tests go through (public function, API route),
as high as possible.

### The loop (red → green, one behaviour at a time)
1. Write one test for one behaviour, through the seam. Run it; it must fail for the right reason.
2. Write just enough code to pass. Run it.
3. Next behaviour. Never write all tests first, then all code.
4. Run mypy and the single test file often; the full suite before you finish.
Tidy-ups happen after green, never mixed into a red step.

### Good tests
- Go through the public interface, read like a sentence ("customer as of last Monday shows old city").
- Check what a user of the code can observe: return values, raised exception types, rows read back
  through the interface, payloads sent out.
- Expected values come from the requirement as literal numbers or examples, never recomputed the way
  the code does it.
- Two imagined edits: break the behaviour → the test must fail. Change only internals → it must
  still pass. A test failing either check gets rewritten.
- Mock only at the system edge: outside services, time (freeze it), randomness (seed it). Use a real
  Postgres test database (a container or a local DB), not a mocked session. Never mock our own modules.

### Finish
- Every acceptance criterion has a test, or a command whose output shows it.
- `python3 tools/check_database.py` passes when data changed.
- Small commits, each green on its own: `type(scope): subject`.
- Nothing stray committed: `git status --short` before each commit shows only intended files
  (no `*-E` from `sed -i -E` on macOS, no egg-info, no caches).
- Final message:
```
WORKTREE: <path>
REUSED: <what, or nothing found>
TESTS: <command> → <result line>
NOTES: <shortcuts taken, anything the validator should look at>
STATUS: DONE | DONE_WITH_CONCERNS | BLOCKED | NEEDS_CONTEXT
SUMMARY: <one or two sentences>
CONCERNS: <out of scope: ..., or what the chief should know; "none">
```
