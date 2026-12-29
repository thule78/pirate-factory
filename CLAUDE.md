# pirate-factory

A Claude Code plugin: a chief of staff (main session) runs a data-first Python software factory with
five staff agents. Self-contained: it never calls skills from other packs.

## Layout
- `skills/<name>/SKILL.md`: chief (entry) + 11 stage skills, linked as `../<name>/SKILL.md`.
- `agents/`: builder, validator, researcher, writer, learner.
- `hooks/`: resume_state, brief_staff, block_secrets (read + commit), size_guard, waste_report, edge_gate, merge_gate, guard_writes (read-only roles, 100-line cap,
  `PIRATE_LINE_CAP` env), stop_gate.
- `scripts/`: check_database.py, check_architecture.py (copied into each project), mistakes.py (ledger; `due` before G5),
  diff_size.py (G5 cap, `PIRATE_DIFF_CAP` env).
- `templates/`: project CLAUDE.md, DATABASE.md, ARCHITECTURE.md, DRIVE.md (→ `docs/drive.md`), questionnaire, ticket.

## Check
`python3 -m unittest discover -s tests` and `claude plugin validate .`

## Rules
- Skills and agents stay under 150 lines; CLAUDE.md/AGENTS.md under 100 (tests and a hook enforce).
- Never reference another pack's skill (tests/test_plugin.py::test_self_contained).
- Ideas borrowed from other packs are rewritten in our own words and credited in README.
- Scripts and hooks: Python stdlib only.
