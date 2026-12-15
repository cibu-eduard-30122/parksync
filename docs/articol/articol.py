"""Construiește articolul ParkSync în șablonul IEEE al cursului, prin Word (COM), ca stilurile șablonului să rămână
neatinse: numerotarea capitolelor (I, II, ...), „Fig. 1.”, „TABLE I”, referințele [1], [2], ...

Rulare (Windows, cu Microsoft Word instalat):
    python docs/articol/articol.py            # engleză (content_en.py) -> ParkSync_article_IEEE_en.docx / .pdf
    python docs/articol/articol.py ro         # română (continut_ro.py) -> ParkSync_articol_IEEE.docx / .pdf
Al doilea argument, opțional: calea șablonului (implicit „Model articol stiintific RC.docx” din Downloads).
Figurile se generează înainte cu figuri.py (fig/ pentru română, fig/en/ pentru engleză).

Blocuri de conținut: ("h1", text) | ("h2", text) | ("p", text) | ("bullets", [..]) | ("fig", fișier, legendă)
                     | ("table", legendă, [antet], [[rânduri]], [lățimi relative]) | ("eq", [(text, stil)], nr)
"""
import importlib
import pathlib
import shutil
import sys

import win32com.client as win32

HERE = pathlib.Path(__file__).resolve().parent
args = [a for a in sys.argv[1:]]
LANG_CODE = args.pop(0) if args and args[0] in ("en", "ro") else "en"
TEMPLATE = pathlib.Path(args[0]) if args else pathlib.Path.home() / "Downloads/Model articol stiintific RC.docx"
C = importlib.import_module("content_en" if LANG_CODE == "en" else "continut_ro")
TITLE, AUTHORS, AFFIL, ABSTRACT, KEYWORDS, BODY, REFERENCES = (C.TITLE, C.AUTHORS, C.AFFIL, C.ABSTRACT, C.KEYWORDS,
                                                               C.BODY, C.REFERENCES)
OUT_DOCX = HERE / f"{C.LANG['out']}.docx"
OUT_PDF = HERE / f"{C.LANG['out']}.pdf"
FIG = HERE / C.LANG["fig"]
COL_W = 243            # lățimea unei coloane (pt): A4, margini 44,65 pt, spațiu între coloane 18 pt

# ------------------------------------------------------------------ Word
WD_STORY, WD_SECTION_CONT, WD_ALIGN_CENTER = 6, 3, 1
WD_HEADING1, WD_HEADING2, WD_BODYTEXT, WD_NORMAL = -2, -3, -67, -1
WD_FORMAT_DOCX, WD_FORMAT_PDF = 16, 17


def build():
    shutil.copy(TEMPLATE, OUT_DOCX)
    word = win32.DispatchEx("Word.Application")
    word.Visible = False
    word.DisplayAlerts = 0
    doc = word.Documents.Open(str(OUT_DOCX))
    try:
        fill(doc, word.Selection)
        doc.SaveAs2(str(OUT_DOCX), FileFormat=WD_FORMAT_DOCX)
        doc.ExportAsFixedFormat(str(OUT_PDF), WD_FORMAT_PDF)
        print("pagini:", doc.ComputeStatistics(2), "cuvinte:", doc.ComputeStatistics(0))
    finally:
        doc.Close(False)
        word.Quit()


