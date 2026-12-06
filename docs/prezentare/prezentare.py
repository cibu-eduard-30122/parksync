"""Prezentarea ParkSync: construită cu python-pptx, apoi animată în PowerPoint (COM): tranziții Morph între slide-uri,
animații de intrare pe fiecare element, agendă cu link-uri. Rulare (Windows + PowerPoint):

    python docs/prezentare/prezentare.py

Ieșire: docs/prezentare/ParkSync_prezentare.pptx și previzualizări în docs/prezentare/preview/.
Convenții: o formă numită „A<ordine>_<efect>_...” primește o animație de intrare; aceeași ordine = pornesc împreună.
Formele „!!orbit” și „!!sat” au același nume pe toate slide-urile, deci Morph le mișcă de la un slide la altul.
"""
import pathlib
import re
import sys

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION, XL_MARKER_STYLE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

HERE = pathlib.Path(__file__).resolve().parent
SHOTS = HERE / "shots"
OUT = HERE / "ParkSync_prezentare.pptx"
PREVIEW = HERE / "preview"

W, H = 13.333, 7.5
FONT, FONT_B = "Segoe UI", "Segoe UI Semibold"
INK, NAVY, NAVY2 = "0A1433", "0C1E52", "1B2D66"
BG, WHITE, TINT, LINE = "F4F6FA", "FFFFFF", "E6EBF7", "DFE4EE"
TEXT, SUB, FAINT = "0B1533", "55607A", "8A93A8"
AMBER, GREEN, RED = "FFB81C", "0E9F6E", "D92D20"
ON_DARK, ON_DARK2 = "FFFFFF", "AEB9D6"


def rgb(h):
    return RGBColor.from_string(h)


prs = Presentation()
prs.slide_width, prs.slide_height = Inches(W), Inches(H)
BLANK = prs.slide_layouts[6]
SLIDES = {}


# ------------------------------------------------------------------ primitive
def slide(key, dark=False, notes=""):
    s = prs.slides.add_slide(BLANK)
    bg = s.background.fill
    bg.solid()
    bg.fore_color.rgb = rgb(INK if dark else BG)
    s.dark = dark
    SLIDES[key] = s
    if notes:
        s.notes_slide.notes_text_frame.text = notes
    return s


def text(s, x, y, w, h, content, size=16, color=None, bold=False, align=PP_ALIGN.LEFT, name=None, font=None,
         anchor=MSO_ANCHOR.TOP, spacing=None, italic=False):
    """content: str sau listă de paragrafe; un paragraf = str sau listă de (text, {opțiuni}) pentru run-uri."""
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        tb.name = name
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    paras = content if isinstance(content, list) else [content]
    col = color or (ON_DARK if s.dark else TEXT)
    for i, p in enumerate(paras):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.alignment = align
        if spacing:
            para.space_after = Pt(spacing)
        runs = p if isinstance(p, list) else [(p, {})]
        for t, o in runs:
            r = para.add_run()
            r.text = t
            f = r.font
            f.name = o.get("font", font or (FONT_B if (o.get("bold", bold)) else FONT))
            f.size = Pt(o.get("size", size))
            f.bold = False
            f.italic = o.get("italic", italic)
            f.color.rgb = rgb(o.get("color", col))
    return tb


def box(s, x, y, w, h, fill=WHITE, line=None, radius=0.12, name=None, shape=MSO_SHAPE.ROUNDED_RECTANGLE, lw=1.0, dash=False):
    sh = s.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        sh.name = name
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        sh.adjustments[0] = radius
    if fill is None:
        sh.fill.background()
    else:
        sh.fill.solid()
        sh.fill.fore_color.rgb = rgb(fill)
    if line is None:
        sh.line.fill.background()
    else:
        sh.line.color.rgb = rgb(line)
        sh.line.width = Pt(lw)
        if dash:
            sh.line.dash_style = 4          # MSO_LINE.DASH
    sh.shadow.inherit = False
    sh.text_frame.margin_left = sh.text_frame.margin_right = Inches(0.12)
    return sh


def label_in(sh, content, size=14, color=TEXT, bold=False, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE):
    tf = sh.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    paras = content if isinstance(content, list) else [content]
    for i, p in enumerate(paras):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.alignment = align
        runs = p if isinstance(p, list) else [(p, {})]
        for t, o in runs:
            r = para.add_run()
            r.text = t
            r.font.name = FONT_B if o.get("bold", bold) else FONT
            r.font.size = Pt(o.get("size", size))
            r.font.color.rgb = rgb(o.get("color", color))


def arrow(s, x1, y1, x2, y2, color=NAVY, width=2.0, dash=False, name=None):
    c = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = rgb(color)
    c.line.width = Pt(width)
    if dash:
        c.line.dash_style = 4
    ln = c.line._get_or_add_ln()
    tail = ln.makeelement(qn("a:tailEnd"), {"type": "triangle", "w": "med", "len": "med"})
    ln.append(tail)
    if name:
        c.name = name
    return c


def picture(s, path, x, y, h=None, w=None, name=None, frame=True):
    pic = s.shapes.add_picture(str(path), Inches(x), Inches(y), height=Inches(h) if h else None, width=Inches(w) if w else None)
    if name:
        pic.name = name
    if frame:
        pic.auto_shape_type = MSO_SHAPE.ROUNDED_RECTANGLE
        try:
            pic.adjustments[0] = 0.09
        except AttributeError:
            pass
        pic.line.color.rgb = rgb(NAVY)
        pic.line.width = Pt(5)
    return pic


