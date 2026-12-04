---
name: debug
description: Find and fix a bug at its root - build a fast red command first, minimise, rank falsifiable guesses, probe one variable at a time, fix where it first went wrong, lock it with a regression test; after two failed fixes, attack the shared premise. Use for /debug or a stuck ticket.
disable-model-invocation: true
---

# Debug

No theory before a loop. Reading code to guess is the classic failure.

## 1. Build the loop (spend most of the effort here)
One command that goes **red on the exact symptom**, is deterministic, runs in seconds, and you can
run yourself. Options, roughly in order: a failing pytest at a seam that reaches the bug; a curl or
httpx script against the dev server; a CLI run on a fixture diffed against known-good output;
replaying a captured request; a throwaway harness calling one function; a hypothesis property test;
`git bisect run` with a script; old vs new side by side.
Make it sharp (assert the exact symptom), fast (narrow it), and deterministic (freeze time, seed
randomness, fixed data). Flaky? Loop it 100 times until it fails reliably.
Can't build one? Stop: list what you tried and ask for what's missing (access, a redacted sample).
Done when you show the command and its red output.

Redact secrets in everything you paste.

## 2. Minimise
Remove inputs, steps, config one at a time, rerunning each time. Done when every remaining piece
matters.

## 3. Guess, ranked
3-5 falsifiable guesses: "if X is the cause, changing Y fixes it and Z makes it worse". Take the
probe that rules out the most first.

## 4. Probe
One variable per probe; each probe tests one prediction. pdb or a REPL beats logs; targeted logs at
boundaries beat logging everything. Tag temporary logs `[DEBUG-<id>]`. When evidence refutes a
guess, undo what it motivated.

## 5. Fix at the root
The root is the first place the system did something wrong. Is the triggering state legitimate? Yes
→ handle it where it broke. No → find what produced it. Guards, retries, swallowed exceptions and
clamps that hide it are not fixes. Fix the pattern everywhere it appears (grep), not one instance.
Commit the red regression test first, then the fix; rerun the original loop.
If the cause took a deep dig, propose a cheap always-on signal (an assert, a log line) that would
have shown it at once.

## Attack the premise
Two or more fixes that share one assumption failed the same check? Stop fixing. Write the assumption
as one sentence. Find an observation that would differ if it were false, and make it. No next fix
until the premise is tested.

## 6. Clean up
Original loop green; regression test in place (or the missing seam reported); `grep -rn "DEBUG-"`
empty; throwaway scripts deleted; the true cause in the commit message. Record the mistake:
`mistakes.py add <key> "<cause>"`.

Report: broken / root cause / fix / red-then-green output.
