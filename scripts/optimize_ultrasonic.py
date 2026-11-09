"""Bucla de optimizare pentru senzorul ULTRASONIC (cerința proiectului).

Ultrasonicul e activ: consumul e dominat de ping-uri, nu de radio. Optimizăm pentru două profiluri:
  baterie   - montat în carosabil, pe baterie 3.6 V x 3.6 Ah. Obiectiv: autonomie maximă.
              Constrângeri: latență p95 <= 120 s, acuratețe >= 99%, ocupări fantomă <= 0.5/zi/loc.
  alimentat - pe stâlp / tavan de parking, cu rețea sau panou solar. Obiectiv: latență minimă.
              Constrângeri: acuratețe >= 99.5%, fantome <= 0.5/zi/loc.
Parametri: perioada ping, K (citiri de confirmare), pauza de confirmare (gap). Heartbeat 20 min (cerință
de detecție a senzorului mort, din optimizarea anterioară). Câștigătorii sunt apoi testați la 20% pierderi.
Ieșiri: results/ultrasonic_experiments.csv, results/ultrasonic_report.md
"""
import csv, itertools, pathlib, sys, time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from parksync_sim.sim import Config, run, E_PING_J, E_BASE_US_J_PER_DAY  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "results"
SPOTS = 30
BASE = dict(sensor="ultrasonic", heartbeat_s=1200, retries=3)
PROFILES = {
    "baterie": dict(max_p95=120, min_acc=0.99, max_phantom=0.5, key=lambda r: (r["battery_years"], r["accuracy"])),
    "alimentat": dict(max_p95=10_000, min_acc=0.995, max_phantom=0.5, key=lambda r: (-r["lat_p95_s"], r["accuracy"])),
}

t0 = time.time()
rows = []
grid = list(itertools.product((5, 10, 20, 30, 60, 120), (2, 3, 4), (0, 2, 5, 10)))
for ping, k, gap in grid:
    if gap and gap >= ping:
        continue                                   # gap mai mare decât perioada nu are sens
    r = run(Config(**BASE, ping_s=ping, confirm_k=k, confirm_gap_s=gap), spots_per_zone=SPOTS)
    r["ping_s"], r["confirm_k"], r["confirm_gap_s"] = ping, k, gap
    rows.append(r)
print(f"{len(rows)} configurații în {time.time()-t0:.0f}s")

winners = {}
for name, P in PROFILES.items():
    ok = [r for r in rows if r["lat_p95_s"] <= P["max_p95"] and r["accuracy"] >= P["min_acc"]
          and r["false_switches_per_day"] <= P["max_phantom"]]
    winners[name] = max(ok, key=P["key"]) if ok else None
    print(name, "->", winners[name]["label"] if winners[name] else "nicio configurație fezabilă")

# referință: magnetometrul din optimizarea anterioară
mag = run(Config(heartbeat_s=1200, debounce_s=20, retries=3), spots_per_zone=SPOTS)
robust = {n: run(Config(**BASE, ping_s=w["ping_s"], confirm_k=w["confirm_k"], confirm_gap_s=w["confirm_gap_s"],
                        p_loss=0.20), spots_per_zone=SPOTS) for n, w in winners.items() if w}

cols = ["label", "ping_s", "confirm_k", "confirm_gap_s", "accuracy", "false_switches_per_day", "lat_p50_s", "lat_p95_s",
        "missed_pct", "msgs_per_day", "pings_per_day", "energy_j_per_day", "energy_sensing_pct", "battery_years"]
with open(OUT / "ultrasonic_experiments.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
    w.writeheader()
    w.writerows(rows)


def fmt(name, r):
    sens = f"{r['energy_sensing_pct']:.0f}%" if r.get("energy_sensing_pct") is not None else "–"
    return (f"| {name} | {r['label'].split(' R')[0]} | {r['accuracy']*100:.2f}% | {r['false_switches_per_day']:.2f} | "
            f"{r['lat_p50_s']:.0f} | {r['lat_p95_s']:.0f} | {r['msgs_per_day']:.0f} | {r['pings_per_day']:.0f} | "
            f"{r['energy_j_per_day']:.1f} | {sens} | {r['battery_years']:.1f} |")


HDR = ("| Profil | Configurație | Acuratețe | Fantome/zi | Lat. p50 (s) | p95 (s) | Mesaje/zi | Ping-uri/zi | "
       "Energie (J/zi) | Din care măsurare | Baterie (ani) |\n|---|---|---|---|---|---|---|---|---|---|---|")
lines = [fmt(f"**{n}**", w) for n, w in winners.items() if w]
lines += [fmt(f"{n} @ 20% pierderi", r) for n, r in robust.items()]
lines += [fmt("referință: magnetometru", mag)]
# efectul confirmării rapide, la aceeași perioadă și același K
pairs = []
for gap, name in ((0, "fără confirmare rapidă"), (5, "gap 5 s (fereastră 10 s)"), (10, "gap 10 s (fereastră 20 s)")):
    pairs.append(fmt(name, next(r for r in rows if r["ping_s"] == 60 and r["confirm_k"] == 3 and r["confirm_gap_s"] == gap)))

solar_j = 0.5 * 1.0 * 3600 * 0.7        # panou 0.5 W, ~1 h echivalent soare plin în decembrie la Cluj, randament 70%
md = f"""# ParkSync - optimizarea senzorului ultrasonic

{len(rows)} configurații x {SPOTS * 3} locuri x 24 h. Energie per ping {E_PING_J*1000:.0f} mJ, somn {E_BASE_US_J_PER_DAY} J/zi,
erori de ecou 1% (fals ocupat) / 2% (mașină ratată), trecători/mașini în tranzit peste senzor ca în modelul anterior.

## Câștigătorii pe profil
{HDR}
{chr(10).join(lines)}

## Efectul confirmării rapide (ping 60 s, K = 3)
{HDR}
{chr(10).join(pairs)}

## Concluzii
- La ultrasonic, măsurarea consumă {winners['baterie']['energy_sensing_pct']:.0f}% din energie în profilul pe baterie: radioul nu mai e problema.
  Pe baterie, câștigătoarea ține {winners['baterie']['battery_years']:.1f} ani, față de >=10 ani la magnetometru, cu latență mai mare.
- Montajul pe stâlp sau tavan cu alimentare rezolvă problema. Un panou de 0.5 W dă ~{solar_j/1000:.1f} kJ/zi chiar și în decembrie,
  față de {winners['alimentat']['energy_j_per_day']:.0f} J/zi necesari în profilul „alimentat”.
- Confirmarea rapidă reduce latența de 2-3 ori aproape fără cost energetic, dar fereastra de confirmare
  (K-1) x gap trebuie să fie mai lungă decât trecerea unui pieton sau a unei mașini peste senzor (până la ~20 s).
  Altfel aceste treceri sunt confirmate ca mașini parcate, iar fantomele cresc (vezi gap 5 s). Optimul găsit: K = 3, gap 10 s.
"""
(OUT / "ultrasonic_report.md").write_text(md, encoding="utf-8")
print(md)
