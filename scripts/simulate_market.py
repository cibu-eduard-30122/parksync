"""Simulare cu conturi de utilizatori: locuri private împrumutate în Cluj, 3 săptămâni.

Întrebarea: cât de mare trebuie să fie marja dintre plecarea șoferului și întoarcerea proprietarului?
  - marjă fixă mică  -> multe rezervări, dar proprietarul își găsește des locul ocupat (conflict)
  - marjă fixă mare  -> puține conflicte, dar se pierd multe rezervări
  - marjă adaptivă   -> calculată din punctualitatea dovedită a fiecărui șofer (parksync_live/trust.py)

Lumea simulată (aceeași pentru toate politicile, seed fix):
  - 350 de gazde, cu locuri pe pozițiile parcărilor private reale din OpenStreetMap și orare de tip
    „la muncă L-V”, „tură”, „weekend”, „garaj nefolosit”
  - 900 de șoferi cu o punctualitate ASCUNSĂ (70% punctuali, 22% medii, 8% întârzie cronic), pe care
    sistemul nu o cunoaște și trebuie s-o învețe din plecări
  - cereri spre destinații reale (birouri, facultăți, spitale, mall-uri din data/places.json)
  - gazdele se întorc de obicei la ora anunțată, dar 15% din zile vin mai devreme
Folosește exact codul din backend (Market + matching.rank), cu ceas simulat.
Ieșiri: results/market_report.md, results/market_experiments.csv
"""
import csv, heapq, json, math, pathlib, random, sys, time
from datetime import datetime, timedelta

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from parksync_live import trust                      # noqa: E402
from parksync_live.market import TZ, Market, MarketError   # noqa: E402
from parksync_live.matching import rank              # noqa: E402

DAYS, N_HOSTS, N_DRIVERS = 21, 350, 900
START = datetime(2026, 11, 2, tzinfo=TZ)             # o zi de luni
CENTER = (46.7700, 23.5895)
CLASSES = [("punctual", 0.70, 0.05, 8.0), ("mediu", 0.22, 0.20, 18.0), ("cronic", 0.08, 0.50, 40.0)]
DEST_WEIGHT = {"birouri": 5, "universitate": 4, "facultate": 4, "spital": 4, "clinică": 2, "mall": 5, "primărie": 3,
               "tribunal": 3, "teatru": 2, "cinema": 2, "gară": 2, "piață": 3, "muzeu": 1, "sport": 1, "stadion": 1}
POLICIES = [("fixă 0 min", {"fixed_buffer_min": 0}), ("fixă 15 min", {"fixed_buffer_min": 15}),
            ("fixă 30 min", {"fixed_buffer_min": 30}), ("fixă 60 min", {"fixed_buffer_min": 60}),
            ("adaptivă, risc 3%", {"eps": 0.03}), ("adaptivă, risc 1%", {"eps": 0.01})]


def ts(day: int, minute: float) -> float:
    return (START + timedelta(days=day, minutes=minute)).timestamp()


def hhmm(m: int) -> str:
    return f"{m // 60:02d}:{m % 60:02d}"


def build_world(seed=11):
    rng = random.Random(seed)
    feats = json.loads((ROOT / "data" / "parking_lots.geojson").read_text(encoding="utf-8"))["features"]
    private = [f["properties"] for f in feats if not f["properties"]["public"]]
    places = [p for p in json.loads((ROOT / "data" / "places.json").read_text(encoding="utf-8")) if p["kind"] in DEST_WEIGHT]
    hosts = []
    for i in range(N_HOSTS):
        p = rng.choice(private)
        lat, lon = p["lat"] + rng.gauss(0, 0.0006), p["lon"] + rng.gauss(0, 0.0008)
        r = rng.random()
        q = lambda x: int(round(x / 15) * 15)
        if r < 0.65:
            a, b = q(rng.gauss(8 * 60, 40)), q(rng.gauss(17 * 60, 50))
            win = [{"days": [0, 1, 2, 3, 4], "start": hhmm(max(360, a)), "end": hhmm(min(1320, max(a + 240, b)))}]
        elif r < 0.75:
            win = [{"days": list(range(7)), "start": "13:30", "end": "22:30"}]
        elif r < 0.85:
            win = [{"days": [5, 6], "start": "09:00", "end": "20:00"}]
        else:
            win = [{"days": [0, 1, 2, 3, 4], "start": "07:00", "end": "20:00"}]
        d_km = math.hypot((lat - CENTER[0]) * 110.54, (lon - CENTER[1]) * 76.2)
        hosts.append({"lat": lat, "lon": lon, "windows": win, "price": round(max(1.5, 7 - 1.4 * d_km) * 2) / 2,
                      "min_trust": rng.choices([0, 55, 75], [0.7, 0.2, 0.1])[0], "early_prob": 0.15,
                      "kind": rng.choice(["curte", "bloc", "garaj", "subteran"])})
    drivers = []
    for i in range(N_DRIVERS):
        name, _, p, m = rng.choices(CLASSES, [c[1] for c in CLASSES])[0]
        drivers.append({"cls": name, "p_late": p, "mean_late": m, "noshow": 0.02})
    requests = []
    w = [DEST_WEIGHT[p["kind"]] for p in places]
    for day in range(DAYS):
        weekend = day % 7 >= 5
        for _ in range(rng.randint(170, 230) if weekend else rng.randint(470, 560)):
            start = rng.choices([rng.gauss(9 * 60, 70), rng.gauss(13 * 60, 90), rng.gauss(17 * 60, 60)], [0.45, 0.35, 0.20])[0]
            start = int(min(20 * 60, max(7 * 60, start)) / 5) * 5
            dur = int(min(480, max(30, rng.lognormvariate(math.log(110), 0.6))) / 15) * 15
            dest = rng.choices(places, w)[0]
            requests.append({"day": day, "start": start, "dur": max(30, dur), "driver": rng.randrange(N_DRIVERS),
                             "dest": (dest["lat"], dest["lon"]), "lead": rng.choice([10, 20, 30, 60, 120]),
                             "priority": rng.betavariate(2, 2), "u": [rng.random() for _ in range(4)],
                             "e": [rng.expovariate(1) for _ in range(2)]})
    requests.sort(key=lambda r: ts(r["day"], r["start"] - r["lead"]))
    return hosts, drivers, requests


