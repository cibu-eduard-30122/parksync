"""Flota de senzori ULTRASONICI ParkSync: câte un nod virtual per loc de parcare, peste UDP (simulează radio).

Detecția fiecărui nod = modelul ultrasonic din parksync_sim (ping periodic + K citiri de confirmare cu
„confirmare rapidă”), cu parametrii aleși de scripts/optimize_ultrasonic.py pentru montajul lui:
  sol   (carosabil, baterie):  ping 60 s, K=3, gap 10 s
  stalp (stâlp/tavan, alimentat): ping 10 s, K=3, gap 10 s
Raportare pe eveniment + heartbeat 20 min (cu jitter) + 3 retransmisii cu backoff exponențial.
Defect injectat: ~1% din senzorii din carosabil sunt acoperiți (zăpadă/murdărie) în timpul rulării;
firmware-ul vede distanțe < 5 cm la K ping-uri consecutive și trimite flag-ul „obturat”.

Rulare: python -m parksync_live.sensors --gateway 127.0.0.1:1700 --loss 0.02 --speed 60
"""
from __future__ import annotations
import argparse, asyncio, bisect, heapq, json, logging, random, time

from . import frame as fr
from .common import ROOT, US_PROFILES, SimClock, load_registry, now_ms, udp_loop_factory, udp_socket
from parksync_sim.sim import (DAY, E_TX_J, E_PING_J, E_BASE_US_J_PER_DAY, BATTERY_J,
                              raw_sensor, true_timeline, ultrasonic_detect)

log = logging.getLogger("sensors")
HEARTBEAT_S, RETRIES = 1200, 3
ACK_TIMEOUT_S = 0.25             # real; dublat la fiecare încercare (backoff exponențial)
OBSTRUCT_FRACTION = 0.01
OBSTRUCT_CM = 5


class Node:
    __slots__ = ("sid", "key", "mount", "det_t", "det_s", "pings_day", "seq", "day", "sent", "bat",
                 "obstruct_at", "obstructed", "rng")

    def __init__(self, sid, key, mount, det, pings_day, obstruct_at=None):
        self.sid, self.key, self.mount = sid, key, mount
        self.det_t = [t for t, _ in det]
        self.det_s = [s for _, s in det]
        self.pings_day = pings_day
        self.seq, self.day, self.sent = 0, 0, 0
        self.rng = random.Random(sid * 13)
        self.bat = self.rng.randint(3450, 3650) if mount == "sol" else 3700
        self.obstruct_at, self.obstructed = obstruct_at, False

    def state(self, sim_t):
        i = bisect.bisect_right(self.det_t, sim_t % DAY) - 1
        return self.det_s[max(i, 0)]

    def distance(self, occupied: bool) -> int:
        p = US_PROFILES[self.mount]
        if self.obstructed:
            return self.rng.randint(2, 4)
        if occupied:
            return self.rng.randint(*p["occ_cm"])
        return fr.NO_ECHO if p["free_cm"] is None else self.rng.randint(*p["free_cm"])

    def next_change(self, after):
        """Următoarea schimbare detectată strict după momentul simulat 'after' (ziua se repetă).
        Toleranța de 1 ms contează: după prima zi, (base + t) - base nu mai e exact t în virgulă mobilă,
        iar fără ea funcția întorcea la nesfârșit același moment (buclă de trimitere la ~700 msg/s)."""
        while True:
            base = self.day * DAY
            j = bisect.bisect_right(self.det_t, after - base + 1e-3)
            if j < len(self.det_t):
                return base + self.det_t[j]
            self.day += 1


