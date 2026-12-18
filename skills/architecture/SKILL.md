---
name: architecture
description: Design the parts of a Python system around the signed-off DATABASE.md, compare two shapes, explain the chosen one to a non-technical customer in ARCHITECTURE.md, and record hard-to-reverse decisions as ADRs. Pirate-factory stage 3; also use to review an existing codebase's shape.
disable-model-invocation: true
---

# Architecture

Goal: the fewest parts that serve DATABASE.md, each with one job, explained so the customer can
say yes.

## Words we use
- **module**: anything with an interface and an implementation (a function, a class, a package).
- **interface**: everything a caller must know: signature, rules, errors, order of calls.
- **deep** module: a lot of behaviour behind a small interface. Aim for deep.
- **seam**: a place where behaviour can be swapped without editing callers. One implementation is a
  guess; two make it real.
- **deletion test**: imagine deleting the module. If the complexity just disappears, it was a
  pass-through: remove it. If it reappears in every caller, it earns its place.

## 1. Trace
Read DATABASE.md, CONTEXT.md, `docs/adr/`, and (in an existing repo) the code the change touches. Use
a `researcher` for wide reads. List: where data **enters** (forms, APIs, imports), where it is
**stored**, where it **leaves** (pages, exports, other systems), and who acts on it.

## 2. Two shapes
For a part that is unfamiliar or complex, first brief a `researcher` with rung 5 of
`../lazy/SKILL.md`: how 2-3 open-source projects solve it, their architecture, license and
trade-offs. The best fit may become one of the two shapes; adopting it is an ADR.
Sketch two different designs: module names, their interfaces, which DATABASE.md items each owns.
Show them as a **comparison**: the same rows in the same order for both, so only the real
differences stand out, and mark those.
Pick the one where each piece of data has **one owner**, each task has **one way** to do it, and
callers need to know the least. For a big or disputed choice, brief 2-3 researchers each with one
constraint (fewest entry points / most common caller simplest / ports and adapters) and compare.

## 3. Rules for the chosen shape
- **Edges check, the inside trusts.** Parse raw input into pydantic contracts at the edge (API,
  import, config, env, DB rows). Inside, no re-validation and no defensive None checks.
- **Business logic is pure functions**; a thin shell (FastAPI route, job, CLI) calls them.
- **Illegal states can't be written**: `Literal`/`Enum` instead of free strings, `NewType` for ids,
  a state machine instead of several booleans that must agree.
- **Rerunnable**: every job that changes data gives the same end state when run twice or after a
  crash (read current state, apply the difference, write via temp + rename or a transaction).
- **Dependencies by kind** decide testing: in-process → test directly; Postgres → a real test
  database, not a mock; another service we own → port + in-memory adapter; outside service (payments,
  email) → injected port, fake in tests.
- Default stack: FastAPI, SQLAlchemy 2, pydantic v2, Postgres, pytest. Change it only with an ADR.

## 4. Write ARCHITECTURE.md
Every picture answers one question, so pick one pattern before drawing: **structure** (what is it
made of?), **flow** (how does it work? the default for "How data moves"), **comparison** (X or Y?)
or **metaphor** (what is it like in everyday life?). Never mix two in one picture.

From `${CLAUDE_PLUGIN_ROOT}/templates/ARCHITECTURE.md`. Plain words first, technical names in
brackets. You say *what*; the script draws *where*: fill "The parts" table (id, part, who uses it,
the DATABASE.md items it reads and writes, same names), then `python3 tools/check_architecture.py
--write` draws the diagram. Never edit the diagram by hand; change the table and redraw. The check
holds what a reader takes in at once: at most 8 parts and 12 boxes, part names of 1-4 words. "Not in this version" names what the customer might expect but won't get.
"Walk-through": 3-7 numbered steps following one record from where it enters to where it leaves,
one sentence each, ending `boxes: <diagram ids>`. `python3 tools/check_architecture.py` must pass.

## 5. ADRs
Write `docs/adr/NNNN-<slug>.md` only when a decision is hard to reverse, would surprise a newcomer,
and came from a real trade-off. One to three sentences: context, decision, why. Number = highest + 1.

## 6. Sign-off
Read the walk-through steps to the user, one at a time, pointing at the boxes each one names; these
are the lines they repeat to the customer. Corrections come back naming a box id or a step number:
change that row of the parts table (or that step), redraw, and show only what changed.
Record the sign-off date at the top. This is gate G3.
