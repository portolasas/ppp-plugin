# M and DAX: errors and values only Desktop shows

`ppp pbi check` is static: names, structure and bindings. M and DAX run only in Desktop, so an error there shows after **Apply external changes** or a refresh, often as one failing table that takes every visual on it along. The checks below catch the known ones; the rest needs Desktop or a test query ([value-tests.md](value-tests.md)), with the expected values on a card.

## DAX
- A variable name takes a-z, A-Z, 0-9 and `_`, no digit first, no quotes or brackets, and is no reserved word; Microsoft forbids table names too [D], which Desktop accepted in a calculated table. [B] `Name` is one: `VAR Name = COALESCE(…)` in a calculated table gave "incorrect syntax for Name" in Desktop, and every page on that table failed. [B] Microsoft publishes no list of the words: a descriptive name (`MaterialName`, `__Basis`) avoids the question. `ppp pbi check` M6.
- `DIVIDE` returns BLANK when the denominator is 0, also a slicer value 0 or the substitute in `SELECTEDVALUE(…, 0)`. A table visual shows only rows where at least one measure is not BLANK, so its rows vanish while a card or a title still shows a value. Keep the ratio BLANK; when the rows must stay, add a hidden measure that is not BLANK for them, e.g. `IF(SELECTEDVALUE(Factor[Value]) = 0, COUNTROWS(Detail))`. Reproduce at the visual's grain with a test query before suspecting the import or access rights [B] (PBI-20261202-WIN-01).
- A ratio over several rows is the sum of the hits over the sum of the evaluated slots (`1/1` and `1/3` give `2/4`), never the mean of the row percentages [B] (PBI-20261201-WIN-11).
- A denominator or target maintained by hand (a capacity per site and year) lives in its own table at its own grain and is resolved once per reporting period; whether a period is complete is its own input, not read from the state of its rows. Missing or conflicting inputs leave the figure BLANK, and the page shows why ([pages.md](pages.md)) [B] (PBI-20261201-WIN-05). Metrics (scorecards) as the store for such inputs: [O] until effective dates, history, edit rights and refresh are tested in the Service.

## M
- The last step of `let` has no comma: `Step = …,` directly before `in` is a syntax error. [B] `ppp pbi check` M7.
- A shared helper declared `as table` that returns a record (`[Rows = …, Shifts = …]`) fails every query that uses it; when several queries fail together, check the return type of their shared helper first [B] (PBI-20261201-WIN-02).

## Row errors after a refresh
- Each click on **View errors** adds a query `'Fehler in <table>'` in a query group `'Abfragefehler: <time>'` (German Desktop; English `'Errors in …'`, `'Query Errors - …'` [O]), and the next save writes both into `expressions.tmdl` and `model.tmdl`: three clicks, three copies. Read them to find the table, then remove the expressions, their `queryGroup` declarations and their names in `PBI_QueryOrder` in the same edit as the fix [B] (PBI-20261110-MAC-01). `ppp pbi check` M5 warns.
- The errors often come from arithmetic on an empty value in a step after the last `Table.RemoveRowsWithErrors`: `Date.AddDays([Datum], 3 - Date.DayOfWeek([Datum], Day.Monday))` raises one for every row without a date. Guard the step with `if [Column] = null then null else …` [B] (PBI-20261110-MAC-01).