def motif(s, pos):
    """Orbita „satelitului” (tema CubeSat): aceeași formă pe fiecare slide, în altă poziție. Morph o mișcă."""
    ox, oy, ow, oh, sx, sy = pos
    ring = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(ox), Inches(oy), Inches(ow), Inches(oh))
    ring.name = "!!orbit"
    ring.fill.background()
    ring.line.color.rgb = rgb(NAVY2 if s.dark else LINE)
    ring.line.width = Pt(1.5)
    ring.shadow.inherit = False
    sat = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(sx), Inches(sy), Inches(0.22), Inches(0.22))
    sat.name = "!!sat"
    sat.fill.solid()
    sat.fill.fore_color.rgb = rgb(AMBER)
    sat.line.fill.background()
    sat.shadow.inherit = False
    # orbita stă în spatele conținutului
    tree = s.shapes._spTree
    for sh in (sat, ring):
        tree.remove(sh._element)
        tree.insert(2, sh._element)


def header(s, kicker, title, n):
    text(s, 0.7, 0.5, 9, 0.35, kicker.upper(), size=12, color=AMBER if s.dark else "B07A00", bold=True, name=f"A01_fade_kicker")
    text(s, 0.7, 0.82, 10.6, 0.9, title, size=34, bold=True, name="A02_rise_title")
    text(s, W - 1.2, H - 0.55, 0.6, 0.3, f"{n:02d}", size=11, color=ON_DARK2 if s.dark else FAINT, align=PP_ALIGN.RIGHT)


def home(s):
    """Buton spre agendă (navigare interactivă)."""
    b = box(s, W - 1.85, 0.5, 1.15, 0.42, fill=WHITE if not s.dark else NAVY2, line=LINE if not s.dark else None, radius=0.5)
    label_in(b, "↩  Agendă", size=11, color=SUB if not s.dark else ON_DARK2)
    b.name = "nav_home"
    return b


def stat(s, x, y, w, big, small, big_color=None, size=60, name_order=3, effect="zoom", small_color=None, align=PP_ALIGN.LEFT):
    text(s, x, y, w, 1.1, big, size=size, bold=True, color=big_color or (AMBER if s.dark else NAVY), align=align,
         name=f"A{name_order:02d}_{effect}_stat")
    text(s, x, y + size / 72 * 1.18, w, 0.9, small, size=15, color=small_color or (ON_DARK2 if s.dark else SUB), align=align,
         name=f"A{name_order:02d}_fade_statlabel")


def style_chart(chart, dark=False, size=12):
    chart.font.name = FONT
    chart.font.size = Pt(size)
    chart.font.color.rgb = rgb(ON_DARK2 if dark else SUB)


def gridlines(axis, dark=False):
    axis.has_major_gridlines = True
    gl = axis.major_gridlines.format.line
    gl.color.rgb = rgb(NAVY2 if dark else LINE)
    gl.width = Pt(0.75)


def axis_line(axis, dark=False, visible=True):
    if visible:
        axis.format.line.color.rgb = rgb(NAVY2 if dark else LINE)
    else:
        axis.format.line.fill.background()


# ------------------------------------------------------------------ slide-uri
def s_title():
    s = slide("title", dark=True, notes="Ne prezentăm: echipa și tema. ParkSync e un sistem IoT pentru parcările din Cluj, "
                                         "cu senzori ultrasonici, gateway, MQTT, backend și aplicație.")
    motif(s, (7.2, -1.6, 8.4, 8.4, 7.75, 0.55))
    tile = box(s, 0.75, 1.55, 0.95, 0.95, fill=AMBER, radius=0.22, name="A01_zoom_logo")
    label_in(tile, "P", size=34, color=INK, bold=True)
    text(s, 0.75, 0.62, 10, 0.4, "REȚELE DE CALCULATOARE  ·  INTERNET OF THINGS  ·  UTCN", size=13, color=AMBER, bold=True,
         name="A02_fade_kicker")
    text(s, 0.72, 2.75, 9, 1.4, "ParkSync", size=88, bold=True, name="A03_rise_title")
    text(s, 0.75, 4.2, 7.6, 1.1, "Rețea IoT de senzori ultrasonici pentru parcările din Cluj-Napoca", size=26,
         color=ON_DARK2, name="A04_fade_sub")
    text(s, 0.75, 5.85, 9, 0.4, "Eduard-George Cibu   ·   Alex Goga   ·   Vlad Botanel   ·   Mihnea Dobocan", size=16,
         name="A05_fade_team")
    text(s, 0.75, 6.3, 9, 0.35, "Facultatea de Automatică și Calculatoare, Universitatea Tehnică din Cluj-Napoca", size=12,
         color=ON_DARK2, name="A05_fade_univ")
    for i, (big, small) in enumerate([("4000", "senzori"), ("22 B", "pe mesaj"), ("99,97%", "acuratețe")]):
        y = 2.3 + i * 1.15
        text(s, 9.6, y, 3.1, 0.65, big, size=34, bold=True, color=WHITE, align=PP_ALIGN.RIGHT, name=f"A{6 + i:02d}_rise_k{i}")
        text(s, 9.6, y + 0.6, 3.1, 0.35, small, size=13, color=ON_DARK2, align=PP_ALIGN.RIGHT, name=f"A{6 + i:02d}_fade_k{i}l")


def s_problem():
    s = slide("problem", notes="Cluj are un singur precedent public: CityParking, 367 de locuri cu senzori. Restul orașului, "
                               "zeci de mii de locuri, e invizibil. Asta produce trafic de căutare.")
    motif(s, (9.4, -3.2, 6.5, 6.5, 9.75, 2.05))
    header(s, "Problema", "Orașul nu știe unde e loc liber", 2)
    home(s)
    stat(s, 0.75, 2.05, 6.6, "367", "locuri cu senzori în tot Clujul (CityParking Cluj, 2020)", size=96, name_order=3)
    stat(s, 0.75, 4.15, 6.6, "~32.400", "locuri publice estimate din OpenStreetMap", size=54, name_order=4,
         big_color=FAINT, effect="fade")
    text(s, 0.75, 5.95, 6.4, 0.8, [[("Restul se caută „pe ocolite”: ", {"bold": True}),
                                    ("trafic de căutare, timp pierdut, emisii.", {})]], size=17, name="A05_fade_insight")
    picture(s, SHOTS / "explore.png", 8.55, 1.1, h=5.6, name="A06_rise_phone")
    text(s, 7.95, 6.82, 3.7, 0.3, "Harta ParkSync, date live", size=11, color=FAINT, align=PP_ALIGN.CENTER, name="A06_fade_cap")


