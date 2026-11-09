"""ParkSync - simulator discret de evenimente pentru lanțul senzor -> gateway -> backend.

Model (o zi = 86 400 s):
  1. Starea reală a fiecărui loc: lanț Markov cu rate dependente de ora din zi (profil pe zonă).
  2. Senzorul magnetic vede starea reală + declanșări false (mașini care trec peste el, 3-20 s).
     Debounce D: o schimbare e confirmată doar dacă ține cel puțin D secunde.
  3. Raportare: 'periodic' (la fiecare T s) sau 'event' (la schimbare + heartbeat la H s).
  4. Legătura radio senzor->gateway pierde pachete cu p_loss; ACK-ul se poate pierde și el
     (=> retransmisii și duplicate). Maxim R retransmisii.
  5. Gateway-ul trimite spre backend; dacă uplink-ul e căzut (pană sau fereastră de contact
     CubeSat închisă) bufferează până la B mesaje (store-and-forward, se aruncă cele mai vechi).
  6. Backend-ul aplică un mesaj doar dacă seq > ultimul seq văzut (elimină duplicate/reordonări).

Metrici: acuratețe (fracțiune de timp în care harta = realitatea), latență p50/p95,
schimbări ratate, mesaje/senzor/zi, rata de livrare, autonomie estimată a bateriei.
"""
from __future__ import annotations
import bisect, math, random, statistics
from collections import deque
from dataclasses import dataclass, field, asdict

DAY = 86_400

# Ocuparea țintă pe ore (0..23), pe zonă. Ipoteze rezonabile, de înlocuit cu date reale când există.
PROFILES = {
    "centru":      [.40,.35,.33,.32,.32,.35,.45,.65,.85,.93,.96,.97,.97,.96,.95,.95,.94,.93,.90,.85,.75,.65,.55,.45],
    "rezidential": [.92,.93,.93,.93,.92,.88,.78,.65,.58,.55,.55,.55,.56,.57,.58,.62,.68,.76,.84,.88,.90,.91,.92,.92],
    "comercial":   [.05,.04,.03,.03,.03,.05,.08,.15,.30,.45,.55,.62,.68,.66,.64,.66,.72,.80,.82,.75,.60,.40,.20,.10],
    "periferie":   [.30,.28,.27,.27,.28,.33,.45,.62,.72,.75,.75,.74,.72,.72,.72,.70,.65,.55,.45,.40,.36,.34,.32,.31],
}
MEAN_DWELL_S = {"centru": 1.5 * 3600, "rezidential": 7 * 3600, "comercial": 1.0 * 3600, "periferie": 5 * 3600}
SPURIOUS_PER_H = {"centru": 4.0, "rezidential": 1.0, "comercial": 3.0, "periferie": 0.5}

# Model energetic (ipoteze, documentate în raport): radio NB-IoT/LoRa clasa ~100 mJ/încercare TX+RX ACK,
# somn + eșantionare magnetometru ~1.5 J/zi, baterie Li-SOCl2 3.6 V x 3.6 Ah, 80% utilizabil.
E_TX_J = 0.100
E_BASE_J_PER_DAY = 1.5
BATTERY_J = 3.6 * 3.6 * 3600 * 0.8
MAX_BATTERY_YEARS = 10.0

# Senzor ULTRASONIC (cerința proiectului: JSN-SR04T rezistent la apă / HC-SR04 + ESP32).
# Spre deosebire de magnetometru (pasiv, se trezește la schimbarea câmpului), ultrasonicul e ACTIV:
# trebuie să emită un ping periodic. Energie per ping ~15 mJ = trezire ESP32 din deep sleep
# (~40 mA x 80 ms x 3.3 V ≈ 10 mJ) + modul ultrasonic la 5 V (~15-30 mA x ~60 ms ≈ 5 mJ).
# Somn: ESP32 deep sleep ~10 µA x 3.3 V ≈ 2.9 J/zi. Erori de ecou (ipoteze, documentate):
#   p_echo_noise - loc liber citit ca ocupat (ecou parazit: ploaie, frunze, interferență)
#   p_echo_miss  - mașină necitită (ecou deviat de o suprafață înclinată, timeout)
E_PING_J = 0.015
E_BASE_US_J_PER_DAY = 2.9


def occupancy_target(zone: str, t: float) -> float:
    """Interpolare liniară între orele profilului."""
    p = PROFILES[zone]
    h = (t / 3600.0) % 24
    i = int(h)
    return p[i] + (p[(i + 1) % 24] - p[i]) * (h - i)


