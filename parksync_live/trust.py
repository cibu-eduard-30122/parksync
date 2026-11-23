"""Modelul de încredere ParkSync (funcții pure, folosite de backend și de simulare).

Ideea: un loc privat e împrumutat cât proprietarul e plecat. Riscul real al proprietarului este să se
întoarcă și să-și găsească locul ocupat. De aceea nu folosim o „marjă” fixă înainte de întoarcerea lui,
ci o calculăm pentru fiecare șofer din istoricul lui de punctualitate:

  p  = P(șoferul întârzie)            -> estimare Beta-Binomială (prior: 1 întârziere din 5 rezervări)
  m  = întârzierea medie când întârzie -> medie cu prior (20 min, greutate 2 observații)
  întârzierea | întârzie ~ Exponențială(m)
  P(depășește marja B) = p * exp(-B / m)  <=  eps      =>      B = m * ln(p / eps)

Un șofer nou primește 40 min de marjă; unul cu 20 de plecări la timp, 10 min; unul care întârzie des,
peste o oră (sau e refuzat de gazdele care cer un scor minim). Marja se micșorează singură pe măsură
ce șoferul își dovedește punctualitatea: încrederea se câștigă, nu se declară.
"""
from __future__ import annotations
import math
from dataclasses import dataclass

EPS_DEFAULT = 0.03                 # riscul acceptat ca proprietarul să-și găsească locul ocupat
PRIOR_LATE, PRIOR_N = 1.0, 5.0     # prior Beta: 20% întârzieri
PRIOR_MEAN_MIN, PRIOR_MEAN_W = 20.0, 2.0
GRACE_MIN = 5                      # sub 5 minute nu se consideră întârziere
MIN_BUFFER, MAX_BUFFER = 5, 120


@dataclass
class DriverStats:
    done: int = 0            # rezervări încheiate
    late: int = 0            # dintre care cu plecare întârziată (> GRACE_MIN)
    late_min: float = 0.0    # suma minutelor de întârziere
    noshow: int = 0
    cancel_late: int = 0     # anulări cu mai puțin de 30 min înainte
    rating_sum: float = 0.0
    rating_n: int = 0
    verified: int = 0        # câte verificări are (email, telefon, număr de înmatriculare): 0..3


@dataclass
class HostStats:
    done: int = 0
    cancel: int = 0          # rezervări anulate de gazdă
    rating_sum: float = 0.0
    rating_n: int = 0
    verified: int = 0


def late_model(s: DriverStats) -> tuple[float, float]:
    """(probabilitatea de a întârzia, întârzierea medie în minute când întârzie)."""
    p = (s.late + PRIOR_LATE) / (s.done + PRIOR_N)
    m = (s.late_min + PRIOR_MEAN_MIN * PRIOR_MEAN_W) / (s.late + PRIOR_MEAN_W)
    return p, m


def required_buffer_min(s: DriverStats, eps: float = EPS_DEFAULT) -> int:
    """Marja minimă (minute) dintre sfârșitul rezervării și întoarcerea proprietarului."""
    p, m = late_model(s)
    b = m * math.log(p / eps) if p > eps else 0.0
    return int(min(MAX_BUFFER, max(MIN_BUFFER, math.ceil(b / 5) * 5)))


def overstay_risk(s: DriverStats, buffer_min: float) -> float:
    p, m = late_model(s)
    return p * math.exp(-buffer_min / m)


def _rating(sum_: float, n: int) -> float:
    """Nota medie cu prior (4.5 din 5, greutate 3), scalată la 0..1."""
    return ((sum_ + 4.5 * 3) / (n + 3) - 1) / 4


def driver_score(s: DriverStats) -> int:
    """Scor 0-100 afișat în aplicație. Punctualitatea cântărește cel mai mult."""
    p, m = late_model(s)
    punct = 1 - min(1.0, p * (0.5 + m / 40))                    # întârzierile lungi costă mai mult
    exp = 1 - math.exp(-s.done / 8)
    total = s.done + s.noshow + s.cancel_late
    unreliable = (s.noshow + 0.5 * s.cancel_late) / (total + 3)
    score = 100 * (0.55 * punct + 0.20 * _rating(s.rating_sum, s.rating_n) + 0.15 * exp + 0.10 * s.verified / 3)
    return int(round(max(0.0, min(100.0, score - 60 * unreliable))))


def host_score(s: HostStats) -> int:
    cancel_rate = (s.cancel + 0.5) / (s.done + s.cancel + 5)
    exp = 1 - math.exp(-s.done / 8)
    score = 100 * (0.50 * (1 - min(1.0, 3 * cancel_rate)) + 0.25 * _rating(s.rating_sum, s.rating_n)
                   + 0.15 * exp + 0.10 * s.verified / 3)
    return int(round(max(0.0, min(100.0, score))))


def host_cancel_prob(s: HostStats) -> float:
    return (s.cancel + 0.5) / (s.done + s.cancel + 10)


def level(score: int) -> str:
    return "Exemplar" if score >= 85 else "De încredere" if score >= 70 else "Nou" if score >= 50 else "Sub observație"


def driver_breakdown(s: DriverStats) -> dict:
    """Explicația scorului, afișată în profil: utilizatorul vede exact din ce e compus."""
    p, m = late_model(s)
    return {
        "score": driver_score(s), "level": level(driver_score(s)),
        "on_time_pct": round(100 * (1 - s.late / s.done)) if s.done else None,
        "completed": s.done, "late": s.late, "noshow": s.noshow,
        "avg_late_min": round(s.late_min / s.late) if s.late else 0,
        "rating": round(s.rating_sum / s.rating_n, 2) if s.rating_n else None, "rating_n": s.rating_n,
        "verified": s.verified, "buffer_min": required_buffer_min(s),
        "late_prob_pct": round(100 * p), "next_level_tip": _tip(s),
    }


def _tip(s: DriverStats) -> str:
    if s.verified < 3:
        return "Verifică-ți contul (email, telefon, număr de înmatriculare) pentru +3 puncte fiecare."
    if s.done < 8:
        return "Fiecare plecare la timp îți scurtează marja și îți deschide mai multe locuri."
    if s.late:
        return "Pleacă la timp la următoarele rezervări: întârzierile vechi contează tot mai puțin."
    return "Ești la nivel maxim de punctualitate. Păstrează-l."
