"""Potrivirea ParkSync: ce parcare se potrivește cel mai bine cu nevoia ta de acum.

Nu sortăm după distanță. Fiecare opțiune (loc privat rezervabil sau parcare publică) primește un
COST GENERALIZAT exprimat în minute, ca în economia transporturilor:

    cost = 2 x mers pe jos            (dus și întors până la destinație)
         + preț / valoarea timpului   (creditele transformate în minute; depinde de preferința ta)
         + timp de căutat loc         (1 min la un loc rezervat; până la ~20 min la o parcare publică aproape plină)
         + risc                       (gazdă care anulează des; parcare publică fără certitudine)

„Valoarea timpului” vine din cursorul Ieftin <-> Aproape: cine se grăbește „plătește” mai puține minute
pentru același preț. Un loc privat e garantat (rezervat), deci nu are timp de căutare; o parcare publică
are o probabilitate de a mai avea loc la ora sosirii, estimată din ocuparea de acum și din profilul zonei.
"""
from __future__ import annotations
import math
from datetime import datetime

from . import trust
from .market import TZ, Market, fuzz, haversine_m

WALK_M_PER_MIN = 80.0       # ~4.8 km/h
DETOUR = 1.3                # drumul pe străzi e mai lung decât linia dreaptă
PUBLIC_TARIFF = {"centru": 6.0, "comercial": 0.0, "rezidential": 3.0, "periferie": 2.0}   # credite/oră, estimări
MAX_RESULTS = 12
MIN_PRIVATE = 4


def walk_min(dist_m: float) -> float:
    return dist_m * DETOUR / WALK_M_PER_MIN


def value_of_time(priority: float) -> float:
    """priority 0 = cât mai ieftin, 1 = cât mai aproape -> credite pe care le „valorează” un minut."""
    return 0.15 * 10 ** max(0.0, min(1.0, priority))        # 0.15 .. 1.5 credite/min (9 .. 90 credite/oră)


def p_free_public(free: int, cap: int, drift: float = 0.0) -> float:
    """P(mai e cel puțin un loc la sosire). drift = cu cât se așteaptă să crească ocuparea zonei până atunci."""
    if cap <= 0:
        return 0.0
    free_exp = max(0.0, free - drift * cap)
    return 1 - math.exp(-free_exp / 1.5)


def score_of(cost_min: float) -> int:
    return int(round(100 * math.exp(-cost_min / 70)))


def _hm(ts: float) -> str:
    return datetime.fromtimestamp(ts, TZ).strftime("%H:%M")


