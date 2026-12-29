# pirate-factory

A Claude Code plugin that runs Python software projects **data first**. You talk to one chief of
staff. It interviews you (or your customer), gets the data and the design signed off, plans small
tickets, and runs a staff of agents that build lazily and prove their work. When a mistake happens
twice, it becomes a rule, ideally one the code enforces.

```
/pirate-factory:chief "idea" [--fast | --auto | --interactive]
  0 setup          CLAUDE.md, tools/check_database.py, .pirate/ state
  1 grill          rounds of questions + recommended answers, CONTEXT.md   → G1
  2 data           DATABASE.md: the 4 data-audit questions, customer signs  → G2
  3 architecture   ARCHITECTURE.md in plain words, customer signs, ADRs     → G3
  4 plan           spec + few whole tickets, each with a risk tier          → G4
  5 build          by tier: light → chief builds; risky → builder + validator
  6 review+learn   two-axis proof-only review, mistakes → rules           → G5 → merge
```

## The data audit (DATABASE.md)

Every table, document and metric answers four questions, each backed by code that
`tools/check_database.py` verifies (ARCHITECTURE.md has its own check,
`tools/check_architecture.py`):

| Question | Prevents | Backed by |
|---|---|---|
| Who owns it? | a renamed column breaking things downstream | named owner + pydantic contract at the edge |
| What did it look like on the day? | models that "see the future" | SCD2 history keyed to arrival time |
| What does it mean, in one definition? | three counts of "active customers" | one metric function |
| Who is allowed to see it? | leaked private records | classification + access policy with the data |

## The team

| Who | What |
|---|---|
| chief (skill, main session) | talks to you, runs gates, briefs staff, keeps `docs/wiki/` memory |
| builder (Sonnet) | one ticket, test-first, reuse ladder before new code; commits only the files it meant to change |
| validator (Opus, read-only) | proves the ticket on the real code; data rules; safety fact |
| researcher (Sonnet, read-only) | code maps, reuse scans, open-source surveys, one review axis, design options |
| writer (Sonnet) | questionnaires and sign-off summaries for non-technical customers |
| learner (Opus) | turns a repeated mistake into a proven check |

Every agent ends its report with `STATUS: DONE | DONE_WITH_CONCERNS | BLOCKED | NEEDS_CONTEXT`, a
summary and concerns. The chief reacts to the status (more context, a smaller ticket, the user's
decision) instead of re-sending the same brief.

## Fast by default: risk tiers and modes

Each ticket gets a risk tier at planning, approved at G4:

| Tier | When | Built by | Checked by |
|---|---|---|---|
| light | everything not below | the chief, in its own session | the chief runs tests + typecheck |
| standard | crosses modules or changes a public interface | the chief, or a builder when two can run apart | one validator for the whole branch |
| risky | data contracts, history, metrics, access, money, secrets, deleting data, outside services | a builder in a worktree | a validator per ticket |

A fix round continues the same agent instead of starting a fresh one, and the learner runs once, at
stage 6. Modes: `--fast` (one approval for goal + tickets; data and design stages only when the data
model or a part changes), `--auto` (goal and plan gates logged, not asked; customer sign-offs and the
merge are still asked), `--interactive` (also stop after each ticket).

Why: trip-studio, built with the old flow, took 27 tickets, 193 agents and about 9x the output
tokens of the same kind of app built with one in-session pass. Most of it went to a fresh builder
and validator per ticket and per fix round. The data rules and the validator stay on where a
mistake costs data or money.

Every stage skill can also be used alone: `/pirate-factory:debug`, `:review`, `:lazy`,
`:delusional`, `:verify`, `:learn`, and so on.

## The reuse ladder

Before writing code, builders (and `/lazy`) climb a ladder and stop at the first rung that works:
does it need to exist → already in the repo → Python stdlib → an installed dependency →
**solved in open source** → one clear line → the minimum code that works.

The open-source rung is only for unfamiliar or complex features (a parser, sync, retries,
scheduling, auth, a file format, a real algorithm). A researcher compares 2-3 GitHub projects on
approach, license, last release, open issues and what they would pull in. The chief then
**adopts** one as a dependency (recorded as an ADR), **borrows** the approach (own code, credited),
or **writes our own** with a one-line reason. GPL, AGPL or unlicensed code goes to you first. The
architecture stage runs the same survey before sketching its two design shapes.

## Proof in the real app

- **Drive map** (`docs/drive.md`): how an agent starts the app on throwaway data, reaches each
  feature, uses it like a user and sees that it worked. The first ticket a user could run creates it;
  tickets that change a feature update it. The validator drives the features a ticket touches; on a
  branch with only light tickets the chief does.