def s_question():
    s = slide("question", dark=True, notes="Întrebarea experimentală, cerută de curs. Tot ce urmează măsoară răspunsul la ea.")
    motif(s, (10.2, -3.6, 6.0, 6.0, 10.27, 0.31))
    text(s, 0.9, 0.9, 10, 0.4, "ÎNTREBAREA EXPERIMENTALĂ", size=13, color=AMBER, bold=True, name="A01_fade_k")
    text(s, 0.9, 1.6, 11.4, 2.6, "Cât de mult putem reduce traficul radio și consumul unui senzor ultrasonic "
                                  "fără ca harta locurilor libere să devină mai puțin corectă?", size=36, bold=True,
         name="A02_rise_q")
    text(s, 0.9, 4.35, 11, 0.9, "…și cum rezistă sistemul la pierderi de pachete, pene și atacuri radio?", size=24,
         color=AMBER, name="A03_fade_q2")
    for i, t in enumerate(["trafic radio", "energie", "acuratețea hărții", "toleranță la defecte"]):
        b = box(s, 0.9 + i * 2.75, 5.75, 2.5, 0.62, fill=NAVY2, radius=0.5, name=f"A04_zoom_chip{i}")
        label_in(b, t, size=15, color=WHITE)


def s_agenda():
    s = slide("agenda", notes="Agenda e interactivă: fiecare card duce la secțiunea lui, iar butonul Agendă de pe slide-uri "
                              "aduce înapoi aici.")
    motif(s, (10.6, 4.2, 5.2, 5.2, 10.85, 5.95))
    header(s, "Agenda", "Ce vă arătăm", 4)
    items = [("01", "Arhitectura și protocolul", "de la senzor la aplicație, cadrul de 22 B", "arch"),
             ("02", "Senzorul ultrasonic", "energie, latență și unde îl montăm", "sensor"),
             ("03", "Experimentul cu defecte", "4000 de senzori, atac radio, pene", "exp"),
             ("04", "Aplicația și piața privată", "harta live, abonamente, încredere", "app")]
    cards = []
    for i, (n, t, d, key) in enumerate(items):
        x = 0.75 + (i % 2) * 6.0
        y = 2.0 + (i // 2) * 2.35
        c = box(s, x, y, 5.6, 2.0, fill=WHITE, radius=0.1, name=f"A{3 + i:02d}_rise_card{i}")
        text(s, x + 0.4, y + 0.35, 1.2, 0.8, n, size=40, bold=True, color=AMBER, name=f"A{3 + i:02d}_rise_n{i}")
        text(s, x + 1.6, y + 0.42, 3.8, 0.5, t, size=21, bold=True, name=f"A{3 + i:02d}_rise_t{i}")
        text(s, x + 1.6, y + 0.98, 3.8, 0.7, d, size=15, color=SUB, name=f"A{3 + i:02d}_rise_d{i}")
        cards.append((c, key))
    text(s, 0.75, 6.85, 8, 0.35, "Apăsați pe un card pentru a sări la secțiune.", size=12, color=FAINT, name="A07_fade_hint")
    s.agenda_cards = cards


def s_arch():
    s = slide("arch", notes="Datele urcă de la senzori la aplicație. Tot lanțul e scris de noi, inclusiv brokerul MQTT, "
                            "pe care l-am verificat cu clientul standard paho-mqtt.")
    motif(s, (-3.0, -3.4, 6.0, 6.0, 2.62, 1.55))
    header(s, "01 · Arhitectura", "De la senzor la aplicație, în cinci pași", 5)
    home(s)
    nodes = [("4000 senzori", "ultrasonici"), ("Gateway", "validare, ACK"), ("Broker MQTT", "scris de la zero"),
             ("Backend", "stație de sol"), ("Aplicație", "+ dashboard")]
    labels = ["UDP · 22 B", "MQTT · QoS 1", "subscribe", "REST · WS"]
    bw, gap, y = 1.95, 0.55, 2.55
    for i, (t, d) in enumerate(nodes):
        x = 0.75 + i * (bw + gap)
        dark = i == 3
        b = box(s, x, y, bw, 1.45, fill=NAVY if dark else WHITE, line=None if dark else LINE, radius=0.14,
                name=f"A{3 + i:02d}_wipe_node{i}")
        label_in(b, [[(t, {"bold": True, "size": 18, "color": WHITE if dark else TEXT})],
                     [(d, {"size": 13, "color": ON_DARK2 if dark else SUB})]])
        if i < 4:
            ax = x + bw + 0.06
            arrow(s, ax, y + 0.72, ax + gap - 0.12, y + 0.72, name=f"A{3 + i:02d}_wipe_ar{i}")
            text(s, ax - 0.35, y - 0.42, gap + 0.6, 0.3, labels[i], size=11, color=SUB, align=PP_ALIGN.CENTER,
                 name=f"A{3 + i:02d}_fade_lab{i}")
    # sub gateway: ce face; sub broker: sursa satelitară
    gx = 0.75 + (bw + gap)
    text(s, gx - 0.2, 4.2, bw + 0.4, 1.2, ["ACK autentificat", "deduplicare, anti-replay", "store-and-forward"], size=13,
         color=SUB, align=PP_ALIGN.CENTER, name="A08_fade_gwnotes")
    bx = 0.75 + 2 * (bw + gap)
    cs = box(s, bx, 5.25, bw, 1.15, fill=TINT, radius=0.14, name="A09_rise_cubesat")
    label_in(cs, [[("CubeSat + bariere", {"bold": True, "size": 15})], [("la trecere, la 95 min", {"size": 12, "color": SUB})]])
    arrow(s, bx + bw / 2, 5.2, bx + bw / 2, 4.08, dash=True, color=FAINT, name="A09_fade_csar")
    text(s, bx + bw / 2 + 0.12, 4.45, 1.9, 0.5, "fereastră de contact", size=11, color=SUB, name="A09_fade_cslab")
    rx = 0.75 + 3 * (bw + gap)
    tip = box(s, rx, 4.35, 2 * bw + gap, 2.05, fill=WHITE, radius=0.1, name="A10_rise_tip")
    label_in(tip, [[("Plan de control", {"bold": True, "size": 16})],
                   [("backend-ul înrolează senzori noi și trimite comenzi prin topicuri MQTT reținute", {"size": 13, "color": SUB})]],
             align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.MIDDLE)


def s_frame():
    s = slide("frame", notes="Un mesaj are 22 de octeți. Același conținut în JSON are în jur de 150. Fiecare câmp are un "
                             "rol: CRC prinde erorile, HMAC respinge cadrele false, numărul de secvență blochează replay-ul.")
    motif(s, (9.8, 4.9, 5.4, 5.4, 9.73, 7.02))
    header(s, "01 · Protocolul", "22 de octeți în loc de 150", 6)
    home(s)
    fields = [("ver", 1, NAVY2), ("sensor_id", 4, NAVY), ("seq", 2, NAVY2), ("flag", 1, NAVY), ("bat", 2, NAVY2),
              ("dist", 2, NAVY), ("timestamp", 4, NAVY2), ("CRC", 2, GREEN), ("HMAC", 4, "B07A00")]
    x, unit, y = 0.75, 11.8 / 22, 2.25
    for i, (n, b, col) in enumerate(fields):
        w = b * unit
        seg = box(s, x + 0.02, y, w - 0.04, 0.95, fill=col, radius=0.08, name=f"A03_wipe_f{i}")
        seg.text_frame.margin_left = seg.text_frame.margin_right = 0
        label_in(seg, [[(n, {"bold": True, "size": 13 if b > 1 else 10, "color": WHITE})],
                       [(f"{b} B", {"size": 11, "color": "D6DCEB"})]])
        x += w
    text(s, 0.75, 3.35, 11.8, 0.35, "cadrul binar ParkSync, la scară: 1 bloc = 1 octet", size=12, color=FAINT,
         name="A04_fade_cap")
    full = 11.8
    text(s, 0.75, 4.05, 1.6, 0.4, "binar", size=15, bold=True, name="A05_fade_l1")
    box(s, 2.35, 4.08, full * 22 / 150 * (full - 1.6) / full, 0.38, fill=NAVY, radius=0.5, name="A05_wipe_b1")
    text(s, 2.35 + 1.55, 4.05, 2, 0.4, "22 B", size=15, bold=True, color=NAVY, name="A05_fade_v1")
    text(s, 0.75, 4.65, 1.6, 0.4, "JSON", size=15, bold=True, color=FAINT, name="A06_fade_l2")
    box(s, 2.35, 4.68, full - 1.6, 0.38, fill="C5CCDC", radius=0.5, name="A06_wipe_b2")
    text(s, 10.25, 4.12, 2.3, 0.4, "~7× mai mic", size=20, bold=True, color="B07A00", align=PP_ALIGN.RIGHT, name="A07_zoom_x7")
    pills = [("CRC-16", "erori de transmisie"), ("HMAC-SHA256", "cadre false"), ("Nr. secvență", "replay"),
             ("ACK 11 B", "livrare confirmată")]
    for i, (t, d) in enumerate(pills):
        b = box(s, 0.75 + i * 3.0, 5.55, 2.8, 1.1, fill=WHITE, radius=0.14, name=f"A{8 + i:02d}_rise_p{i}")
        label_in(b, [[(t, {"bold": True, "size": 16})], [(d, {"size": 13, "color": SUB})]])


def s_sensor():
    s = slide("sensor", dark=True, notes="Surpriza principală: la ultrasonic, nu radioul consumă, ci măsurarea. Confirmarea "
                                         "rapidă reduce latența de 2,4 ori practic fără energie în plus.")
    motif(s, (-3.2, 4.4, 6.4, 6.4, 3.04, 6.93))
    header(s, "02 · Senzorul ultrasonic", "Energia se duce pe măsurare, nu pe radio", 7)
    home(s)
    stat(s, 0.75, 2.1, 5.6, "67–92%", "din energia senzorului se consumă pe ping-urile ultrasonice", size=80, name_order=3)
    text(s, 0.75, 4.75, 5.4, 1.4, "Magnetometrul se trezește singur când vine o mașină. Ultrasonicul trebuie să „întrebe” "
                                  "periodic dacă locul e ocupat.", size=16, color=ON_DARK2, name="A04_fade_expl")
    data = CategoryChartData()
    data.categories = ["Fără confirmare rapidă", "Cu confirmare rapidă", "Magnetometru (referință)"]
    data.add_series("Latența p95 (s)", (211, 87, 20))
    gf = s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(6.9), Inches(2.05), Inches(5.7), Inches(3.6), data)
    gf.name = "A05_wipe_chart"
    ch = gf.chart
    style_chart(ch, dark=True, size=13)
    ch.has_title = True
    ch.chart_title.text_frame.text = "Latența p95 a detecției (s)"
    tr = ch.chart_title.text_frame.paragraphs[0].runs[0].font
    tr.size, tr.color.rgb, tr.name = Pt(14), rgb(ON_DARK), FONT
    ch.has_legend = False
    plot = ch.plots[0]
    plot.gap_width = 55
    plot.has_data_labels = True
    dl = plot.data_labels
    dl.font.size, dl.font.color.rgb, dl.position = Pt(14), rgb(WHITE), XL_LABEL_POSITION.OUTSIDE_END
    dl.number_format, dl.number_format_is_linked = '0" s"', False
    ser = plot.series[0]
    for i, col in enumerate([FAINT, AMBER, NAVY2]):
        pt = ser.points[i]
        pt.format.fill.solid()
        pt.format.fill.fore_color.rgb = rgb(col)
    ca, va = ch.category_axis, ch.value_axis
    ca.reverse_order = True
    ca.tick_labels.font.color.rgb = rgb(ON_DARK)
    axis_line(ca, True)
    va.visible = False
    va.has_major_gridlines = False
    va.maximum_scale = 260
    text(s, 6.9, 5.85, 5.7, 0.9, "Confirmare rapidă: K−1 citiri la 10 s, cu fereastra mai lungă decât trecerea unui pieton "
                                  "(~20 s), altfel apar detecții false.", size=13, color=ON_DARK2, name="A06_fade_note")


