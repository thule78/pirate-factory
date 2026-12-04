# <Project name>

<One sentence: what this software does and for whom.>

Read before work: `DATABASE.md` (what the data means, who owns and sees it),
`ARCHITECTURE.md` (the parts), `CONTEXT.md` (words to use), `docs/adr/` (decisions not to undo).

## Factory
- paths: src, tests
- test: pytest -q && python3 tools/check_database.py
- typecheck: mypy src

## Stack
Python 3.12+, FastAPI, SQLAlchemy 2, pydantic v2, Postgres, pytest.

## Rules
<!-- Added by the learn step when a mistake happens twice. Prefer a test, lint or hook over a line here.
     This file stays under 100 lines: a hook blocks anything longer. -->
