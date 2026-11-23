"""Backend ParkSync („stația de sol”): MQTT -> stare + SQLite -> REST + WebSocket -> dashboard web și aplicația mobilă.

- abonat la parksync/v1/# (QoS 1); la pornire primește starea retained => se reface după restart
- deduplicare pe seq per senzor (a doua linie de apărare după gateway)
- latență end-to-end măsurată per mesaj: ceasul senzorului -> sosirea în backend
- senzori ultrasonici: distanța măsurată, senzor obturat (exclus din numărătoare + alertă), baterie
- senzor 'tăcut' (mort) = fără mesaj în 2.5 x heartbeat
- istoric de ocupare per parcare (eșantion la 15 min simulate), persistat în SQLite

API pentru aplicația mobilă:
  GET /api/summary                       totaluri pentru antet
  GET /api/lots?lat=&lon=&only_free=&limit=  parcări (sortate după distanță dacă se dă poziția)
  GET /api/lots/{id}                     detaliu: locuri individuale, istoric azi
  GET /api/nearest?lat=&lon=&min_free=   cele mai apropiate parcări cu locuri libere
  GET /api/alerts                        senzori obturați / baterie slabă / tăcuți, gateway-uri offline
  WS  /ws                                actualizări în timp real (parcări modificate + rezumat + metrici)
Piața de locuri private (conturi, rezervări, potrivire): vezi market_api.py
Dashboard / experimente: GET / , /api/geo, /api/metrics, /api/spots, POST /api/metrics/reset

Rulare: python -m parksync_live.backend --host 0.0.0.0 --port 8080 --mqtt 127.0.0.1:1883
"""
from __future__ import annotations
import argparse, asyncio, json, logging, math, sqlite3, statistics, time
from collections import deque
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from .common import DATA, ROOT, T_ENROLL, SimClock, age_ms, load_registry
from .frame import seq_newer
from .market import Market, MarketError
from .payments import PaymentError
from .market_api import build_router, hood_of, market_error_handler, seed_demo
from .mqtt_client import MQTTClient
from .sensors import HEARTBEAT_S

log = logging.getLogger("backend")
SAMPLE_SIM_S = 15 * 60          # istoric: un eșantion la 15 minute simulate
HISTORY_LEN = 96                # 24 h simulate
LOW_BATTERY_MV = 3300


def haversine_m(lat1, lon1, lat2, lon2):
    r = 6_371_000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


