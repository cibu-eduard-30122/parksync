"""Figurile articolului ParkSync (format IEEE: o coloană = 3,5 in, font serif, alb-negru cu un singur accent).

Rulare: python docs/articol/figuri.py [en]  (din rădăcina proiectului). Datele vin din results/.
Fără argument: etichete în română, în fig/; cu „en”: în engleză, în fig/en/.
"""
import csv
import pathlib
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
LANG = "en" if "en" in sys.argv[1:] else "ro"
OUT = pathlib.Path(__file__).resolve().parent / ("fig/en" if LANG == "en" else "fig")
OUT.mkdir(parents=True, exist_ok=True)
APP = ROOT / "docs/prezentare/art"          # capturile aplicației (3x), aceleași ca în prezentare
POLICY_EN = {"fixă 0 min": "fixed 0 min", "fixă 15 min": "fixed 15 min", "fixă 30 min": "fixed 30 min",
             "fixă 60 min": "fixed 60 min", "adaptivă, risc 3%": "adaptive, 3% risk", "adaptivă, risc 1%": "adaptive, 1% risk"}


def t(ro, en):
    return en if LANG == "en" else ro
ACCENT = "#0C1E52"     # bleumarinul aplicației
AMBER = "#E8A317"
GREY = "#8A93A8"

plt.rcParams.update({
    "font.family": "serif", "font.serif": ["Times New Roman", "DejaVu Serif"], "font.size": 8,
    "axes.labelsize": 8, "axes.titlesize": 8, "xtick.labelsize": 7, "ytick.labelsize": 7, "legend.fontsize": 7,
    "axes.spines.top": False, "axes.spines.right": False, "axes.linewidth": 0.6, "savefig.dpi": 300,
})


def save(fig, name):
    fig.savefig(OUT / f"{name}.png", bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)


# ---------------------------------------------------------------- Fig. 1: arhitectura
def arhitectura():
    """Arhitectura pe verticală, ca să încapă într-o coloană IEEE: datele urcă de la senzori la aplicații."""
    fig, ax = plt.subplots(figsize=(3.45, 4.3))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 124)
    ax.axis("off")

    def box(x, y, w, h, title, sub, fill="white", edge=ACCENT, tc="black"):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.6,rounding_size=2", fc=fill, ec=edge, lw=0.9))
        ax.text(x + w / 2, y + h * 0.66, title, ha="center", va="center", fontsize=7.4, weight="bold", color=tc)
        ax.text(x + w / 2, y + h * 0.27, sub, ha="center", va="center", fontsize=6, color=tc if fill != "white" else "#333333")

    def arrow(x1, y1, x2, y2, style="-", both=False):
        ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="<|-|>" if both else "-|>", mutation_scale=7,
                                     lw=0.8, color=ACCENT, linestyle=style))

    def note(x, y, text, ha="left"):
        ax.text(x, y, text, ha=ha, va="center", fontsize=5.9, color="#222222")

    X, W = 22, 46
    box(X, 2, W, 13, t("4000 senzori ultrasonici", "4000 ultrasonic sensors"), t("stâlp (rețea) / carosabil (baterie)", "pole (mains) / road surface (battery)"))
    box(X, 31, W, 13, "Gateway", t("validare, ACK, store-and-forward", "validation, ACK, store-and-forward"))
    box(X, 60, W, 13, "Broker MQTT", t("QoS 0/1, mesaje reținute, Last Will", "QoS 0/1, retained, Last Will"))
    box(X, 89, W, 13, t("Backend (stație de sol)", "Backend (ground station)"), t("stare, metrici, SQLite, API", "state, metrics, SQLite, API"), fill=ACCENT, tc="white")
    box(X - 4, 111, 25, 11, "Dashboard", t("operator", "operator"))
    box(X + 25, 111, 25, 11, t("Aplicație", "Application"), t("Android (Expo)", "Android (Expo)"))
    cx = X + W / 2
    arrow(cx - 6, 16.5, cx - 6, 29.5)
    arrow(cx + 6, 29.5, cx + 6, 16.5)
    note(cx + 8, 23, "ACK 11 B")
    note(cx - 8, 23, t("UDP, cadru 22 B\nCRC-16 + HMAC", "UDP, 22 B frame\nCRC-16 + HMAC"), ha="right")
    arrow(cx, 45.5, cx, 58.5)
    note(cx + 2, 52, "MQTT, QoS 1")
    arrow(cx, 74.5, cx, 87.5)
    note(cx + 2, 81, "subscribe")
    arrow(cx - 10, 103.5, cx - 13, 109.5)
    arrow(cx + 10, 103.5, cx + 13, 109.5)
    note(cx, 107, "REST / WS", ha="center")
    # sursă cu legătură intermitentă, intră direct în broker
    box(74, 60, 24, 13, t("CubeSat +\nbariere", "CubeSat +\nbarriers"), t("la trecere, 95 min", "per pass, 95 min"), edge=GREY)
    arrow(73.3, 66.5, 69, 66.5)
    # planul de control: înrolare și comenzi, de la backend în jos
    ax.add_patch(FancyArrowPatch((X - 3, 93), (X - 3, 40), arrowstyle="-|>",
                                 mutation_scale=7, lw=0.8, color=GREY, linestyle="--"))
    note(X - 5, 66, t("plan de\ncontrol:\nînrolare,\ncomenzi", "control\nplane:\nenrolment,\ncommands"), ha="right")
    save(fig, "fig1_arhitectura")


