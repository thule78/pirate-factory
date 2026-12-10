# pirate-factory 0.2.0: to-do list

Working list for the next version (started 2026-12-09, Sketchy added 2026-12-10). Ideas come from
two outside sources. Borrow the **ideas only**: no code or text from either. Write everything in our
own words and credit the source in README.md when an item lands, as CLAUDE.md requires.

- **AgentKit Engineer** (paid kit, installed at `~/code/AK-engineer/.claude`, agentkit.best).
- **Sketchy** (github.com/ddkbs/sketchy, MIT, by ddkbs): a Node MCP server that draws hand-sketched,
  interactive diagrams. We do **not** install or bundle it (Node, outside CLI); we take its ideas
  about how to explain a system to a person.

## Rules that still apply

- Skills and agents stay under 150 lines; CLAUDE.md/AGENTS.md under 100 (tests and a hook enforce).
- Hooks and scripts: Python stdlib only. No Node, no outside CLI.
- Self-contained: never reference another pack's skill.
- Every change ships with tests in `tests/`. Check: `python3 -m unittest discover -s tests` and
  `claude plugin validate .`

## Order

1. First (most value, least code): A1, A2, A4, A5.
2. Then the sign-off diagrams: S1, S2, S3, S4.
3. Then the rest: A3, A6, A7, S5, S6, S7.

## From AgentKit Engineer

### [x] A1. Resume after compaction
- Problem: a chief run spans six gates and many tickets; when Claude Code compacts a long session,
  the chief can lose its place.
- Idea: a `SessionStart` hook with matcher `compact` (and `resume`) that reads `.pirate/state.md`
  and injects a short reminder as additional context, e.g. "feature X, stage 3, ticket 4, waiting on
  customer sign-off; read .pirate/state.md before acting".
- Note: PreCompact output is not shown to the model afterwards, so the reminder must come from
  SessionStart. The state file is already updated after every step (skills/chief/SKILL.md).
- Done when: `hooks/resume_state.py` plus a test that feeds it a sample state.md and checks the
  injected text; silent (exit 0, no output) when `.pirate/state.md` is missing.

### [x] A2. Block reading secrets, not only committing them
- Problem: `hooks/block_secrets.py` only stops `git add`/`git commit` of secret files. Claude can
  still Read, Edit or `cat` a `.env` and pull its values into context.
- Idea: extend the guard to Read/Edit/Write/MultiEdit and to Bash reads (`cat`, `less`, `head`,
  `tail`, `grep`, `cp` ...) of paths matching `SECRET_PATTERNS` (reuse the list and `ALLOWED`).
  Deny with exit 2 and a reason telling Claude to ask the user. Optional: allow-once approval
  (not done yet; add it if blocking real work becomes annoying).
- Fits the data audit's question "who is allowed to see it?".
- Done when: tests cover allowed (`.env.example`, `*.pub`), blocked Read, blocked `cat .env`, and
  a normal file passing.

### [x] A3. Brief every staff agent automatically
- A `SubagentStart` hook that, for builder and validator, injects the current ticket path, the
  DATABASE.md rules summary and the top of `docs/mistakes.md`. Keep it under ~200 words.

### [x] A4. A fixed report-back format for agents
- Every file in `agents/` ends its reply with:
  ```
  Status: DONE | DONE_WITH_CONCERNS | BLOCKED | NEEDS_CONTEXT
  Summary: one or two sentences
  Concerns/Blockers: optional
  ```
- The chief reacts by status: on BLOCKED or NEEDS_CONTEXT it changes the brief, scope or approach
  instead of retrying the same prompt. Text only; update `skills/chief/SKILL.md`.
- Done when: a test checks each agent file contains the status block.

### [x] A5. Signed decisions stay signed
- A decision the customer signed (G1-G5, DATABASE.md, ARCHITECTURE.md, rows in
  `.pirate/decisions.tsv`) or one already proven by a test is not reversed because a review raises
  an abstract concern. Reverse only on new evidence. On conflict, show the decision, the concern,
  the trade-off and the options, then wait for the user.
- Where: `skills/review/SKILL.md`, `skills/verify/SKILL.md`, and the chief's gate section.

### [x] A6. Warn before merging a big diff
- At G5, measure `git diff <base>...HEAD --stat`; over a limit (e.g. 400 changed lines, overridable
  like `PIRATE_LINE_CAP`), send the branch back through `/lazy` before merge.

### [x] A7. List edge cases before testing
- In `skills/plan`, break each ticket into edge-case categories (empty input, limits and sizes,
  timing and order, permissions, bad or missing data, history/"as of" dates) and turn the relevant
  ones into acceptance criteria the validator must prove.

