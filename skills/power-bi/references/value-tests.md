# Checking values: a test query

`ppp pbi check` sees names and structure; whether a measure returns the right value shows only in Desktop. A test query checks it there, and its result comes back to the agent as text, without a screenshot. Microsoft's guidance for agents that edit a model as files ("file mode") does the same: write the DAX test queries and hand them to the user. [D]

## The query
- One file per topic in the model folder: `<Name>.SemanticModel/DAXQueries/<topic>.Tests.dax`. It returns one row per test with the columns `TestName`, `ExpectedValue`, `ActualValue`, `Passed`:
```dax
DEFINE
    VAR __Tol = 0.005 // half the last digit of the expected values
    VAR __Tests =
        UNION (
            // expected: <source>, <who>, <date>
            ROW ( "TestName", "Amount, plant A, 23-29 Nov 2026", "ExpectedValue", 1234,
                  "ActualValue", CALCULATE ( [Amount], Sales[Plant] = "A",
                      DATESBETWEEN ( 'Date'[Date], DATE ( 2026, 11, 23 ), DATE ( 2026, 11, 29 ) ) ) ),
            ROW ( "TestName", "Amount, plant without rows", "ExpectedValue", BLANK (),
                  "ActualValue", CALCULATE ( [Amount], Sales[Plant] = "none" ) )
        )
EVALUATE
ADDCOLUMNS ( __Tests, "Passed",
    IF ( ISBLANK ( [ExpectedValue] ) || ISBLANK ( [ActualValue] ),
        ISBLANK ( [ExpectedValue] ) && ISBLANK ( [ActualValue] ),
        ABS ( [ActualValue] - [ExpectedValue] ) <= __Tol ) )
```
- Numbers only: one text expected value turns the column into text (UNION coerces the types). BLANK passes only against BLANK, never against 0. [D]
- The expected value comes from outside the measure: a number the user trusts, the source export, the workbook being replaced, or a simpler DAX expression; never from the measure under test. Name its source in a `//` line above the test. Expected values of real data go to git with the file: check them before a commit when the data is confidential. [D]
- The grain and filters of a visual: Report view › Optimize › Performance Analyzer › Start recording › Refresh visuals, expand the visual, **Copy query** [D]; the agent reads it from the clipboard (step 3 below). Its filter variables (`__DS0FilterTable…`) become filter arguments of `CALCULATE`; its group-by columns give the grain, so a test of one cell filters one value of each. Not **Run in DAX query view**: that grid holds the visual's rows.
- An empty visual: count its rows under the reader's filters with every measure the visual has, hidden ones included, `COUNTROWS ( SUMMARIZECOLUMNS ( <group-by columns>, <filter tables>, "A", [A], "B", [B] ) )`, against the groups that have data, the same with `"Rows", COUNTROWS ( <fact table> )` in place of the measures. SUMMARIZECOLUMNS keeps a row only when one of its expressions is not BLANK [D], like a visual without "Show items with no data" ([m-and-dax.md](m-and-dax.md)). The filter tables are the `__DS0FilterTable…` variables of the copied query; with a value filter or Top N on the visual, count the table the copied query builds instead. [O]
- Edge cases: BLANK against 0, a filter that matches no row, one item, the first and the last period, a month or year boundary, a zero in a denominator ([m-and-dax.md](m-and-dax.md)), and the total of the visual. [D]
- On real data a test returns numeric totals, one row per test: never rows, keys or texts, no test whose filters select one person or one record, and no copied grid of a visual or a quick query (decision of the user 9.12., PLUGIN PL-22).

## Logic on invented data
- To check the logic of a measure without the model's data: `DEFINE TABLE __Data = DATATABLE ( … )` with invented rows, and the measure's expression copied as `DEFINE MEASURE` with the table name replaced; or `DEFINE MEASURE 'Sales'[Base] = 0.499` to override an input at a threshold and test the measures that build on it. [B 7./8.12.] Microsoft marks a query-scoped `TABLE` as internal [D]; on a runtime error use a copy of the project.
- Relationships and a date table need a copy of the project whose source returns invented rows (`#table`), opened in Desktop ([pbip.md](pbip.md) › Copy of a project). [B]
- On invented data the agent may read every value.

## Round trip
1. The agent writes the file and puts the query on the clipboard: `powershell -NoProfile -Command "Get-Content -Raw -Encoding UTF8 '<file>' | Set-Clipboard"` (cmdlets only, no script, so it runs in constrained PowerShell). [O]
2. A card, after the external changes are applied: in Desktop, DAX query view, the tab `<topic>.Tests` (a new tab renamed to that, if missing), Ctrl+A, paste, **Run**, then **Copy** above the result grid; an error has its own copy button [D]. The card names the English and the German labels (German [O]). Answers: "Result copied", "Error copied", "Does not work". On an error, `Query (line, column)` points into the file [D]: fix it and repeat.
3. The agent saves the clipboard and reads the file: `powershell -NoProfile -Command "Get-Clipboard -Raw | Set-Content -Encoding UTF8 exchange/pbi-result.txt"` (plain `Get-Clipboard` output loses umlauts in constrained PowerShell). It is a result only if the first line names `TestName` and `Passed` and there is one line per test; text starting with `DEFINE` means nothing was copied: ask again. Tab-separated with a header [D]; decimal comma, True/False and an empty BLANK [O]: decide by `Passed`. Report each test with expected and actual value; a test that could not run is "not run", never passed. If the clipboard cannot be read, the user pastes the result into the chat.
4. A failed test: find the cause first (definition, relationship, data or the expected value); an expected value changes only after a card. [D]
5. Saved, the tab becomes `DAXQueries/<topic>.Tests.dax` [D]; the tab order is in `DAXQueries/.pbi/daxQueries.json` (`tabOrder`, `defaultTab`) [D]. Whether Desktop shows a file the agent wrote and entered in `tabOrder` after the project is reopened, without pasting: [O].
