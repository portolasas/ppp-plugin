# ppp guide

`ppp guide docs/handbook/<name>.md` writes the handbook as `docs/handbook/<name>.docx`. The rules for its chapters are in SKILL.md; the walks and their pictures in ppp-app-walk.

## What it reads
- Headings, paragraphs, lists and tables of the Markdown.
- `<!-- walk: <name> -->` on its own line: the numbered `text` of `docs/handbook/walks/<name>.json`, its pictures with caption and the legend of the frames.
- `<!-- toc -->`: the heading Inhalt (Contents) and a table of contents that `--word` fills. `<!-- pagebreak -->`: a new page.
- `> text`: a shaded box for a note or caution. `- [ ] text`: a box to tick.
- `<!-- for: … -->`, `<!-- kind: … -->`, `<!-- avoid: … -->` and `<!-- solution -->`: SKILL.md, steps 2 and 4.

## Layout
In a handbook the title opens a page of its own; lines between the title and `<!-- toc -->` or the first chapter (a version line) stay on it as subtitle, and contents or first chapter start the next page. A quick guide and an exercise sheet start below their title. A step, its picture, caption and one-line legend stay on one page; a picture takes at most half the page height. Table heads repeat, tables up to 15 rows stay on one page, and a blank paragraph keeps two tables apart, because Word joins tables that touch when it saves [B]. `--orientation portrait|landscape` turns every section whatever the template has; portrait suits step-by-step guides with screenshots, about two steps with picture per page.

## Options
- `--word` then opens the file in Microsoft Word, updates table of contents and fields and saves it, so nobody presses F9. On Windows it also draws every page from Word's layout into `exchange/pages/<file>/`: `overview-N.png` shows several pages at a glance for the page breaks, `page-NNN.png` one page to read. These pictures are the way to look at the pages (GEN-20261201-WIN-02: a PDF export from a hidden Word hung for 53 minutes and kept the file). A Word that gives no sign for three minutes is ended, only that one. On macOS Word opens through Launch Services, because its sandbox refuses an AppleScript open [B]; there are no page pictures, judge the pages in Word.
- `--role <role>` takes only the sections marked for that role, `--kind quick|exercises` the quick guide or the exercise sheet. The default file is `<name>[-<kind>][-<role>].docx`.
- `--kind deck --role <role>`: the role's training deck, [deck.md](deck.md).
- `ppp guide <walk> [<walk> ...] --title "<title>"` builds a guide of walks alone, one chapter per walk, as `docs/handbook/<first walk>.docx`. With `--role "<name>"` it builds the guide of one role from the given walks, `docs/handbook/<first walk>-<role>.docx`, and names the role under each chapter title; it refuses pictures from a run that did not finish or is not proven as that role.
- `--out` sets the file, `--template` a Word template other than the project's.

Warnings: more than three clicks in a row without a text, words of `<!-- avoid: … -->`, a quick guide above about one page, a template with text of its own. A note: a walk of another role in a role's handbook.

## Template and look
- The look comes from `--template`, else from the project's `docs/handbook/template.docx`, else it is neutral: A4 portrait, Calibri in greys, the title in the header, page X of Y in the footer. The line `Look:` of the output names which.
- A template holds styles, page, header and footer, no text: `ppp guide` builds title page and contents itself. It fills these styles: Title, Subtitle, Heading 1–3, TOC Heading, Caption, List Bullet, `ppp Step`, `ppp Legend`, `ppp Note` (the box of `> text`), `ppp Table`. Those a template lacks come in the neutral look, and `Look:` lists them.
- If bi-designer is installed, copy the Word template its `office.md` names to `docs/handbook/template.docx`: it defines every one of these styles in the brand. Set `markColor` of the walks to a brand colour from its tokens that stands out from the app.
- `ppp guide` sets the document title and turns `STYLEREF "Title"` in headers and footers into a `TITLE` field that shows it: German Word looked for a style "Titel" and printed an error in the footer [B] (GEN-20261104-WIN-02).
- Word knows fonts installed while it runs only after a restart; a font missing on the computer shows as a substitute in the page pictures too. Word for Mac's own PDF export may replace a corporate font, so judge the font in Word itself [B] (GEN-20261104-MAC-01).
