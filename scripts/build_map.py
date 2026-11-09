"""Generează web/index.html: harta ParkSync a Clujului cu ocupare simulată pe 24 h (pas 15 min).

Surse de date per parcare (arhitectura hibridă ParkSync):
  senzor  - senzor magnetic pe fiecare loc (centru, parcări pe stradă, parcări mici)  -> timp real
  bariera - contor intrare/ieșire la barieră (parkinguri supraetajate / subterane)    -> timp real
  satelit - estimare din imagini (parcări mari de suprafață din periferie / comerciale)
            -> actualizată doar la trecerile satelitului (la fiecare 95 min), deci poate fi învechită
Fișierul rezultat e autonom (datele sunt incluse); se deschide direct în browser.
"""
import json, pathlib, sys
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from parksync_sim.sim import MEAN_DWELL_S, occupancy_target  # noqa: E402

STEP_MIN, FRAME_MIN = 1, 15
SAT_PASS_MIN, SAT_FIRST_MIN = 95, 10


def source_of(p):
    if p["kind"] in ("multi-storey", "underground", "rooftop"):
        return "bariera"
    if p["zone"] in ("comercial", "periferie") and p["kind"] == "surface" and p["capacity"] >= 80:
        return "satelit"
    return "senzor"


def round_geom(g):
    def r(c):
        return [round(c[0], 5), round(c[1], 5)] if isinstance(c[0], (int, float)) else [r(x) for x in c]
    return {"type": g["type"], "coordinates": r(g["coordinates"])}


def main():
    feats = json.loads((ROOT / "data" / "parking_lots.geojson").read_text(encoding="utf-8"))["features"]
    lots = [f for f in feats if f["properties"]["public"]]
    rng = np.random.default_rng(42)
    cap = np.array([f["properties"]["capacity"] for f in lots])
    zones = [f["properties"]["zone"] for f in lots]
    mu = np.array([1 / MEAN_DWELL_S[z] for z in zones]) * 60 * STEP_MIN
    # variație între parcări: unele sunt mereu mai pline decât media zonei
    bias = rng.normal(0, 0.08, len(lots))
    occ = rng.binomial(cap, np.clip([occupancy_target(z, 0) for z in zones] + bias, 0.01, 0.99))
    frames, sat_val = [], occ.copy()
    sources = [source_of(f["properties"]) for f in lots]
    is_sat = np.array([s == "satelit" for s in sources])
    for m in range(0, 24 * 60, STEP_MIN):
        p = np.clip(np.array([occupancy_target(z, m * 60) for z in zones]) + bias, 0.01, 0.985)
        lam = mu * p / (1 - p)
        arrive = rng.binomial(cap - occ, 1 - np.exp(-lam))
        leave = rng.binomial(occ, 1 - np.exp(-mu))
        occ = np.clip(occ + arrive - leave, 0, cap)
        if m >= SAT_FIRST_MIN and (m - SAT_FIRST_MIN) % SAT_PASS_MIN == 0:
            # imaginea numără mașinile cu o eroare de detecție de ~5%
            sat_val = np.clip(np.round(occ * rng.normal(1, 0.05, len(lots))), 0, cap).astype(int)
        if m % FRAME_MIN == 0:
            shown = np.where(is_sat, sat_val, occ)
            frames.append([int(x) for x in shown])

    out_feats = []
    for f, s in zip(lots, sources):
        p = f["properties"]
        out_feats.append({"type": "Feature", "geometry": round_geom(f["geometry"]), "properties": {
            "id": p["id"], "name": p["name"], "kind": p["kind"], "cap": p["capacity"],
            "capsrc": p["capacity_source"], "zone": p["zone"], "fee": p["fee"], "src": s,
            "lat": p["lat"], "lon": p["lon"], "osm": p["osm"]}})
    data = {"lots": {"type": "FeatureCollection", "features": out_feats}, "frames": frames,
            "frame_min": FRAME_MIN, "sat_pass_min": SAT_PASS_MIN, "sat_first_min": SAT_FIRST_MIN}
    tpl = (ROOT / "web" / "template.html").read_text(encoding="utf-8")
    html = tpl.replace("/*__DATA__*/null", json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    (ROOT / "web" / "index.html").write_text(html, encoding="utf-8")
    print(f"{len(lots)} parcări publice, {int(cap.sum())} locuri, surse:",
          {s: sources.count(s) for s in set(sources)}, f"-> web/index.html ({len(html)//1024} KB)")


if __name__ == "__main__":
    main()
