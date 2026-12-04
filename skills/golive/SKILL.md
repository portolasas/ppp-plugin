---
name: golive
description: Completion and operation of a ppp solution - full test, move to the test or production environment, go-live, hypercare and maintenance. Use in a ppp project when all planned packages are done, before a move to another environment, or after go-live when fixes come in.
---

# Go-live and operation

## 1. Full test
Until now only critical scenarios were tested. Now every scenario of `specs/` is tested once: a test plan in `tests/test-plan.md` (scenario, role, expected values, result), then one card per scenario or per group the user can run in one go. Deviations become packages (skill package) or diagnoses (diagnose).

Done when every scenario has a result and every deviation has a decision.

## 2. Move to test or production
Environments: citizen development, an own test environment, production. Production goes directly with ppp (a card before each import) or through a governance process of the company, as the user decides.
1. **IDs per environment** in `environments/<environment>.json`: site URLs, list IDs, connection references, values of environment variables. Nothing environment-specific stays fixed in a flow; a fixed site URL becomes an environment variable in a package first.
1a. **Office Scripts** (module office-scripts) are no part of the solution: before the import, a card puts the script library, the host workbook and every script into the target site, then the target's script ID goes into its environment variable (skill office-scripts, references/library.md, "Per environment"). Connected and offline alike.

**Connected project, target of role `test` or `production`:** the move is `ppp connect "<name>" --role <test|production> --target`, the bindings and values written into `environments/<environment>.json` after a card (a variable whose value must differ there gets it from the card; otherwise the value of the project's environment travels with the export), and `ppp import --environment <environment>` after a card: it moves the fresh export of the main solution with its version, in place of points 2 and 3. An app comes along only if it is in the main solution (the card of point 2 up to `ppp export`) and `--with-apps` is given; its follow-up card (point 3a) and the setup flow of point 3 stay by hand. Steps, answers and refusals: [../package/references/connected-move.md](../package/references/connected-move.md). Points 3a, 4 and 5 stay. Offline, or for any other target, points 2 and 3:

2. **Package with apps**: for the move the app comes into the solution (card: Solutions › main solution › Add existing › App), fresh export, `ppp unpack`, then `ppp pack --solution <main solution> --version <next> --with-apps --label <environment>`.
3. **Import card** for the target environment: connections, values of the environment variables from `environments/<environment>.json`, then the setup flow with phase Schema (and Daten, if start values are needed).
3a. **Follow-up card after the import of an app**, connected and offline alike: open the app in Studio in the target, (1) add its data sources, (2) add or refresh each flow it calls; then save, publish and share it.
4. Where the company has a governance process for production and the user follows it, ppp prepares the documents it asks for, the user submits them.
5. After the move, ask on a decision card whether the app stays in the main solution (every later package then needs `--with-apps` and carries the app from the last export, so changes in Studio must be exported first) or leaves it again; record the answer with `ppp new decision`.

## 3. Go-live and hypercare
Handbook and training ready (skill docs). During hypercare the user reports errors; diagnose with exports (diagnose). Small fixes the user makes by hand are noted in `STATE.md` and rebuilt in the next package; everything else is a package.

After hypercare ask on one decision card which building blocks proved themselves (a flow pattern, a screen, a part of the schema). For each one the user names: `ppp catalog --add <path under components/> --note "<one sentence: what it does, why it proved itself>"`, then commit. The next project finds them with `ppp catalog`.

## 4. Maintenance
Maintenance runs through the same package cycle. Before the first package after a longer break: a fresh export and `ppp unpack` (connected: `ppp export`), so that manual changes in the tenant show up in the diff.
