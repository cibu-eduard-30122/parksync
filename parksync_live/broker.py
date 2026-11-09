"""Broker MQTT 3.1.1 minimal pentru ParkSync (asyncio, fără dependențe).

Suportă: QoS 0/1, mesaje retained, wildcard-uri (+, #), keepalive, Last Will (LWT),
sesiuni persistente (clean_session=0) cu coadă offline pentru QoS 1 și retrimitere cu DUP la reconectare,
autentificare username/parolă (opțională) din config/broker_users.json.
Limite declarate: fără QoS 2, fără TLS, sesiunile nu supraviețuiesc unui restart al brokerului.
Poate fi înlocuit oricând cu Mosquitto pe același port: ceilalți membri ai sistemului vorbesc MQTT standard.

Rulare: python -m parksync_live.broker --port 1883 [--auth config/broker_users.json]
"""
from __future__ import annotations
import argparse, asyncio, hmac, json, logging, time
from collections import deque
from dataclasses import dataclass, field

from . import mqtt_codec as m

log = logging.getLogger("broker")
MAX_OFFLINE_QUEUE = 10_000


@dataclass
class Session:
    client_id: str
    subs: dict = field(default_factory=dict)          # filtru -> qos
    inflight: dict = field(default_factory=dict)      # pid -> (Publish, t_trimis)
    offline: deque = field(default_factory=lambda: deque(maxlen=MAX_OFFLINE_QUEUE))
    next_pid: int = 1
    conn: "Conn | None" = None
    clean: bool = True

    def alloc_pid(self) -> int:
        for _ in range(65535):
            pid = self.next_pid
            self.next_pid = pid % 65535 + 1
            if pid not in self.inflight:
                return pid
        raise RuntimeError("fără packet id liber")


class Conn:
    def __init__(self, broker: "Broker", reader, writer):
        self.b, self.r, self.w = broker, reader, writer
        self.session: Session | None = None
        self.will: m.Publish | None = None
        self.clean_exit = False
        self.peer = writer.get_extra_info("peername")

    def send(self, data: bytes):
        if not self.w.is_closing():
            self.w.write(data)


