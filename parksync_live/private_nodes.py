"""Senzorii ultrasonici ai locurilor private: câte un nod virtual pentru fiecare loc înrolat, peste UDP spre gateway.

Spre deosebire de flota din sensors.py (care rulează pe timp simulat accelerat, pentru parcările publice), aceste
noduri rulează în timp real, pentru că rezervările din aplicație sunt în timp real.

Ce simulează un nod:
  - starea locului (liber / ocupat), raportată la fiecare schimbare și printr-un heartbeat la 60 s (cu jitter)
  - întârzierea detecției: o schimbare e raportată după 3 citiri de confirmare (câteva secunde)
  - ACK + până la 3 retransmisii cu backoff, ca nodurile publice; același cadru radio de 22 de octeți, cu HMAC

Ce NU simulează: mașina. În prototip, mașina de pe un loc privat e mutată doar prin comenzi demo trimise din
aplicație (backend -> MQTT parksync/v1/sim/car/{sid} -> acest proces). Cu un ESP32 și un senzor real, procesul
acesta dispare: dispozitivul trimite aceleași cadre spre același gateway.

Rulare: python -m parksync_live.private_nodes --gateway 127.0.0.1:1700 --mqtt 127.0.0.1:1883
"""
from __future__ import annotations
import argparse, asyncio, json, logging, random, time

from . import frame as fr
from .common import T_ENROLL, T_SIM_CAR, now_ms, udp_loop_factory, udp_socket
from .mqtt_client import MQTTClient

log = logging.getLogger("private_nodes")
HEARTBEAT_S = 60
ACK_TIMEOUT_S = 0.4
RETRIES = 3
CONFIRM_S = (3.0, 7.0)          # cât durează până la a treia citire de confirmare


class Node:
    def __init__(self, sid: int, key: bytes):
        self.sid, self.key = sid, key
        self.occupied = False
        self.seq = 0
        self.bat = random.randint(3480, 3650)
        self.next_hb = time.time() + random.uniform(2, HEARTBEAT_S)


class PrivateNodes(asyncio.DatagramProtocol):
    def __init__(self, gw_addr, master: bytes):
        self.gw_addr, self.master = gw_addr, master
        self.nodes: dict[int, Node] = {}
        self.pending: dict[tuple[int, int], list] = {}    # (sid, seq) -> [cadru, încercări, următoarea retransmisie]
        self.st = dict(sent=0, attempts=0, acked=0, failed=0, commands=0)

    def connection_made(self, tr):
        self.tr = tr

    def error_received(self, exc):
        pass                                               # gateway oprit: retransmisiile se ocupă

    def datagram_received(self, data, addr):
        r = fr.decode_ack(data, lambda s: self.nodes[s].key if s in self.nodes else b"")
        if r and self.pending.pop(r, None) is not None:
            self.st["acked"] += 1

    def add(self, sid: int):
        if sid not in self.nodes:
            self.nodes[sid] = Node(sid, fr.node_key(self.master, sid))
            self.send(self.nodes[sid], fr.T_BOOT)

    def send(self, n: Node, ftype: int):
        n.seq = (n.seq + 1) & 0xFFFF
        dist = random.randint(15, 40) if n.occupied else fr.NO_ECHO
        data = fr.Frame(n.sid, n.seq, n.occupied, n.bat, now_ms(), ftype, False, dist, False).encode(n.key)
        self.st["sent"] += 1
        self._tx(data)
        self.pending[(n.sid, n.seq)] = [data, 1, time.time() + ACK_TIMEOUT_S]
        n.next_hb = time.time() + HEARTBEAT_S * random.uniform(0.9, 1.1)

    def _tx(self, data: bytes):
        self.st["attempts"] += 1
        self.tr.sendto(data, self.gw_addr)

    async def command(self, sid: int, action: str):
        """Comandă demo: mașina intră pe loc sau pleacă. Senzorul o raportează după citirile de confirmare."""
        n = self.nodes.get(sid)
        if n is None or action not in ("arrive", "leave"):
            return
        self.st["commands"] += 1
        await asyncio.sleep(random.uniform(*CONFIRM_S))
        want = action == "arrive"
        if n.occupied != want:
            n.occupied = want
            log.info("senzor %s: %s", sid, "ocupat" if want else "liber")
            self.send(n, fr.T_STATUS)

    async def loop(self):
        while True:
            await asyncio.sleep(0.1)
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
            for n in list(self.nodes.values()):
                if now >= n.next_hb:
                    self.send(n, fr.T_HEARTBEAT)


async def amain(a):
    host, port = a.gateway.split(":")
    loop = asyncio.get_running_loop()
    _, nodes = await loop.create_datagram_endpoint(lambda: PrivateNodes((host, int(port)), fr.DEMO_MASTER_KEY),
                                                   sock=udp_socket(bind=("127.0.0.1", 0)))
    mh, mp = a.mqtt.split(":")
    mq = MQTTClient("private-nodes", mh, int(mp), keepalive=10)

    def on_message(pub):
        sid = int(pub.topic.rsplit("/", 1)[1])
        if pub.topic.startswith("parksync/v1/enroll/") and pub.payload:
            nodes.add(sid)                                 # locul a fost înrolat: „montăm” senzorul
        elif pub.topic.startswith("parksync/v1/sim/car/"):
            asyncio.get_running_loop().create_task(nodes.command(sid, pub.payload.decode()))

    mq.on_message = on_message
    await mq.subscribe(T_ENROLL.format(sid="+"), 1)
    await mq.subscribe(T_SIM_CAR.format(sid="+"), 1)
    mq.start()

    async def report():
        while True:
            await asyncio.sleep(30)
            log.info("%d senzori privați; cadre=%d încercări=%d ack=%d eșuate=%d comenzi=%d", len(nodes.nodes),
                     *(nodes.st[k] for k in ("sent", "attempts", "acked", "failed", "commands")))

    await asyncio.gather(nodes.loop(), report())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gateway", default="127.0.0.1:1700")
    ap.add_argument("--mqtt", default="127.0.0.1:1883")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    try:
        asyncio.run(amain(a), loop_factory=udp_loop_factory())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
