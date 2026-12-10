---
name: grill
description: Interview the user (or their customer) until the goal is clear, in rounds of numbered questions each with a recommended answer; or write a questionnaire for someone who isn't here. Pirate-factory stage 1.
disable-model-invocation: true
---

# Grill

Goal: you and the user share one picture of what to build and why, with nothing silently assumed.

## 1. Restate
Before any question, write in your own words: the user's goal, the problem underneath it, and the
smallest thing that would solve it. If they correct you, restate again.

## 2. Look things up yourself
Facts are your job; decisions are the user's. Never ask what the code, the docs, `docs/wiki/` or a
`researcher` can answer. Send a researcher for anything that needs more than a few reads.

## 3. Ask in rounds
The open decisions form a tree: each answer opens new questions. The **frontier** is every decision
whose parent is settled. Each round, ask the whole frontier, numbered, most important first:

```
Q1 - <short title>: <question, with options if there are any>
   → Recommended: <your answer and the reason in one line>
```

Then wait. A question that depends on an unanswered one waits for a later round. Keep each question
to one idea, in plain words. Ask about the **data** early: what things the customer keeps track of,
who decides what each one means, whether its past matters, who may see it. Those answers feed stage 2.

While grilling, keep the words straight: when the user uses two words for one thing, or one word for
two things, ask which they mean and write the chosen word in `CONTEXT.md` (format below) right away.
Invent an edge case to test a rule ("a customer pays, then refunds: still active?"). If something they
say contradicts the code, say so.

Draw **who does what** as you learn it: the customer's process today, as a flowchart with one lane
per role (a Mermaid `subgraph` each), steps as boxes, every decision with two ways out (yes / no).
Show it back each round; a customer spots a wrong lane faster than a wrong sentence. The lanes
become the owners in stage 2.

Done when the frontier is empty and the user confirms the restated goal.

## 4. Questionnaire (when only someone else knows)
If answers must come from a person who isn't here (usually the customer), write
`docs/questionnaires/<slug>.md` from `${CLAUDE_PLUGIN_ROOT}/templates/questionnaire.md`. First settle
two things with the user: who receives it (role, how technical), and the list of facts needed back.
One question per fact, plain words, no jargon. Done when every needed fact has a question. When the
answers come back, the user pastes them; continue the rounds from there.

## CONTEXT.md format
````
# <Project>
<one or two sentences: what this domain is>

## Language
**Customer**: a company that has paid us at least once.
_Avoid_: client, account

## Process
```mermaid
flowchart LR
  subgraph sales[Sales person]
    take[Take order] --> paid{Paid up front?}
  end
  subgraph finance[Finance]
    invoice[Send invoice]
  end
  paid -- no --> invoice
  paid -- yes --> done([Ship])
```
````
Only words specific to this project; define what the thing **is**; pick one word and list the rest
under Avoid. No implementation detail.

## Push the goal (optional)
If the goal reads timid ("a bit faster", "clean it up"), offer `../delusional/SKILL.md` once. Skip it
for small fixes where the obvious fix is the best one.
