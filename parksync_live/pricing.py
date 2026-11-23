"""Prețul locurilor private: intervalul permis, recomandarea și comisioanele.

Regula de bază: șoferul trebuie să plătească mai puțin decât la cea mai ieftină alternativă publică din apropiere,
inclusiv taxa noastră de serviciu. De aceea intervalul se calculează din tarifele oficiale (`data/market_prices.json`)
și e plafonat sub ele. Gazda alege orice preț din interval; aplicația îi recomandă unul, cu motivele lui.

Recomandarea combină:
  1. reperul (tariful public relevant, ținând cont de program: zona I se plătește doar 07-21 L-S),
  2. un indice de cerere 0..1: ocuparea live a parcărilor publice din jur (senzorii), căutările din zonă față de
     oferta de locuri private, evenimentele și sărbătorile din calendar (`data/events.json`),
  3. ce a acceptat piața: pentru fiecare zonă (~1 km) se numără de câte ori s-a afișat un loc la un anumit raport
     preț/reper și de câte ori s-a rezervat. Cu un posterior Beta pe rata de rezervare se alege raportul cu venit
     așteptat maxim. Fără date, contează doar regulile; cu cât se strâng observații, cu atât contează mai mult.

Totul e determinist și explicabil: fiecare recomandare întoarce și motivele ei, afișate gazdei.
"""
from __future__ import annotations
import json, math, sqlite3, time
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Bucharest")
DATA = Path(__file__).resolve().parent.parent / "data"
GARAGE_WALK_M = 500          # o parcare cu barieră la peste ~6 min de mers nu mai e alternativa reală
EVENT_RADIUS_M = 1500
EVENT_MARGIN_H = 2           # cererea crește cu ~2 ore înainte și după eveniment
SEARCH_RADIUS_M = 800
PRIOR_STRENGTH = 8.0         # câte observații „valorează” curba implicită de acceptare
LEARN_HALF = 40.0            # după atâtea afișări în zonă, învățarea are pondere 50%

SCHEMA = """
CREATE TABLE IF NOT EXISTS price_obs (cell TEXT NOT NULL, bucket INTEGER NOT NULL, shown INTEGER NOT NULL DEFAULT 0,
  booked INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (cell, bucket));
CREATE TABLE IF NOT EXISTS searches (ts REAL NOT NULL, lat REAL NOT NULL, lon REAL NOT NULL);
CREATE INDEX IF NOT EXISTS searches_ts ON searches(ts);
"""


