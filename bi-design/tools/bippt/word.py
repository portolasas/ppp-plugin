"""Word-Vorlage im BI-Design: Stile, Seite, Logo und Fußzeile, ohne Inhalt. Für Handbücher und Anleitungen mit
Bildschirmfotos (ppp guide --template) und andere generierte Word-Dokumente (reference/office.md › Word).

Die Vorlage definiert jeden Stil, aus dem ppp guide ein Dokument baut (walk_word.STYLES in ppp, PLUGIN PL-21): die
eingebauten (Title, Subtitle, Heading 1–3, Caption, List Bullet) und die von ppp (ppp Step, ppp Legend, ppp Note,
ppp Table). ppp füllt sie nur noch; ein Test im ppp-Repo hält beide Listen gleich."""
import zipfile
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

from .marke import Marke

THEMA = [qn(f"w:{a}") for a in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme")]
LOGO = Path("Boehringer Ingelheim Logo") / "Digital_RGB" / "Boehringer_Logo_RGB_Dark_Green.png"
VORLAGE = Path(__file__).resolve().parents[2] / "vorlagen" / "BI_Vorlage_Handbuch.docx"


def _logo(quelle) -> Path | bytes:
    """Das Logo aus dem BrandDesign-Ordner, sonst aus dem Kopf einer vorhandenen Vorlage (.docx): so baut sich die
    Vorlage auch ohne den Ordner neu, wenn sich nur Stile ändern."""
    quelle = Path(quelle)
    if quelle.is_dir() and (quelle / LOGO).is_file():
        return quelle / LOGO
    docx = quelle if quelle.suffix.lower() == ".docx" else VORLAGE
    if docx.is_file():
        with zipfile.ZipFile(docx) as z:
            bilder = sorted(n for n in z.namelist() if n.startswith("word/media/"))
            if bilder:
                return z.read(bilder[0])
    raise SystemExit(f"Logo fehlt: {quelle / LOGO} (BrandDesign-Ordner oder vorhandene Vorlage angeben)")


def _ppp_stile(doc, m: Marke) -> None:
    """Die Stile von ppp guide im BI-Design: Schritt mit hängendem Einzug, Legende Gray 7, Hinweiskasten Light Gray mit
    Balken Dark Green, Tabelle mit Kopfzeile Dark Green und weißer Schrift, Zeilen im Wechsel White und Light Gray,
    Rahmen Warm Gray (Word-Rezept in office.md)."""
    normal = doc.styles["Normal"].style_id
    rahmen = "".join(f'<w:{s} w:val="single" w:sz="4" w:space="0" w:color="{m.c("warmGray")}"/>'
                     for s in ("top", "left", "bottom", "right", "insideH", "insideV"))
    stile = [
        f'<w:style {nsdecls("w")} w:type="paragraph" w:customStyle="1" w:styleId="pppStep"><w:name w:val="ppp Step"/>'
        f'<w:basedOn w:val="{normal}"/><w:qFormat/><w:pPr><w:spacing w:before="120"/>'
        '<w:ind w:left="425" w:hanging="425"/></w:pPr></w:style>',
        f'<w:style {nsdecls("w")} w:type="paragraph" w:customStyle="1" w:styleId="pppLegend"><w:name w:val="ppp Legend"/>'
        f'<w:basedOn w:val="{normal}"/><w:qFormat/><w:pPr><w:spacing w:after="0"/><w:ind w:left="425"/></w:pPr>'
        f'<w:rPr><w:color w:val="{m.c("gray7")}"/><w:sz w:val="18"/><w:szCs w:val="18"/></w:rPr></w:style>',
        f'<w:style {nsdecls("w")} w:type="paragraph" w:customStyle="1" w:styleId="pppNote"><w:name w:val="ppp Note"/>'
        f'<w:basedOn w:val="{normal}"/><w:qFormat/><w:pPr>'
        f'<w:pBdr><w:left w:val="single" w:sz="24" w:space="8" w:color="{m.c("darkGreen")}"/></w:pBdr>'
        f'<w:shd w:val="clear" w:color="auto" w:fill="{m.c("lightGray")}"/><w:spacing w:before="120" w:after="120"/>'
        '<w:ind w:left="170" w:right="170"/></w:pPr></w:style>',
        f'<w:style {nsdecls("w")} w:type="table" w:customStyle="1" w:styleId="pppTable"><w:name w:val="ppp Table"/>'
        f'<w:uiPriority w:val="59"/><w:tblPr><w:tblStyleRowBandSize w:val="1"/><w:tblBorders>{rahmen}</w:tblBorders>'
        '<w:tblCellMar><w:top w:w="40" w:type="dxa"/><w:left w:w="108" w:type="dxa"/><w:bottom w:w="40" w:type="dxa"/>'
        '<w:right w:w="108" w:type="dxa"/></w:tblCellMar></w:tblPr>'
        f'<w:tblStylePr w:type="firstRow"><w:rPr><w:b/><w:color w:val="{m.c("white")}"/></w:rPr>'
        f'<w:tcPr><w:shd w:val="clear" w:color="auto" w:fill="{m.c("darkGreen")}"/></w:tcPr></w:tblStylePr>'
        f'<w:tblStylePr w:type="band2Horz"><w:tcPr><w:shd w:val="clear" w:color="auto" w:fill="{m.c("lightGray")}"/>'
        '</w:tcPr></w:tblStylePr></w:style>',
    ]
    for xml in stile:
        doc.styles.element.append(parse_xml(xml))


def _textfarbe(doc, farbe: str) -> None:
    """Die Textfarbe in den Dokumentvorgaben, nicht im Stil Normal: eine Absatzvorlage schlägt in Word die
    Tabellenvorlage, die weiße Schrift der Kopfzeile erschien sonst schwarz auf Dark Green."""
    rpr = doc.styles.element.find(qn("w:docDefaults")).find(qn("w:rPrDefault")).find(qn("w:rPr"))
    rpr.get_or_add_color().set(qn("w:val"), farbe)  # an der Stelle, die das Schema verlangt: vor sz und lang


def _feld(absatz, anweisung: str) -> None:
    feld = OxmlElement("w:fldSimple")
    feld.set(qn("w:instr"), anweisung)
    absatz._p.append(feld)


def _ohne_themenschrift(doc) -> None:
    """Word nimmt eine Themenschrift (asciiTheme …) vor dem Schriftnamen; die Standardvorlage setzt sie für Überschriften
    und Grundtext, sonst erschiene Calibri statt der Markenschrift."""
    for rfonts in doc.styles.element.iter(qn("w:rFonts")):
        for a in THEMA:
            rfonts.attrib.pop(a, None)


def word_vorlage(brand_ordner, ziel) -> Path:
    m = Marke()
    farbe = lambda name: RGBColor.from_string(m.c(name))
    doc = Document()
    for stil in doc.styles:
        if getattr(stil, "font", None) is not None:
            stil.font.name = m.schrift_text
    doc.styles["Normal"].font.size = Pt(11)
    _textfarbe(doc, m.c("black"))
    for name, groesse in (("Title", 28), ("Heading 1", 22), ("Heading 2", 18), ("Heading 3", 14)):
        f = doc.styles[name].font
        f.name, f.size, f.color.rgb = m.schrift_kopf, Pt(groesse), farbe("darkGreen")
    titel = doc.styles["Title"].element.find(qn("w:pPr"))
    if titel is not None and titel.find(qn("w:pBdr")) is not None:
        titel.remove(titel.find(qn("w:pBdr")))  # blaue Linie der Standardvorlage
    doc.styles["Caption"].font.size = Pt(9)
    doc.styles["Caption"].font.color.rgb = farbe("gray7")
    untertitel = doc.styles["Subtitle"].font  # Zeilen zwischen Titel und Inhaltsverzeichnis auf der Titelseite von ppp guide
    untertitel.name, untertitel.size, untertitel.italic, untertitel.color.rgb = m.schrift_text, Pt(14), False, farbe("gray7")
    rahmen = OxmlElement("w:tblBorders")
    for seite in ("top", "left", "bottom", "right", "insideH", "insideV"):
        linie = OxmlElement(f"w:{seite}")
        for k, v in (("val", "single"), ("sz", "4"), ("space", "0"), ("color", m.c("warmGray"))):
            linie.set(qn(f"w:{k}"), v)
        rahmen.append(linie)
    stil = doc.styles["Table Grid"].element
    tabelle = stil.find(qn("w:tblPr"))
    if tabelle is None:
        tabelle = OxmlElement("w:tblPr")
        stil.append(tabelle)
    for alt in tabelle.findall(qn("w:tblBorders")):
        tabelle.remove(alt)
    tabelle.append(rahmen)
    _ppp_stile(doc, m)
    _ohne_themenschrift(doc)

    seite = doc.sections[0]  # quer, damit Bildschirmfotos lesbar bleiben
    seite.orientation = WD_ORIENT.LANDSCAPE
    seite.page_width, seite.page_height = Cm(29.7), Cm(21)
    seite.left_margin = seite.right_margin = seite.top_margin = seite.bottom_margin = Cm(1.5)
    logo = _logo(brand_ordner)
    kopf = seite.header.paragraphs[0]
    kopf.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    if isinstance(logo, bytes):
        import io
        logo = io.BytesIO(logo)
    else:
        logo = str(logo)
    kopf.add_run().add_picture(logo, height=Cm(1.0))
    fuss = seite.footer.paragraphs[0]
    _feld(fuss, "TITLE")  # Titel aus den Dokumenteigenschaften: STYLEREF "Title" fand das deutsche Word nicht (ppp GEN-20261104-WIN-02)
    fuss.add_run(" | ONLY FOR INTERNAL USE | ")
    _feld(fuss, "PAGE")
    for r in fuss.runs:
        r.font.size = Pt(9)
        r.font.color.rgb = farbe("gray7")

    for element in list(doc.element.body):
        if element.tag != qn("w:sectPr"):
            doc.element.body.remove(element)
    doc.core_properties.title = doc.core_properties.author = ""
    ziel = Path(ziel)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    doc.save(ziel)
    return ziel
