"""Client MQTT 3.1.1 asyncio pentru componentele ParkSync (gateway, backend, feeds).

- reconectare automată cu backoff exponențial (1 s .. 10 s)
- publish QoS 1 care așteaptă PUBACK (întoarce True/False) -> baza pentru store-and-forward
- Last Will, keepalive cu PINGREQ, re-subscribe după reconectare
"""
from __future__ import annotations
import asyncio, logging, struct
from typing import Awaitable, Callable

from . import mqtt_codec as m

log = logging.getLogger("mqtt")


class MQTTClient:
    def __init__(self, client_id: str, host="127.0.0.1", port=1883, keepalive=10,
                 will: m.Publish | None = None, username=None, password=None, clean=True):
        self.cid, self.host, self.port, self.keepalive = client_id, host, port, keepalive
        self.will, self.username, self.password, self.clean = will, username, password, clean
        self.subs: dict[str, int] = {}
        self.on_message: Callable[[m.Publish], Awaitable[None] | None] | None = None
        self.on_connect: Callable[[], Awaitable[None] | None] | None = None
        self.connected = asyncio.Event()
        self._w: asyncio.StreamWriter | None = None
        self._pending: dict[int, asyncio.Future] = {}
        self._pid = 0
        self._task: asyncio.Task | None = None
        self._stop = False
        self.reconnects = 0

    # ---- ciclu de viață
    def start(self):
        self._task = asyncio.create_task(self._run())
        return self

    async def stop(self):
        self._stop = True
        if self._w and self.connected.is_set():
            self._w.write(m.packet(m.DISCONNECT, 0, b""))
            try:
                await self._w.drain()
            except ConnectionError:
                pass
            self._w.close()
        if self._task:
            self._task.cancel()

    async def _run(self):
        delay = 1.0
        while not self._stop:
            try:
                r, w = await asyncio.open_connection(self.host, self.port)
                w.write(m.Connect(self.cid, self.clean, self.keepalive,
                                  self.will.topic if self.will else None, self.will.payload if self.will else b"",
                                  self.will.qos if self.will else 0, self.will.retain if self.will else False,
                                  self.username, self.password.encode() if isinstance(self.password, str) else self.password).encode())
                ptype, _, body = await asyncio.wait_for(m.read_packet(r), 5)
                if ptype != m.CONNACK or body[1] != m.ACCEPTED:
                    raise ConnectionRefusedError(f"CONNACK rc={body[1] if len(body) > 1 else '?'}")
                self._w, delay = w, 1.0
                if self.subs:
                    w.write(m.subscribe(self._next_pid(), list(self.subs.items())))
                self.connected.set()
                log.info("%s conectat la %s:%s", self.cid, self.host, self.port)
                if self.on_connect:                 # ca task: poate publica QoS1 (are nevoie de reader activ)
                    res = self.on_connect()
                    if asyncio.iscoroutine(res):
                        asyncio.create_task(res)
                ping = asyncio.create_task(self._pinger(w))
                try:
                    await self._reader(r)
                finally:
                    ping.cancel()
            except (OSError, asyncio.IncompleteReadError, asyncio.TimeoutError, ConnectionError, m.ProtocolError) as e:
                if not self._stop:
                    log.warning("%s: legătura cu brokerul a căzut (%s), reîncerc în %.0fs", self.cid, type(e).__name__, delay)
            finally:
                self.connected.clear()
                for f in self._pending.values():
                    if not f.done():
                        f.set_result(False)
                self._pending.clear()
                if self._w:
                    self._w.close()
                    self._w = None
            if self._stop:
                return
            self.reconnects += 1
            await asyncio.sleep(delay)
            delay = min(delay * 2, 10.0)

    async def _pinger(self, w):
        while True:
            await asyncio.sleep(self.keepalive / 2)
            w.write(m.packet(m.PINGREQ, 0, b""))

    async def _reader(self, r):
        timeout = self.keepalive * 2
        while True:
            ptype, flags, body = await asyncio.wait_for(m.read_packet(r), timeout)
            if ptype == m.PUBLISH:
                pub = m.Publish.decode(flags, body)
                if pub.qos == 1:
                    self._w.write(m.puback(pub.pid))
                if self.on_message:
                    try:                            # un mesaj greșit nu are voie să oprească clientul
                        res = self.on_message(pub)
                        if asyncio.iscoroutine(res):
                            await res
                    except Exception:
                        log.exception("%s: eroare la procesarea mesajului de pe %s", self.cid, pub.topic)
            elif ptype == m.PUBACK:
                f = self._pending.pop(struct.unpack("!H", body[:2])[0], None)
                if f and not f.done():
                    f.set_result(True)

    def _next_pid(self) -> int:
        self._pid = self._pid % 65535 + 1
        return self._pid

    # ---- API
    async def subscribe(self, flt: str, qos: int = 1):
        self.subs[flt] = qos
        if self.connected.is_set():
            self._w.write(m.subscribe(self._next_pid(), [(flt, qos)]))

    async def publish(self, topic: str, payload: bytes | str, qos: int = 0, retain=False, timeout=5.0) -> bool:
        """QoS 0: True dacă a fost scris pe socket. QoS 1: True doar după PUBACK de la broker."""
        if not self.connected.is_set() or self._w is None:
            return False
        if isinstance(payload, str):
            payload = payload.encode()
        pid = self._next_pid() if qos else None
        fut = None
        if qos:
            fut = asyncio.get_running_loop().create_future()
            self._pending[pid] = fut
        try:
            self._w.write(m.Publish(topic, payload, qos, retain, pid=pid).encode())
            await self._w.drain()
        except (ConnectionError, AttributeError):
            return False
        if not qos:
            return True
        try:
            return await asyncio.wait_for(fut, timeout)
        except asyncio.TimeoutError:
            self._pending.pop(pid, None)
            return False
