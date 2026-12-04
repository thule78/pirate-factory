# DATABASE

<!--
Every table, document and metric this software keeps gets one block.
Each block answers the four data-audit questions:
  1 Who owns it?               owner + a contract tested at the boundary
  2 What did it look like on the day?   history (scd2 = versioned by arrival time) + a dated example
  3 What does it mean, in one definition?  means + (for metrics) the ONE function that computes it
  4 Who is allowed to see it?  classification + who can see + the access policy kept with the data
Write `means` and `who can see` in the customer's words. Check with:
  python3 tools/check_database.py
-->

## customer
- kind: table
- owner: <named person and role, e.g. Anna (Sales ops)>
- contract: <path::Name, e.g. src/app/contracts/customer.py::Customer>
- history: <scd2 | none: why the past never matters>
- on the day: <dated example, e.g. as of 2026-12-04 {id: 1042, name: "Pho 24", status: active}>
- means: <one sentence the customer agrees with>
- classification: <public | internal | confidential | restricted>
- who can see: <roles and which fields, e.g. Sales and Finance all; Support name and city>
- access: <path::NAME, e.g. src/app/contracts/customer.py::ACCESS>

## active_customers
- kind: metric
- owner: <named person>
- contract: <path::Name of the data it is computed from>
- history: none: computed on read from customer history
- on the day: <dated value, e.g. 2026-12-04 = 312>
- means: <one sentence>
- metric: <path::function, the only place this number is computed>
- classification: <...>
- who can see: <...>
- access: <path::NAME, unless public>
