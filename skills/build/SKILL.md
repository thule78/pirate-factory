---
name: build
description: How the chief runs the ticket graph by risk tier - light tickets built in the chief's own session, risky ones by a builder in a worktree with a validator per ticket, standard ones checked once per branch - with fix rounds that continue the same agent. The building method itself lives in agents/builder.md. Pirate-factory stage 5.
disable-model-invocation: true
---

# Build

## The ticket graph
Tickets form a graph; the **frontier** is every `todo` ticket whose blockers are all merged.
1. Create `pirate/<slug>` from the base branch. Integration happens there.
2. Take the frontier ticket by ticket, by its `Risk:` tier (chief skill, "Risk tiers"):
   - **light**: build it yourself on `pirate/<slug>` with the method in
     `${CLAUDE_PLUGIN_ROOT}/agents/builder.md`. Run test + typecheck, read your diff, mark `merged`.
   - **standard**: build it yourself the same way, or, when two frontier tickets touch different
     files, give one to a `builder` in a worktree. Mark `merged` when its checks pass; the branch
     gets one `validator` after the last ticket (step 6).
   - **risky**: always a `builder` in a worktree, then a `validator` per ticket (steps 3-5).
3. Worktree: `git worktree add .pirate/wt/<NN> -b pirate/<slug>-<NN> pirate/<slug>`. Brief the
   `builder` with the ticket path, `WORKTREE` and `PLUGIN`. Max 2 builders at once.
4. Builder done → read its diff → brief a `validator` with the ticket, `WORKTREE`, the base commit and
   `../verify/SKILL.md`.
5. `PASS` → merge the ticket branch into `pirate/<slug>`, run the full test command there, remove the
   worktree, mark `merged`. `FAIL` → record each critical finding with `mistakes.py add`, then send
   the findings (`FIX:`) to the **same** builder with SendMessage, and the fix back to the **same**
   validator. A fresh agent only if the old one is gone. Max 2 fix rounds, then `stuck` → user.
6. All tickets merged and any were `standard` → one `validator` for the whole branch: `BASE` = the base
   branch, every standard ticket's acceptance criteria, `../verify/SKILL.md`. FAIL → fix the findings
   yourself (or the builder that built them), same validator re-checks.
   Only light tickets → no validator ran, so drive the changed features yourself once
   (`../verify/SKILL.md` section 4) before stage 6.
7. Same ticket failing twice for the same reason → brief yourself with `../debug/SKILL.md` section
   "Attack the premise" before another fix round.

## Checks: narrow first, then broad
While building, run the one test file you touch; run the full suite once before marking `merged` and
once on the branch at the end. Re-run a check only when its inputs changed. A change to docs only
(`*.md`) needs no test run.

## A tier that was wrong
Building shows a light or standard ticket touches a DATABASE.md item, money, secrets or deletion →
stop, raise its tier in the ticket and state, and continue as `risky`. Never lower a tier mid-build.