def rank(market: Market, driver_id: int | None, dest: tuple[float, float], start_ts: float, duration_min: int,
         public_lots: list[dict] | None = None, priority: float = 0.5, max_walk_min: float = 12,
         need_covered: bool = False, need_ev: bool = False, drift_of=None, eps: float = trust.EPS_DEFAULT,
         fixed_buffer_min: int | None = None, limit: int = MAX_RESULTS) -> list[dict]:
    """Întoarce opțiunile ordonate crescător după costul generalizat, fiecare cu explicația ei."""
    lat, lon = dest
    end_ts = start_ts + duration_min * 60
    hours = duration_min / 60
    vot = value_of_time(priority)
    radius = max_walk_min * WALK_M_PER_MIN / DETOUR
    out = []

    for c in market.candidates(driver_id, lat, lon, radius, start_ts, end_ts, eps, fixed_buffer_min):
        s, host = c["spot"], c["host"]
        if (need_covered and not s["covered"]) or (need_ev and not s["ev"]):
            continue
        hs = market.host_stats(host)
        w = walk_min(c["dist_m"])
        q = market.quote_c(s["price_c"], duration_min)        # cu plafonul zilnic și taxa de serviciu: ce plătește șoferul
        price = q["total_c"] / 100
        risk = trust.host_cancel_prob(hs) * 20
        cost = 2 * w + price / vot + 1.0 + risk
        flat, flon = fuzz(s["lat"], s["lon"], s["id"])
        reasons = ["Loc garantat", f"{round(w)} min pe jos"]
        if host["h_rating_n"] >= 3:
            reasons.append(f"Gazdă {host['h_rating_sum'] / host['h_rating_n']:.1f}★")
        slack = (c["latest_end_ts"] - end_ts) / 60
        if slack >= 30:
            reasons.append(f"Poți prelungi până la {_hm(c['latest_end_ts'])}")
        if s["covered"]:
            reasons.append("Acoperit")
        if s["ev"]:
            reasons.append("Încărcare EV")
        if duration_min / 60 > market.pricing.day_cap_hours:
            reasons.append(f"Plătești maximum {market.pricing.day_cap_hours} ore")
        out.append({"type": "private", "id": s["id"], "title": s["title"], "kind": s["kind"],
                    "lat": flat, "lon": flon, "walk_min": round(w), "dist_m": round(c["dist_m"]),
                    "price_total": round(price, 2), "price_hour": s["price_c"] / 100, "certainty": 1.0,
                    "price_subtotal": q["subtotal_c"] / 100, "service_fee": q["driver_fee_c"] / 100, "subs": bool(s["subs"]),
                    "cost_min": round(cost, 1), "score": score_of(cost), "reasons": reasons,
                    "buffer_min": c["buffer_min"], "latest_end_ts": c["latest_end_ts"],
                    "host_returns_ts": c["window_end_ts"],
                    "host": {"name": host["name"], "score": trust.host_score(hs),
                             "rating": round(host["h_rating_sum"] / host["h_rating_n"], 1) if host["h_rating_n"] else None,
                             "hosted": host["h_done"]},
                    "covered": bool(s["covered"]), "ev": bool(s["ev"]), "photo": market.cover_of(s["id"])})

    if not (need_covered or need_ev):
        for lot in public_lots or []:
            if not lot.get("live"):
                continue
            d = haversine_m(lat, lon, lot["lat"], lot["lon"])
            if d > radius:
                continue
            p = p_free_public(lot["free"], lot["cap"], drift_of(lot) if drift_of else 0.0)
            if p < 0.15:
                continue
            w = walk_min(d)
            known_fee = lot.get("fee") in ("yes", "no")
            rate = 0.0 if lot.get("fee") == "no" else PUBLIC_TARIFF.get(lot.get("zone"), 3.0) * (1.0 if lot.get("fee") == "yes" else 0.5)
            price = rate * hours
            search = 1.5 + 20 * (1 - p)      # dacă e plin: te învârți și cauți în altă parte
            cost = 2 * w + price / vot + search
            reasons = ["Un singur loc liber acum" if lot["free"] == 1 else f"{lot['free']} locuri libere acum", f"{round(w)} min pe jos"]
            if rate == 0:
                reasons.append("Gratuit")
            if p < 0.7:
                reasons.append("S-ar putea ocupa până ajungi")
            out.append({"type": "public", "id": lot["id"], "title": lot["name"], "kind": lot.get("kind"),
                        "lat": lot["lat"], "lon": lot["lon"], "walk_min": round(w), "dist_m": round(d),
                        "price_total": round(price, 2), "price_hour": rate, "price_estimated": not known_fee or rate > 0,
                        "certainty": round(p, 2), "cost_min": round(cost, 1), "score": score_of(cost),
                        "reasons": reasons, "free": lot["free"], "cap": lot["cap"], "src": lot.get("src")})

    out.sort(key=lambda o: o["cost_min"])
    # Diversificare: lista scurtă trebuie să conțină și alternative garantate, nu doar cele mai ieftine parcări
    # publice. Păstrăm cele mai bune `limit` opțiuni, dar cu cel puțin MIN_PRIVATE locuri private dacă există.
    top, rest = out[:limit], out[limit:]
    missing = min(MIN_PRIVATE, sum(o["type"] == "private" for o in out)) - sum(o["type"] == "private" for o in top)
    for extra in [o for o in rest if o["type"] == "private"][:max(0, missing)]:
        worst_public = max((o for o in top if o["type"] == "public"), key=lambda o: o["cost_min"], default=None)
        if worst_public is None:
            break
        top.remove(worst_public)
        top.append(extra)
    out = sorted(top, key=lambda o: o["cost_min"])
    if out:
        out[0]["badge"] = "Cea mai bună potrivire"
        rest = out[1:]
        if rest:
            nearest = min(rest, key=lambda o: o["walk_min"])
            if nearest["walk_min"] < out[0]["walk_min"]:
                nearest["badge"] = "Cea mai aproape"
            cheapest = min(rest, key=lambda o: o["price_total"])
            if cheapest["price_total"] < out[0]["price_total"] and "badge" not in cheapest:
                cheapest["badge"] = "Cea mai ieftină"
    return out
