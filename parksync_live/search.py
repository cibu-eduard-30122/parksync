"""Căutarea de destinații ParkSync: locală, peste un index OpenStreetMap al Clujului (vezi scripts/fetch_search_index.py).

Ce înțelege:
  - nume parțiale, în orice ordine, fără diacritice:  „camin 1f”, „fsega”, „spital copii”, „unirii piata”
  - prescurtări:  „str observatorului 34”, „bd 21 decembrie”, „p-ta mihai viteazu”, „fac de constructii”
  - greșeli de tastare:  „obsevatorului”, „doroban­tilor” (o literă greșită la cuvinte de 4+, două la 8+)
  - forme articulate / nearticulate:  „camin” ↔ „Căminul”, „spital” ↔ „Spitalul”
  - felul locului, cartierul și strada lui:  „camin 1f”, „kaufland marasti”, „farmacie observatorului”
  - cuvinte despărțite care în nume sunt lipite:  „bt arena” ↔ „BTarena”
  - adrese:  o stradă urmată de număr e rezolvată la poziția casei, dacă numărul există în OSM
Ordinea rezultatelor ține cont de cât de bine se potrivește textul, de importanța locului și de distanța față de tine.
Nu trimite nimic în afara serverului: ce caută utilizatorii rămâne local.
"""
from __future__ import annotations
import json, math, re, unicodedata
from bisect import bisect_left
from pathlib import Path

HOODS = [("Centru", 46.770, 23.590), ("Mărăști", 46.781, 23.613), ("Gheorgheni", 46.764, 23.625), ("Zorilor", 46.755, 23.580),
         ("Mănăștur", 46.755, 23.555), ("Grigorescu", 46.765, 23.560), ("Gruia", 46.778, 23.575), ("Bulgaria", 46.790, 23.610),
         ("Între Lacuri", 46.775, 23.635), ("Andrei Mureșanu", 46.758, 23.605), ("Bună Ziua", 46.745, 23.600),
         ("Iris", 46.795, 23.620), ("Dâmbul Rotund", 46.790, 23.570), ("Someșeni", 46.780, 23.660), ("Europa", 46.745, 23.570),
         ("Plopilor", 46.762, 23.572), ("Borhanci", 46.745, 23.625), ("Sopor", 46.755, 23.640)]

ABBREV = {"str": "strada", "strd": "strada", "bd": "bulevardul", "bld": "bulevardul", "bdul": "bulevardul", "blvd": "bulevardul",
          "bulevard": "bulevardul", "b": "bulevardul", "pta": "piata", "p": "piata", "cal": "calea", "al": "aleea", "sos": "soseaua",
          "fac": "facultatea", "univ": "universitatea", "sp": "spitalul", "lic": "liceul", "sc": "scoala", "bis": "biserica",
          "sf": "sfantul", "dr": "doctor", "prof": "profesor", "gen": "general", "ing": "inginer"}
STREET_WORDS = {"strada", "bulevardul", "calea", "aleea", "piata", "splaiul", "drumul", "intrarea", "soseaua", "pasajul", "fundatura"}
STOP = {"nr", "numar", "numarul", "de", "din", "la", "cu", "si", "cluj", "napoca", "cluj-napoca", "romania"}
NUM_RE = re.compile(r"^\d+[a-z]?$")
CTX_WEIGHT = 0.7           # un cuvânt găsit în fel/cartier/stradă valorează mai puțin decât unul din nume
PROMINENT = ("mall", "universitate", "spital", "gară", "piață", "stadion", "primărie", "cartier", "parc", "autogară")


def _cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def hood_of(lat: float, lon: float) -> str:
    return min(HOODS, key=lambda h: (h[1] - lat) ** 2 + ((h[2] - lon) * 0.69) ** 2)[0]


def norm(s: str) -> str:
    """Litere mici, fără diacritice, doar litere și cifre separate prin spații."""
    s = unicodedata.normalize("NFD", s.lower())
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    return " ".join(re.sub(r"[^a-z0-9]+", " ", s).split())


def tokens(s: str, expand: bool = True) -> list[str]:
    out = []
    for t in norm(s).split():
        t = ABBREV.get(t, t) if expand else t
        if t and t not in STOP:
            out.append(t)
    return out


def edit_distance(a: str, b: str, limit: int) -> int:
    """Distanța Levenshtein, oprită devreme când depășește `limit` (întoarce limit + 1)."""
    if abs(len(a) - len(b)) > limit:
        return limit + 1
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        best = i
        for j, cb in enumerate(b, 1):
            v = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb))
            cur.append(v)
            best = min(best, v)
        if best > limit:
            return limit + 1
        prev = cur
    return prev[-1]


def haversine_m(lat1, lon1, lat2, lon2):
    r = 6_371_000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


