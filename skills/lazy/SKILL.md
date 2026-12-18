---
name: lazy
description: Solve the whole problem with the least new code - scope first, then the reuse ladder (does it need to exist, already in the repo, stdlib, installed dependency, open source, one line, minimum), delete before adding, mark shortcuts. Used by builders and the reuse scan; also /lazy on any change.
disable-model-invocation: true
---

# Lazy

The best code is code never written. Be lazy about the **solution**, never about the **change**:
every caller, test, fixture, config and export the change touches still gets finished.

## 1. Scope
Read the task and the code it touches. List every place the change must reach: callers (grep them),
tests, fixtures, config, exports. List what it could break for users: data lost or exposed, callers
that stop working. That list is the scope. Extra features are not.

## 2. Reuse ladder: take the first rung that fully works
1. **Does it need to exist?** Drop options, flags and flexibility nobody asked for; name what you
   dropped in one line.
2. **Already in this repo?** grep for the nouns and verbs of the task; check shared modules (`core/`,
   `services/`, `models/`, `contracts/`, `utils/`). Use it the way its neighbours do.
3. **Python stdlib?** pathlib, dataclasses, enum, itertools, functools, json, csv, sqlite3,
   zoneinfo, datetime. A house helper beats stdlib.
4. **Already installed?** Check pyproject. Never add a dependency to save a few lines.
5. **Solved in open source?** Only for an unfamiliar or complex feature (a parser, sync, retries,
   scheduling, auth, a file format, a real algorithm). A `researcher` compares 2-3 GitHub projects:
   approach and architecture, license (MIT/BSD/Apache fine; GPL/AGPL/none → ask the user), last
   release and open issues, what it would pull in. Then pick one: **adopt** it as a dependency
   (ADR), **borrow** the approach (own code, credited in a comment), or **write our own** with
   the reason in one line.
6. **One clear line?** One line.
7. **Otherwise** the minimum code that works.

Write what you found in your report: `reused: <thing>` or `nothing found, wrote <thing> (<n> lines)`.

## 3. Rules that ride along
- Delete before adding: dead code, unused flags, redundant checks go first, then build on the
  simpler base.
- No abstraction, wrapper, option, config or "for later" code nobody asked for. One-caller wrappers
  and pass-throughs get inlined.
- Keep values in the shape the library hands you. Keep the repo's existing layers and conventions.
- Return a value rather than mutate; local state rather than module or global.
- When a new internal API replaces an old one, move every caller and delete the old one in the same
  ticket. No compatibility shims inside the project.
- Bug fix: grep every caller of the function first; fix the root cause once, in the shared code.
- Moved code keeps its validation and error handling.
- Equal size: pick the option that is correct on edge cases.
- Comments only for a why the code can't show, one line.
- New non-trivial logic (a branch, a loop, a parser, money, security) ships with one small test.

## 4. Shortcuts
A deliberate shortcut with a known limit gets one comment:
`# shortcut: <the limit>, <when to upgrade>`
Reviewers treat a marked shortcut as a decision, not a finding, unless real load already passes the
limit. List them with `git grep -n "# shortcut:"`.

## Never cut
Validation where data enters, error handling that prevents data loss, security, access rules from
DATABASE.md, anything the user asked for.