# ---------------------------------------------------------------- Fig. 2: energie vs latență
def energie():
    rows = list(csv.DictReader(open(ROOT / "results/ultrasonic_experiments.csv", encoding="utf-8")))
    normal = [r for r in rows if "loss2%" in r["label"] and "normal" in r["label"] and r["label"].startswith("US/")]
    fig, ax = plt.subplots(figsize=(3.45, 2.35))
    xs = [float(r["lat_p95_s"]) for r in normal]
    ys = [float(r["battery_years"]) for r in normal]
    acc = [float(r["accuracy"]) for r in normal]
    ok = [a >= 0.99 for a in acc]
    ax.scatter([x for x, o in zip(xs, ok) if not o], [y for y, o in zip(ys, ok) if not o], s=9, c="white",
               edgecolors=GREY, linewidths=0.6, label=t("acuratețe < 99%", "accuracy < 99%"), zorder=2)
    ax.scatter([x for x, o in zip(xs, ok) if o], [y for y, o in zip(ys, ok) if o], s=9, c=GREY, label=t("acuratețe ≥ 99%", "accuracy ≥ 99%"), zorder=2)
    best = next(r for r in normal if r["label"].startswith("US/ping60s/k3/gap10s"))
    nofast = next(r for r in normal if r["label"].startswith("US/ping60s/k3/gap60s"))
    ax.scatter([float(best["lat_p95_s"])], [float(best["battery_years"])], s=40, marker="*", c=ACCENT, zorder=3,
               label=t("ales: ping 60 s, K=3, gap 10 s", "chosen: ping 60 s, K=3, gap 10 s"))
    ax.annotate("", xy=(float(best["lat_p95_s"]), float(best["battery_years"])),
                xytext=(float(nofast["lat_p95_s"]), float(nofast["battery_years"])),
                arrowprops=dict(arrowstyle="-|>", color=AMBER, lw=1))
    ax.text(float(nofast["lat_p95_s"]), float(nofast["battery_years"]) - 0.4, t("confirmare rapidă", "fast confirmation"), fontsize=6,
            color="#7a5600", ha="center", va="top")
    ax.axhline(10, color=ACCENT, lw=0.7, ls="--")
    ax.text(t(5, 6.5), 9.4, t("magnetometru (referință): 10 ani, p95 = 20 s", "magnetometer (reference): 10 years, p95 = 20 s"), fontsize=6, color=ACCENT, va="top")
    ax.set_xscale("log")
    ax.set_xlabel(t("Latența p95 a detecției (s, scară log)", "p95 detection latency (s, log scale)"))
    ax.set_ylabel(t("Autonomie estimată (ani)", "Estimated battery life (years)"))
    ax.set_ylim(0, 10.6)
    ax.legend(loc="upper left", bbox_to_anchor=(0.0, 0.86), frameon=False, handletextpad=0.3, borderaxespad=0.2)
    ax.grid(axis="y", lw=0.3, color="#dddddd")
    save(fig, "fig2_energie_latenta")


# ---------------------------------------------------------------- Fig. 3: experimentul live
PHASES = ["1 normal", "2 atac radio", "3a broker căzut (15 s)", "3 după pana de broker (20 s)", "4 gateway căzut (10 s)",
          "4b după repornire gateway (10 s)", "4c după un heartbeat (25 s)"]
SHORT_RO = ["Normal", "Atac\nradio", "Broker\ncăzut", "Broker\nrepornit", "Gateway\ncăzut", "Gateway\nrepornit", "După\nheartbeat"]
SHORT_EN = ["Normal", "Radio\nattack", "Broker\ndown", "Broker\nrestarted", "Gateway\ndown", "Gateway\nrestarted", "After\nheartbeat"]


