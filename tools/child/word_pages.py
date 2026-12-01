"""Child process of ppp guide --word: turns the pages Word drew (page-NNN.emf, from Page.EnhMetaFileBits) into
pictures, page-NNN.png, and overview pictures of several pages each, overview-N.png, for a look at the layout of the
whole document: page breaks, pictures, empty pages. Pillow draws a metafile on Windows only. Argument: options as JSON
with folder, pages (the page count Word reported) and root (for the paths it prints).

The pages come from the layout of Word, not from a PDF export: the export hung on the company computer
(GEN-20261201-WIN-02)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

DPI = 96              # an A4 page becomes 794 x 1123 pixels: the text stays legible
THUMB = 380           # width of a page in the overview
HIGH = 1200           # an overview is at most this high: two portrait or three landscape rows of four pages
COLUMNS = 4
GAP, LABEL = 16, 22
BACK, EDGE, INK = (226, 226, 226), (150, 150, 150), (60, 60, 60)


def draw(emf: Path) -> Image.Image:
    picture = Image.open(emf)
    picture.load(dpi=DPI)
    page = Image.new("RGB", picture.size, "white")  # a metafile leaves the paper transparent
    page.paste(picture.convert("RGBA"), mask=picture.convert("RGBA"))
    return page


def overview(pages: list[Image.Image], first: int = 1) -> list[Image.Image]:
    """Sheets of COLUMNS pages per row and as many rows as fit into HIGH, each page with a frame and its number."""
    if not pages:
        return []
    cell_w = THUMB
    cell_h = max(round(THUMB * p.height / p.width) for p in pages)
    rows = max(1, (HIGH - GAP) // (cell_h + LABEL + GAP))
    per_sheet = rows * COLUMNS
    sheets = []
    for start in range(0, len(pages), per_sheet):
        batch = pages[start:start + per_sheet]
        used_rows = (len(batch) + COLUMNS - 1) // COLUMNS
        width = GAP + min(len(batch), COLUMNS) * (cell_w + GAP)
        height = GAP + used_rows * (cell_h + LABEL + GAP)
        sheet = Image.new("RGB", (width, height), BACK)
        pen = ImageDraw.Draw(sheet)
        for index, page in enumerate(batch):
            row, column = divmod(index, COLUMNS)
            x = GAP + column * (cell_w + GAP)
            y = GAP + row * (cell_h + LABEL + GAP)
            pen.text((x, y + 4), str(first + start + index), fill=INK)
            small = ImageOps.contain(page, (cell_w, cell_h))
            sheet.paste(small, (x, y + LABEL))
            pen.rectangle((x - 1, y + LABEL - 1, x + small.width, y + LABEL + small.height), outline=EDGE)
        sheets.append(sheet)
    return sheets


def main(options: dict) -> int:
    folder, root = Path(options["folder"]), Path(options.get("root") or ".")
    files = sorted(folder.glob("page-*.emf"))
    pages = []
    try:
        for emf in files:
            page = draw(emf)
            page.save(emf.with_suffix(".png"), optimize=True)
            pages.append(page)
    except OSError as ex:
        print(f"WARN: Pillow could not draw {emf.name} ({ex}); the metafiles stay in {folder}", file=sys.stderr)
        return 0
    for emf in files:
        emf.unlink()
    sheets = overview(pages)
    for number, sheet in enumerate(sheets, 1):
        sheet.save(folder / f"overview-{number}.png", optimize=True)
    try:
        shown = folder.relative_to(root).as_posix()
    except ValueError:
        shown = str(folder)
    print(f"Pages as pictures in {shown}/: page-001.png to page-{len(pages):03d}.png, "
          f"{len(sheets)} overviews (overview-1.png …) to see the layout at a glance")
    if options.get("pages") and options["pages"] != len(pages):
        print(f"WARN: Word counted {options['pages']} pages but drew {len(pages)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(json.loads(sys.argv[1])))
