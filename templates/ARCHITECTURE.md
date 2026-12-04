# ARCHITECTURE

<!--
Written for the customer to read and sign off. Plain words first, technical names in brackets.
Every part names the DATABASE.md items it reads or writes, using the same names.
-->

**Signed off:** <customer name>, <YYYY-MM-DD>  ·  **Based on DATABASE.md as of:** <YYYY-MM-DD>

## What it does
<2-3 sentences: who uses it, what they get.>

## The parts
| Part | What it does, in plain words | Reads | Writes |
|---|---|---|---|
| <Web page (FastAPI)> | <...> | <customer> | <-> |
| <Nightly import (job)> | <...> | <-> | <customer> |

## How data moves
```mermaid
flowchart LR
  user([Sales person]) --> web[Web page]
  web --> db[(Database)]
  import[Nightly import] --> db
```

## Where the edges are
<Each place data enters or leaves (forms, imports, other systems, exports). Each one checks data
against its contract here, and nowhere else.>

## Decisions that are hard to change
- <decision, the alternative we turned down, and why, in one or two sentences>

## Not in this version
- <what the customer might expect but we are deliberately not building now>