class Fleet(asyncio.DatagramProtocol):
    def __init__(self, nodes, clock, loss, seed=7):
        self.nodes, self.clock, self.loss = nodes, clock, loss
        self.by_sid = {n.sid: n for n in nodes}
        self.rng = random.Random(seed)
        self.pending = {}            # (sid, seq) -> [bytes, încercări, următoarea retransmisie (real), montaj]
        self.st = dict(msgs=0, attempts=0, acked=0, failed=0, dropped_up=0, dropped_ack=0, obstructed=0)
        self.attempts_by_mount = {"sol": 0, "stalp": 0}
        self.t0 = time.time()
        self.gw_addr = None

    def connection_made(self, transport):
        self.tr = transport

    def error_received(self, exc):                    # ex. gateway căzut: continuăm, retransmisiile se ocupă
        self.st["udp_errors"] = self.st.get("udp_errors", 0) + 1

    def datagram_received(self, data, addr):
        if self.rng.random() < self.loss:
            self.st["dropped_ack"] += 1
            return
        r = fr.decode_ack(data, lambda s: self.by_sid[s].key if s in self.by_sid else b"")
        if r and self.pending.pop(r, None) is not None:
            self.st["acked"] += 1

    def _tx(self, data, mount):
        self.st["attempts"] += 1
        self.attempts_by_mount[mount] += 1
        if self.rng.random() < self.loss:
            self.st["dropped_up"] += 1
        else:
            self.tr.sendto(data, self.gw_addr)

    def send(self, node: Node, sim_t: float, ftype: int):
        node.seq = (node.seq + 1) & 0xFFFF
        node.sent += 1
        if node.mount == "sol":
            node.bat = max(3000, node.bat - (1 if self.rng.random() < 0.02 else 0))
        occ = False if node.obstructed else bool(node.state(sim_t))
        f = fr.Frame(node.sid, node.seq, occ, node.bat, now_ms(), ftype, node.bat < 3300,
                     node.distance(occ), node.obstructed)
        data = f.encode(node.key)
        self.st["msgs"] += 1
        self._tx(data, node.mount)
        self.pending[(node.sid, node.seq)] = [data, 1, time.time() + ACK_TIMEOUT_S, node.mount]

    async def retry_loop(self):
        while True:
            await asyncio.sleep(0.05)
            now = time.time()
            for k, p in list(self.pending.items()):
                if p[2] > now:
                    continue
                if p[1] > RETRIES:
                    del self.pending[k]
                    self.st["failed"] += 1
                    continue
                p[1] += 1
                p[2] = now + ACK_TIMEOUT_S * 2 ** (p[1] - 1)
                self._tx(p[0], p[3])

    async def schedule_loop(self):
        start = self.clock.now()
        heap = []
        for i, n in enumerate(self.nodes):            # boot eșalonat pe primele 3 s reale
            heapq.heappush(heap, (start + self.rng.uniform(0, 3 * self.clock.speed), i, "boot", 0))
            if n.obstruct_at is not None:
                # firmware-ul confirmă obturarea după K ping-uri < 5 cm (cu confirmare rapidă)
                p = US_PROFILES[n.mount]
                heapq.heappush(heap, (start + n.obstruct_at + (p["confirm_k"] - 1) * p["confirm_gap_s"], i, "obs", 0))
        while heap:
            t, i, kind, token = heap[0]
            d = self.clock.real_delay(t)
            if d > 0:
                await asyncio.sleep(min(d, 0.05))
                continue
            heapq.heappop(heap)
            n = self.nodes[i]
            if kind == "hb" and token != n.sent:         # heartbeat amânat de un mesaj mai nou
                continue
            if kind == "chg" and n.obstructed:           # senzorul acoperit nu mai vede mașinile
                continue
            if kind == "obs":
                n.obstructed = True
                self.st["obstructed"] += 1
                log.info("senzor %d obturat (distanță < %d cm)", n.sid, OBSTRUCT_CM)
            self.send(n, t, {"boot": fr.T_BOOT, "hb": fr.T_HEARTBEAT, "chg": fr.T_STATUS, "obs": fr.T_STATUS}[kind])
            if kind in ("boot", "chg"):
                heapq.heappush(heap, (n.next_change(t), i, "chg", 0))
            # jitter: fără el, senzorii porniți simultan trimit heartbeat-urile sincron (rafale de mii de
            # mesaje la fiecare 20 min - „thundering herd”). Primul heartbeat e decalat aleator în [10%, 100%].
            hb = HEARTBEAT_S * (self.rng.uniform(0.1, 1.0) if kind == "boot" else self.rng.uniform(0.9, 1.1))
            heapq.heappush(heap, (t + hb, i, "hb", n.sent))

    def summary(self):
        el = time.time() - self.t0
        sim_days = max(el * self.clock.speed / DAY, 1e-9)
        out = {**self.st, "sensors": len(self.nodes), "real_s": round(el, 1),
               "sim_h": round(el * self.clock.speed / 3600, 2), "pending": len(self.pending),
               "ack_ratio": round(self.st["acked"] / max(1, self.st["msgs"] - len(self.pending)), 4)}
        for mount in ("sol", "stalp"):
            ns = [n for n in self.nodes if n.mount == mount]
            if not ns:
                continue
            att = self.attempts_by_mount[mount] / len(ns) / sim_days
            pings = sum(n.pings_day for n in ns) / len(ns)
            e_day = att * E_TX_J + pings * E_PING_J + E_BASE_US_J_PER_DAY
            out[mount] = {"sensors": len(ns), "attempts_per_day": round(att, 1), "pings_per_day": round(pings),
                          "energy_j_per_day": round(e_day, 1),
                          "battery_years_est": round(min(BATTERY_J / e_day / 365, 10), 1)}
        out["attempts_per_sensor_day"] = round(self.st["attempts"] / len(self.nodes) / sim_days, 1)
        if "sol" in out:
            out["battery_years_est"] = out["sol"]["battery_years_est"]   # doar montajul pe baterie contează
        return out

    async def report_loop(self, out):
        while True:
            await asyncio.sleep(5)
            s = self.summary()
            try:
                out.write_text(json.dumps(s, indent=1), encoding="utf-8")
            except OSError as e:                      # fișier blocat (OneDrive / cititor): încercăm data viitoare
                log.warning("nu pot scrie %s: %s", out.name, e)
            log.info("mesaje=%d încercări=%d ack=%.2f%% eșuate=%d obturați=%d", s["msgs"], s["attempts"],
                     100 * s["ack_ratio"], s["failed"], s["obstructed"])

    async def truth_loop(self, out):
        """„Adevărul” detectat de fiecare senzor, scris la fiecare secundă (atomic), ca launcher-ul să
        compare instantaneu harta din backend cu realitatea -> acuratețea end-to-end a rețelei.
        Senzorii obturați sunt excluși (null): starea lor reală nu mai poate fi măsurată."""
        tmp = out.with_suffix(".tmp")
        while True:
            await asyncio.sleep(1)
            t = self.clock.now()
            try:
                tmp.write_text(json.dumps({"sim_t": t, "real_t": time.time(), "state": {
                    n.sid: (None if n.obstructed else n.state(t)) for n in self.nodes}}), encoding="utf-8")
                tmp.replace(out)
            except OSError as e:
                # Pe Windows os.replace eșuează (WinError 5) dacă fișierul țintă e deschis de alt proces
                # (launcher-ul care îl citește sau OneDrive). Prima versiune nu prindea eroarea și, fiind în
                # același gather cu bucla de trimitere, oprea toată flota de senzori.
                log.warning("nu pot actualiza %s: %s", out.name, e)


