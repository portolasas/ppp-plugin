---
name: clarify
description: Clarification of a ppp project's requirements in card rounds until nothing is assumed silently, then planning of the packages in ROADMAP.md; results in specs/, decisions/ and ROADMAP.md. Use after intake, when new material (a meeting transcript too) or a new requirement arrives, when a questionnaire for someone else is needed, when the specs are settled and the work has to be cut into packages, or when the plan changes.
metadata:
  origin: "mattpocock/skills@49dd158 skills/productivity/grilling, skills/productivity/to-questionnaire, skills/engineering/domain-modeling (decision criteria); MIT; adapted, see THIRD_PARTY.md"
---

# Clarification

Clarify until you and the user share one understanding of the solution. Map it as a **design tree**: every decision branches into the decisions that hang off it.

## Depth by mode (`project.json`)
- **small**: settle what the build needs; name your assumptions on one card and let the user correct them.
- **medium**: settle what the first packages need; the rest iteratively. Probe the data: which lists, which volumes, which exports exist.
- **large**: current state, concept, specification with success criteria, no contradictions. If the project plan provides Six Sigma, follow its DMAIC phases and keep the documents in `docs/six-sigma/`.

## Rounds
1. **Read the material.** Everything in `inputs/` and the exports. A presentation with a slide description beside it (`<name>.md`, section from `<!-- bippt:folienbeschreibung`) is read through that description, the PPTX only for what it does not say. A Power BI report is read as PBIP with `ppp pbi list`; for a `.pbix` a card asks the user to save it as PBIP (skill power-bi). `inputs/transcripts/` only through [references/transcripts.md](references/transcripts.md): a subagent reads the prepared parts, never this chat the transcript, and `speakers.md` holds names. Facts are your job: look them up in files and exports, never ask the user for something you can find. Set the row of each file you read to `evaluated` in `inputs/README.md`, adding a missing row; when material arrives later, read the rows that say `new`. Done when every row says `evaluated` and its facts are noted.
   - Material from a solution being replaced (a workbook, an old report): write down what it actually does, read from its formulas rather than its labels, which rules the owner keeps and which change on purpose. Its figures are evidence for the tests, not the specification (PBI-20261201-WIN-11).
2. **Borrow what proved itself.** `ppp catalog --module <module>` for each module of the project lists the building blocks the user marked as proven in other projects; `ppp catalog --show <number>` prints one. A match becomes an option on the card of the decision it answers, named with its project. Without a match go on silently.
3. **Ask the frontier.** The frontier is every decision whose prerequisites are settled. Ask the whole frontier in one turn, one card per question, the recommended answer first, worded so that accepting it settles the question. A question that depends on another open question waits for a later round.
4. **Challenge.** Check each answer for contradictions with earlier answers, gaps and hidden assumptions, and advise with a recommendation. A requirement the user confirmed stays confirmed.
5. **Write down at once.** Each settled capability goes into `specs/<capability>.md` (`ppp new spec "<capability>"`): requirements as SHALL, scenarios as WHEN/THEN with concrete values. The scenarios are the base for the critical tests later.
6. **Repeat** with the new frontier. New material (a meeting, an answer from a third party) goes to `inputs/`, a transcript to `inputs/transcripts/`, and starts a new round.

Done when the frontier is empty: every branch visited, every assumption confirmed on a card, every requirement in `specs/`.

## Decisions
Record a decision with `ppp new decision "<title>"` only when all three hold: hard to reverse, surprising without its context, and the result of a real trade-off. Context, decision, rejected alternatives, consequences. An accepted decision stays as written: a new decision replaces it, and the old one's status becomes "superseded by NNN".

## Questionnaire for a third party
When a decision needs knowledge only someone else has: ask the user who receives it and what is needed back, then write `docs/project/questionnaire-<slug>.md`: purpose, from and to, context in one paragraph, how to answer, questions grouped by theme, most important first, one idea per question with an answer line. The answers come back as material into `inputs/`.

## End of clarification
Stopping point of clarification: overwrite `STATE.md` (next step: prototype or planning), commit and push as the core rules say, then `ppp checkpoint --after clarify` and what it prints (in mode small no card: go on with planning below).

## Planning
The plan is `ROADMAP.md`: every package with number, goal and status (planned, active, done). It stays changeable; when it changes, plan again from here.

1. **Size by mode**: small, usually one package; medium, a few; large, a rough plan with sections, detailed plans per section when it begins.
2. **Order by dependency**: lists and setup flow first (SharePoint), then the flows that write, then the app and the flows it calls, then reports. Scaffolds the user creates in the tenant (an empty flow with its trigger and one action per connector, an empty app, the solution with its publisher, skill package step 2) belong to the first package that needs them.
3. **One package = one import the user can test.** It ends with critical scenarios the user can check in a few minutes. A package that would need a long test is two packages.
4. Each line: number (`001`, `002`, …), short name, goal in one sentence, status "planned".

Done when every requirement of `specs/` belongs to a package and every package has a goal the user can test.

Show the plan in the chat and confirm it with one decision card. It offers "Audit first" (skill audit): in mode large as the first option, in medium as the second, in small not at all. Then the stopping point of planning: overwrite `STATE.md` (next step: package 001 with the skill package), commit and push as the core rules say, then `ppp checkpoint --after plan` and what it prints (in mode small no card: go on with package 001).