def s_mounts():
    s = slide("mounts", notes="Am optimizat 63 de configurații pentru două montaje. Pe baterie, în carosabil, ține 3 ani; "
                              "magnetometrul ar ține 10. Recomandarea: senzor pe stâlp, alimentat.")
    motif(s, (-2.8, 4.3, 5.6, 5.6, 2.6, 6.6))
    header(s, "02 · Montajul", "Unde montăm senzorul", 8)
    home(s)
    cards = [("În carosabil", "pe baterie", "3,0 ani", "autonomie", [("p95", "87 s"), ("acuratețe", "99,08%"), ("energie", "34 J/zi")], False),
             ("Pe stâlp sau tavan", "alimentat", "33 s", "latența p95", [("acuratețe", "99,53%"), ("energie", "141 J/zi"),
                                                                        ("sursă", "rețea / panou 0,5 W")], True),
             ("Magnetometru", "referință, nu cerința", "10 ani", "autonomie", [("p95", "20 s"), ("acuratețe", "99,64%"),
                                                                                ("energie", "10 J/zi")], False)]
    for i, (t, sub, big, bigl, rows, rec) in enumerate(cards):
        x = 0.75 + i * 4.0
        fill = NAVY if rec else WHITE
        tc, sc = (WHITE, ON_DARK2) if rec else (TEXT, SUB)
        box(s, x, 1.95, 3.7, 4.85, fill=fill, radius=0.08, name=f"A{3 + i:02d}_rise_c{i}")
        if rec:
            tag = box(s, x + 0.35, 2.25, 1.75, 0.38, fill=AMBER, radius=0.5, name=f"A{3 + i:02d}_rise_tag")
            label_in(tag, "RECOMANDAT", size=11, color=INK, bold=True)
        text(s, x + 0.35, 2.8, 3.1, 0.5, t, size=21, bold=True, color=tc, name=f"A{3 + i:02d}_rise_t{i}")
        text(s, x + 0.35, 3.25, 3.1, 0.4, sub, size=14, color=sc, name=f"A{3 + i:02d}_rise_s{i}")
        text(s, x + 0.35, 3.75, 3.1, 0.9, big, size=44, bold=True, color=AMBER if rec else NAVY, name=f"A{3 + i:02d}_rise_b{i}")
        text(s, x + 0.35, 4.55, 3.1, 0.35, bigl, size=13, color=sc, name=f"A{3 + i:02d}_rise_bl{i}")
        for j, (k, v) in enumerate(rows):
            yy = 5.15 + j * 0.47
            text(s, x + 0.35, yy, 1.4, 0.35, k, size=14, color=sc, name=f"A{3 + i:02d}_rise_rk{i}{j}")
            text(s, x + 1.55, yy, 1.85, 0.35, v, size=14, bold=True, color=tc, align=PP_ALIGN.RIGHT, name=f"A{3 + i:02d}_rise_rv{i}{j}")