def live_table(name):
    out = {}
    for line in open(ROOT / f"results/live_report_{name}.md", encoding="utf-8"):
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) > 3 and cells[0] in PHASES:
            out[cells[0]] = float(cells[1].rstrip("%"))
    return [out[p] for p in PHASES]


def live():
    runs = [("coalesce_loss2", "coalescing, 2%", ACCENT, "-", "o"),
            ("coalesce_loss20", "coalescing, 20%", AMBER, "-", "s"),
            ("fifo_loss2", "FIFO, 2%", GREY, "--", "^")]
    fig, ax = plt.subplots(figsize=(3.45, 2.3))
    for i in (2, 4):
        ax.axvspan(i - 0.4, i + 0.4, color="#f1d9d9", lw=0)
    for name, label, col, ls, mk in runs:
        ax.plot(range(len(PHASES)), live_table(name), ls=ls, marker=mk, ms=3, lw=1, color=col, label=label)
    ax.set_xticks(range(len(PHASES)))
    ax.set_xticklabels(t(SHORT_RO, SHORT_EN), fontsize=6)
    ax.set_ylabel(t("Acuratețea hărții (%)", "Map accuracy (%)"))
    ax.set_ylim(90, 100.6)
    ax.grid(axis="y", lw=0.3, color="#dddddd")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.06), ncol=3, frameon=False, columnspacing=1.0,
              handlelength=1.6, title=t("pierderi radio:", "radio loss:"), title_fontsize=6.5)
    ax.text(2, 100.25, t("defect", "fault"), ha="center", fontsize=6, color="#9b2c2c")
    ax.text(4, 100.25, t("defect", "fault"), ha="center", fontsize=6, color="#9b2c2c")
    save(fig, "fig3_live")


# ---------------------------------------------------------------- Fig. 4: piața, marja adaptivă
def piata():
    rows = list(csv.DictReader(open(ROOT / "results/market_experiments.csv", encoding="utf-8")))
    fig, ax = plt.subplots(figsize=(3.45, 1.9))
    labels, shown, conf, match = [], [], [], []
    for r in rows:
        lab = r["policy"]
        labels.append(lab)
        shown.append(lab if LANG == "ro" else POLICY_EN[lab])
        conf.append(float(r["conflict_per_1000"]))
        match.append(float(r["match_pct"]))
    cols = [ACCENT if "adaptiv" in l and "3%" in l else GREY for l in labels]
    ax.barh(range(len(labels)), conf, color=cols, height=0.6)
    for i, v in enumerate(conf):
        ax.text(v + 0.15, i, f"{v:.1f}".replace(".", "," if LANG == "ro" else "."), va="center", fontsize=6.5)
    ax.set_yticks(range(len(labels)))
    ax.set_yticklabels(shown, fontsize=6.5)
    ax.invert_yaxis()
    ax.set_xlabel(t("Conflicte la 1000 de rezervări (gazda își găsește locul ocupat)", "Conflicts per 1000 bookings (host finds the space occupied)"))
    save(fig, "fig4_marja")


# ---------------------------------------------------------------- Fig. 5: aplicația (trei capturi alăturate)
def aplicatie():
    from PIL import Image, ImageDraw
    shots = [Image.open(APP / f).convert("RGB") for f in ("app_home.png", "app_spot.png", "app_book.png")]
    w, h = shots[0].size
    gap, pad, r = 60, 6, 70
    sheet = Image.new("RGB", (3 * (w + 2 * pad) + 2 * gap, h + 2 * pad), "white")
    for i, im in enumerate(shots):
        x = i * (w + 2 * pad + gap)
        frame = Image.new("RGB", (w + 2 * pad, h + 2 * pad), "#1b1f2a")
        mask = Image.new("L", frame.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, frame.size[0] - 1, frame.size[1] - 1), r, fill=255)
        inner = Image.new("L", im.size, 0)
        ImageDraw.Draw(inner).rounded_rectangle((0, 0, w - 1, h - 1), r - pad, fill=255)
        frame.paste(im, (pad, pad), inner)
        sheet.paste(frame, (x, 0), mask)
    sheet = sheet.resize((sheet.width // 2, sheet.height // 2), Image.LANCZOS)
    sheet.save(OUT / "fig5_app.png", dpi=(300, 300))


if __name__ == "__main__":
    arhitectura()
    energie()
    live()
    print(open(ROOT / "results/market_experiments.csv", encoding="utf-8").readline())
    try:
        piata()
    except KeyError as e:
        print("piata: coloană lipsă", e)
    aplicatie()
    print("ok:", sorted(p.name for p in OUT.iterdir()))
