"""Flota de senzori ParkSync: câte un nod virtual per loc de parcare, peste UDP (simulează legătura radio).

Fiecare nod folosește configurația câștigătoare din bucla de optimizare:
raportare pe eveniment + debounce 20 s (aplicat în modelul de detecție) + heartbeat 20 min + 3 retransmisii.
Legătura radio e UDP către gateway, cu pierderi injectate (--loss) în ambele sensuri (uplink și ACK).

Rulare: python -m parksync_live.sensors --gateway 127.0.0.1:1700 --loss 0.02 --speed 60
"""
from __future__ import annotations
import argparse, asyncio, bisect, heapq, json, logging, random, time

from . import frame as fr
from .common import ROOT, SimClock, load_registry, now_ms, udp_loop_factory, udp_socket
from parksync_sim.sim import DAY, E_TX_J, E_BASE_J_PER_DAY, BATTERY_J, debounce, raw_sensor, true_timeline

log = logging.getLogger("sensors")
HEARTBEAT_S, DEBOUNCE_S, RETRIES = 1200, 20, 3
ACK_TIMEOUT_S = 0.25             # real; dublat la fiecare încercare (backoff exponențial)


class Node:
    __slots__ = ("sid", "key", "det_t", "det_s", "seq", "ci", "day", "sent", "bat")

    def __init__(self, sid, key, det):
        self.sid, self.key = sid, key
        self.det_t = [t for t, _ in det]
        self.det_s = [s for _, s in det]
        self.seq, self.ci, self.day, self.sent = 0, 0, 0, 0
        self.bat = random.randint(3450, 3650)

    def state(self, sim_t):
        i = bisect.bisect_right(self.det_t, sim_t % DAY) - 1
        return self.det_s[max(i, 0)]

    def next_change(self, after):
        """Următoarea schimbare detectată după momentul simulat 'after' (ziua se repetă)."""
        while True:
            base = self.day * DAY
            j = bisect.bisect_right(self.det_t, after - base)
            if j < len(self.det_t):
                return base + self.det_t[j]
            self.day += 1


class Fleet(asyncio.DatagramProtocol):
    def __init__(self, nodes, clock, loss, seed=7):
        self.nodes, self.clock, self.loss = nodes, clock, loss
        self.by_sid = {n.sid: n for n in nodes}
        self.rng = random.Random(seed)
        self.pending = {}            # (sid, seq) -> [bytes, încercări, următoarea retransmisie (real)]
        self.st = dict(msgs=0, attempts=0, acked=0, failed=0, dropped_up=0, dropped_ack=0, acks=0)
        self.t0 = time.time()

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

    def _tx(self, data):
        self.st["attempts"] += 1
        if self.rng.random() < self.loss:
            self.st["dropped_up"] += 1
        else:
            self.tr.sendto(data, self.gw_addr)

    def send(self, node: Node, sim_t: float, ftype: int):
        node.seq = (node.seq + 1) & 0xFFFF
        node.sent += 1
        node.bat = max(3000, node.bat - (1 if self.rng.random() < 0.02 else 0))
        f = fr.Frame(node.sid, node.seq, bool(node.state(sim_t)), node.bat, now_ms(), ftype, node.bat < 3300)
        data = f.encode(node.key)
        self.st["msgs"] += 1
        self._tx(data)
        self.pending[(node.sid, node.seq)] = [data, 1, time.time() + ACK_TIMEOUT_S]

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
                self._tx(p[0])

    async def schedule_loop(self):
        start = self.clock.now()
        heap = []
        for i, n in enumerate(self.nodes):            # boot eșalonat pe primele 3 s reale
            heapq.heappush(heap, (start + self.rng.uniform(0, 3 * self.clock.speed), i, "boot", 0))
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
            self.send(n, t, {"boot": fr.T_BOOT, "hb": fr.T_HEARTBEAT, "chg": fr.T_STATUS}[kind])
            if kind in ("boot", "chg"):
                heapq.heappush(heap, (n.next_change(t), i, "chg", 0))
            # jitter: fără el, senzorii porniți simultan trimit heartbeat-urile sincron (rafale de mii de
            # mesaje la fiecare 20 min - „thundering herd”). Primul heartbeat e decalat aleator în [10%, 100%].
            hb = HEARTBEAT_S * (self.rng.uniform(0.1, 1.0) if kind == "boot" else self.rng.uniform(0.9, 1.1))
            heapq.heappush(heap, (t + hb, i, "hb", n.sent))

    def summary(self):
        el = time.time() - self.t0
        sim_days = max(el * self.clock.speed / DAY, 1e-9)
        per_node_day = self.st["attempts"] / len(self.nodes) / sim_days
        return {**self.st, "sensors": len(self.nodes), "real_s": round(el, 1),
                "sim_h": round(el * self.clock.speed / 3600, 2), "pending": len(self.pending),
                "attempts_per_sensor_day": round(per_node_day, 1),
                "battery_years_est": round(min(BATTERY_J / (per_node_day * E_TX_J + E_BASE_J_PER_DAY) / 365, 10), 1),
                "ack_ratio": round(self.st["acked"] / max(1, self.st["msgs"] - len(self.pending)), 4)}

    async def report_loop(self, out):
        while True:
            await asyncio.sleep(5)
            s = self.summary()
            try:
                out.write_text(json.dumps(s, indent=1), encoding="utf-8")
            except OSError as e:                      # fișier blocat (OneDrive / cititor): încercăm data viitoare
                log.warning("nu pot scrie %s: %s", out.name, e)
            log.info("mesaje=%d încercări=%d ack=%.2f%% eșuate=%d", s["msgs"], s["attempts"], 100 * s["ack_ratio"], s["failed"])

    async def truth_loop(self, out):
        """„Adevărul” detectat de fiecare senzor, scris la fiecare secundă (atomic), ca launcher-ul să
        compare instantaneu harta din backend cu realitatea -> acuratețea end-to-end a rețelei."""
        tmp = out.with_suffix(".tmp")
        while True:
            await asyncio.sleep(1)
            t = self.clock.now()
            try:
                tmp.write_text(json.dumps({"sim_t": t, "real_t": time.time(),
                                           "state": {n.sid: n.state(t) for n in self.nodes}}), encoding="utf-8")
                tmp.replace(out)
            except OSError as e:
                # Pe Windows os.replace eșuează (WinError 5) dacă fișierul țintă e deschis de alt proces
                # (launcher-ul care îl citește sau OneDrive). Prima versiune nu prindea eroarea și, fiind în
                # același gather cu bucla de trimitere, oprea toată flota de senzori.
                log.warning("nu pot actualiza %s: %s", out.name, e)


def build_nodes(master: bytes, limit: int | None = None):
    reg = load_registry()
    nodes = []
    for k, s in enumerate(reg["sensors"][:limit]):
        rng = random.Random(s["sid"])
        tl = true_timeline(s["zone"], rng)
        det = debounce(raw_sensor(tl, s["zone"], rng), DEBOUNCE_S)
        nodes.append(Node(s["sid"], fr.node_key(master, s["sid"]), det))
    return nodes


async def amain(a):
    clock = SimClock.from_args(a)
    t = time.time()
    nodes = build_nodes(fr.DEMO_MASTER_KEY, a.limit)
    log.info("%d senzori pregătiți în %.1fs", len(nodes), time.time() - t)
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
