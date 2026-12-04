---
name: delusional
description: Rewrite a timid goal or prompt into an order-of-magnitude target on the same axis (10-100x faster, half the code deleted, every past bug turned into a check, every invariant proven), locked to what must not break and how success is measured. Returns the rewritten prompt and stops.
disable-model-invocation: true
argument-hint: "[prompt or goal; default the latest request]"
---

# Delusional

A small target gets a small tweak. A target the current design can't reach forces a better design.
Landing a third of the way to 100x beats hitting a 20% goal, as long as nothing breaks and the result
is measured. Idea credited to Lauren Tan (@poteto), "your prompts should feel a little delusional".

**Input:** the text after the command; else the user's latest request; else ask for it in one line.

## 1. Measure first
In a repo, get the real baseline before multiplying it: time the slow path, count lines or
dependencies, count past fix commits (`git log --oneline | grep -ci fix`), list the invariants. A
delusional target needs a real number.

## 2. Decline when it doesn't fit
A tiny bug fix, a standard security setting, or a fixed protocol has one right answer. Say the plain
fix is best and stop.

## 3. Pick the move
Stay on the prompt's own axis: a speed ask gets a speed target, never new features.

| Move | Turns | Into |
|---|---|---|
| Multiply | "make it faster / cheaper / smaller" | 10x-100x on the metric that matters |
| Halve | "clean it up", "simplify" | 50%+ of code, config, deps or steps deleted, behaviour unchanged |
| Every | "add a test for this bug" | every past bug from git history as a permanent check |
| Prove | "check the edge cases" | every implicit rule proven, or broken by a counterexample |

## 4. Anchor it
- **Can't break:** the behaviour, contract or test suite that must hold exactly. Bigger target,
  stronger pull to cheat: name it precisely.
- **Proven by:** the benchmark, diff stat, test run or checker output that settles it.
- **Honest floor:** if a real limit stops the run first, it reports the measured limit and what it
  gained. It never quietly lowers the target.

Only numbers, "every", "all", "zero" or a proof. "Much better", "robust", "world-class" don't count.

## Reply
1. One line each: what the original settles for, the move, the new target, can't-break, proven-by.
2. The rewritten prompt in one fenced block, in the user's voice, with baseline, target, can't-break,
   proof and the honest-floor clause.
3. One line offering to run it. Wait for a yes.
