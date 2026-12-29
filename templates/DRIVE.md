# Driving <Project name>

How an agent runs the real app and uses it like a user. Read only the features your change touches.
A ticket that changes how a feature is reached or behaves updates its entry in the same commit.

## Run
- isolate: <how to use a throwaway data folder, database or port, never the user's own data>
- start: <exact command from an empty data folder, migrations and sample data included>
- ready: <what shows it is usable, not just started; for a command-line tool: `<app> --help` exits 0>
- stop: <how to stop what you started, by its process id; keep the evidence>
- sample data: <realistic data to use: real shapes and spellings, private values replaced>
- never: <what must not run here: paid calls, emails, live services, and what stands in for them>

## Features

### <feature, in the user's words>
- reach: <every command, page or route that leads to it>
- drive: <exact steps; for a web page, Playwright with labels or test ids, not coordinates>
- proves it: <what the user sees AND what changed: the file, the row, the message>
- traps: <what looks like success but isn't, or none>
