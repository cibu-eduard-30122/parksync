"""Configurație comună: ceasul simulat, registrul de senzori (înrolarea nodurilor), topicuri MQTT."""
from __future__ import annotations
import asyncio, json, math, pathlib, time

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
REGISTRY = DATA / "registry.json"
CENTER = (46.7700, 23.5895)

# ---- topicuri MQTT (versionate, ierarhice)
T_SPOT = "parksync/v1/spot/{lot}/{n}"            # starea unui loc (de la gateway), QoS1, retained
T_LOT_COUNT = "parksync/v1/lot/{lot}/count"      # număr ocupat (barieră / satelit), QoS1, retained
T_GW_STATUS = "parksync/v1/gateway/{gw}/status"  # online/offline (Last Will), retained
T_GW_STATS = "parksync/v1/gateway/{gw}/stats"    # metrici periodice
T_ENROLL = "parksync/v1/enroll/{sid}"            # înrolarea unui senzor de loc privat (backend -> gateway), retained
T_SIM_CAR = "parksync/v1/sim/car/{sid}"          # DOAR DEMO: comandă pentru mașina simulată de pe un loc privat


def udp_loop_factory():
    """Bucla asyncio pentru procesele cu UDP.
    Pe Windows, un ICMP 'port unreachable' (ex. ACK trimis unui atacator care și-a închis socketul, sau
    gateway căzut) face ca următorul recvfrom să eșueze cu WSAECONNRESET (10054). Bucla implicită (Proactor)
    apelează error_received dar NU mai re-armează citirea: socketul devine surd pentru totdeauna.
    Bucla Selector apelează error_received și continuă. (Găsit de testul de securitate din run_live.py.)"""
    import sys
    return asyncio.SelectorEventLoop if sys.platform == "win32" else None


def udp_socket(bind: tuple | None = None, connect: tuple | None = None):
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    if bind:
        s.bind(bind)
    if connect:
        s.connect(connect)
    s.setblocking(False)
    return s


def now_ms() -> int:
    return int(time.time() * 1000) & 0xFFFFFFFF


def age_ms(ts_ms: int) -> int:
    """Diferența (acum - ts) pe ceasul de 32 de biți, tolerantă la wrap-around."""
    d = (now_ms() - ts_ms) & 0xFFFFFFFF
    return d - (1 << 32) if d >= (1 << 31) else d


class SimClock:
    """Ceas simulat comun tuturor proceselor: t_sim = start_h*3600 + (acum - epoch) * speed."""

    def __init__(self, epoch: float, start_h: float, speed: float):
        self.epoch, self.start_h, self.speed = epoch, start_h, speed

    def now(self) -> float:
        return self.start_h * 3600 + (time.time() - self.epoch) * self.speed

    def real_delay(self, sim_t: float) -> float:
        return max(0.0, (sim_t - self.now()) / self.speed)

    @staticmethod
    def add_args(ap):
        ap.add_argument("--epoch", type=float, default=None, help="unix time comun (setat de launcher)")
        ap.add_argument("--start-h", type=float, default=7.5)
        ap.add_argument("--speed", type=float, default=60.0, help="secunde simulate pe secundă reală")

    @classmethod
    def from_args(cls, a):
        return cls(a.epoch or time.time(), a.start_h, a.speed)


# Senzori ULTRASONICI (cerința proiectului), două montaje, cu parametrii aleși de scripts/optimize_ultrasonic.py:
#   sol   - în carosabil, orientat în sus, pe baterie (parcări pe marginea străzii): ping rar, confirmare rapidă
#   stalp - pe stâlp / tavan deasupra locului, alimentat (rețea sau panou solar): ping des
US_PROFILES = {
    "sol":   {"ping_s": 60, "confirm_k": 3, "confirm_gap_s": 10, "power": "baterie",
              "free_cm": None, "occ_cm": (15, 40)},          # liber: fără ecou; ocupat: șasiul mașinii
    "stalp": {"ping_s": 10, "confirm_k": 3, "confirm_gap_s": 10, "power": "alimentat",
              "free_cm": (245, 255), "occ_cm": (90, 150)},   # liber: asfaltul la ~2.5 m; ocupat: plafonul mașinii
}


def mount_of(lot: dict) -> str:
    return "sol" if lot["kind"] in ("street_side", "lane") else "stalp"


def build_registry(max_sensors: int = 4000) -> dict:
    """Înrolarea senzorilor: alege parcările de tip 'senzor' cele mai apropiate de centru până la
    max_sensors locuri și dă fiecărui loc un sensor_id unic. Gateway-ul acceptă doar ID-uri din registru."""
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    from build_map import source_of                                   # aceeași regulă ca harta
    feats = json.loads((DATA / "parking_lots.geojson").read_text(encoding="utf-8"))["features"]
    lots = []
    for f in feats:
        p = f["properties"]
        if not p["public"]:
            continue
        p["src"] = source_of(p)
        p["dist_km"] = math.hypot((p["lat"] - CENTER[0]) * 110.54,
                                  (p["lon"] - CENTER[1]) * 111.32 * math.cos(math.radians(p["lat"])))
        lots.append(p)
    sensor_lots = sorted((p for p in lots if p["src"] == "senzor"), key=lambda p: p["dist_km"])
    sensors, sid, live_lots = [], 1001, set()
    for p in sensor_lots:
        if len(sensors) + p["capacity"] > max_sensors:
            continue
        for n in range(1, p["capacity"] + 1):
            sensors.append({"sid": sid, "lot": p["id"], "n": n, "zone": p["zone"], "mount": mount_of(p)})
            sid += 1
        live_lots.add(p["id"])
    reg = {"sensors": sensors,
           "lots": {p["id"]: {"cap": p["capacity"], "src": p["src"], "zone": p["zone"], "mount": mount_of(p),
                              "name": p["name"], "lat": p["lat"], "lon": p["lon"], "kind": p["kind"], "fee": p["fee"],
                              "live": p["id"] in live_lots or p["src"] != "senzor"} for p in lots}}
    REGISTRY.write_text(json.dumps(reg), encoding="utf-8")
    return reg


def load_registry() -> dict:
    return json.loads(REGISTRY.read_text(encoding="utf-8"))
