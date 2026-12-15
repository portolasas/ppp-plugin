# Connected project: ppp exports and imports

A project is **connected** when `project.json` names an `environment`: `ppp` then exports, imports and reads the result via pac. Status per statement: [solutions.md](solutions.md). Drift, a failed import, pac failing, a restore: [connected-trouble.md](connected-trouble.md). A new solution, the transfer solution's members: [connected-create.md](connected-create.md). A move: [connected-move.md](connected-move.md).

## What changes in the package cycle
`ppp export` replaces the user's export at the start of every package, after the scaffold of step 2 and after step 6 (the next base). `ppp import` replaces the import of step 6; a card if it asks.

## Export
`ppp export` fetches the package solution, unpacks and commits it as "Export <name> <version>". The online version rises by an import; in mode large `ppp import --environment <target> --raise-version` raises the main solution's ([connected-move.md](connected-move.md)).
- Lines with `M`, `D` or `??` are manual tenant changes (the diff shows them), now in the working copy: compare with the notes in `STATE.md`, remove those settled.
- Mode large with a transfer solution: it, as `ppp pack`. The main solution comes with `ppp export --solution <Name>`: at intake, after a scaffold created in it, and when the user asks.
- Refusals: see "Refusals" in [connected-trouble.md](connected-trouble.md).

Done when it reports a commit or "Same content as the last commit."

## Import
`ppp import` takes the newest `ppp pack` package. A call that reaches the drift check exports anew (`CONFIRM FIRST` too). Refusals: see "Refusals" in [connected-trouble.md](connected-trouble.md). Act on the first word of the answer:

| Answer | What happened | You |
|---|---|---|
| `IMPORTED:` | Package online, job ended; below record, switches, bindings. Failures in the record are a `WARNING` line. The record's "The original workflow definition has been deactivated and replaced." is normal per replaced flow: do not show it, no card. `Import record: not readable yet` is no deviation (`ppp tenant --log` shows it later). A flow that is on is no deviation either, also when the import switched it on (`On since this import`): no card, no diagnosis | Report these lines; clear each `WARNING` or card it. Then one card for what stays by hand (changed flows saved in the designer, critical scenarios), then `ppp export` |
| `CONFIRM FIRST` | Nothing imported; a card is due | Show its tenant-step card ("Import", "Not now"); after "Import" the command its line ends with, `--confirmed <code>` included. `CHANGED:`: the state moved on since the card; show the new one |
| `DRIFT:` | Nothing imported; the tenant differs from the base | Show the files and lines; card: take the changes over (recommended) or overwrite them (`--accept-drift`, then `CONFIRM FIRST`); see "Drift" in [connected-trouble.md](connected-trouble.md) |
| `RUNNING:` | The server still imports or does not show it yet (queue, long upload) or the version is online but the job has not ended (then record and switches are not final yet). pac was ended on purpose; the server imports on without it | Wait the "Usual here: about … from the start of an import to IMPORTED" it names, then the same command: it waits, starts no second import |
| `FAILED:` | Rejected (reason from pac or this import's job) | "Failed import" in [connected-trouble.md](connected-trouble.md) |
| `ERROR:` | A check refused, or pac did not get through; `… did not reach <alias>`: nothing was handed over or the server never showed it, nothing is used up | "Refusals" and "When pac does not get through" in [connected-trouble.md](connected-trouble.md) |

- **After `IMPORTED`** `ppp pack` and `ppp import` refuse until `ppp export` ran (or `ppp unpack` of an export of that version; not `--compare`, `--no-commit`).
- **Waiting**: `--wait <seconds>` (default 100; `--wait 540` only with the terminal tool's time limit above it, at most 10 minutes). A call the terminal ends goes on with the same command.
- **One at a time**: `Another call of ppp runs in this project`: wait for it; never two calls against the tenant at once.

Done when `ppp export` after `IMPORTED` reports "Same content as the last commit." or an explicable diff.

## Backup
Before each import the tenant's state is saved as `exchange/tenant/<Name>/before_<version>.zip` until the next import (`imports.jsonl` logs imports). `ppp archive` leaves `exchange/tenant/` alone when it tidies `exchange/`. Back: "Restore" in [connected-trouble.md](connected-trouble.md).

## Reading the tenant
`ppp tenant`, `ppp connect` show "Usual here: export about …, import about … (a whole ppp import up to IMPORTED, checks and backup included)"; `ppp tenant` also shows versions against the project, flows that are off, references without or with a broken connection. `--log` adds the last import's record, `--values` variable values (on request), `--write` saves bindings and switches in `environments/<alias>.json`.

`ppp runs [<flow>] [--hours <n>] [--failed]`: runs of the project's flows with the error text of a failed one; read it before a card asks for a run's status or error ([connected-trouble.md](connected-trouble.md), "Flow runs").

## Setting the connection
- **Offline, and the user asks ppp to export, import or create itself**: a card connects with the intake's questions (environment, role, card before an import); answers "Connect for good (recommended)", "Only this time", "Stay offline". Only this time: `ppp connect "<name>" --role <role> --once`, then `ppp connect --off`. Else it stays connected; `--off` has its own card (15.12.).
- `ppp connect "<environment name>" --role <development|test|production> --imports <card|auto|never>` finds the environment by its exact display name (similar names are suggested) and writes its address into `environments/<alias>.json`; without a name it refreshes; `--off`: offline. Its line on the publisher: [connected-create.md](connected-create.md), "Create a solution".
- An environment of role `test` or `production` can be the target of a move: `ppp connect "<name>" --role <test|production> --target` connects a second one and leaves `project.json` as it is: [connected-move.md](connected-move.md).
- pac does not name an environment's role: the first `ppp connect` needs `--role`, then the file's role counts.
- The role says what an environment is for; `--imports` what ppp may do there, the user's choice: `card` (before every import; the default for every role), `auto` (a card only on drift, the first import and a new solution) or `never` (ppp only reads). Working directly in a production environment such as Citizen Developments is the user's free choice. Against the default: name the risk once, set it, record it with `ppp new decision`, ask no more.
- `imports` alone sets the card before an import, whatever the role.
- Addresses and IDs stay in `environments/`, out of lessons, skills, chat.

## What stays with the user
- Without chosen [computer use](computer-use.md): scaffolds (an empty first solution excepted: `ppp import --create` builds it after a card), removing members of the transfer solution (ppp adds them: `ppp members`), the cards after an import, switching flows, connections, "paste code", publishing an app, deleting.
- A governance process of the company for production stays the user's to follow, when they want it (golive).

The tenant is reached through `ppp connect`, `export`, `import`, `tenant`, `runs` and `members`: with checks, backup and record. pac on files (`solution pack`, `unpack`, `create-settings`, `canvas pack`/`unpack`, `help`) is free. Where hooks run, pac against the tenant is refused; where they do not, nothing stops it, so it is the rule here; pac quoted in a text (a commit message, a here-string) passes unless the shell runs that text (`bash -c`, `$( )`). `pacDirect allow` is the user's choice: `ppp connect --pac-direct allow`, after its card. The rest goes to the user on a card.
