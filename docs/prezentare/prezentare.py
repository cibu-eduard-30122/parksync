"""Prezentarea ParkSync: construită cu python-pptx, apoi animată în PowerPoint (COM): tranziții Morph între slide-uri,
animații de intrare pe fiecare element, agendă cu link-uri. Rulare (Windows + PowerPoint, cu fonturile Barlow instalate
prin instaleaza_fonturi.ps1):

    python docs/prezentare/prezentare.py

Ieșire: docs/prezentare/ParkSync_prezentare.pptx (cu fonturile încorporate) și previzualizări în docs/prezentare/preview/.
Convenții: o formă numită „A<ordine>_<efect>_...” primește o animație de intrare; aceeași ordine = pornesc împreună.

Aspectul vine din aplicație: fonturile Barlow, albastrul #2B47F5, galbenul senzorului, semnul cu locurile de parcare.
Imaginile din art/: harta 3D de noapte a Clujului (MapLibre + OpenFreeMap, cu parcările din backend), radarul randat
din componenta Radar de la React Bits și capturi din aplicația web (vezi art/README.md).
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
from pptx.util import Inches, Pt

HERE = pathlib.Path(__file__).resolve().parent
ART = HERE / "art"
OUT = HERE / "ParkSync_prezentare.pptx"
TMP = HERE / "ParkSync_prezentare.tmp.pptx"
PREVIEW = HERE / "preview"

W, H = 13.333, 7.5
# familie, bold: așa le vede Windows după instalare (Semi Condensed și Condensed există doar în greutatea Bold)
FACES = {"body": ("Barlow", False), "medium": ("Barlow Medium", False), "semi": ("Barlow SemiBold", False),
         "head": ("Barlow Semi Condensed", True), "num": ("Barlow Condensed", True)}
INK, BLUE, BLUE_D, BLUE_T = "081229", "2B47F5", "1F35C4", "EEF1FE"
YEL, MINT, GREEN, RED = "FFC21A", "7FE3B8", "067A48", "D92D20"
WHITE, TEXT, SUB, FAINT, LINE = "FFFFFF", "0B1533", "4A5572", "8A93A8", "DDE2EF"
ON_DARK, ON_DARK2, ON_DARK3 = "FFFFFF", "C9D4F2", "8D9AC2"
ON_BLUE = "DCE2FF"


def rgb(h):
    return RGBColor.from_string(h)


prs = Presentation()
prs.slide_width, prs.slide_height = Inches(W), Inches(H)
BLANK = prs.slide_layouts[6]
SLIDES = {}


# ------------------------------------------------------------------ primitive
def slide(key, bg=WHITE, notes=""):
    s = prs.slides.add_slide(BLANK)
    fill = s.background.fill
    fill.solid()
    fill.fore_color.rgb = rgb(bg)
    s.dark = bg != WHITE
    SLIDES[key] = s
    if notes:
        s.notes_slide.notes_text_frame.text = notes
    return s


def text(s, x, y, w, h, content, size=16, color=None, face="body", bold=False, align=PP_ALIGN.LEFT, name=None,
         anchor=MSO_ANCHOR.TOP, spacing=None, line=None):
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
        if line:
            para.line_spacing = line
        runs = p if isinstance(p, list) else [(p, {})]
        for t, o in runs:
            r = para.add_run()
            r.text = t
            fam, b = FACES[o.get("face", "semi" if bold else face)]
            r.font.name = fam
            r.font.bold = b
            r.font.size = Pt(o.get("size", size))
            r.font.color.rgb = rgb(o.get("color", col))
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
    return sh


def dot(s, cx, cy, d, fill, name=None, line=None, lw=1.0):
    return box(s, cx - d / 2, cy - d / 2, d, d, fill=fill, line=line, lw=lw, shape=MSO_SHAPE.OVAL, name=name)


def label_in(sh, content, size=14, color=TEXT, face="body", align=PP_ALIGN.CENTER):
    tf = sh.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    paras = content if isinstance(content, list) else [content]
    for i, p in enumerate(paras):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.alignment = align
        runs = p if isinstance(p, list) else [(p, {})]
        for t, o in runs:
            r = para.add_run()
            r.text = t
            fam, b = FACES[o.get("face", face)]
            r.font.name, r.font.bold = fam, b
            r.font.size = Pt(o.get("size", size))
            r.font.color.rgb = rgb(o.get("color", color))


def rule(s, x1, y1, x2, y2, color=LINE, width=1.0, dash=False, name=None):
    c = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = rgb(color)
    c.line.width = Pt(width)
    if dash:
        c.line.dash_style = 4
    if name:
        c.name = name
    return c


def picture(s, file, x, y, w=None, h=None, name=None):
    pic = s.shapes.add_picture(str(ART / file), Inches(x), Inches(y), width=Inches(w) if w else None,
                               height=Inches(h) if h else None)
    if name:
        pic.name = name
    return pic


def backdrop(s, file, x=0, y=0, w=W, name="backdrop"):
    """Imagine de fundal (harta, radarul), trimisă în spatele conținutului. Poate ieși din slide: se taie la proiecție."""
    pic = picture(s, file, x, y, w=w, name=name)
    tree = s.shapes._spTree
    tree.remove(pic._element)
    tree.insert(2, pic._element)
    return pic


def phone(s, file, x, y, h, name=None):
    """Captură din aplicație, cu colțuri rotunjite și o ramă subțire, ca un telefon."""
    pic = picture(s, file, x, y, h=h, name=name)
    pic.auto_shape_type = MSO_SHAPE.ROUNDED_RECTANGLE
    geom = pic._element.spPr.find(qn("a:prstGeom"))             # python-pptx nu expune ajustarea pe imagini
    av = geom.find(qn("a:avLst"))
    if av is None:
        av = geom.makeelement(qn("a:avLst"), {})
        geom.append(av)
    av.append(av.makeelement(qn("a:gd"), {"name": "adj", "fmla": "val 12000"}))
    pic.line.color.rgb = rgb(TEXT)
    pic.line.width = Pt(5)
    return pic


def header(s, title, w=11.8):
    text(s, 0.75, 0.6, w, 1.3, title, size=40, face="head", name="A02_rise_title", line=0.92)


def footer(s, section, n):
    """Semnul ParkSync duce înapoi la agendă; lângă el, secțiunea în care suntem."""
    picture(s, "mark.png", 0.75, 6.9, w=0.3, name="nav_home")      # legat de agendă în build()
    text(s, 1.17, 6.93, 5, 0.3, section, size=11, color=ON_DARK3 if s.dark else FAINT, face="medium")
    text(s, W - 1.35, 6.93, 0.6, 0.3, str(n), size=11, color=ON_DARK3 if s.dark else FAINT, face="medium",
         align=PP_ALIGN.RIGHT)


def style_chart(chart, dark=False, size=12):
    chart.font.name = "Barlow"
    chart.font.size = Pt(size)
    chart.font.color.rgb = rgb(ON_DARK2 if dark else SUB)


def data_labels(plot, color, fmt, size=18):
    plot.has_data_labels = True
    dl = plot.data_labels
    dl.font.name, dl.font.bold = "Barlow Condensed", True
    dl.font.size, dl.font.color.rgb = Pt(size), rgb(color)
    dl.number_format, dl.number_format_is_linked = fmt, False
    return dl


def axis_line(axis, dark=False, visible=True):
    if visible:
        axis.format.line.color.rgb = rgb("2A3A6B" if dark else LINE)
    else:
        axis.format.line.fill.background()


# ------------------------------------------------------------------ slide-uri
def s_title():
    s = slide("title", bg=INK, notes="Ne prezentăm: echipa și tema. ParkSync e un sistem IoT pentru parcările din Cluj, "
                                     "cu senzori ultrasonici, gateway, MQTT, backend și aplicație. În spate: Clujul noaptea, "
                                     "cu parcările publice din backend-ul nostru.")
    backdrop(s, "title_map.jpg", name="map")
    picture(s, "mark.png", 0.75, 0.7, w=0.62, name="A01_zoom_logo")
    text(s, 0.66, 2.3, 9, 1.8, "ParkSync", size=124, face="head", name="A02_rise_title", line=0.9)
    text(s, 0.75, 4.15, 6.2, 1.0, "Rețea IoT de senzori ultrasonici pentru parcările din Cluj-Napoca", size=26,
         color=ON_DARK2, name="A03_fade_sub", line=1.05)
    text(s, 0.75, 5.9, 9, 0.4, "Eduard-George Cibu, Alex Goga, Vlad Botanel, Mihnea Dobocan", size=17, face="medium",
         name="A04_fade_team")
    text(s, 0.75, 6.32, 9, 0.35, "Rețele de calculatoare, Facultatea de Automatică și Calculatoare, UTCN", size=12,
         color=ON_DARK3, name="A04_fade_univ")
    text(s, W - 5.3, 6.98, 4.55, 0.3, "Parcările publice din Cluj, din backend-ul ParkSync. Hartă © OpenStreetMap", size=10,
         color=ON_DARK3, align=PP_ALIGN.RIGHT)


def s_problem():
    s = slide("problem", notes="Cluj are un singur precedent public: CityParking, 367 de locuri cu senzori. Restul orașului, "
                               "zeci de mii de locuri, e invizibil: bara arată cât de puțin din oraș e acoperit. "
                               "Asta produce trafic de căutare.")
    header(s, "Orașul nu știe unde e loc liber", w=7.2)
    text(s, 0.66, 1.65, 6.5, 2.0, "367", size=150, face="num", color=BLUE, name="A03_zoom_stat", line=0.85)
    text(s, 0.75, 3.7, 6.3, 0.7, "locuri cu senzori în tot Clujul (CityParking Cluj, 2020)", size=18, color=SUB,
         name="A03_fade_statl")
    box(s, 0.75, 4.6, 6.3, 0.36, fill="E3E7F3", shape=MSO_SHAPE.RECTANGLE, name="A04_wipe_all")
    box(s, 0.75, 4.6, max(6.3 * 367 / 32400, 0.07), 0.36, fill=BLUE, shape=MSO_SHAPE.RECTANGLE, name="A04_wipe_part")
    text(s, 0.75, 5.05, 1.5, 0.3, "367", size=13, color=BLUE, face="semi", name="A04_fade_bl1")
    text(s, 2.0, 5.05, 5.05, 0.3, "~32.400 locuri publice estimate din OpenStreetMap", size=13, color=SUB,
         align=PP_ALIGN.RIGHT, name="A04_fade_bl2")
    text(s, 0.75, 5.75, 6.3, 0.8, [[("Restul se caută „pe ocolite”: ", {"face": "semi"}),
                                    ("trafic de căutare, timp pierdut, emisii.", {})]], size=18, name="A05_fade_insight")
    phone(s, "app_night.png", 8.95, 0.7, h=5.75, name="A06_rise_phone")
    text(s, 8.0, 6.55, 4.6, 0.3, "Harta ParkSync, date live, noaptea", size=11, color=FAINT, align=PP_ALIGN.CENTER,
         name="A06_fade_cap")
    footer(s, "Problema", 2)


def s_question():
    s = slide("question", bg=INK, notes="Întrebarea experimentală, cerută de curs. Tot ce urmează măsoară răspunsul la ea.")
    backdrop(s, "radar_tilt_t.png", x=3.4, y=2.85, w=13.0, name="radar")
    text(s, 0.75, 0.95, 11.6, 2.6, "Cât de mult putem reduce traficul radio și consumul unui senzor ultrasonic "
                                   "fără ca harta locurilor libere să devină mai puțin corectă?", size=40, face="head",
         name="A02_rise_q", line=0.95)
    text(s, 0.75, 3.5, 10.6, 0.9, "…și cum rezistă sistemul la pierderi de pachete, pene și atacuri radio?", size=24,
         color=YEL, name="A03_fade_q2")
    for i, t in enumerate(["trafic radio", "energie", "acuratețea hărții", "toleranță la defecte"]):
        x = 0.75 + i * 2.75
        dot(s, x + 0.08, 4.97, 0.16, YEL, name=f"A04_zoom_md{i}")
        text(s, x + 0.32, 4.8, 2.4, 0.4, t, size=18, face="medium", name=f"A04_zoom_m{i}")
    footer(s, "Întrebarea", 3)


def s_agenda():
    s = slide("agenda", bg=BLUE, notes="Agenda e interactivă: fiecare loc de parcare duce la secțiunea lui, iar semnul "
                                       "ParkSync din colțul slide-urilor aduce înapoi aici.")
    header(s, "Ce vă arătăm")
    items = [("Arhitectura și protocolul", "de la senzor la aplicație, cadrul de 22 B", "arch"),
             ("Senzorul ultrasonic", "energie, latență și unde îl montăm", "sensor"),
             ("Experimentul cu defecte", "4000 de senzori, atac radio, pene", "exp"),
             ("Aplicația și piața privată", "harta live, abonamente, încredere", "app")]
    x0, bw, top, bot = 0.75, 2.95, 1.9, 6.15
    for i in range(5):
        rule(s, x0 + i * bw, top, x0 + i * bw, bot, color="A3B1FB", width=4, name=f"A03_fade_v{i}")
    rule(s, x0, bot, x0 + 4 * bw, bot, color="A3B1FB", width=4, name="A03_fade_base")
    bays = []
    for i, (t, d, key) in enumerate(items):
        x = x0 + i * bw
        hit = box(s, x + 0.08, top, bw - 0.16, bot - top - 0.08, fill=BLUE, shape=MSO_SHAPE.RECTANGLE,
                  name=f"A{4 + i:02d}_fade_hit{i}")
        tt = text(s, x + 0.3, top + 0.35, bw - 0.6, 1.0, t, size=23, face="head", name=f"A{4 + i:02d}_rise_t{i}", line=0.95)
        dd = text(s, x + 0.3, top + 1.4, bw - 0.6, 1.2, d, size=15, color=ON_BLUE, name=f"A{4 + i:02d}_rise_d{i}")
        cx = x + bw / 2
        ring = dot(s, cx, bot - 0.75, 0.5, WHITE, name=f"A{4 + i:02d}_zoom_r{i}")
        sens = dot(s, cx, bot - 0.75, 0.32, YEL, name=f"A{4 + i:02d}_zoom_s{i}")
        bays.append(([hit, tt, dd, ring, sens], key))
    text(s, 0.75, 6.45, 9, 0.3, "Apăsați pe un loc ca să săriți la secțiunea lui.", size=12, color=ON_BLUE,
         name="A08_fade_hint")
    text(s, W - 1.35, 6.93, 0.6, 0.3, "4", size=11, color=ON_BLUE, face="medium", align=PP_ALIGN.RIGHT)
    s.agenda_bays = bays


def s_arch():
    s = slide("arch", notes="Datele urcă de la senzori la aplicație, ca pe o linie de tramvai. Tot lanțul e scris de noi, "
                            "inclusiv brokerul MQTT, pe care l-am verificat cu clientul standard paho-mqtt. Sus, ramura "
                            "satelitară: un CubeSat descarcă datele barierelor la fiecare trecere.")
    header(s, "De la senzor la aplicație, în cinci pași")
    nodes = [("4000 senzori", "ultrasonici"), ("Gateway", "validare, ACK"), ("Broker MQTT", "scris de la zero"),
             ("Backend", "stație de sol"), ("Aplicație", "și dashboard")]
    labels = ["UDP, 22 B", "MQTT, QoS 1", "subscribe", "REST, WebSocket"]
    xs = [1.55 + i * 2.55 for i in range(5)]
    ly = 3.45
    rule(s, xs[0], ly, xs[4], ly, color=BLUE, width=10, name="A03_wipe_line")
    for i, (t, d) in enumerate(nodes):
        x = xs[i]
        dot(s, x, ly, 0.46, YEL if i == 3 else WHITE, line=TEXT, lw=4.5, name=f"A{3 + i:02d}_zoom_st{i}")
        text(s, x - 1.25, 3.88, 2.5, 0.45, t, size=20, face="head", align=PP_ALIGN.CENTER, name=f"A{3 + i:02d}_rise_n{i}")
        text(s, x - 1.25, 4.32, 2.5, 0.4, d, size=14, color=SUB, align=PP_ALIGN.CENTER, name=f"A{3 + i:02d}_rise_d{i}")
        if i < 4:
            mid = (xs[i] + xs[i + 1]) / 2
            text(s, mid - 1.0, 3.0, 2.0, 0.3, labels[i], size=12, color=BLUE, face="semi", align=PP_ALIGN.CENTER,
                 name=f"A{3 + i:02d}_fade_l{i}")
    text(s, xs[1] - 1.3, 4.9, 2.6, 1.1, ["ACK autentificat", "deduplicare, anti-replay", "store-and-forward"], size=13,
         color=SUB, align=PP_ALIGN.CENTER, name="A08_fade_gw")
    # ramura satelitară, deasupra liniei
    rule(s, xs[2], 2.15, xs[2], ly - 0.25, color=FAINT, width=2.5, dash=True, name="A09_fade_br")
    dot(s, xs[2], 1.98, 0.34, WHITE, line=FAINT, lw=3, name="A09_zoom_cs")
    text(s, xs[2] + 0.35, 1.8, 5.4, 0.5, [[("CubeSat și bariere  ", {"face": "semi", "size": 15}),
                                           ("la trecere, o dată la 95 min", {"size": 13, "color": SUB})]],
         name="A09_fade_cst")
    text(s, xs[2] + 0.15, 2.5, 2.2, 0.3, "fereastră de contact", size=11, color=FAINT, name="A09_fade_csl")
    text(s, 8.1, 5.2, 4.5, 1.2, [[("Plan de control", {"face": "semi", "size": 16})],
                                 [("backend-ul înrolează senzori noi și trimite comenzi prin topicuri MQTT reținute",
                                   {"size": 13, "color": SUB})]], name="A10_rise_ctrl")
    footer(s, "Arhitectura", 5)


def s_frame():
    s = slide("frame", notes="Un mesaj are 22 de octeți. Același conținut în JSON are în jur de 150. Fiecare câmp are un "
                             "rol: CRC prinde erorile, HMAC respinge cadrele false, numărul de secvență blochează replay-ul.")
    header(s, "22 de octeți în loc de 150")
    fields = [("ver", 1, BLUE_D), ("sensor_id", 4, BLUE), ("seq", 2, BLUE_D), ("flag", 1, BLUE), ("bat", 2, BLUE_D),
              ("dist", 2, BLUE), ("timestamp", 4, BLUE_D), ("CRC", 2, GREEN), ("HMAC", 4, YEL)]
    x, unit, y = 0.75, 11.8 / 22, 2.0
    for i, (n, b, col) in enumerate(fields):
        w = b * unit
        on = TEXT if col == YEL else WHITE
        seg = box(s, x + 0.025, y, w - 0.05, 1.0, fill=col, radius=0.08, name=f"A03_wipe_f{i}")
        label_in(seg, [[(n, {"face": "semi", "size": 13 if b > 1 else 10, "color": on})],
                       [(f"{b} B", {"size": 11, "color": "5A4300" if col == YEL else "D6DCFB"})]])
        x += w
    text(s, 0.75, 3.12, 11.8, 0.35, "cadrul binar ParkSync, la scară: un bloc de lățime = un octet", size=12, color=FAINT,
         name="A04_fade_cap")
    full = 11.8
    text(s, 0.75, 3.92, 1.6, 0.4, "binar", size=15, face="semi", name="A05_fade_l1")
    bw = (full - 1.6) * 22 / 150
    box(s, 2.35, 3.96, bw, 0.36, fill=BLUE, shape=MSO_SHAPE.RECTANGLE, name="A05_wipe_b1")
    text(s, 2.35 + bw + 0.15, 3.92, 2, 0.4, "22 B", size=15, face="semi", color=BLUE, name="A05_fade_v1")
    text(s, 0.75, 4.52, 1.6, 0.4, "JSON", size=15, face="semi", color=FAINT, name="A06_fade_l2")
    box(s, 2.35, 4.56, full - 1.6, 0.36, fill="C9D0E4", shape=MSO_SHAPE.RECTANGLE, name="A06_wipe_b2")
    text(s, 9.6, 3.85, 2.95, 0.5, "~7× mai mic", size=26, face="head", color=BLUE, align=PP_ALIGN.RIGHT, name="A07_zoom_x7")
    legend = [("CRC-16", "erori de transmisie", GREEN), ("HMAC-SHA256", "cadre false", YEL),
              ("Nr. de secvență", "replay", BLUE_D), ("ACK de 11 B", "livrare confirmată", TEXT)]
    for i, (t, d, col) in enumerate(legend):
        x = 0.75 + i * 3.0
        box(s, x, 5.58, 0.2, 0.2, fill=col, radius=0.25, name=f"A{8 + i:02d}_rise_k{i}")
        text(s, x + 0.34, 5.48, 2.6, 0.4, t, size=17, face="semi", name=f"A{8 + i:02d}_rise_t{i}")
        text(s, x + 0.34, 5.9, 2.6, 0.4, d, size=14, color=SUB, name=f"A{8 + i:02d}_rise_d{i}")
    footer(s, "Protocolul", 6)


def s_sensor():
    s = slide("sensor", bg=INK, notes="Surpriza principală: la ultrasonic, nu radioul consumă, ci măsurarea. Confirmarea "
                                      "rapidă reduce latența de 2,4 ori practic fără energie în plus.")
    backdrop(s, "radar_sweep_sq.png", x=8.3, y=-1.3, w=5.5, name="radar")
    header(s, "Energia se duce pe măsurare, nu pe radio", w=6.6)
    text(s, 0.66, 2.0, 7.2, 2.1, "67–92%", size=150, face="num", color=YEL, name="A03_zoom_stat", line=0.85)
    text(s, 0.75, 4.05, 6.0, 0.8, "din energia senzorului se consumă pe ping-urile ultrasonice", size=19, color=ON_DARK2,
         name="A03_fade_statl")
    text(s, 0.75, 5.0, 6.0, 1.0, "Magnetometrul se trezește singur când vine o mașină. Ultrasonicul trebuie să „întrebe” "
                                 "periodic dacă locul e ocupat.", size=15, color=ON_DARK3, name="A04_fade_expl")
    data = CategoryChartData()
    data.categories = ["Fără confirmare rapidă", "Cu confirmare rapidă", "Magnetometru (referință)"]
    data.add_series("Latența p95 (s)", (211, 87, 20))
    gf = s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(7.35), Inches(4.5), Inches(5.3), Inches(1.9), data)
    gf.name = "A05_wipe_chart"
    ch = gf.chart
    style_chart(ch, dark=True, size=12)
    ch.has_title = True
    ch.chart_title.text_frame.text = "Latența p95 a detecției (s)"
    tr = ch.chart_title.text_frame.paragraphs[0].runs[0].font
    tr.size, tr.color.rgb, tr.name, tr.bold = Pt(13), rgb(ON_DARK), "Barlow SemiBold", False
    ch.has_legend = False
    plot = ch.plots[0]
    plot.gap_width = 45
    data_labels(plot, WHITE, '0" s"').position = XL_LABEL_POSITION.OUTSIDE_END
    for i, col in enumerate(["3A4A7A", YEL, MINT]):
        pt = plot.series[0].points[i]
        pt.format.fill.solid()
        pt.format.fill.fore_color.rgb = rgb(col)
    ca, va = ch.category_axis, ch.value_axis
    ca.reverse_order = True
    ca.tick_labels.font.color.rgb = rgb(ON_DARK2)
    axis_line(ca, True)
    va.visible = False
    va.has_major_gridlines = False
    va.maximum_scale = 270
    text(s, 7.45, 6.4, 5.2, 0.5, "Confirmare rapidă: K−1 citiri la 10 s, cu fereastra mai lungă decât trecerea unui pieton "
                                 "(~20 s), altfel apar detecții false.", size=12, color=ON_DARK3, name="A06_fade_note")
    footer(s, "Senzorul", 7)


def s_mounts():
    s = slide("mounts", notes="Am optimizat 63 de configurații pentru două montaje. Pe baterie, în carosabil, ține 3 ani; "
                              "magnetometrul ar ține 10. Recomandarea: senzor pe stâlp, alimentat.")
    header(s, "Unde montăm senzorul")
    cols = [("În carosabil", "pe baterie", "3,0 ani", "autonomie",
             [("p95", "87 s"), ("acuratețe", "99,08%"), ("energie", "34 J/zi")], False),
            ("Pe stâlp sau tavan", "alimentat", "33 s", "latența p95",
             [("acuratețe", "99,53%"), ("energie", "141 J/zi"), ("sursă", "rețea / panou 0,5 W")], True),
            ("Magnetometru", "referință, nu cerința", "10 ani", "autonomie",
             [("p95", "20 s"), ("acuratețe", "99,64%"), ("energie", "10 J/zi")], False)]
    for i, (t, sub, big, bigl, rows, rec) in enumerate(cols):
        x = 0.75 + i * 4.2
        tc, sc = (WHITE, ON_BLUE) if rec else (TEXT, SUB)
        if rec:
            box(s, x - 0.35, 1.75, 4.0, 5.0, fill=BLUE, radius=0.06, name=f"A{3 + i:02d}_rise_panel")
            tag = box(s, x, 2.02, 1.4, 0.36, fill=YEL, radius=0.5, name=f"A{3 + i:02d}_rise_tag")
            label_in(tag, "Recomandat", size=12, color=TEXT, face="semi")
        text(s, x, 2.6, 3.3, 0.5, t, size=24, face="head", color=tc, name=f"A{3 + i:02d}_rise_t{i}")
        text(s, x, 3.08, 3.3, 0.4, sub, size=15, color=sc, name=f"A{3 + i:02d}_rise_s{i}")
        bigc = YEL if rec else (BLUE if i == 0 else FAINT)
        text(s, x, 3.5, 3.3, 1.0, big, size=60, face="num", color=bigc, name=f"A{3 + i:02d}_rise_b{i}", line=0.9)
        text(s, x, 4.48, 3.3, 0.35, bigl, size=14, color=sc, name=f"A{3 + i:02d}_rise_bl{i}")
        for j, (k, v) in enumerate(rows):
            yy = 5.08 + j * 0.47
            rule(s, x, yy - 0.08, x + 3.25, yy - 0.08, color="5A72F7" if rec else LINE, width=0.75)
            text(s, x, yy, 1.4, 0.35, k, size=14, color=sc, name=f"A{3 + i:02d}_rise_rk{i}{j}")
            text(s, x + 1.2, yy, 2.05, 0.35, v, size=14, face="semi", color=tc, align=PP_ALIGN.RIGHT,
                 name=f"A{3 + i:02d}_rise_rv{i}{j}")
    footer(s, "Montajul", 8)


def s_experiment():
    s = slide("exp", notes="Experimentul rulează rețeaua reală, nu doar o simulare: 4000 de procese-senzor virtuale trimit "
                           "UDP spre gateway, care publică în broker. Injectăm defectele pe rând.")
    header(s, "4000 de senzori, o rețea reală, defecte injectate")
    steps = [("Regim normal", "măsurăm acuratețea și latența", BLUE),
             ("Atac radio", "200 de cadre: MAC fals, ID necunoscut, corupte, replay", RED),
             ("Brokerul cade", "oprit 15 s, apoi repornit", RED),
             ("Gateway-ul cade", "oprit 10 s, apoi repornit", RED)]
    rule(s, 1.15, 2.6, 11.15, 2.6, color=LINE, width=3, name="A03_wipe_line")
    for i, (t, d, col) in enumerate(steps):
        x = 0.75 + i * 3.25
        c = dot(s, x + 0.4, 2.6, 0.66, col, name=f"A{4 + i:02d}_zoom_dot{i}")
        label_in(c, str(i + 1), size=20, color=WHITE, face="semi")
        text(s, x, 3.2, 3.0, 0.45, t, size=22, face="head", name=f"A{4 + i:02d}_rise_st{i}")
        text(s, x, 3.68, 2.9, 1.0, d, size=14, color=SUB, name=f"A{4 + i:02d}_rise_sd{i}")
    conds = [("2% și 20%", "pierderi pe legătura radio"), ("coalescing sau FIFO", "politica buffer-ului din gateway"),
             ("× 60", "timp simulat accelerat")]
    rule(s, 0.75, 5.0, 12.58, 5.0, color=LINE, width=1, name="A08_fade_sep")
    for i, (t, d) in enumerate(conds):
        x = 0.75 + i * 4.0
        text(s, x, 5.25, 3.7, 0.5, t, size=24, face="head", color=BLUE, name=f"A{8 + i:02d}_rise_m{i}")
        text(s, x, 5.75, 3.7, 0.4, d, size=14, color=SUB, name=f"A{8 + i:02d}_rise_md{i}")
    text(s, 0.75, 6.35, 11.5, 0.35, "Acuratețea hărții = procentul senzorilor pe care backend-ul îi arată exact în starea lor "
                                    "reală.", size=12, color=FAINT, name="A11_fade_def")
    footer(s, "Experimentul", 9)


def s_results():
    s = slide("results", notes="Harta scade cât timp brokerul sau gateway-ul sunt oprite, dar revine la peste 99,9% în cel "
                               "mult 25 de secunde. La pana brokerului, gateway-ul ține aproape 4000 de mesaje și nu pierde niciunul.")
    header(s, "Harta revine în sub 25 s după orice defect")
    data = CategoryChartData()
    data.categories = ["Normal", "Atac radio", "Broker căzut", "Broker repornit", "Gateway căzut", "Gateway repornit",
                       "După heartbeat"]
    data.add_series("coalescing, 2% pierderi", (99.97, 100.00, 91.95, 99.95, 94.12, 96.90, 99.95))
    data.add_series("coalescing, 20% pierderi", (99.77, 99.82, 91.67, 99.92, 94.29, 96.57, 99.87))
    data.add_series("FIFO, 2% pierderi", (99.92, 99.80, 91.82, 99.90, 94.27, 96.87, 99.97))
    gf = s.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS, Inches(0.6), Inches(1.7), Inches(8.5), Inches(5.0), data)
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
    va.has_major_gridlines = True
    gl = va.major_gridlines.format.line
    gl.color.rgb, gl.width = rgb("E9ECF5"), Pt(0.75)
    axis_line(va, visible=False)
    axis_line(ca)
    ca.tick_labels.font.size = Pt(11)
    for ser, col, width in zip(ch.plots[0].series, [BLUE, "E0A100", "A9B1C6"], [3.5, 2.25, 2.25]):
        ser.format.line.color.rgb = rgb(col)
        ser.format.line.width = Pt(width)
        ser.smooth = False
        ser.marker.style = XL_MARKER_STYLE.CIRCLE
        ser.marker.size = 7
        ser.marker.format.fill.solid()
        ser.marker.format.fill.fore_color.rgb = rgb(col)
        ser.marker.format.line.color.rgb = rgb(col)
    for i, (big, small, col) in enumerate([("3989", "mesaje ținute în buffer cât brokerul e oprit", BLUE),
                                           ("0", "mesaje pierdute la pana brokerului", GREEN),
                                           ("~25 s", "până la 99,9% după căderea gateway-ului", TEXT)]):
        y = 1.9 + i * 1.6
        text(s, 9.6, y, 3.0, 0.8, big, size=48, face="num", color=col, name=f"A{4 + i:02d}_rise_cn{i}", line=0.9)
        text(s, 9.6, y + 0.78, 3.0, 0.6, small, size=13, color=SUB, name=f"A{4 + i:02d}_rise_cl{i}")
    footer(s, "Rezultate", 10)


def s_numbers():
    s = slide("numbers", bg=INK, notes="Cifrele pe care le reținem din experiment.")
    backdrop(s, "radar_blue_sq.png", x=7.9, y=1.3, w=6.4, name="radar")
    header(s, "Ce a arătat rețeaua reală")
    stats = [("99,97%", "acuratețea hărții în regim normal"), ("150 / 150", "cadre invalide respinse, fără ACK"),
             ("0", "mesaje pierdute când a căzut brokerul"), ("99,77%", "acuratețe și la 20% pierderi radio")]
    for i, (big, small) in enumerate(stats):
        x = 0.75 + (i % 2) * 3.85
        y = 2.0 + (i // 2) * 2.3
        text(s, x, y, 3.7, 1.0, big, size=64, face="num", color=YEL, name=f"A{3 + i:02d}_zoom_n{i}", line=0.9)
        text(s, x, y + 1.08, 3.4, 0.7, small, size=16, color=ON_DARK2, name=f"A{3 + i:02d}_fade_l{i}")
    footer(s, "Pe scurt", 11)


def s_lessons():
    s = slide("lessons", notes="Trei defecte reale, găsite abia când am rulat rețeaua adevărată. Sunt în articol la lecții învățate.")
    header(s, "Ce n-a prins simularea")
    rows = [("Socket UDP „surd” pe Windows", "După atac, ACK-urile spre portul închis al atacatorului dau WSAECONNRESET, "
                                             "iar bucla asyncio nu mai citește.", "SelectorEventLoop pentru UDP"),
            ("Colaps de congestie în broker", "Retrimiterea pe timer a mesajelor QoS 1 a îngropat backend-ul în duplicate: "
                                              "acuratețea a scăzut la 59%.", "retrimitere doar la reconectare"),
            ("Heartbeat-uri sincronizate", "Senzorii porniți odată trimiteau rafale de 4000 de mesaje la fiecare 20 s.",
             "decalaj aleator și jitter ±10%")]
    text(s, 10.1, 1.62, 2.6, 0.3, "Reparația", size=12, color=FAINT, face="medium", name="A03_fade_fixh")
    for i, (t, d, fix) in enumerate(rows):
        y = 2.0 + i * 1.5
        rule(s, 0.75, y - 0.12, 12.58, y - 0.12, color=LINE, width=1, name=f"A{3 + i:02d}_fade_r{i}")
        text(s, 0.75, y + 0.05, 4.2, 0.9, t, size=21, face="head", name=f"A{3 + i:02d}_rise_t{i}", line=0.95)
        text(s, 5.15, y + 0.08, 4.6, 1.2, d, size=14, color=SUB, name=f"A{3 + i:02d}_rise_d{i}")
        dot(s, 10.17, y + 0.22, 0.14, GREEN, name=f"A{3 + i:02d}_rise_fd{i}")
        text(s, 10.4, y + 0.08, 2.2, 1.0, fix, size=15, face="semi", color=GREEN, name=f"A{3 + i:02d}_rise_f{i}")
    footer(s, "Lecții", 12)


def s_app():
    s = slide("app", notes="Aplicația: harta cu locurile libere, citite din senzori; pagina unui loc privat, care are senzorul "
                           "lui; rezervarea o dată sau cu abonament. Rulează pe telefon prin Expo Go.")
    header(s, "Harta live, rezervări, abonamente")
    shots = [("app_home.png", "Locurile libere, pe hartă", 1.85), ("app_spot.png", "Un loc privat, cu senzorul lui", 1.6),
             ("app_book.png", "Rezervare o dată sau abonament", 1.85)]
    for i, (f, cap, y) in enumerate(shots):
        cx = 2.75 + i * 3.92
        h = 4.6
        w = h * 390 / 844
        phone(s, f, cx - w / 2, y, h=h, name=f"A{3 + i:02d}_rise_ph{i}")
        text(s, cx - 1.7, y + h + 0.15, 3.4, 0.35, cap, size=14, color=SUB, align=PP_ALIGN.CENTER,
             name=f"A{3 + i:02d}_fade_cap{i}")
    footer(s, "Aplicația", 13)


def s_market():
    s = slide("market", notes="Peste parcările publice: locuri private închiriate pe orar. Fiecare are senzorul lui, deci "
                              "sosirea și plecarea sunt măsurate. Marja de plecare se adaptează la punctualitatea fiecăruia.")
    header(s, "Locuri private, verificate de senzor")
    steps = [("Gazda își listează locul", "senzorul se înrolează automat prin MQTT"),
             ("Senzorul vede mașina", "sosirea apare în aplicație în ~4 s"),
             ("Plecarea se măsoară", "întârzierea nu se mai declară, se citește")]
    for i, (t, d) in enumerate(steps):
        y = 1.95 + i * 1.08
        c = dot(s, 1.02, y + 0.3, 0.52, BLUE, name=f"A{3 + i:02d}_zoom_sd{i}")
        label_in(c, str(i + 1), size=16, color=WHITE, face="semi")
        text(s, 1.55, y, 5.0, 0.4, t, size=20, face="head", name=f"A{3 + i:02d}_rise_st{i}")
        text(s, 1.55, y + 0.42, 5.0, 0.4, d, size=14, color=SUB, name=f"A{3 + i:02d}_rise_sx{i}")
    rule(s, 0.75, 5.25, 6.55, 5.25, color=LINE, width=1, name="A06_fade_fsep")
    text(s, 0.75, 5.4, 5.8, 0.6, "B = m · ln(p / ε)", size=32, face="head", color=BLUE, name="A06_rise_formula")
    text(s, 0.75, 6.0, 5.8, 0.5, "marja de plecare, din punctualitatea dovedită a șoferului", size=14, color=SUB,
         name="A06_fade_formulal")
    data = CategoryChartData()
    data.categories = ["Fără marjă", "Marjă fixă 30 min", "Marjă adaptivă"]
    data.add_series("Conflicte la 1000 de rezervări", (10.5, 2.5, 1.5))
    gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(7.1), Inches(1.85), Inches(5.6), Inches(4.45), data)
    gf.name = "A07_wipe_chart"
    ch = gf.chart
    style_chart(ch, size=12)
    ch.has_title = True
    ch.chart_title.text_frame.text = "Conflicte la 1000 de rezervări"
    tr = ch.chart_title.text_frame.paragraphs[0].runs[0].font
    tr.size, tr.color.rgb, tr.name, tr.bold = Pt(14), rgb(TEXT), "Barlow SemiBold", False
    ch.has_legend = False
    plot = ch.plots[0]
    plot.gap_width = 70
    data_labels(plot, TEXT, "0.0", size=20).position = XL_LABEL_POSITION.OUTSIDE_END
    for i, col in enumerate(["C9D0E4", "9AA6CF", BLUE]):
        pt = plot.series[0].points[i]
        pt.format.fill.solid()
        pt.format.fill.fore_color.rgb = rgb(col)
    ch.value_axis.visible = False
    ch.value_axis.has_major_gridlines = False
    axis_line(ch.category_axis)
    text(s, 7.1, 6.4, 5.6, 0.35, "Simulare: 900 de șoferi, 350 de gazde, 8864 de cereri în 21 de zile.", size=12,
         color=FAINT, name="A08_fade_note")
    footer(s, "Piața privată", 14)


def s_limits():
    s = slide("limits", notes="Spunem direct ce nu am demonstrat și ce urmează.")
    header(s, "Limite și pașii următori")
    cols = [("Ce nu am demonstrat încă", False, ["Ocuparea e simulată, nu măsurată pe străzi reale",
                                                 "Energia per ping e o ipoteză, nemăsurată pe hardware",
                                                 "Totul rulează pe un laptop: latența nu include radioul",
                                                 "Brokerul nu are TLS și nici QoS 2"]),
            ("Ce urmează", True, ["Prototip ESP32 + JSN-SR04T, cu energia măsurată",
                                  "LoRaWAN în locul UDP-ului simulat",
                                  "TLS între gateway și broker (sau Mosquitto)",
                                  "Buffer local în senzor, pentru căderea gateway-ului"])]
    for i, (t, nxt, items) in enumerate(cols):
        x = 0.75 + i * 6.25
        text(s, x, 1.95, 5.6, 0.5, t, size=24, face="head", color=BLUE if nxt else TEXT, name=f"A{3 + i:02d}_rise_t{i}")
        for j, it in enumerate(items):
            yy = 2.75 + j * 0.92
            rule(s, x, yy - 0.15, x + 5.6, yy - 0.15, color=LINE, width=1, name=f"A{3 + i:02d}_rise_rl{i}{j}")
            if nxt:
                dot(s, x + 0.1, yy + 0.18, 0.2, BLUE, name=f"A{3 + i:02d}_rise_dot{i}{j}")
            else:
                dot(s, x + 0.1, yy + 0.18, 0.2, WHITE, line=FAINT, lw=1.75, name=f"A{3 + i:02d}_rise_dot{i}{j}")
            text(s, x + 0.45, yy, 5.1, 0.8, it, size=17, name=f"A{3 + i:02d}_rise_it{i}{j}")
    footer(s, "Limite", 15)


def s_end():
    s = slide("end", bg=INK, notes="Răspunsul la întrebarea experimentală, în trei rânduri. Codul și datele sunt publice.")
    backdrop(s, "end_map.jpg", name="map")
    text(s, 0.75, 0.7, 11, 0.9, "Răspunsul la întrebare", size=44, face="head", name="A02_rise_title")
    rows = [("18×", "mai puțin trafic radio decât raportarea periodică, cu acuratețe peste 99%"),
            ("67–92%", "din energie se duce pe măsurare: senzorul se montează pe stâlp, alimentat"),
            ("< 25 s", "până când harta revine după pene; atacurile radio nu trec")]
    for i, (big, small) in enumerate(rows):
        y = 2.0 + i * 1.22
        text(s, 0.75, y, 2.9, 1.0, big, size=54, face="num", color=YEL, name=f"A{3 + i:02d}_rise_b{i}", line=0.9)
        text(s, 3.75, y + 0.2, 7.6, 0.9, small, size=20, color=WHITE, name=f"A{3 + i:02d}_rise_s{i}")
    link = text(s, 0.75, 5.95, 7.5, 0.4, "github.com/cibu-eduard-30122/parksync", size=16, face="medium", color=ON_DARK2,
                name="A06_fade_link")
    link.click_action.hyperlink.address = "https://github.com/cibu-eduard-30122/parksync"
    text(s, 0.75, 6.38, 9, 0.35, "Eduard-George Cibu, Alex Goga, Vlad Botanel, Mihnea Dobocan", size=13, color=ON_DARK3,
         name="A06_fade_team")
    text(s, 8.1, 5.55, 4.5, 1.1, "Întrebări?", size=60, face="head", align=PP_ALIGN.RIGHT, name="A07_zoom_q")
    text(s, W - 4.05, 7.02, 3.3, 0.3, "Hartă © OpenStreetMap", size=10, color=ON_DARK3, align=PP_ALIGN.RIGHT)


def build():
    for f in (s_title, s_problem, s_question, s_agenda, s_arch, s_frame, s_sensor, s_mounts, s_experiment, s_results,
              s_numbers, s_lessons, s_app, s_market, s_limits, s_end):
        f()
    agenda = SLIDES["agenda"]
    for shapes, key in agenda.agenda_bays:
        for sh in shapes:
            sh.click_action.target_slide = SLIDES[key]
    for s in SLIDES.values():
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
        # fonturile Barlow intră în fișier, ca prezentarea să arate la fel pe calculatorul din sală
        # PowerPoint încorporează fonturile doar la „Salvare ca” sub alt nume; -1 = msoTrue (constantă Office)
        deck.SaveAs(FileName=str(TMP), FileFormat=c.ppSaveAsOpenXMLPresentation, EmbedTrueTypeFonts=-1)
        PREVIEW.mkdir(exist_ok=True)
        for old in PREVIEW.glob("*.png"):
            old.unlink()
        for i, sld in enumerate(deck.Slides, start=1):
            sld.Export(str(PREVIEW / f"slide-{i:02d}.png"), "PNG", 1600, 900)
        print("animat și exportat:", deck.Slides.Count, "slide-uri")
    finally:
        deck.Close()
    if TMP.exists():
        TMP.replace(OUT)


if __name__ == "__main__":
    build()
    if "--no-anim" not in sys.argv:
        animate()
