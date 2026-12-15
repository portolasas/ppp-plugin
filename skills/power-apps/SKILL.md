---
name: power-apps
description: Platform knowledge for Power Apps canvas apps - screens as YAML for "paste code", Power Fx notation de-DE and en-US, App.Formulas theme, control versions, runtime behaviour, delegation and performance, layout of classic controls, generators. Use before building, changing, checking or diagnosing a screen or formula.
---

# Power Apps (canvas)

Status per statement: **[B]** observed in the tenant, **[D]** documentation, not yet confirmed here, **[O]** open, **[V]** version-dependent. Lesson IDs name the evidence.

## Always
1. Screens reach the app as YAML by "paste code"; the `.msapp` in a solution is never edited, the app is not in the package (A-7). [B]
2. YAML formulas in en-US; formula bar and App.Formulas in the user's Studio notation, de-DE from `ppp canvas --de`. Every instruction names the notation. [B]
3. Control versions only from a probe (`versionen.py`), never guessed. [B]
4. Colours only through theme roles (`BIRole`, `BIColor`, `BIFont`, `BISize` in App.Formulas; brand values from the skill bi-designer). [B]
5. Before a screen goes to the user: `ppp canvas` ends with RESULT: OK, every warning explained.
6. Permission checks run in the flow, not in the app. [B]
7. Before diagnosing a fault, search `lessons/` of the project and these references with English words as well (blank, empty, combo box, delegation): the lessons are in English, and on 14.12. a search for property names and a German field name missed the lesson that had solved the same fault a week before. Then a fix found in Studio goes into the generator in the same step, or the next paste brings the fault back (PAPPS-20261207-WIN-01). [B]

## References
| Topic | File |
|---|---|
| Change path, notation de-DE and en-US | [references/notation.md](references/notation.md) |
| YAML for "paste code", control versions, generators and the central blocks, `ppp canvas` | [references/yaml.md](references/yaml.md) |
| Runtime: start, navigation, flow calls, errors, Monitor, Dataverse roles | [references/behaviour.md](references/behaviour.md) |
| Performance and delegation with SharePoint and flows | [references/performance.md](references/performance.md) |
| Layout, auto layout, classic control colours, theme, media, timelines | [references/layout.md](references/layout.md) |
| Selection controls: dropdowns, combo boxes (blank rows, projection, default selection, `IsSearchable`), date pickers | [references/selection.md](references/selection.md) |
| App state in a solution export | [references/solution.md](references/solution.md) |

Checking a pasted screen in the running app: skill app-walk.
