"""Codec MQTT 3.1.1 minimal (OASIS MQTT v3.1.1), comun brokerului și clientului ParkSync.

Implementează pachetele folosite de ParkSync: CONNECT, CONNACK, PUBLISH (QoS 0/1), PUBACK,
SUBSCRIBE, SUBACK, UNSUBSCRIBE, UNSUBACK, PINGREQ, PINGRESP, DISCONNECT. QoS 2 nu e suportat.
"""
from __future__ import annotations
import asyncio, struct
from dataclasses import dataclass, field

CONNECT, CONNACK, PUBLISH, PUBACK = 1, 2, 3, 4
SUBSCRIBE, SUBACK, UNSUBSCRIBE, UNSUBACK = 8, 9, 10, 11
PINGREQ, PINGRESP, DISCONNECT = 12, 13, 14

# coduri CONNACK
ACCEPTED, BAD_PROTOCOL, ID_REJECTED, UNAVAILABLE, BAD_CREDENTIALS, NOT_AUTHORIZED = range(6)


class ProtocolError(Exception):
    pass


def enc_varint(n: int) -> bytes:
    out = bytearray()
    while True:
        b, n = n % 128, n // 128
        out.append(b | (0x80 if n else 0))
        if not n:
            return bytes(out)


def enc_str(s: str | bytes) -> bytes:
    b = s.encode() if isinstance(s, str) else s
    return struct.pack("!H", len(b)) + b


def packet(ptype: int, flags: int, body: bytes) -> bytes:
    return bytes([(ptype << 4) | flags]) + enc_varint(len(body)) + body


async def read_packet(reader: asyncio.StreamReader) -> tuple[int, int, bytes]:
    """Citește un pachet complet: (tip, flag-uri, corp). Ridică IncompleteReadError la EOF."""
    h = (await reader.readexactly(1))[0]
    mult, length = 1, 0
    for _ in range(4):
        b = (await reader.readexactly(1))[0]
        length += (b & 0x7F) * mult
        if not b & 0x80:
            break
        mult *= 128
    else:
        raise ProtocolError("lungime invalidă")
    body = await reader.readexactly(length) if length else b""
    return h >> 4, h & 0x0F, body


class Buf:
    def __init__(self, b: bytes):
        self.b, self.i = b, 0

    def u8(self):
        self.i += 1
        return self.b[self.i - 1]

    def u16(self):
        self.i += 2
        return struct.unpack_from("!H", self.b, self.i - 2)[0]

    def bin(self):
        n = self.u16()
        self.i += n
        return self.b[self.i - n:self.i]

    def str(self):
        return self.bin().decode()

    def rest(self):
        return self.b[self.i:]

    def more(self):
        return self.i < len(self.b)


@dataclass
class Connect:
    client_id: str
    clean: bool = True
    keepalive: int = 60
    will_topic: str | None = None
    will_payload: bytes = b""
    will_qos: int = 0
    will_retain: bool = False
    username: str | None = None
    password: bytes | None = None

    def encode(self) -> bytes:
        flags = (0x02 if self.clean else 0)
        payload = enc_str(self.client_id)
        if self.will_topic:
            flags |= 0x04 | (self.will_qos << 3) | (0x20 if self.will_retain else 0)
            payload += enc_str(self.will_topic) + enc_str(self.will_payload)
        if self.username is not None:
            flags |= 0x80
            payload += enc_str(self.username)
        if self.password is not None:
            flags |= 0x40
            payload += enc_str(self.password)
        body = enc_str("MQTT") + bytes([4, flags]) + struct.pack("!H", self.keepalive) + payload
        return packet(CONNECT, 0, body)

    @classmethod
    def decode(cls, body: bytes) -> "Connect":
        b = Buf(body)
        if b.str() != "MQTT" or b.u8() != 4:
            raise ProtocolError("doar MQTT 3.1.1 (nivel 4)")
        flags, keep = b.u8(), b.u16()
        c = cls(client_id=b.str(), clean=bool(flags & 0x02), keepalive=keep)
        if flags & 0x04:
            c.will_topic, c.will_payload = b.str(), b.bin()
            c.will_qos, c.will_retain = (flags >> 3) & 3, bool(flags & 0x20)
        if flags & 0x80:
            c.username = b.str()
        if flags & 0x40:
            c.password = b.bin()
        return c


@dataclass
class Publish:
    topic: str
    payload: bytes
    qos: int = 0
    retain: bool = False
    dup: bool = False
    pid: int | None = None

    def encode(self) -> bytes:
        flags = (0x08 if self.dup else 0) | (self.qos << 1) | (1 if self.retain else 0)
        body = enc_str(self.topic) + (struct.pack("!H", self.pid) if self.qos else b"") + self.payload
        return packet(PUBLISH, flags, body)

    @classmethod
    def decode(cls, flags: int, body: bytes) -> "Publish":
        b = Buf(body)
        qos = (flags >> 1) & 3
        if qos > 1:
            raise ProtocolError("QoS 2 nesuportat")
        topic = b.str()
        pid = b.u16() if qos else None
        return cls(topic, b.rest(), qos, bool(flags & 1), bool(flags & 8), pid)


def puback(pid: int) -> bytes:
    return packet(PUBACK, 0, struct.pack("!H", pid))


def connack(rc: int, session_present: bool = False) -> bytes:
    return packet(CONNACK, 0, bytes([1 if session_present else 0, rc]))


def subscribe(pid: int, filters: list[tuple[str, int]]) -> bytes:
    return packet(SUBSCRIBE, 2, struct.pack("!H", pid) + b"".join(enc_str(t) + bytes([q]) for t, q in filters))


def decode_subscribe(body: bytes) -> tuple[int, list[tuple[str, int]]]:
    b = Buf(body)
    pid, out = b.u16(), []
    while b.more():
        out.append((b.str(), b.u8() & 3))
    return pid, out


def decode_unsubscribe(body: bytes) -> tuple[int, list[str]]:
    b = Buf(body)
    pid, out = b.u16(), []
    while b.more():
        out.append(b.str())
    return pid, out


def topic_matches(flt: str, topic: str) -> bool:
    """Potrivire cu wildcard-urile MQTT: '+' un nivel, '#' restul. Topicurile '$...' nu se potrivesc cu wildcard la primul nivel."""
    if topic.startswith("$") and flt[:1] in ("+", "#"):
        return False
    f, t = flt.split("/"), topic.split("/")
    for i, part in enumerate(f):
        if part == "#":
            return True
        if i >= len(t) or (part != "+" and part != t[i]):
            return False
    return len(f) == len(t)


def valid_filter(flt: str) -> bool:
    parts = flt.split("/")
    return bool(flt) and all(("#" not in p or (p == "#" and i == len(parts) - 1)) and ("+" not in p or p == "+")
                             for i, p in enumerate(parts))