@dataclass
class Config:
    mode: str = "event"          # 'event' | 'periodic'
    period_s: int = 60           # pentru 'periodic'
    heartbeat_s: int = 1800      # pentru 'event'
    debounce_s: int = 15
    retries: int = 3
    p_loss: float = 0.02
    buffer: int = 500
    buffer_policy: str = "fifo"  # 'fifo' (păstrează tot istoricul) | 'coalesce' (doar ultimul mesaj per senzor)
    uplink: str = "normal"       # 'normal' | 'outage' | 'cubesat'
    sensor: str = "magnetic"     # 'magnetic' | 'ultrasonic'
    ping_s: int = 10             # ultrasonic: intervalul dintre măsurători
    confirm_k: int = 2           # ultrasonic: K citiri consecutive identice pentru a schimba starea
    confirm_gap_s: int = 0       # ultrasonic: pauza dintre ping-urile de confirmare (0 = ping_s)
    p_echo_noise: float = 0.01
    p_echo_miss: float = 0.02

    def label(self) -> str:
        if self.sensor == "ultrasonic":
            m = f"US/ping{self.ping_s}s/k{self.confirm_k}/gap{self.confirm_gap_s or self.ping_s}s/hb{self.heartbeat_s}s"
        else:
            m = f"periodic/{self.period_s}s" if self.mode == "periodic" else f"event/hb{self.heartbeat_s}s/db{self.debounce_s}s"
        b = "coalesce" if self.buffer_policy == "coalesce" else f"B{self.buffer}"
        return f"{m} R{self.retries} {b} loss{self.p_loss:.0%} {self.uplink}"


def uplink_windows(kind: str) -> list[tuple[float, float]]:
    """Intervalele în care gateway-ul are legătură cu backend-ul."""
    if kind == "normal":
        return [(0, DAY)]
    if kind == "outage":                      # două pene de 30 și 45 min în orele de vârf
        return [(0, 8 * 3600), (8.5 * 3600, 17 * 3600), (17.75 * 3600, DAY)]
    if kind == "cubesat":                     # releu LEO: o trecere de 10 min la fiecare 95 min
        w, t = [], 600.0
        while t < DAY:
            w.append((t, min(t + 600, DAY)))
            t += 95 * 60
        return w
    raise ValueError(kind)


def next_link_up(windows, t):
    """Primul moment >= t în care legătura e disponibilă (None dacă nu mai e în ziua simulată)."""
    for a, b in windows:
        if t < b:
            return max(t, a)
    return None


# ---------- 1-2. Starea reală și ce vede senzorul ----------

def true_timeline(zone: str, rng: random.Random) -> list[tuple[float, int]]:
    """Listă de (moment, stare) cu schimbările reale; prima intrare e la t=0."""
    mu = 1.0 / MEAN_DWELL_S[zone]
    state = 1 if rng.random() < occupancy_target(zone, 0) else 0
    tl, dt = [(0.0, state)], 60.0
    for k in range(int(DAY / dt)):
        t = k * dt
        p = min(occupancy_target(zone, t), 0.985)
        rate = mu if state else mu * p / (1 - p)
        if rng.random() < 1 - math.exp(-rate * dt):
            state ^= 1
            tl.append((t + rng.uniform(0, dt), state))
    return tl


def state_at(tl, t):
    i = bisect.bisect_right([x[0] for x in tl], t) - 1
    return tl[max(i, 0)][1]


def raw_sensor(tl, zone, rng):
    """Semnalul brut: starea reală + impulsuri false scurte când locul e liber."""
    events = list(tl)
    lam = SPURIOUS_PER_H[zone] / 3600.0
    t = rng.expovariate(lam)
    while t < DAY:
        d = rng.uniform(3, 20)
        if state_at(tl, t) == 0 and state_at(tl, t + d) == 0:
            events += [(t, 1), (t + d, 0)]
        t += rng.expovariate(lam)
    events.sort()
    # comprimă în segmente (start, stare)
    segs = []
    for t, s in events:
        if segs and segs[-1][1] == s:
            continue
        segs.append((t, s))
    return segs


def debounce(segs, D):
    """Starea detectată: comută la s doar dacă semnalul brut rămâne s cel puțin D secunde."""
    det = [(0.0, segs[0][1])]
    for i, (t, s) in enumerate(segs):
        end = segs[i + 1][0] if i + 1 < len(segs) else DAY
        if s != det[-1][1] and end - t >= D and t + D < DAY:
            det.append((t + D, s))
    return det