def s_experiment():
    s = slide("exp", notes="Experimentul rulează rețeaua reală, nu doar o simulare: 4000 de procese-senzor virtuale trimit "
                           "UDP spre gateway, care publică în broker. Injectăm defectele pe rând.")
    motif(s, (10.3, -2.9, 5.6, 5.6, 10.45, 1.75))
    header(s, "03 · Experimentul", "4000 de senzori, o rețea reală, defecte injectate", 9)
    home(s)
    steps = [("1", "Regim normal", "măsurăm acuratețea și latența", NAVY),
             ("2", "Atac radio", "200 de cadre: MAC fals, ID necunoscut, corupte, replay", RED),
             ("3", "Brokerul cade", "oprit 15 s, apoi repornit", RED),
             ("4", "Gateway-ul cade", "oprit 10 s, apoi repornit", RED)]
    line = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(1.35), Inches(2.85), Inches(11.25), Inches(2.85))
    line.line.color.rgb = rgb(LINE)
    line.line.width = Pt(3)
    line.name = "A03_wipe_line"
    for i, (n, t, d, col) in enumerate(steps):
        x = 0.75 + i * 3.25
        c = box(s, x + 0.3, 2.45, 0.8, 0.8, fill=col, shape=MSO_SHAPE.OVAL, name=f"A{4 + i:02d}_zoom_dot{i}")
        label_in(c, n, size=22, color=WHITE, bold=True)
        text(s, x, 3.5, 3.0, 0.45, t, size=20, bold=True, name=f"A{4 + i:02d}_rise_st{i}")
        text(s, x, 4.0, 2.9, 1.0, d, size=14, color=SUB, name=f"A{4 + i:02d}_rise_sd{i}")
    for i, (t, d) in enumerate([("2% și 20%", "pierderi pe legătura radio"), ("coalescing vs FIFO", "politica buffer-ului din gateway"),
                                ("× 60", "timp simulat accelerat")]):
        b = box(s, 0.75 + i * 4.0, 5.45, 3.7, 1.15, fill=WHITE, radius=0.12, name=f"A{8 + i:02d}_rise_m{i}")
        label_in(b, [[(t, {"bold": True, "size": 19, "color": NAVY})], [(d, {"size": 13, "color": SUB})]])
    text(s, 0.75, 6.85, 11.5, 0.35, "Acuratețea hărții = procentul senzorilor pe care backend-ul îi arată exact în starea lor reală.",
         size=12, color=FAINT, name="A11_fade_def")


