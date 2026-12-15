# Tenant-step cards: names, language, what the solution already holds

Rules for the cards of step 2 (scaffold) and step 6 (import); they hold the same when ppp does the step by computer use ([computer-use.md](computer-use.md)). Status per statement: **[B]** observed in the tenant, **[U]** the user's decision or report. Source: the chats of a pilot on 15.12.2026 and the user's notes on them.

## Names
- Every component the user creates begins with the project prefix from `project.json` and an underscore: flows, also test and placeholder flows (`<PREFIX>_Import_Orders`), environment variables and connection references (ANFORDERUNGEN P5). The publisher prefix is not the project prefix; it belongs only to schema names ([solutions.md](solutions.md), "Publisher"). [U]
- For an environment variable or a connection reference the card gives the Display name `<PREFIX>_<Name>` and, for the Name field, the same text without the publisher prefix: the portal puts `<publisher prefix>_` in front by itself. A pasted schema name doubled the prefix [U]. After the export take the schema names from the export, not from the card: flows use them.

## Language of the portal
- Menu paths and names of actions and triggers on cards stay in English, as in the skills and the designer; do not translate them. German names on a card for an English portal sent the user searching [U]. Where a skill also names the German portal, give both.

## What the solution already holds
- Before a scaffold card run `ppp inventory` on the flows of the last export. An action a flow of the same solution already holds (run a script, send a mail, a request to SharePoint) is copied from there ([solutions.md](solutions.md); skill power-automate, rule 3); the card asks only for the trigger and for actions no flow of the solution holds. Flows outside the solution are not in the export. A card asked for four actions a flow of the same solution already held; asked why, the agent bound them itself and the tests passed [B].

## Switching flows on and off
- An import card does not ask to switch a flow off before the import; the on/off state does not follow the package anyway ([solutions.md](solutions.md), "Import checklist"). It names in one line the flows with an automatic trigger: once on, they run as soon as the trigger fires. [U]
- Placeholder flows of a scaffold: skill power-automate, [designer.md](../../power-automate/references/designer.md), "Scaffolds and placeholders".