def _detect(s: dict):
    """Ziua simulată a unui senzor: ocupare reală -> semnal brut -> detecție ultrasonică. Determinist (seed = sid)."""
    rng = random.Random(s["sid"])
    p = US_PROFILES[s["mount"]]
    tl = true_timeline(s["zone"], rng)
    return ultrasonic_detect(raw_sensor(tl, s["zone"], rng), p["ping_s"], p["confirm_k"], 0.01, 0.02, rng,
                             p["confirm_gap_s"])


def build_nodes(master: bytes, limit: int | None = None, obstruct_seed: int = 5):
    """Pregătirea a 4000 de noduri durează ~30 s pe un singur nucleu; senzorii sunt independenți,
    deci împărțim calculul pe toate nucleele (rezultat identic, seed-urile depind doar de sid)."""
    import os
    from concurrent.futures import ProcessPoolExecutor
    reg = load_registry()
    sensors = reg["sensors"][:limit]
    if len(sensors) > 200:
        with ProcessPoolExecutor(max_workers=os.cpu_count()) as ex:
            results = list(ex.map(_detect, sensors, chunksize=100))
    else:
        results = [_detect(s) for s in sensors]
    rng_obs = random.Random(obstruct_seed)
    nodes = []
    for s, (det, pings) in zip(sensors, results):
        obstruct_at = None
        if s["mount"] == "sol" and rng_obs.random() < OBSTRUCT_FRACTION:
            obstruct_at = rng_obs.uniform(1800, 3 * 3600)    # după 0.5-3 h simulate de la pornire
        nodes.append(Node(s["sid"], fr.node_key(master, s["sid"]), s["mount"], det, pings, obstruct_at))
    return nodes


async def amain(a):
    clock = SimClock.from_args(a)
    t = time.time()
    nodes = build_nodes(fr.DEMO_MASTER_KEY, a.limit)
    log.info("%d senzori ultrasonici pregătiți în %.1fs (sol: %d, stâlp: %d, vor fi obturați: %d)", len(nodes),
             time.time() - t, sum(n.mount == "sol" for n in nodes), sum(n.mount == "stalp" for n in nodes),
             sum(n.obstruct_at is not None for n in nodes))
    host, port = a.gateway.split(":")
    loop = asyncio.get_running_loop()
    _, fleet = await loop.create_datagram_endpoint(lambda: Fleet(nodes, clock, a.loss),
                                                   sock=udp_socket(bind=("127.0.0.1", 0)))
    fleet.gw_addr = (host, int(port))
    out = ROOT / "results" / "live_fleet.json"
    out.parent.mkdir(exist_ok=True)
    await asyncio.gather(fleet.schedule_loop(), fleet.retry_loop(), fleet.report_loop(out),
                         fleet.truth_loop(out.parent / "live_truth.json"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gateway", default="127.0.0.1:1700")
    ap.add_argument("--loss", type=float, default=0.02)
    ap.add_argument("--limit", type=int, default=None)
    SimClock.add_args(ap)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    try:
        asyncio.run(amain(a), loop_factory=udp_loop_factory())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