def fill(doc, sel):
    doc.Content.Delete()
    for sec in doc.Sections:                       # notele de subsol ale șablonului (finanțare etc.)
        for i in (1, 2, 3):
            sec.Footers(i).Range.Text = ""
            sec.Headers(i).Range.Text = ""
    styles = doc.Styles

    def style(name):
        return styles(name)

    def para(text, st, italic_prefix=None):
        sel.EndKey(WD_STORY)
        sel.Style = style(st)
        if italic_prefix:
            sel.Font.Italic = True
            sel.TypeText(italic_prefix)
            sel.Font.Italic = False
        sel.TypeText(text)
        sel.TypeParagraph()

    # titlul și autorii (secțiunea pe o coloană)
    para(TITLE, "paper title")
    para(AUTHORS, "Author")
    sel.EndKey(WD_STORY)
    sel.Style = style("Author")
    sel.Font.Italic = True
    sel.TypeText(AFFIL[0])
    sel.Font.Italic = False
    for line in AFFIL[1:]:
        sel.TypeText("\v" + line)
    sel.TypeParagraph()
    sel.EndKey(WD_STORY)
    sel.InsertBreak(WD_SECTION_CONT)
    body = doc.Sections(doc.Sections.Count)
    body.PageSetup.TextColumns.SetCount(2)
    body.PageSetup.TextColumns.Spacing = 18
    first = doc.Sections(1)
    first.PageSetup.TextColumns.SetCount(1)

    para(ABSTRACT, "Abstract", italic_prefix=C.LANG["abstract"])
    para(KEYWORDS, "Keywords", italic_prefix=C.LANG["keywords"])

    for block in BODY:
        kind = block[0]
        if kind == "h1":
            para(block[1], WD_HEADING1)
        elif kind == "h2":
            para(block[1], WD_HEADING2)
        elif kind == "p":
            para(block[1], WD_BODYTEXT)
        elif kind == "bullets":
            for item in block[1]:
                para(item, "bullet list")
        elif kind == "eq":
            # variabile cursive, indici ca subscript, în Times New Roman (stilul șablonului folosește fontul Symbol)
            sel.EndKey(WD_STORY)
            sel.Style = style("equation")
            sel.Font.Name = "Times New Roman"
            sel.TypeText("\t")
            for text, how in block[1]:
                sel.Font.Italic = how != "r"
                sel.Font.Subscript = how == "sub"
                sel.TypeText(text)
            sel.Font.Italic = False
            sel.Font.Subscript = False
            sel.TypeText(f"\t({block[2]})")
            sel.TypeParagraph()
        elif kind == "fig":
            sel.EndKey(WD_STORY)
            sel.Style = styles(WD_NORMAL)
            sel.ParagraphFormat.Alignment = WD_ALIGN_CENTER
            sel.ParagraphFormat.SpaceBefore = 6
            sel.ParagraphFormat.KeepWithNext = True
            shape = sel.InlineShapes.AddPicture(str(FIG / block[1]))
            ratio = shape.Height / shape.Width
            shape.Width = COL_W
            shape.Height = COL_W * ratio
            sel.TypeParagraph()
            para(block[2], "figure caption")
        elif kind == "table":
            _, caption, head, rows, widths = block
            para(caption, "table head")
            doc.Paragraphs(doc.Paragraphs.Count - 1).KeepWithNext = True
            sel.EndKey(WD_STORY)
            sel.Style = style("table copy")
            tbl = doc.Tables.Add(sel.Range, len(rows) + 1, len(head))
            tbl.Borders.Enable = True
            total = sum(widths)
            for ci, w in enumerate(widths, start=1):
                tbl.Columns(ci).Width = COL_W * w / total
            for ci, h in enumerate(head, start=1):
                cell = tbl.Cell(1, ci).Range
                cell.Text = h
                cell.Style = style("table col head")
                cell.Font.Bold = True
            for ri, row in enumerate(rows, start=2):
                for ci, v in enumerate(row, start=1):
                    cell = tbl.Cell(ri, ci).Range
                    cell.Text = v
                    cell.Style = style("table copy")
            tbl.Rows(1).HeadingFormat = True
            tbl.Rows.AllowBreakAcrossPages = False
            # tabelul rămâne întreg, lângă titlul lui (altfel Word îl rupe între coloane)
            for ri in range(1, len(rows) + 1):
                tbl.Rows(ri).Range.ParagraphFormat.KeepWithNext = True
            sel.EndKey(WD_STORY)
            sel.Style = styles(WD_NORMAL)
            sel.ParagraphFormat.SpaceAfter = 6
            sel.TypeParagraph()

    para(C.LANG["references"], WD_HEADING1)
    # titlul „Referințe” nu se numerotează, ca în șablonul IEEE
    last_head = doc.Paragraphs(doc.Paragraphs.Count - 1).Range
    last_head.ListFormat.RemoveNumbers()
    for ref in REFERENCES:
        para(ref, "references")
    # ultimul paragraf gol rămas după tastare
    tail = doc.Paragraphs(doc.Paragraphs.Count).Range
    if not tail.Text.strip():
        tail.Style = styles(WD_NORMAL)
    doc.Content.LanguageID = C.LANG["word_lang"]


if __name__ == "__main__":
    build()