## From Sketchy

### [x] S1. Walk the customer through the diagram, one step at a time
- Problem: G3 asks the customer to sign one Mermaid picture plus a table. A customer who doesn't
  read diagrams nods along without following how their data moves.
- Idea: ARCHITECTURE.md gets a "Walk-through" section after "How data moves": 3-7 numbered steps,
  one sentence each, following one record from where it enters, to where it is stored, to where it
  leaves. Each step names the boxes it touches by their diagram id. The sign-off in
  `skills/architecture` step 6 reads these steps aloud instead of improvising five lines.
- Done when: template and skill updated; a test checks every id a step names exists in the diagram.

### [x] S2. The agent says *what*, a script draws *where*
- Problem: the Mermaid diagram is hand-written, so it can drift from "The parts" table (a part in
  the table but not in the picture, or a Reads/Writes arrow that doesn't match).
- Idea: `scripts/diagram.py` (stdlib) reads the parts table (Part, Reads, Writes) and writes the
  Mermaid block itself: one box per part, one cylinder per DATABASE.md item, arrows from Reads and
  Writes. The agent only edits the table. `check_database.py` (or a sibling check) fails when the
  diagram block doesn't match what the script would produce. Structure over instructions.
- Done when: script + tests on a sample ARCHITECTURE.md, including a drifted one that fails.

### [x] S3. Pick one explanation pattern per picture
- Idea: before drawing, name the question the picture answers and pick one pattern: **structure**
  (what is it made of), **flow** (how does it work), **comparison** (X vs Y) or **metaphor** (the
  same thing in everyday terms). Use comparison for the "two shapes" in architecture step 2 (same
  boxes in the same order, the difference marked), and offer a metaphor in the writer's sign-off
  summary for a non-technical customer.
- Where: `skills/architecture/SKILL.md`, `agents/writer.md`.

### [x] S4. Diagram quality limits, checked by code
- Idea: limits a reader can take in at once: 3-8 boxes (we already cap at 8), box labels of 1-4
  words with detail moved to the table, at most two highlighted boxes, 3-7 walk-through steps.
- Built: at most 8 parts and 12 boxes in all, part names of at most 4 words, 3-7 steps. Skipped
  "two highlighted boxes": the generated diagram highlights nothing.
- Done when: the check from S2 also enforces these and names the line to fix.

### [x] S5. Who does what: swimlanes in CONTEXT.md
- Idea: the grill stage draws the customer's business process as a flowchart with one lane per
  role (Mermaid subgraphs). The lanes become the "who owns it?" answers in DATABASE.md, so data
  ownership comes from the process the customer already recognises. Every decision box has two
  ways out.
- Where: `skills/grill/SKILL.md`, `skills/data-foundation/SKILL.md`.

### [x] S6. Error messages name the line and the fix
- Idea: when a drawing fails, Sketchy names the line to fix so the agent can repair it in one go.
  Make `check_database.py` (and S2/S4 checks) print `file:line: problem -> what to do` for every
  failure, never just "FAIL".
- Done when: tests assert the file:line and fix text for each kind of failure.

### [x] S7. Corrections point at named boxes
- Idea: Sketchy lets a reader mark up the drawing and send it back. Our version, text only: every
  box in the sign-off diagram shows a short id, and the writer's sign-off summary asks "which box or
  step is wrong, and what should it say?". Corrections come back tied to a part, so the loop in
  architecture step 6 changes the right row.
- Where: `templates/ARCHITECTURE.md`, `agents/writer.md`, `templates/questionnaire.md`.

## Not borrowing (and why)

- AgentKit's 100+ skill breadth: we stay small and Python-focused.
- Anything needing Node, the `ak` CLI or the Sketchy MCP server: breaks the stdlib-only rule.
- AgentKit's usage/self-improve recorder: sends session events to an outside tool.
- AgentKit's context-size firewall hook: clever but large; not needed at our size.
- Sketchy's packs (circuits, labs, kitchens, maps, molecules, photo labelling, phone screens):
  outside a Python data factory.
- Sketchy's PNG/SVG/Excalidraw export and themes: Mermaid in Markdown is enough for sign-off.

## Credit (add to README.md "Credits" when an item lands)

- "Resume after compaction, read-time secret blocking, the agent status format and signed decisions
  staying signed were inspired by AgentKit Engineer (agentkit.best); rewritten in our own words."
- "ddkbs, Sketchy (MIT): step-by-step walk-throughs, 'the agent says what, the tool draws where',
  explanation patterns and diagram limits; rewritten in our own words, no code used."
