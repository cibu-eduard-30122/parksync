"""Gateway ParkSync: radio (UDP :1700) -> MQTT.

Pentru fiecare cadru primit:
  1. lungime / CRC / ID cunoscut în registru / MAC  -> altfel e respins și numărat (fără ACK)
  2. ACK autentificat către senzor (și pentru duplicate, ca senzorul să nu mai retransmită)
  3. deduplicare + anti-replay pe seq (aritmetică serială pe 16 biți)
  4. store-and-forward cu COALESCING: păstrează doar ultimul mesaj nepublicat al fiecărui senzor,
     publică QoS 1 retained pe parksync/v1/spot/{lot}/{n} și îl șterge din buffer doar după PUBACK.
     (rezultatul buclei de optimizare: FIFO retrimite istoric vechi după o pană -> ocupări fantomă)
Starea gateway-ului: Last Will 'offline' retained pe parksync/v1/gateway/{gw}/status.
Senzorii locurilor publice vin din registrul local; cei ai locurilor private sunt înrolați din mers de backend,
prin mesaje retained pe parksync/v1/enroll/{sid} (planul de control). Un senzor neînrolat e respins.

Rulare: python -m parksync_live.gateway --id gw-centru --udp 1700 --mqtt 127.0.0.1:1883
"""
from __future__ import annotations
import argparse, asyncio, json, logging, time
from collections import OrderedDict

from . import frame as fr
from . import mqtt_codec as m
from .common import T_ENROLL, T_GW_STATS, T_GW_STATUS, T_SPOT, load_registry, now_ms, udp_loop_factory, udp_socket
from .mqtt_client import MQTTClient

log = logging.getLogger("gateway")
WINDOW = 64                    # câte publicări QoS1 pot fi în zbor simultan