def s_results():
    s = slide("results", notes="Harta scade cât timp brokerul sau gateway-ul sunt oprite, dar revine la peste 99,9% în cel "
                               "mult 25 de secunde. La pana brokerului, gateway-ul ține aproape 4000 de mesaje și nu pierde niciunul.")
    motif(s, (10.6, 4.4, 5.4, 5.4, 10.9, 6.1))
    header(s, "03 · Rezultate", "Harta revine în sub 25 s după orice defect", 10)
    home(s)
    data = CategoryChartData()
    data.categories = ["Normal", "Atac radio", "Broker căzut", "Broker repornit", "Gateway căzut", "Gateway repornit", "După heartbeat"]
    data.add_series("coalescing, 2% pierderi", (99.97, 100.00, 91.95, 99.95, 94.12, 96.90, 99.95))
    data.add_series("coalescing, 20% pierderi", (99.77, 99.82, 91.67, 99.92, 94.29, 96.57, 99.87))
    data.add_series("FIFO, 2% pierderi", (99.92, 99.80, 91.82, 99.90, 94.27, 96.87, 99.97))
    gf = s.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS, Inches(0.6), Inches(1.85), Inches(8.3), Inches(5.0), data)
    gf.name = "A03_wipe_chart"
    ch = gf.chart
    style_chart(ch, size=12)
    ch.has_legend = True
    ch.legend.position = XL_LEGEND_POSITION.TOP
    ch.legend.include_in_layout = False
    ch.legend.font.size = Pt(12)
    va, ca = ch.value_axis, ch.category_axis
    va.minimum_scale, va.maximum_scale, va.major_unit = 90, 100, 2
    va.tick_labels.number_format, va.tick_labels.number_format_is_linked = '0"%"', False
    gridlines(va)
    axis_line(va, visible=False)
    axis_line(ca)
    ca.tick_labels.font.size = Pt(11)
    for ser, col, width in zip(ch.plots[0].series, [NAVY, AMBER, FAINT], [3, 2.25, 2.25]):
        ser.format.line.color.rgb = rgb(col)
        ser.format.line.width = Pt(width)
        ser.smooth = False
        ser.marker.style = XL_MARKER_STYLE.CIRCLE
        ser.marker.size = 7
        ser.marker.format.fill.solid()
        ser.marker.format.fill.fore_color.rgb = rgb(col)
        ser.marker.format.line.color.rgb = rgb(col)
    for i, (big, small, col) in enumerate([("3989", "mesaje ținute în buffer cât brokerul e oprit", NAVY),
                                           ("0", "mesaje pierdute la pana brokerului", GREEN),
                                           ("~25 s", "până la 99,9% după căderea gateway-ului", "B07A00")]):
        y = 1.95 + i * 1.65
        box(s, 9.3, y, 3.35, 1.45, fill=WHITE, radius=0.12, name=f"A{4 + i:02d}_rise_cb{i}")
        text(s, 9.6, y + 0.15, 2.9, 0.6, big, size=30, bold=True, color=col, name=f"A{4 + i:02d}_rise_cn{i}")
        text(s, 9.6, y + 0.78, 2.9, 0.6, small, size=12, color=SUB, name=f"A{4 + i:02d}_rise_cl{i}")


