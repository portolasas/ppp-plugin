# M and DAX: errors only Desktop reports

`ppp pbi check` is static: names, structure and bindings. M and DAX run only in Desktop, so an error there shows after **Apply external changes** or a refresh, often as one failing table that takes every visual on it along. The checks below catch the known ones; the rest needs Desktop, with the expected values on a card.

## DAX
- A variable name takes a-z, A-Z, 0-9 and `_`, no digit first, no quotes or brackets, and is no reserved word; Microsoft forbids table names too [D], which Desktop accepted in a calculated table (SEQONIS). [B] `Name` is one: `VAR Name = COALESCE(…)` in a calculated table gave "incorrect syntax for Name" in Desktop, and every page on that table failed. [B] Microsoft publishes no list of the words: a descriptive name (`MaterialName`, `__Basis`) avoids the question. `ppp pbi check` M6.

## M
- The last step of `let` has no comma: `Step = …,` directly before `in` is a syntax error. [B] `ppp pbi check` M7.

## Row errors after a refresh
- Each click on **View errors** adds a query `'Fehler in <table>'` in a query group `'Abfragefehler: <time>'` (German Desktop; English `'Errors in …'`, `'Query Errors - …'` [O]), and the next save writes both into `expressions.tmdl` and `model.tmdl`: three clicks, three copies. Read them to find the table, then remove the expressions, their `queryGroup` declarations and their names in `PBI_QueryOrder` in the same edit as the fix [B] (PBI-20261110-MAC-01). `ppp pbi check` M5 warns.
- The errors often come from arithmetic on an empty value in a step after the last `Table.RemoveRowsWithErrors`: `Date.AddDays([Datum], 3 - Date.DayOfWeek([Datum], Day.Monday))` raises one for every row without a date. Guard the step with `if [Column] = null then null else …` [B] (PBI-20261110-MAC-01).