class Gateway(asyncio.DatagramProtocol):
    def __init__(self, gw_id: str, mqtt: MQTTClient, master: bytes, policy: str = "coalesce"):
        reg = load_registry()
        self.gw, self.mqtt, self.policy, self.master = gw_id, mqtt, policy, master
        self.sensors = {s["sid"]: s for s in reg["sensors"]}
        self.keys = {sid: fr.node_key(master, sid) for sid in self.sensors}
        self.last_seq: dict[int, int] = {}
        self.buffer: OrderedDict = OrderedDict()   # coalesce: sid -> mesaj; fifo: (sid, seq) -> mesaj
        self.wake = asyncio.Event()
        self.st = dict(rx=0, bad_len=0, bad_crc=0, bad_mac=0, unknown=0, duplicate=0, replay=0,
                       accepted=0, coalesced=0, published=0, publish_fail=0, max_buffer=0)

    # ---- înrolare (plan de control)
    def enroll(self, info: dict):
        """Adaugă un senzor de loc privat: de acum cadrele lui sunt acceptate (cheia se derivă din ID)."""
        sid = int(info["sid"])
        if sid not in self.sensors:
            log.info("senzor înrolat: %s pentru %s", sid, info.get("lot"))
        self.sensors[sid] = {"sid": sid, "lot": info["lot"], "n": info.get("n", 1), "mount": info.get("mount", "sol")}
        self.keys[sid] = fr.node_key(self.master, sid)
        self.st["enrolled"] = sum(1 for s in self.sensors.values() if str(s["lot"]).startswith("S"))

    def on_mqtt(self, pub):
        if pub.topic.startswith("parksync/v1/enroll/") and pub.payload:
            self.enroll(json.loads(pub.payload))

    # ---- radio
    def connection_made(self, tr):
        self.tr = tr

    def error_received(self, exc):
        self.st["udp_errors"] = self.st.get("udp_errors", 0) + 1
        log.warning("eroare UDP ignorată: %s", exc)

    def datagram_received(self, data, addr):
        self.st["rx"] += 1
        try:
            sid = fr.peek_sensor_id(data)
        except fr.FrameError:
            self.st["bad_len"] += 1
            return
        key = self.keys.get(sid)
        if key is None:
            # ID necunoscut: verificăm totuși CRC ca să separăm zgomotul de nodurile neînrolate
            self.st["unknown" if fr.crc_ok(data) else "bad_crc"] += 1
            return
        try:
            f = fr.decode(data, key)
        except fr.FrameError as e:
            self.st["bad_" + str(e) if str(e) in ("crc", "mac") else "bad_len"] += 1
            return
        self.tr.sendto(fr.encode_ack(sid, f.seq, key), addr)
        last = self.last_seq.get(sid)
        if last is not None and not fr.seq_newer(f.seq, last):
            self.st["duplicate" if f.seq == last else "replay"] += 1
            return
        self.last_seq[sid] = f.seq
        self.st["accepted"] += 1
        s = self.sensors[sid]
        msg = {"sid": sid, "lot": s["lot"], "n": s["n"], "occ": int(f.occupied), "seq": f.seq, "type": f.ftype,
               "bat": f.battery_mv, "low_bat": f.low_battery, "ts_s": f.ts_ms, "ts_gw": now_ms(), "gw": self.gw,
               "dist": None if f.distance_cm == fr.NO_ECHO else f.distance_cm, "obstructed": f.obstructed,
               "mount": s.get("mount")}
        if self.policy == "coalesce":
            if sid in self.buffer:
                self.st["coalesced"] += 1
                self.buffer.pop(sid)
            self.buffer[sid] = msg
        else:
            self.buffer[(sid, f.seq)] = msg
        self.st["max_buffer"] = max(self.st["max_buffer"], len(self.buffer))
        self.wake.set()

    # ---- MQTT
    async def forward_loop(self):
        sem = asyncio.Semaphore(WINDOW)
        inflight: set = set()

        async def pub(k, msg):
            try:
                ok = await self.mqtt.publish(T_SPOT.format(lot=msg["lot"], n=msg["n"]), json.dumps(msg), qos=1, retain=True)
                if ok:
                    self.st["published"] += 1
                    if self.buffer.get(k) is msg:          # dacă între timp a venit unul mai nou, îl păstrăm
                        del self.buffer[k]
                else:
                    self.st["publish_fail"] += 1
            finally:
                inflight.discard(k)
                sem.release()

        while True:
            await self.mqtt.connected.wait()
            sent_any = False
            for k, msg in list(self.buffer.items()):
                if k in inflight or not self.mqtt.connected.is_set():
                    continue
                await sem.acquire()
                inflight.add(k)
                asyncio.create_task(pub(k, msg))
                sent_any = True
            if not sent_any:
                self.wake.clear()
                try:
                    await asyncio.wait_for(self.wake.wait(), 0.5)
                except asyncio.TimeoutError:
                    pass
            else:
                await asyncio.sleep(0)

    async def stats_loop(self):
        while True:
            await asyncio.sleep(2)
            s = {**self.st, "buffer": len(self.buffer), "mqtt_up": self.mqtt.connected.is_set(),
                 "reconnects": self.mqtt.reconnects, "policy": self.policy, "ts": now_ms()}
            await self.mqtt.publish(T_GW_STATS.format(gw=self.gw), json.dumps(s), qos=0)


async def amain(a):
    host, port = a.mqtt.split(":")
    status = T_GW_STATUS.format(gw=a.id)
    mqtt = MQTTClient(f"gateway-{a.id}", host, int(port), keepalive=5,
                      will=m.Publish(status, b"offline", 1, True), username=a.user, password=a.password)
    mqtt.on_connect = lambda: mqtt.publish(status, "online", qos=1, retain=True)
    gw = Gateway(a.id, mqtt, fr.DEMO_MASTER_KEY, a.policy)
    mqtt.on_message = gw.on_mqtt
    await mqtt.subscribe(T_ENROLL.format(sid="+"), 1)
    mqtt.start()
    await asyncio.get_running_loop().create_datagram_endpoint(lambda: gw, sock=udp_socket(bind=("127.0.0.1", a.udp)))
    log.info("gateway %s: UDP :%d -> MQTT %s (politică buffer: %s)", a.id, a.udp, a.mqtt, a.policy)
    await asyncio.gather(gw.forward_loop(), gw.stats_loop())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", default="gw-centru")
    ap.add_argument("--udp", type=int, default=1700)
    ap.add_argument("--mqtt", default="127.0.0.1:1883")
    ap.add_argument("--policy", choices=["coalesce", "fifo"], default="coalesce")
    ap.add_argument("--user")
    ap.add_argument("--password")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    try:
        asyncio.run(amain(a), loop_factory=udp_loop_factory())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