def run_policy(name, kw, hosts, drivers, requests):
    m = Market()
    t0 = ts(0, 0)
    spot_host = {}
    for i, h in enumerate(hosts):
        u = m.register(f"Gazda {i}", f"gazda{i}@sim.local", None, now=t0 - 86400 * 30)
        lo, hi, _ = m.pricing.bounds(h["lat"], h["lon"], m.pricing.typical_time(h["windows"]))
        price = min(hi, max(lo, h["price"]))           # gazdele aleg în intervalul permis de piață
        s = m.create_spot(u["id"], f"Loc {i}", f"Strada Simulată {i}", h["lat"], h["lon"], h["kind"], price,
                          h["windows"], min_trust=h["min_trust"], now=t0 - 86400 * 30)
        spot_host[s["id"]] = h
    ids = [m.register(f"Șofer {i}", f"sofer{i}@sim.local", None, plate=f"CJ{i:05d}", now=t0 - 86400 * 30)["id"]
           for i in range(len(drivers))]
    m.db.execute("UPDATE users SET wallet_c=100000000 WHERE plate IS NOT NULL AND plate!=''")   # creditele nu limitează
    st = dict(requests=0, booked=0, conflicts=0, completed=0, noshow=0, late=0, buffer_sum=0, walk_sum=0,
              hours=0.0, refused_trust=0)
    weekly = {c[0]: [[0, 0] for _ in range(DAYS // 7)] for c in CLASSES}       # [suma marjelor, nr] pe săptămână
    events, seq = [], 0
    for r in requests:
        now = ts(r["day"], r["start"] - r["lead"])
        while events and events[0][0] <= now:
            _, _, kind, bid, when = heapq.heappop(events)
            if kind == "in":
                m.checkin(*bid, now=when)
            else:
                m.checkout(*bid, now=when)
                st["completed"] += 1
        m.sweep(now)
        st["requests"] += 1
        d = drivers[r["driver"]]
        did = ids[r["driver"]]
        start_ts = ts(r["day"], r["start"])
        opts = rank(m, did, r["dest"], start_ts, r["dur"], priority=r["priority"], max_walk_min=10, limit=1, **kw)
        if not opts:
            continue
        o = opts[0]
        try:
            b = m.book(did, o["id"], start_ts, start_ts + r["dur"] * 60, now=now, **kw)
        except MarketError:
            continue                                                  # ex. are deja o rezervare în interval
        st["booked"] += 1
        st["buffer_sum"] += b["buffer_min"]
        st["walk_sum"] += o["walk_min"]
        st["hours"] += r["dur"] / 60
        wk = weekly[d["cls"]][min(r["day"] // 7, DAYS // 7 - 1)]
        wk[0] += b["buffer_min"]
        wk[1] += 1
        if r["u"][0] < d["noshow"]:
            st["noshow"] += 1
            continue                                                  # nu vine: sweep îl marchează
        is_late = r["u"][1] < d["p_late"]
        depart = b["end_ts"] + (60 * (trust.GRACE_MIN + d["mean_late"] * r["e"][0]) if is_late else -60 * 10 * r["u"][2])
        st["late"] += is_late
        h = spot_host[o["id"]]
        back = b["host_returns_ts"] + (-60 * 15 * r["e"][1] if r["u"][3] < h["early_prob"] else 60 * 6 * r["e"][1])
        st["conflicts"] += depart > back
        seq += 1
        heapq.heappush(events, (start_ts, seq, "in", (did, b["id"]), start_ts))
        seq += 1
        heapq.heappush(events, (depart, seq, "out", (did, b["id"]), depart))
    while events:
        _, _, kind, bid, when = heapq.heappop(events)
        (m.checkin if kind == "in" else m.checkout)(*bid, now=when)
    m.sweep(ts(DAYS + 1, 0))
    # ce a învățat sistemul despre fiecare clasă ascunsă de șoferi
    learned = {}
    for cname, *_ in CLASSES:
        rows = [m._user(ids[i]) for i, d in enumerate(drivers) if d["cls"] == cname]
        active = [u for u in rows if u["d_done"] + u["d_noshow"] >= 3]
        if active:
            learned[cname] = {"n": len(active),
                              "score": sum(trust.driver_score(m.driver_stats(u)) for u in active) / len(active),
                              "buffer": sum(trust.required_buffer_min(m.driver_stats(u)) for u in active) / len(active)}
    earn = m.db.execute("SELECT COALESCE(SUM(price_c+late_fee_c),0) FROM bookings WHERE status='completed'").fetchone()[0] / 100
    return {"policy": name, **st, "match_pct": 100 * st["booked"] / st["requests"],
            "conflict_per_1000": 1000 * st["conflicts"] / max(1, st["booked"]),
            "avg_buffer": st["buffer_sum"] / max(1, st["booked"]), "avg_walk": st["walk_sum"] / max(1, st["booked"]),
            "host_credits": earn, "learned": learned,
            "weekly_buffer": {c: [round(a / n, 1) if n else None for a, n in w] for c, w in weekly.items()}}


def main():
    t0 = time.time()
    hosts, drivers, requests = build_world()
    print(f"lume: {len(hosts)} gazde, {len(drivers)} șoferi, {len(requests)} cereri în {DAYS} zile")
    rows = []
    for name, kw in POLICIES:
        t = time.time()
        r = run_policy(name, kw, hosts, drivers, requests)
        rows.append(r)
        print(f"  {name:20s} potrivite {r['match_pct']:5.1f}%  conflicte {r['conflict_per_1000']:5.1f}/1000  "
              f"marjă medie {r['avg_buffer']:4.1f} min  ({time.time() - t:.0f}s)")
    out = ROOT / "results"
    cols = ["policy", "requests", "booked", "match_pct", "conflicts", "conflict_per_1000", "avg_buffer", "avg_walk",
            "hours", "host_credits", "completed", "late", "noshow"]
    with open(out / "market_experiments.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    ad = next(r for r in rows if r["policy"] == "adaptivă, risc 3%")
    f30 = next(r for r in rows if r["policy"] == "fixă 30 min")
    tbl = "\n".join(f"| {r['policy']} | {r['booked']} | {r['match_pct']:.1f}% | {r['conflicts']} | {r['conflict_per_1000']:.1f} | "
                    f"{r['avg_buffer']:.0f} | {r['hours']:.0f} | {r['avg_walk']:.1f} |" for r in rows)
    learn = "\n".join(f"| {c} | {v['n']} | {v['score']:.0f} | {v['buffer']:.0f} min | "
                      f"{' → '.join(str(x) for x in ad['weekly_buffer'][c])} |" for c, v in ad["learned"].items())
    md = f"""# ParkSync Market - simulare cu conturi de utilizatori

{len(hosts)} gazde, {len(drivers)} șoferi, {len(requests)} cereri de parcare în {DAYS} zile, în Cluj-Napoca.
Aceeași lume pentru toate politicile. Un *conflict* = proprietarul se întoarce și își găsește locul ocupat.
Rulat în {time.time() - t0:.0f} s cu exact codul din backend (`market.py`, `matching.py`, `trust.py`).

## Marjă fixă sau adaptivă?

| Politica de marjă | Rezervări | Cereri potrivite | Conflicte | Conflicte / 1000 rezervări | Marjă medie (min) | Ore împrumutate | Mers pe jos (min) |
|---|---|---|---|---|---|---|---|
{tbl}

## Ce a învățat sistemul despre șoferi (politica adaptivă, risc 3%)

Punctualitatea reală a fiecărui șofer e ascunsă; sistemul vede doar plecările. Șoferi cu cel puțin 3 rezervări:

| Clasa ascunsă | Șoferi | Scor mediu la final | Marjă medie la final | Marja medie pe săptămâni (min) |
|---|---|---|---|---|
{learn}

## Concluzii

- Față de marja fixă de 30 min, cea adaptivă (risc 3%) are {ad['conflict_per_1000']:.1f} conflicte la 1000 de rezervări
  față de {f30['conflict_per_1000']:.1f}, cu {ad['booked']} rezervări față de {f30['booked']}.
- Marja se mută de la cine nu are nevoie de ea la cine are: scade săptămânal pentru șoferii punctuali și crește
  pentru cei care întârzie des, fără ca cineva să le eticheteze manual.
- Limite: punctualitatea șoferilor, întoarcerile gazdelor și cererea sunt ipoteze; nu există date reale de utilizare.
"""
    (out / "market_report.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