class Broker:
    def __init__(self, users: dict[str, str] | None = None):
        self.users = users                     # None = fără autentificare
        self.sessions: dict[str, Session] = {}
        self.retained: dict[str, m.Publish] = {}
        self.stats = {"connections": 0, "rejected_auth": 0, "pub_in": 0, "pub_out": 0, "bytes_in": 0, "started": time.time()}

    # ---- rutare
    def route(self, pub: m.Publish):
        self.stats["pub_in"] += 1
        if pub.retain:
            if pub.payload:
                self.retained[pub.topic] = m.Publish(pub.topic, pub.payload, pub.qos, True)
            else:
                self.retained.pop(pub.topic, None)
        for s in list(self.sessions.values()):
            qos = max((q for f, q in s.subs.items() if m.topic_matches(f, pub.topic)), default=None)
            if qos is not None:
                self.deliver(s, m.Publish(pub.topic, pub.payload, min(qos, pub.qos), False))

    def deliver(self, s: Session, pub: m.Publish):
        if s.conn is None:
            if pub.qos:                        # coadă offline doar pentru QoS 1 și sesiuni persistente
                s.offline.append(pub)
            return
        if pub.qos:
            pub.pid = s.alloc_pid()
            s.inflight[pub.pid] = (pub, time.monotonic())
        self.stats["pub_out"] += 1
        s.conn.send(pub.encode())

    # NOTĂ DE PROIECTARE: brokerul NU retrimite pe timer mesajele QoS 1 neconfirmate în aceeași conexiune.
    # O primă versiune o făcea (la 5 s) și a produs un colaps de congestie în experimentul live: după o pană,
    # backend-ul rămânea în urmă, retrimiterile îl îngropau în duplicate, ceea ce îl întârzia și mai mult
    # (feedback pozitiv: 0 mesaje noi/s, acuratețe 59%). TCP garantează deja livrarea în cadrul conexiunii;
    # MQTT 3.1.1 cere retrimiterea doar la reconectare (implementată în handle), iar MQTT 5 o interzice în rest.

    # ---- conexiune
    async def handle(self, reader, writer):
        c = Conn(self, reader, writer)
        try:
            ptype, _, body = await asyncio.wait_for(m.read_packet(reader), 10)
            self.stats["bytes_in"] += len(body)
            if ptype != m.CONNECT:
                return
            req = m.Connect.decode(body)
            if self.users is not None and not (req.username in self.users and req.password is not None and
                                               hmac.compare_digest(self.users[req.username].encode(), req.password)):
                self.stats["rejected_auth"] += 1
                log.warning("autentificare respinsă: %s (%s)", req.client_id, req.username)
                c.send(m.connack(m.BAD_CREDENTIALS))
                await writer.drain()
                return
            if not req.client_id:
                if not req.clean:
                    c.send(m.connack(m.ID_REJECTED))
                    return
                req.client_id = f"anon-{id(c):x}"
            old = self.sessions.get(req.client_id)
            if old and old.conn:                   # același client id: închidem conexiunea veche (spec 3.1.4)
                old.conn.clean_exit = True
                old.conn.w.close()
            present = bool(old) and not req.clean
            s = old if present else Session(req.client_id)
            s.clean = req.clean
            self.sessions[req.client_id] = s
            s.conn, c.session = c, s
            if req.will_topic:
                c.will = m.Publish(req.will_topic, req.will_payload, req.will_qos, req.will_retain)
            self.stats["connections"] += 1
            c.send(m.connack(m.ACCEPTED, present))
            log.info("conectat %s de la %s (clean=%s, keepalive=%ss)", req.client_id, c.peer, req.clean, req.keepalive)
            for pub, _ in list(s.inflight.values()):    # retrimitere după reconectare
                pub.dup = True
                c.send(pub.encode())
            while s.offline:
                self.deliver(s, s.offline.popleft())
            timeout = req.keepalive * 1.5 if req.keepalive else None
            while True:
                ptype, flags, body = await asyncio.wait_for(m.read_packet(reader), timeout)
                self.stats["bytes_in"] += len(body) + 2
                await self.on_packet(c, ptype, flags, body)
                if ptype == m.DISCONNECT:
                    c.clean_exit = True
                    return
                await writer.drain()
        except (asyncio.IncompleteReadError, ConnectionError, asyncio.TimeoutError, m.ProtocolError, OSError) as e:
            log.info("conexiune închisă %s: %s", c.session.client_id if c.session else c.peer, type(e).__name__)
        finally:
            s = c.session
            if s is not None and s.conn is c:
                s.conn = None
                if not c.clean_exit and c.will:            # Last Will la deconectare anormală
                    log.info("publicare Last Will pentru %s pe %s", s.client_id, c.will.topic)
                    self.route(c.will)
                if s.clean and self.sessions.get(s.client_id) is s:   # sesiunile 'clean' nu se păstrează
                    del self.sessions[s.client_id]
            writer.close()

    async def on_packet(self, c: Conn, ptype, flags, body):
        s = c.session
        if ptype == m.PUBLISH:
            pub = m.Publish.decode(flags, body)
            if "+" in pub.topic or "#" in pub.topic:
                raise m.ProtocolError("wildcard în topic de publicare")
            self.route(pub)
            if pub.qos == 1:
                c.send(m.puback(pub.pid))
        elif ptype == m.PUBACK:
            s.inflight.pop(m.Buf(body).u16(), None)
        elif ptype == m.SUBSCRIBE:
            pid, filters = m.decode_subscribe(body)
            granted = []
            for f, q in filters:
                if not m.valid_filter(f):
                    granted.append(0x80)
                    continue
                q = min(q, 1)
                s.subs[f] = q
                granted.append(q)
            c.send(m.packet(m.SUBACK, 0, pid.to_bytes(2, "big") + bytes(granted)))
            for f, q in filters:                            # mesajele retained relevante
                if m.valid_filter(f):
                    for pub in list(self.retained.values()):
                        if m.topic_matches(f, pub.topic):
                            self.deliver(s, m.Publish(pub.topic, pub.payload, min(q, pub.qos), True))
        elif ptype == m.UNSUBSCRIBE:
            pid, filters = m.decode_unsubscribe(body)
            for f in filters:
                s.subs.pop(f, None)
            c.send(m.packet(m.UNSUBACK, 0, pid.to_bytes(2, "big")))
        elif ptype == m.PINGREQ:
            c.send(m.packet(m.PINGRESP, 0, b""))
        elif ptype == m.DISCONNECT:
            c.will = None
        else:
            raise m.ProtocolError(f"pachet neașteptat {ptype}")


async def serve(host="127.0.0.1", port=1883, users=None):
    b = Broker(users)
    srv = await asyncio.start_server(b.handle, host, port)
    log.info("broker MQTT pe %s:%s (auth=%s)", host, port, "da" if users is not None else "nu")
    return b, srv


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=1883)
    ap.add_argument("--auth", help="fișier JSON {utilizator: parolă}")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    users = json.load(open(a.auth, encoding="utf-8")) if a.auth else None

    async def run():
        _, srv = await serve(a.host, a.port, users)
        async with srv:
            await srv.serve_forever()
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
