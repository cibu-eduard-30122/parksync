"""Bucla de optimizare ParkSync: caută configurația senzorului care maximizează calitatea hărții
sub constrângeri de energie și latență, apoi o testează în scenarii de defect.

Întrebarea experimentală (cerută în rubrică): "Cât de mult putem reduce traficul radio și consumul
senzorului fără ca harta locurilor libere să devină mai puțin corectă?"

Etape:
  1. Grilă grosieră peste modul de raportare, heartbeat, debounce, retransmisii (rețea normală).
  2. Filtrare după constrângeri: baterie >= 5 ani, latență p95 <= 60 s.
     Scor = acuratețe - penalizare pentru ocupări fantomă.
  3. Rafinare locală în jurul celei mai bune configurații (pas mai fin).
  4. Test de robustețe al câștigătoarei: pierderi 20%, pene de uplink, releu CubeSat,
     cu și fără buffer store-and-forward.
Ieșiri: results/experiments.csv, results/optimization_report.md
"""
import csv, itertools, pathlib, sys, time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from parksync_sim.sim import Config, run  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "results"
OUT.mkdir(exist_ok=True)
SPOTS = 40
MIN_BATTERY_Y, MAX_P95_S = 5.0, 60.0
TOL = 0.0005        # diferențe de scor sub 0.05 pp sunt zgomot de simulare -> departajăm după baterie
rows, cache = [], {}


MAX_DEAD_DETECT_S = 3600   # un senzor mort trebuie observat în <= 1 h (backend: 2.5 x interval fără mesaje)


def _score(r):
    # o ocupare fantomă trimite un șofer pe lângă un loc de fapt liber (sau invers): o penalizăm
    return r["accuracy"] - 0.001 * r["false_switches_per_day"]


def evaluate(cfg, stage, robust=True):
    """Scor robust = cel mai prost caz dintre rețeaua normală (2% pierderi) și una degradată (20%).
    Fără asta, bucla alege heartbeat foarte rar, care arată perfect doar într-o rețea fără pierderi."""
    if cfg.label() in cache:                     # nu re-rulăm și nu dublăm rânduri
        return cache[cfg.label()]
    r = run(cfg, spots_per_zone=SPOTS)
    cache[cfg.label()] = r
    r["stage"] = stage
    r["score"] = _score(r)
    if robust:
        bad = run(Config(**{**cfg.__dict__, "p_loss": 0.20}), spots_per_zone=SPOTS)
        r["score_lossy"] = _score(bad)
        r["score"] = min(r["score"], r["score_lossy"])
        r["lat_p95_s"] = max(r["lat_p95_s"], bad["lat_p95_s"])
    interval = cfg.period_s if cfg.mode == "periodic" else cfg.heartbeat_s
    r["dead_detect_s"] = 2.5 * interval
    r["feasible"] = (r["battery_years"] >= MIN_BATTERY_Y and r["lat_p95_s"] <= MAX_P95_S
                     and r["dead_detect_s"] <= MAX_DEAD_DETECT_S)
    rows.append(r)
    return r


def best(rs):
    ok = [r for r in rs if r["feasible"]]
    if not ok:
        return None
    top = max(r["score"] for r in ok)
    # dintre configurațiile practic la fel de bune, alegem pe cea care ține bateria cel mai mult
    return max((r for r in ok if r["score"] >= top - TOL), key=lambda r: r["battery_years"])


t0 = time.time()
# ---- Etapa 1: grilă grosieră
stage1 = [evaluate(Config(mode="periodic", period_s=p, retries=R), "1-grid")
          for p in (30, 60, 120, 300) for R in (0, 3)]
stage1 += [evaluate(Config(mode="event", heartbeat_s=h, debounce_s=d, retries=R), "1-grid")
           for h, d, R in itertools.product((600, 1800, 3600), (0, 10, 30, 60), (0, 3))]
b1 = best(stage1)
print(f"etapa 1: {len(stage1)} config, cea mai bună: {b1['label']}  scor={b1['score']:.4f}")

# ---- Etapa 3: rafinare locală
h0, d0 = b1["heartbeat_s"], b1["debounce_s"]
hs = sorted({max(300, min(int(MAX_DEAD_DETECT_S / 2.5), int(h0 * f))) for f in (0.5, 0.75, 1, 1.5, 2)})
ds = sorted({max(0, d0 + k) for k in (-10, -5, 0, 5, 10, 20)})
stage2 = [evaluate(Config(mode="event", heartbeat_s=h, debounce_s=d, retries=b1["retries"]), "2-refine")
          for h, d in itertools.product(hs, ds)]