def ultrasonic_detect(segs, ping_s, k, p_noise, p_miss, rng, gap_s=None):
    """Detecția ultrasonică: măsurători discrete la fiecare ping_s secunde, fiecare cu erori de ecou;
    starea se schimbă doar după K citiri consecutive care o contrazic pe cea curentă.
    gap_s ("confirmare rapidă"): după o citire care contrazice starea, următorul ping vine după gap_s
    în loc de ping_s -> perioadă de bază lungă (baterie) dar confirmare rapidă și strictă (anti-fantome).
    Întoarce (timeline detectat, număr de ping-uri)."""
    # Implementare vectorizată (numpy): ping-urile regulate sunt pe un orar fix (RTC); ping-urile de
    # confirmare sunt inserate suplimentar. Bucla Python rulează doar peste citirile care contrazic starea
    # curentă (rare), nu peste toate cele ~8640 de ping-uri/zi -> ~100x mai rapid, necesar pentru 4000 de noduri.
    import numpy as np
    g = np.random.default_rng(rng.getrandbits(32))
    st_t = np.array([x[0] for x in segs])
    st_s = np.array([x[1] for x in segs], dtype=np.int8)

    def read(times):
        raw = st_s[np.maximum(np.searchsorted(st_t, times, side="right") - 1, 0)]
        u = g.random(len(times))
        return np.where(raw == 1, (u >= p_miss).astype(np.int8), (u < p_noise).astype(np.int8))

    grid = np.arange(rng.uniform(0, ping_s), DAY, ping_s)
    r = read(grid)
    extra_mode = bool(gap_s) and gap_s < ping_s
    cur, i, extra = int(segs[0][1]), 0, 0
    det = [(0.0, cur)]
    n = len(grid)
    pos = (np.flatnonzero(r == 0), np.flatnonzero(r == 1))   # unde citirea ar contrazice starea 1, respectiv 0
    while i < n:
        cand = pos[1 - cur]
        j = int(np.searchsorted(cand, i))
        if j >= len(cand):
            break
        i = int(cand[j])
        t0 = float(grid[i])
        if extra_mode:
            conf_t = t0 + gap_s * np.arange(1, k)
            conf_t = conf_t[conf_t < DAY]
            extra += len(conf_t)
            ok = len(conf_t) == k - 1 and bool(np.all(read(conf_t) != cur))
            t_conf = float(conf_t[-1]) if len(conf_t) else t0
            nxt = int(np.searchsorted(grid, t_conf, side="right"))
        else:
            seg = r[i:i + k]
            ok = len(seg) == k and bool(np.all(seg != cur))
            t_conf = float(grid[min(i + k - 1, n - 1)])
            nxt = i + (k if ok else 1)
        if ok:
            cur ^= 1
            det.append((t_conf, cur))
        i = max(nxt, i + 1)
    return det, n + extra


# ---------- 3-6. Rețea ----------

@dataclass
class SpotResult:
    accuracy: float
    latencies: list = field(default_factory=list)
    missed: int = 0
    changes: int = 0
    msgs: int = 0
    attempts: int = 0
    delivered: int = 0
    dropped_buffer: int = 0
    duplicates: int = 0
    false_switches: int = 0      # harta comută într-o stare care NU e cea reală (ocupări fantomă)
    coalesced: int = 0           # mesaje înlocuite în buffer de unul mai nou al aceluiași senzor
    pings: int = 0               # ultrasonic: măsurători pe zi


