"""Teste pentru cadrul radio și logica gateway-ului (fără rețea: protocolul e apelat direct)."""
import asyncio, json

from parksync_live import frame as fr
from parksync_live.gateway import Gateway


class FakeMQTT:
    def __init__(self):
        self.connected = asyncio.Event()


class FakeTransport:
    def __init__(self):
        self.sent = []

    def sendto(self, data, addr=None):
        self.sent.append(data)


def make_gw(policy="coalesce"):
    gw = Gateway("gw-test", FakeMQTT(), fr.DEMO_MASTER_KEY, policy)
    gw.connection_made(FakeTransport())
    sid = next(iter(gw.sensors))
    return gw, sid, fr.node_key(fr.DEMO_MASTER_KEY, sid)


def frame(sid, key, seq, occ=True):
    return fr.Frame(sid, seq, occ, 3600, 1234).encode(key)


def test_frame_roundtrip_and_size():
    k = fr.node_key(fr.DEMO_MASTER_KEY, 42)
    data = fr.Frame(42, 65535, True, 3300, 2**32 - 1, fr.T_HEARTBEAT, True).encode(k)
    assert len(data) == fr.FRAME_LEN == 22
    f = fr.decode(data, k)
    assert (f.sensor_id, f.seq, f.occupied, f.low_battery, f.ftype) == (42, 65535, True, True, fr.T_HEARTBEAT)
    as_json = json.dumps({"sid": 42, "lot": "P0123", "n": 17, "occ": 1, "seq": 65535, "type": 2, "bat": 3300,
                          "low_bat": True, "ts": 4294967295})
    assert len(as_json) > 5 * len(data)          # argumentul pentru cadrul binar pe radio
    us = fr.decode(fr.Frame(42, 1, False, 3600, 5, distance_cm=3, obstructed=True).encode(k), k)
    assert us.distance_cm == 3 and us.obstructed and not us.occupied


def test_crc_detects_every_single_bit_error():
    k = fr.node_key(fr.DEMO_MASTER_KEY, 7)
    data = fr.Frame(7, 1, False, 3600, 99).encode(k)
    for i in range(fr.HDR_LEN * 8):
        bad = bytearray(data)
        bad[i // 8] ^= 1 << (i % 8)
        try:
            fr.decode(bytes(bad), k)
            assert False, f"bitul {i} nedetectat"
        except fr.FrameError as e:
            assert str(e) == "crc"


def test_seq_wraparound():
    assert fr.seq_newer(1, 65535) and fr.seq_newer(100, 90) and not fr.seq_newer(90, 100) and not fr.seq_newer(5, 5)


def test_gateway_accepts_acks_and_buffers():
    gw, sid, key = make_gw()
    gw.datagram_received(frame(sid, key, 1), ("127.0.0.1", 5000))
    assert gw.st["accepted"] == 1 and sid in gw.buffer
    assert fr.decode_ack(gw.tr.sent[-1], lambda s: key) == (sid, 1)


def test_gateway_rejects_forged_unknown_and_corrupt():
    gw, sid, key = make_gw()
    gw.datagram_received(frame(sid, b"cheie-gresita", 1), None)
    gw.datagram_received(frame(99_999_999, key, 1), None)
    bad = bytearray(frame(sid, key, 2))
    bad[9] ^= 0x10
    gw.datagram_received(bytes(bad), None)
    gw.datagram_received(b"scurt", None)
    assert (gw.st["bad_mac"], gw.st["unknown"], gw.st["bad_crc"], gw.st["bad_len"]) == (1, 1, 1, 1)
    assert gw.st["accepted"] == 0 and not gw.buffer and not gw.tr.sent     # niciun ACK pentru cadre invalide


def test_duplicate_is_acked_but_not_forwarded_and_replay_is_blocked():
    gw, sid, key = make_gw()
    for seq in (1, 2, 3):
        gw.datagram_received(frame(sid, key, seq), None)
    gw.datagram_received(frame(sid, key, 3), None)        # retransmisie (ACK pierdut)
    gw.datagram_received(frame(sid, key, 1), None)        # replay al unui cadru vechi
    assert gw.st["duplicate"] == 1 and gw.st["replay"] == 1 and gw.st["accepted"] == 3
    assert len(gw.tr.sent) == 5                           # ACK și pentru duplicate, ca senzorul să nu mai repete


def test_coalescing_keeps_only_latest_state_per_sensor():
    gw, sid, key = make_gw("coalesce")
    for seq, occ in ((1, True), (2, False), (3, True)):
        gw.datagram_received(frame(sid, key, seq, occ), None)
    assert len(gw.buffer) == 1 and gw.buffer[sid]["seq"] == 3 and gw.st["coalesced"] == 2
    fifo, sid2, key2 = make_gw("fifo")
    for seq in (1, 2, 3):
        fifo.datagram_received(frame(sid2, key2, seq), None)
    assert len(fifo.buffer) == 3


def test_sensor_schedule_always_advances_across_days():
    """Regresie: după miezul nopții simulat, next_change întorcea același moment la nesfârșit (eroare de rotunjire)."""
    from parksync_live.sensors import Node
    det = [(0.0, 0), (1247.4650464182937, 1), (3727.4650464182937, 0), (80000.123456789, 1)]
    n = Node(1, b"k", "stalp", det, 8640)
    t, seen = 70000.0, []
    for _ in range(12):
        nt = n.next_change(t)
        assert nt > t
        seen.append(nt)
        t = nt
    assert seen[0] == 80000.123456789 and seen[1] == 86400.0 and seen[-1] > 3 * 86400


def test_private_sensor_is_rejected_until_enrolled_over_mqtt():
    """Senzorul unui loc privat nu e în registrul local: gateway-ul îl acceptă doar după mesajul de înrolare."""
    gw, _, _ = make_gw()
    sid = 900_123
    key = fr.node_key(fr.DEMO_MASTER_KEY, sid)
    gw.datagram_received(frame(sid, key, 1), None)
    assert gw.st["unknown"] == 1 and gw.st["accepted"] == 0 and not gw.tr.sent
    from parksync_live import mqtt_codec as m
    gw.on_mqtt(m.Publish(f"parksync/v1/enroll/{sid}", json.dumps({"sid": sid, "lot": "S7", "n": 1}).encode(), 1, True))
    gw.datagram_received(frame(sid, key, 2), None)
    assert gw.st["accepted"] == 1 and gw.buffer[sid]["lot"] == "S7" and gw.st["enrolled"] == 1
    assert fr.decode_ack(gw.tr.sent[-1], lambda s: key) == (sid, 2)
