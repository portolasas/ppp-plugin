# Standard visuals: templates

Templates in the plugin's [templates/components/power-bi/visuals/](../../../templates/components/power-bi/visuals/), each a complete `visual.json` (or a bookmark) that Desktop saved or that a user confirmed in Desktop [B]. Their fields are placeholders: table `Sales` with the columns `Category`, `Plant`, `Date`, the measure `Amount` and measures named `Amount …`.

## Using one
1. Copy it to `definition/pages/<page>/visuals/<name>/visual.json`; `name` and folder get the new name (letters, digits, `_`, `-`).
2. Set `position` and replace the fields with the model's: `Entity` and `Property` in the query and in formatting, and `queryRef` and every `metadata` selector, which name `<Table>.<Field>`. A colour measure the template binds goes into the model as well; it returns a colour as text, e.g. `"#4A90D9"`.
3. `ppp pbi check`; then the round trip in Desktop. Desktop raises the `$schema` version on save. [B]

## Templates
| Template | `visualType` | Roles | Shows | Pitfall |
|---|---|---|---|---|
| `card-visual` | cardVisual | Data | new card, divider per measure | the role is `Data`, not `Values` |
| `card-legacy` | card | Values | old card | the role is `Values` |
| `card-filter-active` | cardVisual | Data | a marker filled by `IF(ISFILTERED(Sales[Category]), "<accent>", "#FFFFFF")` | `visualInteractions` in `page.json` give `NoFilter` from every other slicer; `tabOrder` -1 |
| `column-chart-bold-categories` | columnChart | Category, Y | bold axis, labels, bar colour from a measure | `columnChart` is stacked, `clusteredColumnChart` grouped |
| `column-chart-category-colour` | columnChart | Category, Y | a fixed colour for one category | a `scopeId` selector per value: it carries a data value |
| `clustered-column-label-colour` | clusteredColumnChart | Category, Y | label colour per series from measures | `dataViewWildcard` and `metadata` together, one measure per series |
| `table-no-totals` | tableEx | Values | cell background from a measure | without `total.totals` false a totals row shows |
| `matrix-values-on-rows` | pivotTable | Columns, Values | measures as rows, aligned per column | one `columnFormatting` per measure, `metadata` = its `queryRef` |
| `slicer-dropdown-synced` | slicer | Values | dropdown, single select, synced | `fieldChanges` false keeps a field change local |
| `slicer-dropdown-preselected` | slicer | Values | a stored selection | `general.filter` plus a `filterConfig` at the top; the value is data |
| `slicer-dropdown-multi-synced` | slicer | Values | multi select, synced with `button-slicer` | same `groupName` and same field |
| `button-slicer` | advancedSlicerVisual | Values | tiles with a selected state | integers take `L`, other numbers `D` |
| `button-page-navigation` | actionButton | – | go to a page | `navigationSection` is the page's `name`, not its `displayName` |
| `button-bookmark` | actionButton | – | applies `resetFilters` | the text sits in the entry with `selector` `id` default |
| `shape-rectangle`, `shape-rounded-rectangle` | shape | – | divider, outlined frame | fill and outline take `selector` `id` default; `7L` for the curve |
| `textbox` | textbox | – | a title | `textStyle` holds plain strings, no `expr` |
| `reset-filters.bookmark.json` | bookmark | – | clears two slicers | see Bookmarks below |

## Behaviour [B]
- Desktop rewrites only the visuals changed there: schema raised, CRLF, `z` and `tabOrder` in steps of 1000, fractional positions. The others keep the agent's text.
- A `metadata` selector points to the `queryRef`, not to the property: a renamed measure keeps its old `queryRef`, and the selectors follow that.
- Colour per data point: `dataViewWildcard` (`matchingOption` 1), plus `metadata` for one series or column. A conditional label colour works only that way.
- BLANK draws no data label. A visible zero needs a measure that returns 0, and only where the value really is zero.
- Literals: `D` decimal, `L` integer, text in single quotes.
- An empty slicer selection is saved as `"general": [{"properties": {}}]`. `syncGroup` with the same `groupName` and field syncs slicers of different types and on different pages. A moving default (the last week): [time.md](time.md).
- Text in a shape centres its line box, not the glyph [B, once]: a traffic light is a fill without text (a shape, or a background from a measure as in `card-filter-active`) or a conditional-formatting icon; Deneb only when the requirement names the glyph position.

## Bookmarks
- Prefer recording the state in Desktop: a bookmark with Data on, Display and Current page off, applied to Selected visuals [D] (PBI-20261202-WIN-04).
- By hand: start from `reset-filters.bookmark.json`, list it in `bookmarks/bookmarks.json`, and give each target slicer an explicit empty `Version 2` filter under `merge`; `remove` left the selections active [B] (PBI-20261202-WIN-04). A value preselected in the same bookmark gets an `In` filter there. Desktop rewrites it to schema 2.2.0.
- Test: set every target slicer to a value other than its default, then apply the bookmark and check each one. In Desktop a button acts on Ctrl+click while editing [D].
- The search text of a classic slicer stays visible after a reset in the Service, its list narrowed; an empty search term in the bookmark did not help [B] (PBI-20261202-WIN-03). Test typed search apart from the selection. The built-in **Clear all slicers** button: [D], not tried here.
