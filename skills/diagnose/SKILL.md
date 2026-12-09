---
name: diagnose
description: Diagnosis of errors of a ppp solution in the tenant - a failing flow run, wrong data, an app that misbehaves, a report that shows empty or wrong values, an import that is rejected. Use when the user reports a flow, app, list, report or import that is broken, failing, wrong or slow.
metadata:
  origin: "mattpocock/skills@49dd158 skills/engineering/diagnosing-bugs; MIT; adapted to exports, wdl_sim and cards, see THIRD_PARTY.md"
---

# Diagnosis

No flow runs here, so the whole skill is getting a **feedback loop** that runs here: a local run that goes **red** on exactly the symptom the user reported. Until it is green, further wishes of the user come after, unless the user wants them first.

## 1. What is already here, then evidence from the tenant
In a connected project (`ppp check` names it) start with `ppp tenant`, after a rejected import with `--log`: versions against the project, flows that are off, connection references without a connection or with a broken one, the error texts of the import record. For a flow, `ppp runs <flow>` lists its runs with status, code and error text. `ppp export --compare` lists the files in which the tenant differs from `solution/` and changes nothing; it replaces the card for a fresh solution export below. List data and what a single action took and returned stay exports by card.

Then what needs no tenant step: the error message the user reported, the definition in `solution/` (`ppp inventory <flow>`, search for the action and expression the message names), the list schema and earlier exports in `inputs/`. When message and definition explain the error, go straight to the feedback loop.

When an app misbehaves and a walk is possible (skill app-walk), reproduce the user's steps with `ppp walk <file> --diagnose` before asking: it records the errors behind the app's message per step.

For a Power BI report load the skill power-bi first. The evidence there: the user's screenshot of the page with its slicers and the Filters pane open, `ppp pbi check`, and `ppp pbi show <measure>` for each measure the visual shows. When Desktop is right and the Service is wrong, the Service side is evidence too: the reader's slicer and filter selection (a card: Reset to default; rows that come back point to their own state), a bookmark, their role, the last refresh and the published version.

When neither the report nor `ppp runs` carries a platform error text (an app shows only its own message such as "write failed"; a run ended `Succeeded`), the first card asks for the run as an export into `exchange/` (Run history › the run › Download): you read the failed action there yourself. Where no download is offered, it asks for the error message of the first failed action as text: the red action › its error.

Ask for further evidence only when a concrete question remains that only the tenant answers, and then for exports, not readings: the failed run (Run history › the run › Download, or Monitor export) for the inputs and outputs of an action, the affected list ("Export › CSV with schema") for data, the import message as text, a fresh solution export when the definition may differ from `solution/`. One tenant-step card names exactly what to export, where it goes (`exchange/`, or `inputs/` for data) and which question it answers. Personal data in these exports may be read.

Done when the symptom is captured: the error message, a wrong value or a failed action with its inputs, from the user's report or an export.

## 2. Feedback loop
Build one command that reproduces the symptom here, in this order:
1. `ppp verify --all` and `ppp canvas` when the error is a save or import error (InvalidTemplate, nesting, a missing reference); for a report that Desktop does not open, `ppp pbi check`.
2. For an app: a walk with an `expect` on the wrong value (skill app-walk).
3. A simulation with `wdl_sim` in `tests/` (`ppp run tests/<test>.py`): the exported flow, the trigger input and the list data of the run.
4. For a report: a test query that evaluates the visual's measures at its grain under the reader's filters (skill power-bi, `references/value-tests.md`; PBI-20261202-WIN-01); the user runs it in Desktop by card.
5. A reference calculation in Python for business logic, compared with the values from the export.

Done when the command (for a report, the test query) has run and goes red on the user's symptom, not on a neighbouring one. Without such a command, say so, list what you tried and which export would close the gap.

## 3. Hypotheses
Write 3–5 ranked hypotheses, each falsifiable: "If X is the cause, changing Y makes the error disappear." Every state in the evidence that could produce the symptom (a slicer at 0, a filter, an empty column in an export) stays on the list, beyond five if need be, until the loop or a definition rules it out (`ppp pbi show`: nothing uses it); plausibility rules out none. Show them to the user before testing; they often know which one it is.

## 4. Test and fix
Change one thing at a time and rerun the loop. The fix becomes a package (skill package) or, if the user prefers a small fix by hand in the tenant, a card with the exact change plus a note in `STATE.md` under "Manual changes in the tenant". Keep the loop as a regression test in `tests/` when it is cheap to keep.

Done when the loop is green, the cause is named in the commit message, the fix is either packed or noted, and a cause in platform behaviour you did not know has a lesson proposal (`ppp new lesson`).