def s_numbers():
    s = slide("numbers", dark=True, notes="Cifrele pe care le reținem din experiment.")
    motif(s, (10.6, -3.4, 5.6, 5.6, 10.87, 0.69))
    header(s, "03 · Pe scurt", "Ce a arătat rețeaua reală", 11)
    home(s)
    stats = [("99,97%", "acuratețea hărții în regim normal"), ("150 / 150", "cadre invalide respinse, fără ACK"),
             ("0", "mesaje pierdute când a căzut brokerul"), ("99,77%", "acuratețe și la 20% pierderi radio")]
    for i, (big, small) in enumerate(stats):
        x = 0.75 + (i % 2) * 6.1
        y = 2.0 + (i // 2) * 2.35
        box(s, x, y, 5.7, 2.05, fill=NAVY, radius=0.1, name=f"A{3 + i:02d}_rise_bg{i}")
        text(s, x + 0.45, y + 0.3, 5.0, 1.0, big, size=50, bold=True, color=AMBER, name=f"A{3 + i:02d}_zoom_n{i}")
        text(s, x + 0.45, y + 1.3, 5.0, 0.5, small, size=16, color=ON_DARK2, name=f"A{3 + i:02d}_fade_l{i}")


def s_lessons():
    s = slide("lessons", notes="Trei defecte reale, găsite abia când am rulat rețeaua adevărată. Sunt în articol la lecții învățate.")
    motif(s, (9.9, -3.3, 6.0, 6.0, 10.33, 1.31))
    header(s, "03 · Lecții", "Ce n-a prins simularea", 12)
    home(s)
    cards = [("Socket UDP „surd” pe Windows", "După atac, ACK-urile spre portul închis al atacatorului dau WSAECONNRESET, "
                                              "iar bucla asyncio nu mai citește.", "SelectorEventLoop pentru UDP"),
             ("Colaps de congestie în broker", "Retrimiterea pe timer a mesajelor QoS 1 a îngropat backend-ul în duplicate: "
                                               "acuratețea a scăzut la 59%.", "retrimitere doar la reconectare"),
             ("Heartbeat-uri sincronizate", "Senzorii porniți odată trimiteau rafale de 4000 de mesaje la fiecare 20 s.",
              "decalaj aleator + jitter ±10%")]
    for i, (t, d, fix) in enumerate(cards):
        x = 0.75 + i * 4.0
        box(s, x, 2.0, 3.7, 4.7, fill=WHITE, radius=0.08, name=f"A{3 + i:02d}_rise_c{i}")
        ic = box(s, x + 0.35, 2.35, 0.7, 0.7, fill="FBE4E2", shape=MSO_SHAPE.OVAL, name=f"A{3 + i:02d}_rise_i{i}")
        label_in(ic, "!", size=22, color=RED, bold=True)
        text(s, x + 0.35, 3.25, 3.05, 0.9, t, size=19, bold=True, name=f"A{3 + i:02d}_rise_t{i}")
        text(s, x + 0.35, 4.15, 3.05, 1.6, d, size=14, color=SUB, name=f"A{3 + i:02d}_rise_d{i}")
        fx = box(s, x + 0.35, 5.85, 3.0, 0.55, fill="E3F4EE", radius=0.3, name=f"A{3 + i:02d}_rise_f{i}")
        label_in(fx, "✓  " + fix, size=12, color="0B6B4B", bold=True)


def s_app():
    s = slide("app", notes="Aplicația: fiecare loc dintr-o parcare publică, citit din senzori; abonamentul unui navetist; "
                           "rezervările. Rulează pe telefon prin Expo Go.")
    motif(s, (-3.0, 3.9, 6.0, 6.0, 2.82, 5.3))
    header(s, "04 · Aplicația", "Harta live, rezervări, abonamente", 13)
    home(s)
    shots = [("lot.png", "Fiecare loc, din senzori"), ("subscription.png", "Abonament pentru navetiști"),
             ("bookings.png", "Rezervările și abonamentele")]
    for i, (f, cap) in enumerate(shots):
        x = 1.35 + i * 3.85
        picture(s, SHOTS / f, x, 1.85, h=4.85, name=f"A{3 + i:02d}_rise_ph{i}")
        text(s, x - 0.4, 6.85, 3.05, 0.35, cap, size=14, color=SUB, align=PP_ALIGN.CENTER, name=f"A{3 + i:02d}_fade_cap{i}")


def s_market():
    s = slide("market", notes="Peste parcările publice: locuri private închiriate pe orar. Fiecare are senzorul lui, deci "
                              "sosirea și plecarea sunt măsurate. Marja de plecare se adaptează la punctualitatea fiecăruia.")
    motif(s, (10.4, -3.1, 5.8, 5.8, 10.33, 0.19))
    header(s, "04 · Piața privată", "Locuri private, verificate de senzor", 14)
    home(s)
    steps = [("Gazda își listează locul", "senzorul se înrolează automat prin MQTT"),
             ("Senzorul vede mașina", "sosirea apare în aplicație în ~4 s"),
             ("Plecarea se măsoară", "întârzierea nu se mai declară, se citește")]
    for i, (t, d) in enumerate(steps):
        y = 2.0 + i * 1.12
        dot = box(s, 0.75, y + 0.05, 0.55, 0.55, fill=NAVY, shape=MSO_SHAPE.OVAL, name=f"A{3 + i:02d}_zoom_sd{i}")
        label_in(dot, str(i + 1), size=15, color=WHITE, bold=True)
        text(s, 1.55, y, 5.0, 0.4, t, size=18, bold=True, name=f"A{3 + i:02d}_rise_st{i}")
        text(s, 1.55, y + 0.42, 5.0, 0.4, d, size=14, color=SUB, name=f"A{3 + i:02d}_rise_sd{i}")
    f = box(s, 0.75, 5.45, 5.8, 1.3, fill=NAVY, radius=0.12, name="A06_rise_formula")
    label_in(f, [[("B = m · ln(p / ε)", {"bold": True, "size": 24, "color": WHITE})],
                 [("marja de plecare, din punctualitatea dovedită a șoferului", {"size": 13, "color": ON_DARK2})]])
    data = CategoryChartData()
    data.categories = ["Fără marjă", "Marjă fixă 30 min", "Marjă adaptivă"]
    data.add_series("Conflicte la 1000 de rezervări", (10.5, 2.5, 1.5))
    gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(7.1), Inches(1.95), Inches(5.6), Inches(4.4), data)
    gf.name = "A07_wipe_chart"
    ch = gf.chart
    style_chart(ch, size=12)
    ch.has_title = True
    ch.chart_title.text_frame.text = "Conflicte la 1000 de rezervări"
    tr = ch.chart_title.text_frame.paragraphs[0].runs[0].font
    tr.size, tr.color.rgb, tr.name = Pt(14), rgb(TEXT), FONT
    ch.has_legend = False
    plot = ch.plots[0]
    plot.gap_width = 70
    plot.has_data_labels = True
    dl = plot.data_labels
    dl.font.size, dl.font.color.rgb, dl.position = Pt(14), rgb(TEXT), XL_LABEL_POSITION.OUTSIDE_END
    dl.number_format, dl.number_format_is_linked = "0.0", False
    for i, col in enumerate([FAINT, "C5CCDC", NAVY]):
        pt = plot.series[0].points[i]
        pt.format.fill.solid()
        pt.format.fill.fore_color.rgb = rgb(col)
    ch.value_axis.visible = False
    ch.value_axis.has_major_gridlines = False
    axis_line(ch.category_axis)
    text(s, 7.1, 6.45, 5.6, 0.5, "Simulare: 900 de șoferi, 350 de gazde, 8864 de cereri în 21 de zile.", size=12,
         color=FAINT, name="A08_fade_note")


