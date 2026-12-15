# New parts without the designer

ppp writes a new environment variable, connection reference or flow into `solution/<UniqueName>/` itself; it reaches the tenant with the next package (user, 2026-12-15). Status per statement: **[B]** proven, **[O]** open. The forms follow those the tenant took in the pac test: a variable with its value, a reference bound to a connection, a flow with a connector action that the designer then opened and saved [B]. Three differ and are not observed yet [O]: a new flow comes off, a variable may lack a default, a reference arrives without a connection.

## What stays a scaffold
- The first trigger or action of a connector no flow of the project has yet, and an action of a kind no flow holds (another operation): a scaffold card as in step 2, or computer use; then the export. From then on that flow is the template.
- An empty app, a variable of another type than Text (number, Boolean, JSON, data source, secret) [O].
- Deleting or removing a part stays with the user, as before.

## The commands
- With a transfer solution `ppp add` writes into it, the package solution; `--solution <Main>` writes into the main solution, where new components belong first ([solutions.md](solutions.md)).
- `ppp add variable <Name> [--display "<text>"] [--default "<value>"]`: a Text variable. The publisher's prefix, in its spelling, comes before the name unless it starts with it; the name follows [cards.md](cards.md), "Names" (`ppp add variable ABC_SiteUrl` gives `<publisher prefix>_ABC_SiteUrl`). No secret as default.
- `ppp add reference <Name> --connector shared_<connector>`: only a connector a reference or flow of the project uses (otherwise refused: scaffold first). After the import it has no connection yet.
- `ppp add flow <Name>`: a manual trigger and one Compose, off. Build it in the JSON as in step 3 (`ppp inventory` on the template flow first):
  - a connector trigger or action as a copy of one a flow of the project has, with the same `host` (`apiId`, `operationId`); only the parameters are yours;
  - under `properties.connectionReferences` the entry as in the template flow, with `connectionReferenceLogicalName` of the reference (an existing one or the one `ppp add reference` printed);
  - a variable as a parameter of the definition with `"metadata": {"schemaName": "<schema>"}`, read as `@parameters('<parameter name>')`, as a flow of the project shows it.
- Then step 4: `ppp verify` lists the new parts under C1 and checks them in C16 (template, references and variables present, `.data.xml` and root component of a flow). A C16 error is fixed before `ppp pack`; what a flow had in its last export C16 does not report. With `--allowed`, name `Other/Customizations.xml` after `ppp add reference`.

## Values of the variables
- They stand in `environments/<alias>.json › environmentVariables` (`{"<schema>": "<value>"}`), written with the file tool after the user named them on a card (user, 2026-12-15: no CSV). Offline: `<alias>` names the environment the user imports into; the file may hold only the values. No secret, key or password there; `ppp variables` warns when the file holds a value for a variable of type Secret.
- `ppp variables [--environment <alias>]` prints each variable with its value as text, for entering it: on the card after the import (Solutions › solution › Environment variables › the variable › Current value), in the import dialog of an offline import, or by computer use. It names the variables without a value.
- A move into test or production takes the values of `environments/<target>.json` as before ([connected-move.md](connected-move.md)).

## After the import
- Connected: `ppp import` names `WARNING connection references without a connection`. One card for the rest, or computer use: per new reference a connection (an existing one the user names, or the user signs in to a new one), the current values from `ppp variables`, then switch on the new flows and those that use a new reference. Then `ppp export` as always.
- Offline: the import dialog asks for the connections and can take the values; the card after it names the flows to switch on.
- Whether a new flow stays off without its connection, or the import refuses it, is not observed: the flow comes off on purpose [O].
- Test the new flow as any changed flow (step 7); `ppp runs <flow>` in a connected project.
