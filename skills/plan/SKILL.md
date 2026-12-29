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
- **Assumptions the plan stands on**: each marked `[UNVERIFIED]` until shown, with what breaks if it
  is wrong and the first ticket that proves it (a small spike goes first when it could sink the plan).
- **Out of scope.**
No file paths or code in the spec; they go stale. A short schema or type sketch is fine when it
settles a decision better than words.

## 3. Tickets
One file per ticket from `${CLAUDE_PLUGIN_ROOT}/templates/ticket.md`, in
`docs/tickets/<slug>/NN-<title>.md`, numbered in build order.
- **Thin vertical slices**: each cuts all the way through (contract → logic → storage → route →
  test) and can be shown working alone. Never "all models first, then all routes".
- **Few and whole**: one ticket per working slice the user could see, not per function. A ticket
  fits one builder's context; too big → split, too small to show alone → merge into its neighbour.
- **Complexity check**: more than 8 tickets, a ticket touching more than 8 files, or more than 2 new
  modules needs one line of reason in the spec, or a simpler cut.
- **Risk tier** per ticket (`light | standard | risky`, chief skill "Risk tiers"), with the reason
  when it is risky.
- **Order:** the data-foundation ticket first, then the riskiest unknown, then the rest. Cleanup
  that makes a change easy comes before the change.
- **Big renames or migrations:** add the new beside the old → move callers in batches → delete the
  old, each step green.
- **Drive map:** the first ticket a user could run also creates `docs/drive.md` from
  `${CLAUDE_PLUGIN_ROOT}/templates/DRIVE.md` (in an existing app without one: the first ticket). Make
  it an acceptance criterion: its own steps were run once and worked. A pure library needs none.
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

**Always true (risky tickets).** Six examples can't cover a rule about *every* input. Write such rules
on the ticket's `Always true` line: a name that never leaves, nothing lost in a save and re-read, a
total that never changes, a second run that changes nothing, a role that never sees a field. Most
often about free text, parsing, money, history or access. `none: <why>` is fine; don't invent one.
The first such rule adds `hypothesis` as a dev dependency: say so at G4.

## 4. Reuse scan
One pass over all tickets at once, by you, or by one `researcher` with `../lazy/SKILL.md` when the
repo is large: fill each ticket's **Reuse** line with existing modules, helpers, installed libraries
(pyproject) and stdlib that already do part of the job. "Nothing found" is a valid answer; a guess
is not.

## 5. Review with the user
Show a numbered list: title, risk tier, blocked by, what it delivers, reuse found, then the
`[UNVERIFIED]` assumptions. Ask: right size? right tiers? real dependencies? merge or split? Iterate.
This is gate G4 (in `--fast` it also settles the goal).
