# ARCHITECTURE

<!--
Written for the customer to read and sign off. Plain words first, technical names in brackets.
Every part names the DATABASE.md items it reads or writes, using the same names.
-->

**Signed off:** <customer name>, <YYYY-MM-DD>  ·  **Based on DATABASE.md as of:** <YYYY-MM-DD>

## What it does
<2-3 sentences: who uses it, what they get.>

## The parts
<!--
The example rows show the shape; replace them. Id: short lowercase, shown on the diagram. Used by:
people or outside systems, "-" for none. Reads/Writes: exact DATABASE.md names, "-" for none.
Edit only this table; then draw the diagram: python3 tools/check_architecture.py --write
-->
| Id | Part | What it does, in plain words | Used by | Reads | Writes |
|---|---|---|---|---|---|
| web | Web page (FastAPI) | Sales people add and look up customers | Sales person | customer | customer |
| import | Nightly import (job) | Copies customers from the old system each night | - | - | customer |

## How data moves
<!-- Drawn from the parts table by check_architecture.py --write. Do not edit by hand. -->
```mermaid
flowchart LR
  sales_person(["Sales person"])
  web["web · Web page (FastAPI)"]
  import["import · Nightly import (job)"]
  customer[("customer")]
  sales_person --> web
  web <--> customer
  import --> customer
```

## Walk-through
<!--
Follow ONE record from where it enters, to where it is stored, to where it leaves: 3-7 steps, one
sentence each, in the customer's words. End each step with the diagram ids it touches.
Read these steps aloud at sign-off. Check with: python3 tools/check_architecture.py
-->
1. <A sales person types a new customer into the web page.> boxes: sales_person, web
2. <The web page checks the details and saves the customer.> boxes: web, customer
3. <Each night the import adds customers from the old system to the same list.> boxes: import, customer

## Where the edges are
<Each place data enters or leaves (forms, imports, other systems, exports). Each one checks data
against its contract here, and nowhere else.>

## Decisions that are hard to change
- <decision, the alternative we turned down, and why, in one or two sentences>

## Not in this version
- <what the customer might expect but we are deliberately not building now>