def haversine_m(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 2 * 6_371_000 * math.asin(math.sqrt(a))


def half_lei(x: float) -> float:
    """Prețurile se afișează la 50 de bani, ca la parcările publice."""
    return round(x * 2) / 2


@dataclass
class Fees:
    host: float = 0.10
    driver: float = 0.07

    def split(self, subtotal_c: int) -> dict:
        """Împarte o sumă (bani) în: taxa șoferului, totalul plătit, comisionul gazdei, ce primește gazda."""
        driver_c = round(subtotal_c * self.driver)
        host_c = round(subtotal_c * self.host)
        return {"subtotal_c": subtotal_c, "driver_fee_c": driver_c, "total_c": subtotal_c + driver_c,
                "host_fee_c": host_c, "payout_c": subtotal_c - host_c, "platform_c": driver_c + host_c}


class Pricing:
    def __init__(self, db: sqlite3.Connection | None = None, prices_path: Path | None = None, events_path: Path | None = None):
        cfg = json.loads((prices_path or DATA / "market_prices.json").read_text(encoding="utf-8"))
        self.refs = cfg["references"]
        self.fallback = cfg["fallback"]
        self.sources = cfg["sources"]
        r = cfg["range"]
        self.max_ratio, self.min_ratio, self.min_lei = r["max_ratio"], r["min_ratio"], r["min_lei"]
        self.day_cap_hours = r["day_cap_hours"]
        self.monthly_ref_lei = cfg["monthly_ref_lei"]
        self.fees = Fees(cfg["fees"]["host"], cfg["fees"]["driver"])
        ev = json.loads((events_path or DATA / "events.json").read_text(encoding="utf-8"))
        self.venues = ev["venues"]
        self.events = [self._parse_event(e) for e in ev["events"]]
        self.holidays = set(ev["holidays"])
        self.db = db
        if db is not None:
            db.executescript(SCHEMA)

    @staticmethod
    def _parse_event(e: dict) -> dict:
        return e | {"start_dt": datetime.fromisoformat(e["start"]).replace(tzinfo=TZ),
                    "end_dt": datetime.fromisoformat(e["end"]).replace(tzinfo=TZ)}

    # ------------------------------------------------------------------ preț pe durată
    def charge_c(self, price_h_c: int, minutes: float) -> int:
        """Costul unei șederi: prețul pe oră, dar peste `day_cap_hours` ore se plătește cel mult atât (plafon zilnic)."""
        return round(price_h_c * min(minutes / 60, self.day_cap_hours))

    # ------------------------------------------------------------------ reperul public
    @staticmethod
    def _active(ref: dict, at: datetime) -> bool:
        if "days" in ref and at.weekday() not in ref["days"]:
            return False
        if "hours" in ref:
            a, b = ref["hours"]
            return a <= at.hour < b
        return True

    def reference(self, lat: float, lon: float, at: datetime) -> dict:
        """Cea mai ieftină alternativă publică relevantă la ora `at`: prețul pe oră pentru 2 h și pentru 8 h."""
        best_short = best_long = None
        for ref in self.refs:
            d = haversine_m(lat, lon, ref["lat"], ref["lon"])
            if ref["kind"] == "street":
                if not ref.get("min_radius_m", 0) <= d <= ref["radius_m"] or not self._active(ref, at):
                    continue
            elif d > GARAGE_WALK_M:
                continue
            short_h = ref["cost_2h"] / 2
            long_h = (ref["cost_8h"] / 8) if ref.get("cost_8h") else None
            if not self._active(ref, at) and ref.get("night_cost"):
                short_h, long_h = ref["night_cost"] / 2, ref["night_cost"] / 8
            if best_short is None or short_h < best_short[0]:
                best_short = (short_h, ref, d)
            if long_h is not None and (best_long is None or long_h < best_long[0]):
                best_long = (long_h, ref, d)
        if best_short is None:
            fb = self.fallback
            return {"name": fb["name"], "short_h": fb["cost_2h"] / 2, "long_h": fb["cost_8h"] / 8, "dist_m": None,
                    "src": self.sources[fb["src"]], "note": fb["note"], "fallback": True}
        sh, ref, d = best_short
        lh = best_long[0] if best_long else sh
        return {"name": ref["name"], "short_h": sh, "long_h": lh, "dist_m": round(d), "src": self.sources[ref["src"]],
                "max_h": ref.get("max_h"), "fallback": False}

    def bounds(self, lat: float, lon: float, at: datetime | None = None) -> tuple[float, float, dict]:
        """(minim, maxim) lei/oră permis pentru un loc, la ora reprezentativă `at` (implicit: zi lucrătoare, 12:00)."""
        at = at or self.typical_time()
        ref = self.reference(lat, lon, at)
        hi = max(self.min_lei, math.floor(ref["short_h"] * self.max_ratio * 2) / 2)
        lo = min(hi, max(self.min_lei, half_lei(ref["short_h"] * self.min_ratio)))
        return lo, hi, ref

    @staticmethod
    def typical_time(windows: list[dict] | None = None) -> datetime:
        """Momentul după care se judecă prețul unui loc: mijlocul primului interval din orar, într-o săptămână obișnuită."""
        base = datetime(2026, 11, 16, tzinfo=TZ)          # o luni fără sărbători
        if not windows:
            return base.replace(hour=12)
        w = windows[0]
        sh, sm = map(int, w["start"].split(":"))
        eh, em = map(int, w["end"].split(":"))
        mid = (sh * 60 + sm + eh * 60 + em) // 2
        return base + timedelta(days=int(w["days"][0]), minutes=mid)

    # ------------------------------------------------------------------ cererea
    def event_boost(self, lat: float, lon: float, at: datetime) -> tuple[float, str | None]:
        best, why = 0.0, None
        for e in self.events:
            v = self.venues[e["venue"]]
            if haversine_m(lat, lon, v["lat"], v["lon"]) > EVENT_RADIUS_M:
                continue
            if not (e["start_dt"] - timedelta(hours=EVENT_MARGIN_H) <= at <= e["end_dt"] + timedelta(hours=EVENT_MARGIN_H)):
                continue
            if "daily" in e and not (e["daily"][0] - EVENT_MARGIN_H <= at.hour < e["daily"][1] + 1):
                continue
            if e["boost"] > best:
                best, why = e["boost"], f"{e['name']} ({v['name']})" + (" — eveniment de test" if e.get("exemplu") else "")
        return best, why

    def log_search(self, lat: float, lon: float, now: float | None = None):
        if self.db is not None:
            self.db.execute("INSERT INTO searches VALUES (?,?,?)", (now or time.time(), lat, lon))

    def search_pressure(self, lat: float, lon: float, supply: int, now: float | None = None) -> tuple[float, int]:
        """Căutări în ultimele 7 zile pe o rază de 800 m, raportate la locurile private din zonă. 0..1."""
        if self.db is None:
            return 0.0, 0
        now = now or time.time()
        dlat, dlon = SEARCH_RADIUS_M / 110_540, SEARCH_RADIUS_M / (111_320 * math.cos(math.radians(lat)))
        n = self.db.execute("SELECT COUNT(*) FROM searches WHERE ts>? AND lat BETWEEN ? AND ? AND lon BETWEEN ? AND ?",
                            (now - 7 * 86400, lat - dlat, lat + dlat, lon - dlon, lon + dlon)).fetchone()[0]
        per_spot = n / (1 + supply)
        return 1 - math.exp(-per_spot / 6), n

    def demand(self, lat: float, lon: float, at: datetime, public_occ: float | None, supply: int = 0,
               now: float | None = None) -> dict:
        """Indicele de cerere 0..1 și componentele lui."""
        from parksync_sim.sim import occupancy_target   # profilul orar folosit și de simulatorul de senzori
        profile = occupancy_target("centru", (at.hour * 60 + at.minute) * 60)
        occ = public_occ if public_occ is not None else profile
        press, n = self.search_pressure(lat, lon, supply, now)
        ev, ev_why = self.event_boost(lat, lon, at)
        quiet = at.weekday() >= 5 or at.strftime("%Y-%m-%d") in self.holidays
        idx = 0.55 * occ + 0.25 * press + 0.20 * ev
        if quiet and not ev:
            idx *= 0.75
        return {"index": round(min(1.0, idx), 3), "occupancy": round(occ, 3), "occupancy_live": public_occ is not None,
                "searches_7d": n, "search_pressure": round(press, 3), "event": ev_why, "quiet_day": quiet}

    # ------------------------------------------------------------------ învățarea din rezervări
    @staticmethod
    def cell(lat: float, lon: float) -> str:
        return f"{round(lat / 0.009)}:{round(lon / 0.013)}"      # celule de ~1 km

    def record(self, lat: float, lon: float, price_h: float, ref_short_h: float, booked: bool):
        """O afișare (booked=False) sau o rezervare (booked=True) la raportul preț/reper dat."""
        if self.db is None or ref_short_h <= 0:
            return
        b = max(0, min(10, round(price_h / ref_short_h * 10)))
        col = "booked" if booked else "shown"
        self.db.execute(f"INSERT INTO price_obs (cell,bucket,{col}) VALUES (?,?,1) "
                        f"ON CONFLICT(cell,bucket) DO UPDATE SET {col}={col}+1", (self.cell(lat, lon), b))

    @staticmethod
    def prior_accept(ratio: float) -> float:
        """Curba implicită: la jumătate din prețul public aproape toți rezervă, aproape de el tot mai puțini."""
        return max(0.05, min(0.95, 0.95 - 0.85 * ratio))

    def learned_ratio(self, lat: float, lon: float, lo_r: float, hi_r: float) -> tuple[float | None, int]:
        """Raportul preț/reper cu venit așteptat maxim (ratio × P(rezervare)), din observațiile zonei."""
        if self.db is None:
            return None, 0
        rows = {r[0]: (r[1], r[2]) for r in self.db.execute(
            "SELECT bucket, shown, booked FROM price_obs WHERE cell=?", (self.cell(lat, lon),))}
        total = sum(s for s, _ in rows.values())
        if not total:
            return None, 0
        best, best_r = -1.0, None
        for b in range(int(math.ceil(lo_r * 10)), int(math.floor(hi_r * 10)) + 1):
            ratio = b / 10
            shown, booked = rows.get(b, (0, 0))
            p0 = self.prior_accept(ratio)
            p = (booked + p0 * PRIOR_STRENGTH) / (shown + PRIOR_STRENGTH)
            if ratio * p > best:
                best, best_r = ratio * p, ratio
        return best_r, total

    # ------------------------------------------------------------------ recomandarea
    def recommend(self, lat: float, lon: float, at: datetime | None = None, public_occ: float | None = None,
                  supply: int = 0, now: float | None = None) -> dict:
        at = at or self.typical_time()
        lo, hi, ref = self.bounds(lat, lon, at)
        dem = self.demand(lat, lon, at, public_occ, supply, now)
        rule = lo + (hi - lo) * (0.25 + 0.65 * dem["index"])
        why = []
        if ref["fallback"]:
            why.append(f"Aici parcarea pe stradă e gratuită acum; reperul e un {ref['name']} "
                       f"({ref['short_h']:.2f} lei/oră).")
        else:
            extra = f", maximum {ref['max_h']} ore" if ref.get("max_h") else ""
            why.append(f"Cea mai ieftină alternativă publică: {ref['name']}, {ref['short_h']:.2f} lei/oră{extra}.")
        why.append(f"Prețul maxim e {hi:.2f} lei/oră, ca șoferul să plătească mai puțin decât acolo, cu tot cu taxa de "
                   f"{round(self.fees.driver * 100)}%.")
        occ_txt = "acum, după senzori" if dem["occupancy_live"] else "la ora asta, de obicei"
        why.append(f"Parcările din jur sunt ocupate {round(dem['occupancy'] * 100)}% {occ_txt}.")
        if dem["searches_7d"]:
            why.append(f"{dem['searches_7d']} căutări în zonă în ultima săptămână.")
        if dem["event"]:
            why.append(f"În calendar: {dem['event']}.")
        if dem["quiet_day"] and not dem["event"]:
            why.append("Weekend sau sărbătoare: cerere mai mică.")
        learned, n_obs = self.learned_ratio(lat, lon, lo / ref["short_h"], hi / ref["short_h"])
        rec = rule
        if learned is not None:
            w = n_obs / (n_obs + LEARN_HALF)
            rec = (1 - w) * rule + w * learned * ref["short_h"]
            why.append(f"Din {n_obs} afișări în zonă, locurile la ~{learned * ref['short_h']:.1f} lei/oră aduc cel mai "
                       f"mult (pondere {round(w * 100)}%).")
        rec = min(hi, max(lo, half_lei(rec)))
        return {"min": lo, "max": hi, "recommended": rec, "reference": ref, "demand": dem, "why": why,
                "day_cap_hours": self.day_cap_hours, "fees": {"host": self.fees.host, "driver": self.fees.driver}}

    def monthly_cap_c(self) -> int:
        """Plafonul unui abonament: 85% din chiria lunară mediană a unui loc 24/7."""
        return round(self.monthly_ref_lei * self.max_ratio * 100)