class PlaceSearch:
    def __init__(self, places: list[dict], streets: list[dict], addresses: dict[str, list]):
        self.entries: list[dict] = []
        for p in places:
            toks = set(tokens(p["n"], expand=False))
            for alt in p.get("a", []):
                toks |= set(tokens(alt, expand=False))
            hood = hood_of(p["lat"], p["lon"])
            sub = _cap(p["k"]) + (f", {p['s']}" if p.get("s") else f", {hood}")
            # cuvinte de context: felul locului, cartierul și strada. Se pot căuta („camin 1f”, „kaufland marasti”,
            # „farmacie observatorului”), dar cântăresc mai puțin decât numele.
            ctx = (set(tokens(p["k"], expand=False)) | set(tokens(hood, expand=False)) | set(tokens(p.get("s", ""), expand=False))) - toks
            self.entries.append({"name": self._display(p), "kind": p["k"], "sub": sub, "lat": p["lat"], "lon": p["lon"], "imp": p["i"],
                                 "toks": toks, "ctx": ctx, "kindtoks": set(tokens(p["k"], expand=False)),
                                 "norm": norm(p["n"]), "type": "place"})
        for s in streets:
            toks = set(tokens(s["n"], expand=False))
            hood = hood_of(s["lat"], s["lon"])
            self.entries.append({"name": s["n"], "kind": "stradă", "sub": f"Stradă, {hood}",
                                 "lat": s["lat"], "lon": s["lon"], "imp": min(0.75, 0.45 + 0.03 * s.get("seg", 1)),
                                 "toks": toks, "ctx": set(tokens(hood, expand=False)) - toks, "norm": norm(s["n"]), "type": "street"})
        self.addresses = addresses
        self.inverted: dict[str, list[tuple[int, float]]] = {}       # cuvânt -> [(intrare, pondere)]
        for i, e in enumerate(self.entries):
            for t in e["toks"]:
                self.inverted.setdefault(t, []).append((i, 1.0))
            for t in e["ctx"]:
                self.inverted.setdefault(t, []).append((i, CTX_WEIGHT))
        self.vocab = sorted(self.inverted)
        self.by_first: dict[str, list[str]] = {}
        for t in self.vocab:
            self.by_first.setdefault(t[0], []).append(t)

    @staticmethod
    def _display(p: dict) -> str:
        """Numele afișat. În OSM unele locuri au nume prea scurte ca să spună ceva (un cămin numit „1F”)."""
        name = p["n"]
        if len(norm(name)) > 3:
            return name
        longer = [a for a in p.get("a", []) if norm(name) in norm(a).split()]
        return min(longer, key=len) if longer else f"{p['k'].capitalize()} {name}"

    @classmethod
    def load(cls, path: Path) -> "PlaceSearch":
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(d["places"], d["streets"], d.get("addresses", {}))

    # ------------------------------------------------------------ potrivirea unui cuvânt cu vocabularul
    def match_token(self, q: str, is_last: bool) -> dict[str, float]:
        out: dict[str, float] = {}
        if q in self.inverted:
            out[q] = 1.0
        # prefix: „observ” -> „observatorului”; ultimul cuvânt e încă în curs de tastare, deci prefixul e firesc
        if len(q) >= (1 if is_last else 2):
            i = bisect_left(self.vocab, q)
            while i < len(self.vocab) and self.vocab[i].startswith(q):
                t = self.vocab[i]
                if t != q:
                    closeness = len(q) / len(t)
                    out[t] = max(out.get(t, 0), (0.72 if is_last else 0.62) + 0.2 * closeness)
                i += 1
        if NUM_RE.match(q):
            return out                                    # numerele nu se potrivesc „aproximativ”
        if len(q) >= 5:
            # formă articulată în interogare, nearticulată în nume: „caminul” -> „camin”
            for cut in (1, 2, 3):
                base = q[:-cut]
                if len(base) >= 4 and base in self.inverted:
                    out[base] = max(out.get(base, 0), 0.8)
        if len(q) >= 4:
            limit = 2 if len(q) >= 8 else 1
            for t in self.by_first.get(q[0], []):
                if t in out or NUM_RE.match(t):
                    continue
                # greșeală de tastare față de tot cuvântul sau, dacă încă se tastează, față de începutul lui
                d = edit_distance(q, t, limit)
                if d > limit and is_last and len(t) > len(q):
                    d = edit_distance(q, t[:len(q)], limit)
                if d <= limit:
                    out[t] = 0.58 - 0.08 * (d - 1)
        return out

    # ------------------------------------------------------------ căutarea
    def search(self, query: str, lat: float | None = None, lon: float | None = None, limit: int = 8) -> list[dict]:
        qt = tokens(query)
        if not qt:
            return self.suggest(lat, lon, limit)
        out = self._search(query, qt, lat, lon, limit)
        if not out and len(qt) >= 2:
            # cuvinte scrise despărțit care în nume sunt lipite: „bt arena” -> „BTarena”
            for k in range(len(qt) - 1):
                merged = qt[:k] + [qt[k] + qt[k + 1]] + qt[k + 2:]
                out = self._search(" ".join(merged), merged, lat, lon, limit)
                if out:
                    break
        return out

    def _search(self, query: str, qt: list[str], lat: float | None, lon: float | None, limit: int) -> list[dict]:
        typing_last = not query.endswith(" ")
        number = qt[-1] if len(qt) >= 2 and NUM_RE.match(qt[-1]) else None
        full = norm(query)
        results: dict[int, float] = {}
        for use_number in ((True, False) if number else (True,)):
            content = qt if use_number else qt[:-1]            # fără număr: pentru „stradă + număr de casă”
            need = [t for t in content if t not in STREET_WORDS]
            if not need:
                need = content
            best: dict[int, dict[str, float]] = {}
            for k, q in enumerate(content):
                is_last = typing_last and k == len(content) - 1 and use_number
                for vt, sc in self.match_token(q, is_last).items():
                    for i, w in self.inverted[vt]:
                        cur = best.setdefault(i, {})
                        if sc * w > cur.get(q, 0):
                            cur[q] = sc * w
            for i, m in best.items():
                if any(q not in m for q in need):
                    continue
                e = self.entries[i]
                if not use_number and (e["type"] != "street" or min(m.values()) < 0.6):
                    continue                                    # adresă doar dacă strada e recunoscută limpede, nu ghicită
                text = sum(m.get(q, 0) for q in content) / len(content)
                if e["type"] == "place" and set(content) <= e["kindtoks"]:
                    text = 1.0 + 0.1          # căutare după categorie („gara”, „farmacie”): contează importanța și distanța
                coverage = min(1.0, len(m) / max(1, len(e["toks"] - STREET_WORDS) or 1))
                score = 0.55 * text + 0.10 * coverage + 0.23 * e["imp"]
                if lat is not None and lon is not None:
                    score += 0.12 * math.exp(-haversine_m(lat, lon, e["lat"], e["lon"]) / 3000)
                if e["norm"] == full or e["norm"] == " ".join(content):
                    score += 0.25
                elif e["norm"].startswith(" ".join(content)):
                    score += 0.08
                if e["type"] == "street" and any(t in STREET_WORDS for t in qt):
                    score += 0.12
                if e["type"] == "street" and not use_number:
                    score += 0.10                               # „stradă + număr” e o intenție clară de adresă
                results[i] = max(results.get(i, 0), score)

        out: list[dict] = []
        for i, score in sorted(results.items(), key=lambda x: -x[1]):
            e = self.entries[i]
            item = {"name": e["name"], "kind": e["kind"], "sub": e["sub"], "lat": e["lat"], "lon": e["lon"], "type": e["type"],
                    "score": round(score, 3)}
            if number and e["type"] == "street":
                hit = self._house(e["norm"], number)
                if hit:
                    item |= {"name": f"{e['name']} {hit[0]}", "lat": hit[1], "lon": hit[2], "type": "address",
                             "kind": "adresă", "sub": f"Adresă, {hood_of(hit[1], hit[2])}" + ("" if hit[3] else f" (cel mai apropiat număr de {number})")}
            # același loc cartografiat de două ori (clădire + instituție): păstrăm prima apariție
            if any(o["name"] == item["name"] and haversine_m(o["lat"], o["lon"], item["lat"], item["lon"]) < 250 for o in out):
                continue
            if lat is not None and lon is not None:
                item["dist_m"] = round(haversine_m(lat, lon, item["lat"], item["lon"]))
            out.append(item)
            if len(out) >= limit:
                break
        return out

    def _house(self, street_norm: str, number: str):
        """(număr găsit, lat, lon, exact?) pentru o stradă și un număr; cel mai apropiat număr dacă cel cerut lipsește."""
        houses = self.addresses.get(street_norm)
        if not houses:
            return None
        for h in houses:
            if norm(h[0]) == number:
                return h[0], h[1], h[2], True
        want = int(re.match(r"\d+", number).group())
        numbered = [(abs(int(m.group()) - want), h) for h in houses if (m := re.match(r"\d+", h[0]))]
        if not numbered:
            return None
        d, h = min(numbered, key=lambda x: x[0])
        return (h[0], h[1], h[2], False) if d <= 6 else None

    def suggest(self, lat: float | None, lon: float | None, limit: int = 8) -> list[dict]:
        """Fără text: locuri cunoscute, cele mai apropiate întâi, cel mult două de același fel."""
        ref = (lat, lon) if lat is not None and lon is not None else (46.7694, 23.5899)
        pool = sorted((e for e in self.entries if e["kind"] in PROMINENT and e["imp"] >= 0.8),
                      key=lambda e: haversine_m(ref[0], ref[1], e["lat"], e["lon"]))
        out, seen = [], {}
        for e in pool:
            if seen.get(e["kind"], 0) >= 2:
                continue
            seen[e["kind"]] = seen.get(e["kind"], 0) + 1
            out.append({"name": e["name"], "kind": e["kind"], "sub": e["sub"], "lat": e["lat"], "lon": e["lon"], "type": e["type"],
                        "dist_m": round(haversine_m(ref[0], ref[1], e["lat"], e["lon"]))})
            if len(out) >= limit:
                break
        return out