class State:
    def __init__(self, clock: SimClock, db_path=None):
        self.clock = clock
        reg = load_registry()
        self.reg_lots = reg["lots"]
        self.private_hook = None      # citirile senzorilor locurilor private merg la piață, nu în statistica publică
        self.demo = False
        self.sensors = {s["sid"]: s for s in reg["sensors"]}
        self.lot_sensors: dict[str, list[int]] = {}
        for s in reg["sensors"]:
            self.lot_sensors.setdefault(s["lot"], []).append(s["sid"])
        self.spots: dict[int, dict] = {}                 # sid -> {occ, seq, t, dist, obstructed, bat}
        self.lot_seen: dict[str, int] = {}               # locuri cu date valide (neobturate)
        self.lot_occ: dict[str, int] = {}
        self.lot_obs: dict[str, int] = {}
        self.obstructed_since: dict[int, float] = {}
        self.lot_counts: dict[str, dict] = {}            # barieră / satelit
        self.lot_updated: dict[str, float] = {}
        self.history: dict[str, deque] = {}
        self.dirty: set[str] = set()
        self.latency = deque(maxlen=5000)
        self.gw_latency = deque(maxlen=5000)
        self.rx_times = deque(maxlen=20000)
        self.gw_status, self.gw_stats = {}, {}
        self.st = dict(spot_msgs=0, retained=0, dup=0, changes=0, count_msgs=0)
        self.db = sqlite3.connect(db_path or DATA / "parksync_live.db")
        self.db.execute("CREATE TABLE IF NOT EXISTS events (t_real REAL, sid INT, lot TEXT, occ INT, seq INT, latency_ms INT, gw TEXT)")
        self.db.execute("CREATE TABLE IF NOT EXISTS counts (t_real REAL, lot TEXT, occ INT, cap INT, src TEXT)")
        self.db.execute("CREATE TABLE IF NOT EXISTS lot_samples (t_real REAL, sim_t REAL, lot TEXT, free INT, cap INT)")
        self.pending_rows, self.pending_counts, self.pending_samples = [], [], []
        self.next_sample = (clock.now() // SAMPLE_SIM_S + 1) * SAMPLE_SIM_S

    # ---- ingestie MQTT
    @staticmethod
    def _contrib(spot):
        """Contribuția unui loc la numărătoarea parcării: (văzut valid, ocupat, obturat)."""
        if spot is None:
            return 0, 0, 0
        if spot["obstructed"]:
            return 0, 0, 1
        return 1, spot["occ"], 0

    def on_message(self, pub):
        parts = pub.topic.split("/")
        try:
            msg = json.loads(pub.payload) if parts[2] != "gateway" or parts[-1] == "stats" else pub.payload.decode()
        except (ValueError, IndexError):
            return
        now = time.time()
        if parts[2] == "spot":
            self._on_spot(msg, pub.retain, now)
        elif parts[2] == "lot":
            self.st["count_msgs"] += 1
            self.lot_counts[msg["lot"]] = msg
            self.lot_updated[msg["lot"]] = now
            self.dirty.add(msg["lot"])
            self.pending_counts.append((now, msg["lot"], msg["occ"], msg["cap"], msg["src"]))
        elif parts[2] == "gateway":
            (self.gw_status if parts[-1] == "status" else self.gw_stats)[parts[3]] = msg

    def _on_spot(self, msg, retained, now):
        if str(msg.get("lot", "")).startswith("S"):
            if self.private_hook:
                self.private_hook(msg, now)
            return
        sid = msg["sid"]
        self.st["spot_msgs"] += 1
        if retained:
            self.st["retained"] += 1
        prev = self.spots.get(sid)
        if prev is not None and not seq_newer(msg["seq"], prev["seq"]):
            self.st["dup"] += 1
            return
        lat = None
        if not retained:
            lat = age_ms(msg["ts_s"])
            self.latency.append(lat)
            self.gw_latency.append(age_ms(msg["ts_gw"]))
            self.rx_times.append(now)
        lot = self.sensors.get(sid, msg).get("lot", msg["lot"])
        new = {"occ": msg["occ"], "seq": msg["seq"], "t": now, "dist": msg.get("dist"),
               "obstructed": bool(msg.get("obstructed")), "bat": msg.get("bat")}
        old_c, new_c = self._contrib(prev), self._contrib(new)
        self.lot_seen[lot] = self.lot_seen.get(lot, 0) + new_c[0] - old_c[0]
        self.lot_occ[lot] = self.lot_occ.get(lot, 0) + new_c[1] - old_c[1]
        self.lot_obs[lot] = self.lot_obs.get(lot, 0) + new_c[2] - old_c[2]
        if new["obstructed"] and not (prev and prev["obstructed"]):
            self.obstructed_since[sid] = now
        elif not new["obstructed"]:
            self.obstructed_since.pop(sid, None)
        if old_c != new_c:
            self.st["changes"] += 1
            self.pending_rows.append((now, sid, lot, msg["occ"], msg["seq"], lat, msg.get("gw")))
        self.spots[sid] = new
        self.lot_updated[lot] = now
        self.dirty.add(lot)

    def flush_db(self):
        for table, rows, n in (("events", self.pending_rows, 7), ("counts", self.pending_counts, 5),
                               ("lot_samples", self.pending_samples, 5)):
            if rows:
                self.db.executemany(f"INSERT INTO {table} VALUES ({','.join('?' * n)})", rows)
        if self.pending_rows or self.pending_counts or self.pending_samples:
            self.db.commit()
        self.pending_rows, self.pending_counts, self.pending_samples = [], [], []

    def sample_history(self):
        """Eșantionează gradul de ocupare al fiecărei parcări live la fiecare 15 minute simulate."""
        sim_t = self.clock.now()
        if sim_t < self.next_sample:
            return
        self.next_sample += SAMPLE_SIM_S
        now = time.time()
        for lot in self.reg_lots:
            v = self.lot_view(lot)
            if not v["live"]:
                continue
            self.history.setdefault(lot, deque(maxlen=HISTORY_LEN)).append((round(sim_t), v["free"], v["cap"]))
            self.pending_samples.append((now, sim_t, lot, v["free"], v["cap"]))

    # ---- vederi
    def lot_view(self, lot: str):
        info = self.reg_lots[lot]
        upd = self.lot_updated.get(lot)
        base = {"cap": info["cap"], "age_s": round(time.time() - upd, 1) if upd else None, "unknown": 0, "defect": 0}
        if lot in self.lot_counts:
            c = self.lot_counts[lot]
            return {**base, "free": info["cap"] - c["occ"], "live": True, "sim_t": c.get("sim_t")}
        if self.lot_seen.get(lot) or self.lot_obs.get(lot):
            seen, obs = self.lot_seen.get(lot, 0), self.lot_obs.get(lot, 0)
            return {**base, "free": seen - self.lot_occ.get(lot, 0), "live": True, "sim_t": None,
                    "defect": obs, "unknown": max(0, info["cap"] - seen - obs)}
        return {**base, "free": 0, "live": False, "sim_t": None}

    def lot_full(self, lot: str, lat=None, lon=None):
        i = self.reg_lots[lot]
        out = {"id": lot, "name": i["name"] or f"Parcare în {hood_of(i['lat'], i['lon'])}", "lat": i["lat"], "lon": i["lon"], "src": i["src"],
               "mount": i["mount"] if i["src"] == "senzor" else None, "kind": i["kind"], "fee": i["fee"],
               "zone": i["zone"], **self.lot_view(lot)}
        if lat is not None and lon is not None:
            out["dist_m"] = round(haversine_m(lat, lon, i["lat"], i["lon"]))
        return out

    def summary(self):
        free = cap = live = 0
        for lot in self.reg_lots:
            v = self.lot_view(lot)
            if v["live"]:
                free += v["free"]
                cap += v["cap"]
                live += 1
        return {"sim_t": self.clock.now(), "speed": self.clock.speed, "free": free, "cap": cap, "lots_live": live,
                "lots_total": len(self.reg_lots), "alerts": len(self.obstructed_since) + self._silent_count()
                + sum(1 for s in self.gw_status.values() if s != "online"), "demo": self.demo}

    def _silent_count(self):
        now, lim = time.time(), 2.5 * HEARTBEAT_S / self.clock.speed
        return sum(1 for s in self.spots.values() if now - s["t"] > lim)

    def alerts(self):
        now, lim = time.time(), 2.5 * HEARTBEAT_S / self.clock.speed
        out = []
        for sid, since in sorted(self.obstructed_since.items(), key=lambda x: x[1]):
            s = self.sensors.get(sid, {})
            out.append({"type": "obturat", "severity": "mediu", "sid": sid, "lot": s.get("lot"), "n": s.get("n"),
                        "lot_name": self.reg_lots.get(s.get("lot"), {}).get("name") or "Parcare fără nume",
                        "since_s": round(now - since), "text": "Senzor ultrasonic acoperit (zăpadă/murdărie): distanță < 5 cm"})
        for sid, sp in self.spots.items():
            s = self.sensors.get(sid, {})
            if now - sp["t"] > lim:
                out.append({"type": "tacut", "severity": "mare", "sid": sid, "lot": s.get("lot"), "n": s.get("n"),
                            "since_s": round(now - sp["t"]), "text": "Senzorul nu a mai trimis nimic (> 2.5 x heartbeat)"})
            elif sp["bat"] is not None and s.get("mount") == "sol" and sp["bat"] < LOW_BATTERY_MV:
                out.append({"type": "baterie", "severity": "mic", "sid": sid, "lot": s.get("lot"), "n": s.get("n"),
                            "text": f"Baterie slabă: {sp['bat']} mV"})
        for gw, st in self.gw_status.items():
            if st != "online":
                out.append({"type": "gateway", "severity": "mare", "gw": gw, "text": f"Gateway {gw} offline (Last Will)"})
        return out

    def metrics(self):
        lat = sorted(self.latency)
        q = lambda p: lat[min(len(lat) - 1, int(p * len(lat)))] if lat else None
        now = time.time()
        rate = sum(1 for t in self.rx_times if now - t < 10) / 10
        fleet = {}
        try:
            fleet = json.loads((ROOT / "results" / "live_fleet.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
        return {"sim_t": self.clock.now(), "speed": self.clock.speed,
                "latency_ms": {"p50": q(.5), "p95": q(.95), "p99": q(.99), "max": lat[-1] if lat else None, "n": len(lat)},
                "gw_to_backend_ms_p50": statistics.median(self.gw_latency) if self.gw_latency else None,
                "msgs_per_s": rate, "backend": self.st, "sensors_seen": len(self.spots),
                "sensors_registered": len(self.sensors), "sensors_silent": self._silent_count(),
                "sensors_obstructed": len(self.obstructed_since),
                "gateways": {g: {"status": self.gw_status.get(g), **(self.gw_stats.get(g) or {})}
                             for g in set(self.gw_status) | set(self.gw_stats)},
                "fleet": fleet}


def create_app(clock: SimClock, mqtt_addr: str, demo: bool = True, market_db=None) -> FastAPI:
    state = State(clock)
    market = Market(market_db or DATA / "parksync_market.db")
    if demo and seed_demo(market):
        log.info("piața a fost populată cu date demo (gazde, locuri, istoric)")
    state.demo = demo

    def on_private(msg, now):
        """Citirea senzorului unui loc privat, deja verificată de gateway (CRC, MAC, anti-replay)."""
        ts = now - max(0, age_ms(msg["ts_s"])) / 1000          # momentul măsurătorii, nu al sosirii
        what = market.sensor_event(int(msg["sid"]), bool(msg["occ"]), ts, bool(msg.get("obstructed")))
        if what:
            log.info("senzor privat %s: %s", msg["sid"], what)

    state.private_hook = on_private
    clients: set[WebSocket] = set()

    async def pusher():
        while True:
            await asyncio.sleep(1)
            state.sample_history()
            state.flush_db()
            market.sweep()                      # neprezentările la rezervări
            if not clients:
                state.dirty.clear()
                continue
            payload = json.dumps({"lots": {k: state.lot_view(k) for k in state.dirty if k in state.reg_lots},
                                  "summary": state.summary(), "metrics": state.metrics()})
            state.dirty.clear()
            for ws in list(clients):
                try:
                    await ws.send_text(payload)
                except Exception:
                    clients.discard(ws)

    @asynccontextmanager
    async def lifespan(app):
        host, port = mqtt_addr.split(":")
        mq = MQTTClient("backend", host, int(port), keepalive=10)
        mq.on_message = state.on_message

        async def publish_enrollments():
            # retained: gateway-ul și nodurile le primesc oricând se conectează; republicate la fiecare reconectare,
            # pentru că brokerul nu le păstrează după restart
            for sid, spot_id in market.enrollments():
                await mq.publish(T_ENROLL.format(sid=sid), json.dumps({"sid": sid, "lot": f"S{spot_id}", "n": 1, "mount": "sol"}),
                                 qos=1, retain=True)

        mq.on_connect = publish_enrollments
        await mq.subscribe("parksync/v1/#", 1)
        mq.start()
        app.state.mqtt = mq
        task = asyncio.create_task(pusher())
        yield
        task.cancel()
        state.flush_db()
        await mq.stop()

    app = FastAPI(title="ParkSync Cluj", lifespan=lifespan)
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
    app.state.parksync = state
    app.state.market = market
    app.add_exception_handler(MarketError, market_error_handler)
    app.add_exception_handler(PaymentError, market_error_handler)
    app.include_router(build_router(market, state, demo))
    geo = json.loads((DATA / "parking_lots.geojson").read_text(encoding="utf-8"))
    geo["features"] = [f for f in geo["features"] if f["properties"]["id"] in state.reg_lots]
    for f in geo["features"]:
        f["properties"]["src"] = state.reg_lots[f["properties"]["id"]]["src"]
        f["properties"]["mount"] = state.reg_lots[f["properties"]["id"]]["mount"]

    @app.get("/")
    def index():
        return FileResponse(ROOT / "web" / "live.html")

    @app.get("/api/geo")
    def api_geo():
        return JSONResponse(geo)

    @app.get("/api/summary")
    def api_summary():
        return state.summary()

    @app.get("/api/lots")
    def api_lots(lat: float | None = None, lon: float | None = None, only_free: bool = False,
                 live_only: bool = True, limit: int = 1000):
        lots = [state.lot_full(k, lat, lon) for k in state.reg_lots]
        lots = [l for l in lots if (l["live"] or not live_only) and (l["free"] > 0 or not only_free)]
        if lat is not None and lon is not None:
            lots.sort(key=lambda l: l["dist_m"])
        return lots[:limit]

    @app.get("/api/lots/{lot_id}")
    def api_lot(lot_id: str, lat: float | None = None, lon: float | None = None):
        if lot_id not in state.reg_lots:
            raise HTTPException(404, "parcare inexistentă")
        out = state.lot_full(lot_id, lat, lon)
        spots = []
        for sid in state.lot_sensors.get(lot_id, []):
            s, sp = state.sensors[sid], state.spots.get(sid)
            st = "necunoscut" if sp is None else "defect" if sp["obstructed"] else "ocupat" if sp["occ"] else "liber"
            spots.append({"n": s["n"], "sid": sid, "state": st, "dist_cm": sp["dist"] if sp else None,
                          "bat_mv": sp["bat"] if sp and s["mount"] == "sol" else None})
        out["spots"] = spots
        out["history"] = [{"sim_t": t, "free": f, "cap": c} for t, f, c in state.history.get(lot_id, [])]
        return out

    @app.get("/api/nearest")
    def api_nearest(lat: float, lon: float, min_free: int = 1, limit: int = 5):
        lots = [state.lot_full(k, lat, lon) for k in state.reg_lots]
        lots = [l for l in lots if l["live"] and l["free"] >= min_free]
        return sorted(lots, key=lambda l: l["dist_m"])[:limit]

    @app.get("/api/alerts")
    def api_alerts():
        return state.alerts()

    @app.get("/api/metrics")
    def api_metrics():
        m = state.metrics()
        m["mqtt_connected"] = app.state.mqtt.connected.is_set()
        return m

    @app.get("/api/sensors/state")
    def api_spots():
        return {sid: s["occ"] for sid, s in state.spots.items() if not s["obstructed"]}

    @app.post("/api/metrics/reset")
    def api_reset():
        """Golește ferestrele de latență, ca fiecare fază a unui experiment să fie măsurată separat."""
        state.latency.clear()
        state.gw_latency.clear()
        return {"ok": True}

    @app.websocket("/ws")
    async def ws(sock: WebSocket):
        await sock.accept()
        clients.add(sock)
        await sock.send_text(json.dumps({"lots": {k: state.lot_view(k) for k in state.reg_lots},
                                         "summary": state.summary(), "metrics": state.metrics()}))
        try:
            while True:
                await sock.receive_text()
        except WebSocketDisconnect:
            clients.discard(sock)

    return app


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1", help="0.0.0.0 ca telefonul din rețeaua locală să se poată conecta")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--mqtt", default="127.0.0.1:1883")
    ap.add_argument("--no-demo", action="store_true", help="fără date demo și fără contul demo")
    SimClock.add_args(ap)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    uvicorn.run(create_app(SimClock.from_args(a), a.mqtt, demo=not a.no_demo), host=a.host, port=a.port, log_level="warning")


if __name__ == "__main__":
    main()
