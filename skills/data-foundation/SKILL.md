---
name: data-foundation
description: Audit every table, document and metric with the four data questions (who owns it, what it looked like on the day, what it means in one definition, who may see it), write DATABASE.md for the customer to sign off, and back each answer with code the checker can verify. Pirate-factory stage 2.
disable-model-invocation: true
---

# Data foundation

Data comes first: get its shape and meaning right and the code that follows becomes obvious. Each
question below prevents one known failure.

| # | Question | Failure it prevents | What backs the answer |
|---|---|---|---|
| 1 | Who owns it? | a renamed column silently breaks everything downstream | a named person + a pydantic contract tested where data enters |
| 2 | What did it look like on the day? | a model that "saw the future" because old rows were overwritten | versioned history (SCD2) keyed to **arrival time** |
| 3 | What does it mean, in one definition? | three different counts of "active customers" | one function computes it; nothing else does |
| 4 | Who is allowed to see it? | private records leaked to the wrong people | classification + access policy kept in the contract |

## 1. Find the things
List every thing the software must keep: from the grill, `CONTEXT.md`, existing models
(`__tablename__`), imports, spreadsheets the customer uses. Kinds: `table`, `document`, `metric`.
Done when the user agrees the list is complete.

## 2. Ask the four questions per thing
In plain words, to the user, or through a questionnaire when only the customer knows (see
`../grill/SKILL.md` section 4). Plain versions:
1. "Who in your company decides what this is and when it changes?" Needs a **named** person.
   Start from the CONTEXT.md process: the lane that creates or changes the thing is the first
   candidate; ask for the named person in that role. A thing two lanes change needs one owner.
2. "Will you ever need to see what this looked like on an earlier date?" Yes → `history: scd2`.
   No → `history: none: <why>`. Money, status, prices and anything a report or model learns from: yes.
3. "In one sentence, what is a ___?" If two people give two answers, stop and settle one. Different
   meanings get different names.
4. "Who may see it? Is any part private?" Pick `public | internal | confidential | restricted`;
   list roles and which fields each sees.

## 3. Write DATABASE.md
From `${CLAUDE_PLUGIN_ROOT}/templates/DATABASE.md`, one `## <name>` block per thing, names exactly as
in CONTEXT.md. `means` and `who can see` in the customer's words. `on the day` is a real dated example.

## 4. Back it with code (brief the builder)
One ticket, before any feature ticket, builds what the checker verifies:
- **Contract:** a pydantic model per thing at the edge where data enters (API, import, form).
  A test feeds it a renamed or missing field and expects a clear error.
- **History (scd2):** columns `valid_from`, `valid_to`, `arrived_at`. Updates close the old row and
  insert a new one; never overwrite. A test asks "as of day D" and gets only rows that had
  **arrived** by D, even if their business date is earlier.
- **Metric:** one function in one module. A test pins its value on a fixed fixture.
- **Access:** a policy constant next to the contract, e.g. `ACCESS = {"support": ["name", "city"]}`,
  and one function that filters a record for a role. A test checks each role sees only its fields.

`python3 tools/check_database.py` must pass: every block answers all four, every `path::Name`
exists, every scd2 contract carries the three columns, every table in code has a block.

## 5. Sign-off
Give the user a plain summary for the customer: one line per thing ("Customer: a company that paid
in the last 90 days; Anna decides; we keep its history; Sales and Finance see everything"). The
customer confirms, or corrections loop back to step 2. Record the sign-off date at the top of
DATABASE.md. This is gate G2.