def simulate_spot(zone: str, cfg: Config, seed: int) -> SpotResult:
    rng_world = random.Random(seed)                # aceeași lume pentru toate configurațiile
    rng_net = random.Random(seed * 7919 + 1)
    tl = true_timeline(zone, rng_world)
    segs = raw_sensor(tl, zone, rng_world)
    pings = 0
    if cfg.sensor == "ultrasonic":
        det, pings = ultrasonic_detect(segs, cfg.ping_s, cfg.confirm_k, cfg.p_echo_noise, cfg.p_echo_miss,
                                       random.Random(seed * 31 + 7), cfg.confirm_gap_s or None)
    else:
        det = debounce(segs, cfg.debounce_s)

    # momentele de transmisie ale senzorului
    sends = []
    if cfg.mode == "periodic":
        phase = rng_net.uniform(0, cfg.period_s)
        t = phase
        while t < DAY:
            sends.append(t)
            t += cfg.period_s
    else:
        last = 0.0
        changes = [t for t, _ in det[1:]]
        ci = 0
        while True:
            nxt_hb = last + cfg.heartbeat_s
            nxt_ch = changes[ci] if ci < len(changes) else math.inf
            t = min(nxt_hb, nxt_ch)
            if t >= DAY:
                break
            sends.append(t)
            if nxt_ch <= nxt_hb:
                ci += 1
            last = t

    windows = uplink_windows(cfg.uplink)
    arrivals = []                                   # (moment la gateway, seq, stare)
    res = SpotResult(accuracy=0.0, pings=pings)
    for seq, t in enumerate(sends, 1):
        s = state_at(det, t)
        res.msgs += 1
        at = t
        for _ in range(cfg.retries + 1):
            res.attempts += 1
            if rng_net.random() >= cfg.p_loss:      # pachetul ajunge la gateway
                arrivals.append((at + 0.1, seq, s))
                if rng_net.random() >= cfg.p_loss:  # ACK primit -> stop
                    break
            at += 2.0 * (1 + rng_net.random())      # backoff

    # gateway: store-and-forward cu buffer limitat (drop oldest), flush la 20 msg/s
    arrivals.sort()
    buf, out = deque(), []
    cursor = 0.0                                    # momentul la care uplink-ul devine liber

    def drain(until):
        nonlocal cursor
        while buf:
            ts = next_link_up(windows, max(cursor, buf[0][0]))
            if ts is None or ts > until:
                return
            _, seq, s = buf.popleft()
            out.append((ts + 0.2, seq, s))
            cursor = ts + 0.05

    for msg in arrivals:
        drain(msg[0])
        if cfg.buffer_policy == "coalesce" and buf:
            res.coalesced += len(buf)               # mesajele vechi ale aceluiași senzor sunt înlocuite
            buf.clear()
        buf.append(msg)
        if len(buf) > max(cfg.buffer, 1):
            buf.popleft()
            res.dropped_buffer += 1
        drain(msg[0])
    drain(DAY)

    # backend: aplică doar seq nou
    out.sort()
    backend, last_seq, seen = [(0.0, tl[0][1])], 0, set()
    for t, seq, s in out:
        if seq in seen:
            res.duplicates += 1
            continue
        seen.add(seq)
        res.delivered += 1
        if seq > last_seq:
            last_seq = seq
            if s != backend[-1][1]:
                backend.append((t, s))

    res.false_switches = sum(1 for t, s in backend[1:] if state_at(tl, t) != s)

    # acuratețe ponderată în timp
    pts = sorted({0.0, DAY} | {t for t, _ in tl} | {t for t, _ in backend})
    ok = sum(b - a for a, b in zip(pts, pts[1:]) if state_at(tl, (a + b) / 2) == state_at(backend, (a + b) / 2))
    res.accuracy = ok / DAY

    # latența pentru fiecare schimbare reală
    bt = [t for t, _ in backend]
    for i, (tc, s) in enumerate(tl[1:], 1):
        t_next = tl[i + 1][0] if i + 1 < len(tl) else DAY
        res.changes += 1
        j = bisect.bisect_left(bt, tc)
        hit = next((backend[k][0] for k in range(j, len(backend)) if backend[k][1] == s and backend[k][0] < t_next), None)
        if hit is None:
            res.missed += 1
        else:
            res.latencies.append(hit - tc)
    return res


def run(cfg: Config, spots_per_zone: int = 40, zones=("centru", "rezidential", "comercial"), seed0: int = 1) -> dict:
    rs = [simulate_spot(z, cfg, seed0 + 1000 * zi + k) for zi, z in enumerate(zones) for k in range(spots_per_zone)]
    lat = sorted(x for r in rs for x in r.latencies)
    n = len(rs)
    attempts = sum(r.attempts for r in rs) / n
    if cfg.sensor == "ultrasonic":
        pings = sum(r.pings for r in rs) / n
        e_day = attempts * E_TX_J + pings * E_PING_J + E_BASE_US_J_PER_DAY
    else:
        pings = 0
        e_day = attempts * E_TX_J + E_BASE_J_PER_DAY
    q = lambda p: lat[min(len(lat) - 1, int(p * len(lat)))] if lat else math.nan
    return {
        **asdict(cfg), "label": cfg.label(),
        "accuracy": statistics.mean(r.accuracy for r in rs),
        "lat_p50_s": q(0.50), "lat_p95_s": q(0.95),
        "missed_pct": 100 * sum(r.missed for r in rs) / max(1, sum(r.changes for r in rs)),
        "msgs_per_day": sum(r.msgs for r in rs) / n,
        "tx_attempts_per_day": attempts,
        "delivery_pct": 100 * sum(r.delivered for r in rs) / max(1, sum(r.msgs for r in rs)),
        "dup_per_day": sum(r.duplicates for r in rs) / n,
        "buffer_drops_per_day": sum(r.dropped_buffer for r in rs) / n,
        "false_switches_per_day": sum(r.false_switches for r in rs) / n,
        "uplink_msgs_per_day": sum(r.delivered + r.duplicates for r in rs) / n,
        # plafon 10 ani: auto-descărcarea și durata de viață a bateriei Li-SOCl2 domină peste acest prag
        "battery_years": min(BATTERY_J / e_day / 365, MAX_BATTERY_YEARS),
        "energy_j_per_day": e_day, "pings_per_day": pings,
        "energy_sensing_pct": 100 * pings * E_PING_J / e_day if cfg.sensor == "ultrasonic" else None,
    }
