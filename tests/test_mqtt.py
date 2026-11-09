"""Teste pentru brokerul MQTT ParkSync: protocol, retained, wildcard, LWT, autentificare,
plus interoperabilitate cu clientul standard paho-mqtt (dovada că brokerul respectă specificația)."""
import asyncio, socket, threading, time
import pytest

from parksync_live import mqtt_codec as m
from parksync_live.broker import serve
from parksync_live.mqtt_client import MQTTClient


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def test_topic_matching():
    assert m.topic_matches("parksync/v1/spot/+/+", "parksync/v1/spot/P0001/3")
    assert m.topic_matches("parksync/#", "parksync/v1/gateway/gw1/status")
    assert m.topic_matches("parksync/#", "parksync")
    assert not m.topic_matches("parksync/v1/spot/+", "parksync/v1/spot/P0001/3")
    assert not m.topic_matches("#", "$SYS/x")
    assert m.valid_filter("a/+/#") and not m.valid_filter("a/#/b") and not m.valid_filter("a/b+")


def test_varint_roundtrip():
    for n in (0, 127, 128, 16383, 16384, 2_097_151, 268_435_455):
        enc = m.enc_varint(n)
        mult, val = 1, 0
        for b in enc:
            val += (b & 0x7F) * mult
            mult *= 128
        assert val == n


async def _broker(users=None):
    port = free_port()
    b, srv = await serve("127.0.0.1", port, users)
    return b, srv, port


def test_pubsub_retained_wildcard_and_will():
    async def run():
        b, srv, port = await _broker()
        got = []
        sub = MQTTClient("sub", port=port)
        sub.on_message = lambda p: got.append((p.topic, p.payload, p.retain))
        await sub.subscribe("parksync/v1/#", 1)
        sub.start()
        await asyncio.wait_for(sub.connected.wait(), 3)

        pub = MQTTClient("gw", port=port, keepalive=1,
                         will=m.Publish("parksync/v1/gateway/gw/status", b"offline", 1, True))
        pub.start()
        await asyncio.wait_for(pub.connected.wait(), 3)
        assert await pub.publish("parksync/v1/spot/P1/1", b"occ", qos=1, retain=True)
        assert await pub.publish("other/topic", b"x", qos=1)
        await asyncio.sleep(0.2)
        assert ("parksync/v1/spot/P1/1", b"occ", False) in got
        assert all(t != "other/topic" for t, _, _ in got)

        # un abonat nou primește mesajul retained
        late = []
        sub2 = MQTTClient("late", port=port)
        sub2.on_message = lambda p: late.append((p.topic, p.retain))
        await sub2.subscribe("parksync/v1/spot/+/+", 1)
        sub2.start()
        await asyncio.sleep(0.3)
        assert ("parksync/v1/spot/P1/1", True) in late

        # moarte bruscă a gateway-ului -> Last Will
        pub._task.cancel()
        pub._w.transport.abort()
        await asyncio.sleep(0.5)
        assert ("parksync/v1/gateway/gw/status", b"offline", False) in got
        for c in (sub, sub2):
            await c.stop()
        srv.close()
    asyncio.run(run())


def test_auth_rejects_unknown_client():
    async def run():
        b, srv, port = await _broker({"gateway": "s3cret"})
        bad = MQTTClient("intrus", port=port, username="gateway", password="gresit").start()
        good = MQTTClient("gw", port=port, username="gateway", password="s3cret").start()
        await asyncio.wait_for(good.connected.wait(), 3)
        await asyncio.sleep(0.3)
        assert not bad.connected.is_set() and b.stats["rejected_auth"] >= 1
        await good.stop()
        await bad.stop()
        srv.close()
    asyncio.run(run())


def test_interop_with_paho():
    paho = pytest.importorskip("paho.mqtt.client")
    port = free_port()
    loop = asyncio.new_event_loop()
    ready = threading.Event()

    def run_broker():
        asyncio.set_event_loop(loop)
        loop.run_until_complete(serve("127.0.0.1", port))
        ready.set()
        loop.run_forever()

    threading.Thread(target=run_broker, daemon=True).start()
    ready.wait(3)
    got = []
    c = paho.Client(paho.CallbackAPIVersion.VERSION2, client_id="paho-test")
    c.on_message = lambda cl, u, msg: got.append((msg.topic, msg.payload, msg.qos))
    c.connect("127.0.0.1", port, keepalive=10)
    c.loop_start()
    c.subscribe("parksync/#", qos=1)
    time.sleep(0.3)
    info = c.publish("parksync/v1/test", b"hello", qos=1)
    info.wait_for_publish(3)
    time.sleep(0.3)
    c.loop_stop()
    c.disconnect()
    loop.call_soon_threadsafe(loop.stop)
    assert info.is_published()
    assert ("parksync/v1/test", b"hello", 1) in got
