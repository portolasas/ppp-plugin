# Pages for the reader: brief, figures, accessibility, variants

Status per statement as in SKILL.md. The brand theme gives the look ([design.md](design.md)); what a page says, and in which order, comes from its reader. These rules hold with any brand and without bi-designer.

## Brief before visuals
- Before the first visual of a new page, one card settles who reads it, on which screen (device, fit mode) and what they decide or do next; "Without a brief" is one of its answers. A meeting and the investigation of records get a page each: the meeting page shows the key result, its trust status (data state as in [time.md](time.md), period complete or not) and the next step without hover; the evidence lies one click away [B, pages confirmed in Desktop, no test with readers] (PBI-20261201-WIN-06).
- On the same card a wireframe from top to bottom: each block with a typical value and its state without data. Once confirmed it goes under Pages in the README of `components/power-bi/` (mode quick: the request in `CHANGE.md`), before the first PBIR edit.
- Then each visual by what the reader should see (table in [design.md](design.md)); exact values the reader compares or copies go into a table.

## Figures that explain themselves
- A figure states direction, unit, baseline and condition without help, e.g. "+3 pp against the current rate if the open items count as done". An effect computed under a condition is labelled as such, apart from observed changes [B] (PBI-20261201-WIN-08).
- A share shows its denominator: the evaluated total above the bar, the exclusive outcomes labelled on their segments, what was left out beside it as "not evaluated" with unit and reason. The parts add up to the total on the page (6 as planned + 2 unplanned + 2 other = 10 evaluated); counts in another unit (source rows against items) go elsewhere [B] (PBI-20261201-WIN-12).
- Unavailable is not zero: a figure withheld for missing or conflicting inputs stays BLANK ([m-and-dax.md](m-and-dax.md)) and shows its reason in its place, from a text measure ("not evaluated: capacity missing"); a zero appears only where the value is zero ([visual-recipes.md](visual-recipes.md) › Behaviour) [B] (PBI-20261201-WIN-05, PBI-20261201-WIN-08).
- A verdict needs a threshold the user approved: colours for good and bad, and judging words in a title, only with it (Model in the README, beside the measure); otherwise a neutral colour and a title that says what is measured ("agreement with the plan", not "output") [B] (PBI-20261201-WIN-06, PBI-20261201-WIN-12).
- The view for corrections lists the identifiers needed to act on a record, nothing more [B] (PBI-20261201-WIN-08).

## Accessibility
- Alt text: Format › General › Alt Text, at most 250 characters. A screen reader announces title and type already, so the text carries the message the reader should take away; a message that names values comes from a measure (conditional formatting, fx), since static text goes stale with the data [D].
- Tab order: View › Selection › Tab order; it follows the wireframe from top to bottom. Clicking the number of a decorative shape or image takes it out of the tab order [D].

## A change of look: variants on one card
When the user asks for a change of look by taste ("lighter", "slimmer"), for another kind of control or chart, or takes a change of look back, show two or three variants on one card instead of one round per change. [B] in two sessions (12.2026): eight rounds of colour for four markers; italic, Deneb and back to standard; buttons and back to the dropdown; spacing taken back.
1. Put the variants side by side on a temporary page `Variants` with the report's background: copies of the visual, each under a text box with its letter and difference, and the current state as "As now". Each value is a theme colour or a token of bi-designer.
2. One round trip in Desktop, then a decision card: the variants, your recommendation first, "As now", "Other – I describe it".
3. Apply the choice on its page and delete the temporary page in the same edit; `ppp pbi check`; commit, so that a later "back" is one revert.

A user who names a value (a token, a size) gets it directly. A page added and removed by hand in PBIR: [O].
