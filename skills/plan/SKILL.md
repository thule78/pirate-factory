---
name: plan
description: Turn the settled goal, DATABASE.md and ARCHITECTURE.md into a short spec and thin end-to-end tickets that each end in a checkable state, with a reuse scan per ticket and a build order. Pirate-factory stage 4.
disable-model-invocation: true
---

# Plan

## 1. Define done
Write "done" as something that can fail: a command, a test, a number. "Works well" is not done.

## 2. Spec
`docs/specs/<slug>.md`, built from what's already settled (no new interview):
- **Problem** and **Solution**, from the user's side, plain words.
- **Stories**: numbered, "As a <actor> I want <thing> so that <benefit>", every actor covered.
- **Data**: which DATABASE.md items are created, changed or read.
- **Decisions**: modules built or changed and their interfaces, schema changes, API shapes.
- **Testing**: which seams the tests go through (prefer existing, as high as possible, as few as
  possible), which real dependencies (Postgres) the tests use.
- **Out of scope.**
No file paths or code in the spec; they go stale. A short schema or type sketch is fine when it
settles a decision better than words.

## 3. Tickets
One file per ticket from `${CLAUDE_PLUGIN_ROOT}/templates/ticket.md`, in
`docs/tickets/<slug>/NN-<title>.md`, numbered in build order.
- **Thin vertical slices**: each cuts all the way through (contract → logic → storage → route →
  test) and can be shown working alone. Never "all models first, then all routes".
- Fits one fresh builder's context. Too big → split.
- **Order:** the data-foundation ticket first, then the riskiest unknown, then the rest. Cleanup
  that makes a change easy comes before the change.
- **Big renames or migrations:** add the new beside the old → move callers in batches → delete the
  old, each step green.
- Every acceptance criterion is checkable by a test or a command.

**Edge cases, before any test is written.** For each ticket walk these six and keep the ones that
can happen in this slice, each as an acceptance criterion with the concrete input:
1. **Empty**: no rows, empty string, missing optional field, first run on an empty database.
2. **Limits**: zero, one, the maximum, one past it, very long text, large files, money rounding.
3. **Time and order**: time zones, daylight saving, end of month, the same event twice, out of
   order, retried after a crash.
4. **Permissions**: each role from DATABASE.md "who can see", including one that must be refused.
5. **Bad data**: wrong type, renamed or extra field, duplicates, a broken reference.
6. **History**: "as of" a past day, a late-arriving correction, a row changed after it was read.
Write the categories you skipped as `Edge cases skipped: <n> <why>` so the validator sees the choice.

## 4. Reuse scan
For each ticket, brief a `researcher` with `../lazy/SKILL.md` to fill the ticket's **Reuse** line:
existing modules, helpers, installed libraries (pyproject) and stdlib that already do part of the
job. "Nothing found" is a valid answer; a guess is not.

## 5. Review with the user
Show a numbered list: title, blocked by, what it delivers, reuse found. Ask: right size? real
dependencies? merge or split? Iterate. This is gate G4.
