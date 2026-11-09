"""Cadrul radio ParkSync v2 (senzor ULTRASONIC -> gateway), 22 de octeți, plus ACK-ul de 11 octeți.

Uplink (big-endian):
  [0]     versiune(4b) | tip(4b)       tip: 1=schimbare stare, 2=heartbeat, 3=boot
  [1:5]   sensor_id   uint32
  [5:7]   seq         uint16 (crește la fiecare mesaj nou; retransmisiile păstrează seq)
  [7]     flag-uri    bit0=ocupat, bit1=baterie descărcată, bit2=senzor obturat (zăpadă/murdărie)
  [8:10]  baterie     uint16 mV
  [10:12] distanță    uint16 cm (ultima măsurătoare ultrasonică; 0xFFFF = fără ecou)
  [12:16] timestamp   uint32 ms (ceasul senzorului, modulo 2^32)
  [16:18] CRC-16/CCITT peste [0:16]          -> detectează corupția pe radio
  [18:22] MAC = HMAC-SHA256(K_senzor, [0:18])[:4] -> autenticitate + integritate
ACK (gateway -> senzor): 0xA0 | sensor_id(4) | seq(2) | MAC(4)

K_senzor = HMAC-SHA256(cheie_master, "parksync-node" || sensor_id): fiecare nod are cheia lui,
derivată la înrolare (gateway-ul o poate recalcula, senzorul o primește la fabricație).
Comparativ, același mesaj ca JSON are ~150 de octeți: cadrul binar e de ~7x mai mic.
"""
from __future__ import annotations
import hashlib, hmac, struct
from dataclasses import dataclass

VERSION = 2
T_STATUS, T_HEARTBEAT, T_BOOT = 1, 2, 3
_HDR = struct.Struct("!BIHBHHI")         # 16 octeți
HDR_LEN = _HDR.size
FRAME_LEN, ACK_LEN = HDR_LEN + 6, 11     # 22, 11
NO_ECHO = 0xFFFF
DEMO_MASTER_KEY = b"parksync-demo-master-key-change-me"


class FrameError(ValueError):
    pass


def crc16_ccitt(data: bytes, crc: int = 0xFFFF) -> int:
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else crc << 1
            crc &= 0xFFFF
    return crc


def node_key(master: bytes, sensor_id: int) -> bytes:
    return hmac.new(master, b"parksync-node" + sensor_id.to_bytes(4, "big"), hashlib.sha256).digest()


def _mac(key: bytes, data: bytes) -> bytes:
    return hmac.new(key, data, hashlib.sha256).digest()[:4]


@dataclass
class Frame:
    sensor_id: int
    seq: int
    occupied: bool
    battery_mv: int
    ts_ms: int
    ftype: int = T_STATUS
    low_battery: bool = False
    distance_cm: int = NO_ECHO
    obstructed: bool = False

    def encode(self, key: bytes) -> bytes:
        flags = (1 if self.occupied else 0) | (2 if self.low_battery else 0) | (4 if self.obstructed else 0)
        head = _HDR.pack((VERSION << 4) | self.ftype, self.sensor_id, self.seq & 0xFFFF, flags,
                         self.battery_mv, min(self.distance_cm, NO_ECHO), self.ts_ms & 0xFFFFFFFF)
        head += struct.pack("!H", crc16_ccitt(head))
        return head + _mac(key, head)


def peek_sensor_id(data: bytes) -> int:
    if len(data) != FRAME_LEN:
        raise FrameError("lungime")
    return struct.unpack_from("!I", data, 1)[0]


def crc_ok(data: bytes) -> bool:
    return len(data) == FRAME_LEN and crc16_ccitt(data[:HDR_LEN]) == struct.unpack_from("!H", data, HDR_LEN)[0]


def decode(data: bytes, key: bytes) -> Frame:
    """Verifică în ordine: lungime, CRC (ieftin), MAC (criptografic). Ridică FrameError('crc'|'mac'|...)."""
    if len(data) != FRAME_LEN:
        raise FrameError("lungime")
    if not crc_ok(data):
        raise FrameError("crc")
    if not hmac.compare_digest(_mac(key, data[:HDR_LEN + 2]), data[HDR_LEN + 2:]):
        raise FrameError("mac")
    vt, sid, seq, flags, bat, dist, ts = _HDR.unpack_from(data)
    if vt >> 4 != VERSION:
        raise FrameError("versiune")
    return Frame(sid, seq, bool(flags & 1), bat, ts, vt & 0x0F, bool(flags & 2), dist, bool(flags & 4))


def encode_ack(sensor_id: int, seq: int, key: bytes) -> bytes:
    body = bytes([0xA0]) + struct.pack("!IH", sensor_id, seq & 0xFFFF)
    return body + _mac(key, body)


def decode_ack(data: bytes, key_for) -> tuple[int, int] | None:
    if len(data) != ACK_LEN or data[0] != 0xA0:
        return None
    sid, seq = struct.unpack_from("!IH", data, 1)
    if not hmac.compare_digest(_mac(key_for(sid), data[:7]), data[7:]):
        return None
    return sid, seq


def seq_newer(a: int, b: int) -> bool:
    """a e mai nou decât b, cu wrap-around pe 16 biți (RFC 1982, aritmetica numerelor de serie)."""
    return 0 < ((a - b) & 0xFFFF) < 0x8000