b2 = best(stage1 + stage2)
print(f"etapa 2: {len(stage2)} config, cea mai bună: {b2['label']}  scor={b2['score']:.4f}")

# ---- Etapa 4: robustețe
win = dict(mode=b2["mode"], period_s=b2["period_s"], heartbeat_s=b2["heartbeat_s"],
           debounce_s=b2["debounce_s"], retries=b2["retries"])
stage3 = [evaluate(Config(**win, p_loss=pl, uplink=u, buffer_policy=bp), "3-robust", robust=False)
          for pl, u, bp in [(0.02, "normal", "fifo"), (0.20, "normal", "fifo"),
                            (0.02, "outage", "fifo"), (0.02, "outage", "coalesce"),
                            (0.02, "cubesat", "fifo"), (0.02, "cubesat", "coalesce")]]
stage3 += [evaluate(Config(**{**win, "retries": 0}, p_loss=0.20), "3-robust", robust=False)]
stage3 += [evaluate(Config(mode="periodic", period_s=60, uplink=u, buffer=500), "3-robust", robust=False)
           for u in ("normal", "outage", "cubesat")]

cols = ["stage", "label", "mode", "period_s", "heartbeat_s", "debounce_s", "retries", "p_loss", "buffer",
        "buffer_policy", "uplink", "uplink_msgs_per_day",
        "accuracy", "score", "feasible", "lat_p50_s", "lat_p95_s", "missed_pct", "false_switches_per_day",
        "msgs_per_day", "tx_attempts_per_day", "delivery_pct", "dup_per_day", "buffer_drops_per_day", "battery_years"]
with open(OUT / "experiments.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
    w.writeheader()
    w.writerows(rows)


def fmt(r):
    return (f"| {r['label']} | {r['accuracy']*100:.2f}% | {r['false_switches_per_day']:.2f} | {r['lat_p50_s']:.0f} | "
            f"{r['lat_p95_s']:.0f} | {r['missed_pct']:.1f}% | {r['msgs_per_day']:.0f} | {r['delivery_pct']:.1f}% | "
            f"{r['battery_years']:.1f} | {'da' if r['feasible'] else 'nu'} |")


HDR = ("| Configurație | Acuratețe hartă | Fantome/zi | Lat. p50 (s) | Lat. p95 (s) | Schimbări ratate | Mesaje/zi | "
       "Livrare | Baterie (ani) | Respectă constrângerile |\n|---|---|---|---|---|---|---|---|---|---|")
top = sorted([r for r in stage1 + stage2], key=lambda r: (not r["feasible"], -r["score"]))[:8]
md = [f"# ParkSync - raport de optimizare\n",
      f"{len(rows)} simulări, {SPOTS} locuri x 3 zone (centru, rezidențial, comercial) x 24 h fiecare, "
      f"aceeași 'lume' (seed comun) pentru toate configurațiile. Durată: {time.time()-t0:.0f} s.\n",
      f"Constrângeri: baterie >= {MIN_BATTERY_Y:.0f} ani (plafonată la 10), latență p95 <= {MAX_P95_S:.0f} s, "
      f"senzor mort detectat în <= {MAX_DEAD_DETECT_S//60} min. Etapele 1-2 folosesc scor robust "
      f"(minimul dintre pierderi 2% și 20%). "
      f"Scor = acuratețe - 0.001 x ocupări fantomă/zi; la diferențe de scor < {TOL*100:.2f} pp "
      f"(zgomot) câștigă configurația cu bateria mai lungă.\n",
      f"**Câștigătoare: {b2['label']}**\n",
      "## Etapa 1+2: cele mai bune configurații (rețea normală, pierderi 2%)\n", HDR, *map(fmt, top),
      "\n## Referință: raportare periodică (rețea normală)\n", HDR,
      *map(fmt, [r for r in stage1 if r["mode"] == "periodic" and r["retries"] == 3]),
      f"\n## Etapa 3: robustețea configurației câștigătoare ({b2['label'].split(' R')[0]})\n", HDR, *map(fmt, stage3),
      "\nIpoteze energetice: 100 mJ / încercare TX (+ fereastra ACK), 1.5 J/zi somn+magnetometru, "
      "baterie 3.6 V x 3.6 Ah (80% utilizabilă). Profilurile de ocupare sunt ipoteze până la date reale.\n"]
(OUT / "optimization_report.md").write_text("\n".join(md), encoding="utf-8")
print(f"gata în {time.time()-t0:.0f} s -> results/experiments.csv, results/optimization_report.md")
print(f"câștigătoare: {b2['label']}")