- **Always-true rules**: a risky ticket names the rules that hold for every input ("a listed supplier
  name never leaves the system"). The builder tests each with Hypothesis on varied real values; the
  validator breaks the guard to see the test fail.

## Learning loop

`scripts/mistakes.py add <key> "<what>"` counts mistakes in `docs/mistakes.md` (per project) and
`~/.pirate-factory/mistakes.md` (all projects). Twice in one project → the learner makes it a rule,
preferring structure > types > lint > test > a line of text, and proves the check fails on the real
past mistake. A mistake that comes back after its
rule is open again. Before the merge question, `mistakes.py due` lists every repeated mistake with no
rule: each gets one, or you defer it. `merge` joins keys with one root cause. Seen in two projects → a proposed change to the factory itself. CLAUDE.md and AGENTS.md
are capped at 100 lines by a hook.

## Hooks

> **Heads-up:** plugin hooks run in **every** Claude Code session once the plugin is installed, not
> only during factory runs. Install with `--scope project` to keep them to one repo.

| Hook | Affects | What it does |
|---|---|---|
| `resume_state` | every session, after compaction or resume | reminds the chief of the feature, stage and open tickets from `.pirate/state.md` (silent if none or done) |
| `brief_staff` | builder, validator | adds the ticket in progress (with its file), the four data rules and the project's top open mistakes to the agent's start |
| `block_secrets` | every session | blocks reading .env, keys and credentials (Read, Edit, Write, Grep, and shell reads like `cat`, `grep`, `cp`, `< file`) and `git add`/`commit` of them; `.env.example` and `*.pub` pass |
| `guard_writes` | every session | blocks a CLAUDE.md or AGENTS.md over 100 lines (checked before Write/Edit and after every Bash command) |
| `guard_writes` | researcher, validator | blocks all file writes (read-only roles) |
| `size_guard` | every session | blocks a whole-file Read or bare `cat` of a text file over 256 KB and says how to read a part (`PIRATE_READ_CAP_KB`, `0` off) |
| `waste_report` | every session and agent, at stop | names habits that waste context (a file re-read unchanged, a failed command re-run as-is, a search that floods, tests run after docs-only edits); never blocks; logs counts to `.pirate/waste.tsv` during a run |
| `edge_gate` | validator only | on a risky ticket, can't finish until its `EDGE CASES` line covers all six edge-case groups (ran, or why it can't happen) and, when `docs/drive.md` exists, a `DROVE` line says what was run in the real app; 2 bounces max |
| `merge_gate` | every session with a factory run | blocks `git merge` and `gh pr merge` of the feature branch into its base while a repeated mistake has neither a rule nor your deferral, committed on that branch |
| `stop_gate` | builder only | can't finish while the project's tests or typecheck fail (3 bounces max); commands come from the `## Factory` section of the project's CLAUDE.md (`- test:`, `- typecheck:`, plain or in backticks) |

**Line cap switch:** set `PIRATE_LINE_CAP` in your environment or in Claude Code settings
(`"env": {"PIRATE_LINE_CAP": "200"}`). A number changes the cap; `0` turns it off. If your existing
CLAUDE.md is already longer than 100 lines, the hook reports it after every shell command until you
shorten it or raise the cap.

**Diff cap:** before asking to merge (G5) the chief runs `scripts/diff_size.py <base>`. Over 400
changed lines, the branch goes back through `/lazy` first. `PIRATE_DIFF_CAP` changes the cap the same
way; `0` turns it off.

## Install (local)

```bash
claude plugin marketplace add ~/Code/pirate-factory
claude plugin install pirate-factory@pirate-factory --scope user
```
Try without installing: `claude --plugin-dir ~/Code/pirate-factory`.

## Tests
```bash
python3 -m unittest discover -s tests
claude plugin validate .
```

## Credits

Ideas learned from these MIT-licensed works and rewritten in our own words; no text copied:
- Lauren Tan (@poteto), pstack: delegation, prove-it-works, blast radius, root causes, attack the
  premise, encode lessons in structure, a feature map for driving the real app, and "your prompts should feel a little delusional".
- Matt Pocock, skills: grilling rounds, questionnaires, domain language, deep modules, specs and
  tracer-bullet tickets, TDD, diagnosis loop, two-axis review, chief of staff and wiki memory.
- DietrichGebert, ponytail: the reuse ladder, shortcut comments, never-cut list.
- ddkbs, Sketchy: walk a customer through a diagram one step at a time; the agent says what, a
  script draws where; one explanation pattern per picture; diagram limits checked by code;
  swimlanes for who does what; checker errors that name the line and the fix; corrections that
  point at named boxes.
- Dan McAteer (be-delusional) and JakeSwinford (jstack): order-of-magnitude targets, make it impossible.
- The four data-audit questions come from the "AI Data Readiness Audit" checklist.

Also inspired by AgentKit Engineer (agentkit.best), ideas only, rewritten in our own words:
resume after compaction, blocking secret files at read time, one status block for every agent's
report, signed decisions staying signed, automatic briefing of builder and validator,
the diff cap before merge, edge cases listed per ticket, review and delegation scaled to risk,
a plan built in one pass with its unproven assumptions named, run modes (fast, auto, interactive),
a guard on oversized reads, and a stop-time report of context-wasting habits.

## Known limits
- `block_secrets` checks against the session's working directory; `cd other && git add .` in one
  command is checked in the wrong place.
- `block_secrets` sees paths named in a command, not files a program opens itself (`python app.py`
  reading `.env` is not blocked).
- A Grep over a whole folder relies on the search skipping hidden and gitignored files; a glob
  naming secret files (`.env*`, `*.pem`) is blocked.
- Read-only agents still have Bash; "no writes through Bash" is enforced by their prompt.
- `check_database.py` finds tables by SQLAlchemy `__tablename__` only.
- `merge_gate` sees merges Claude runs, not the Merge button on GitHub, nor `git pull`, `rebase` or `push` onto the base.
- `diff_size.py` is run by the chief before the merge question; no hook forces it.
- The drive map and always-true rules (0.5.0) were tried on copies of trip-studio, not yet in a full run;
  their token cost is not measured.