def s_limits():
    s = slide("limits", notes="Spunem direct ce nu am demonstrat și ce urmează.")
    motif(s, (10.4, -3.3, 5.8, 5.8, 10.81, 1.15))
    header(s, "Onest", "Limite și pașii următori", 15)
    home(s)
    cols = [("Ce nu am demonstrat încă", RED, ["Ocuparea e simulată, nu măsurată pe străzi reale",
                                                "Energia per ping e o ipoteză, nemăsurată pe hardware",
                                                "Totul rulează pe un laptop: latența nu include radioul",
                                                "Brokerul nu are TLS și nici QoS 2"]),
            ("Ce urmează", GREEN, ["Prototip ESP32 + JSN-SR04T, cu energia măsurată",
                                   "LoRaWAN în locul UDP-ului simulat",
                                   "TLS între gateway și broker (sau Mosquitto)",
                                   "Buffer local în senzor, pentru căderea gateway-ului"])]
    for i, (t, col, items) in enumerate(cols):
        x = 0.75 + i * 6.1
        box(s, x, 1.95, 5.7, 4.85, fill=WHITE, radius=0.08, name=f"A{3 + i:02d}_rise_c{i}")
        text(s, x + 0.45, 2.3, 5.0, 0.5, t, size=21, bold=True, color=col, name=f"A{3 + i:02d}_rise_t{i}")
        for j, it in enumerate(items):
            yy = 3.05 + j * 0.9
            d = box(s, x + 0.45, yy + 0.08, 0.2, 0.2, fill=col, shape=MSO_SHAPE.OVAL, name=f"A{3 + i:02d}_rise_dot{i}{j}")
            text(s, x + 0.85, yy, 4.6, 0.8, it, size=16, name=f"A{3 + i:02d}_rise_it{i}{j}")


def s_end():
    s = slide("end", dark=True, notes="Răspunsul la întrebarea experimentală, în trei rânduri. Codul și datele sunt publice.")
    motif(s, (7.2, -1.6, 8.4, 8.4, 14.05, 3.0))
    text(s, 0.75, 0.62, 9, 0.4, "CONCLUZIE", size=13, color=AMBER, bold=True, name="A01_fade_k")
    text(s, 0.75, 1.0, 11, 0.9, "Răspunsul la întrebare", size=40, bold=True, name="A02_rise_t")
    rows = [("18×", "mai puțin trafic radio decât raportarea periodică, cu acuratețe peste 99%"),
            ("67–92%", "din energie se duce pe măsurare: senzorul se montează pe stâlp, alimentat"),
            ("< 25 s", "până când harta revine după pene; atacurile radio nu trec")]
    for i, (big, small) in enumerate(rows):
        y = 2.35 + i * 1.18
        text(s, 0.75, y, 2.7, 0.9, big, size=40, bold=True, color=AMBER, name=f"A{3 + i:02d}_rise_b{i}")
        text(s, 3.5, y + 0.14, 8.5, 0.9, small, size=20, color=WHITE, name=f"A{3 + i:02d}_rise_s{i}")
    link = text(s, 0.75, 6.05, 7.5, 0.4, "github.com/cibu-eduard-30122/parksync", size=16, color=ON_DARK2, name="A06_fade_link")
    link.click_action.hyperlink.address = "https://github.com/cibu-eduard-30122/parksync"
    text(s, 0.75, 6.45, 9, 0.35, "Eduard-George Cibu · Alex Goga · Vlad Botanel · Mihnea Dobocan", size=13, color=ON_DARK2,
         name="A06_fade_team")
    text(s, 8.3, 5.75, 4.3, 1.0, "Întrebări?", size=48, bold=True, align=PP_ALIGN.RIGHT, name="A07_zoom_q")


def build():
    for f in (s_title, s_problem, s_question, s_agenda, s_arch, s_frame, s_sensor, s_mounts, s_experiment, s_results,
              s_numbers, s_lessons, s_app, s_market, s_limits, s_end):
        f()
    agenda = SLIDES["agenda"]
    for card, key in agenda.agenda_cards:
        card.click_action.target_slide = SLIDES[key]
    for key, s in SLIDES.items():
        for sh in s.shapes:
            if sh.name == "nav_home":
                sh.click_action.target_slide = agenda
    prs.core_properties.title = "ParkSync"
    prs.core_properties.author = "Eduard-George Cibu, Alex Goga, Vlad Botanel, Mihnea Dobocan"
    prs.save(OUT)
    print("salvat:", OUT)


# ------------------------------------------------------------------ animații (PowerPoint COM)
def animate():
    import win32com.client as win32
    c = win32.constants
    app = win32.gencache.EnsureDispatch("PowerPoint.Application")
    deck = app.Presentations.Open(str(OUT), WithWindow=False)
    effects = {"fade": c.msoAnimEffectFade, "rise": c.msoAnimEffectRiseUp, "wipe": c.msoAnimEffectWipe,
               "zoom": c.msoAnimEffectFadedZoom}
    pat = re.compile(r"^A(\d+)_([a-z]+)_")
    try:
        for sld in deck.Slides:
            t = sld.SlideShowTransition
            t.EntryEffect = c.ppEffectMorphByObject
            t.Duration = 0.9
            items = []
            for sh in sld.Shapes:
                m = pat.match(sh.Name)
                if m:
                    items.append((int(m.group(1)), sh.ZOrderPosition, m.group(2), sh))
            items.sort(key=lambda x: (x[0], x[1]))
            prev = None
            for order, _, kind, sh in items:
                trig = c.msoAnimTriggerWithPrevious if order == prev else c.msoAnimTriggerAfterPrevious
                eff = sld.TimeLine.MainSequence.AddEffect(sh, effects.get(kind, c.msoAnimEffectFade), 0, trig)
                if kind == "wipe":
                    eff.EffectParameters.Direction = c.msoAnimDirectionLeft
                eff.Timing.Duration = 0.45 if kind != "wipe" else 0.55
                eff.Timing.TriggerDelayTime = 0.0 if order == prev else 0.05
                prev = order
        print("animații:", sum(s.TimeLine.MainSequence.Count for s in deck.Slides))
        deck.Save()
        PREVIEW.mkdir(exist_ok=True)
        for old in PREVIEW.glob("*.png"):
            old.unlink()
        for i, sld in enumerate(deck.Slides, start=1):
            sld.Export(str(PREVIEW / f"slide-{i:02d}.png"), "PNG", 1600, 900)
        print("animat și exportat:", deck.Slides.Count, "slide-uri")
    finally:
        deck.Close()


if __name__ == "__main__":
    build()
    if "--no-anim" not in sys.argv:
        animate()
