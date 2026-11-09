"""Backend ParkSync („stația de sol”): MQTT -> stare + SQLite -> REST + WebSocket -> hartă live.

- abonat la parksync/v1/# (QoS 1); la pornire primește starea retained => se reface după restart
- deduplicare pe seq per senzor (a doua linie de apărare după gateway)
- latență end-to-end măsurată per mesaj: ceasul senzorului -> sosirea în backend
- senzor 'tăcut' (mort) = fără mesaj în 2.5 x heartbeat
- persistă fiecare schimbare în data/parksync_live.db (tabela events)

Endpoint-uri: GET / (harta live), /api/geo, /api/lots, /api/metrics, WS /ws
Rulare: python -m parksync_live.backend --port 8080 --mqtt 127.0.0.1:1883
"""
from __future__ import annotations
import argparse, asyncio, json, logging, sqlite3, statistics, time
from collections import deque
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse

from .common import DATA, ROOT, SimClock, age_ms, load_registry
from .frame import seq_newer
from .mqtt_client import MQTTClient
from .sensors import HEARTBEAT_S

log = logging.getLogger("backend")


class State:
    def __init__(self, clock: SimClock):
        self.clock = clock
        reg = load_registry()
        self.reg_lots = reg["lots"]
        self.spot_lot = {s["sid"]: s["lot"] for s in reg["sensors"]}
        self.spots: dict[int, dict] = {}                 # sid -> {occ, seq, t}
        self.lot_occ: dict[str, int] = {}                # parcări cu senzori: suma locurilor ocupate
        self.lot_known: dict[str, int] = {}
        self.lot_counts: dict[str, dict] = {}            # barieră / satelit
        self.lot_updated: dict[str, float] = {}
        self.dirty: set[str] = set()
        self.latency = deque(maxlen=5000)
        self.gw_latency = deque(maxlen=5000)
        self.rx_times = deque(maxlen=20000)
        self.gw_status, self.gw_stats = {}, {}
        self.st = dict(spot_msgs=0, retained=0, dup=0, changes=0, count_msgs=0)
        self.db = sqlite3.connect(DATA / "parksync_live.db")
        self.db.execute("CREATE TABLE IF NOT EXISTS events (t_real REAL, sid INT, lot TEXT, occ INT, seq INT, latency_ms INT, gw TEXT)")
        self.db.execute("CREATE TABLE IF NOT EXISTS counts (t_real REAL, lot TEXT, occ INT, cap INT, src TEXT)")
        self.pending_rows, self.pending_counts = [], []

    def on_message(self, pub):
        parts = pub.topic.split("/")
        try:
            msg = json.loads(pub.payload) if parts[2] != "gateway" or parts[-1] == "stats" else pub.payload.decode()
        except (ValueError, IndexError):
            return
        now = time.time()
        if parts[2] == "spot":
            sid = msg["sid"]
            self.st["spot_msgs"] += 1
            if pub.retain:
                self.st["retained"] += 1
            prev = self.spots.get(sid)
            if prev is not None and not seq_newer(msg["seq"], prev["seq"]):
                self.st["dup"] += 1
                return
            lat = None
            if not pub.retain:
                lat = age_ms(msg["ts_s"])
                self.latency.append(lat)
                self.gw_latency.append(age_ms(msg["ts_gw"]))
                self.rx_times.append(now)
            lot = self.spot_lot.get(sid, msg["lot"])
            old = prev["occ"] if prev else None
            self.spots[sid] = {"occ": msg["occ"], "seq": msg["seq"], "t": now}
            if prev is None:
                self.lot_known[lot] = self.lot_known.get(lot, 0) + 1
            if old != msg["occ"]:
                self.lot_occ[lot] = self.lot_occ.get(lot, 0) + msg["occ"] - (old or 0)
                self.st["changes"] += 1
                self.pending_rows.append((now, sid, lot, msg["occ"], msg["seq"], lat, msg.get("gw")))
            self.lot_updated[lot] = now
            self.dirty.add(lot)
        elif parts[2] == "lot":
            self.st["count_msgs"] += 1
            self.lot_counts[msg["lot"]] = msg
            self.lot_updated[msg["lot"]] = now
            self.dirty.add(msg["lot"])
            self.pending_counts.append((now, msg["lot"], msg["occ"], msg["cap"], msg["src"]))
        elif parts[2] == "gateway":
            (self.gw_status if parts[-1] == "status" else self.gw_stats)[parts[3]] = msg

    def flush_db(self):
        if self.pending_rows:
            self.db.executemany("INSERT INTO events VALUES (?,?,?,?,?,?,?)", self.pending_rows)
        if self.pending_counts:
            self.db.executemany("INSERT INTO counts VALUES (?,?,?,?,?)", self.pending_counts)
        if self.pending_rows or self.pending_counts:
            self.db.commit()
        self.pending_rows, self.pending_counts = [], []

    def lot_view(self, lot: str):
        info = self.reg_lots[lot]
        if lot in self.lot_counts:
            c = self.lot_counts[lot]
            occ, live = c["occ"], True
        elif lot in self.lot_known:
            occ, live = self.lot_occ.get(lot, 0), True
        else:
            occ, live = 0, False
        upd = self.lot_updated.get(lot)
        return {"free": info["cap"] - occ, "cap": info["cap"], "live": live,
                "age_s": round(time.time() - upd, 1) if upd else None,
                "sim_t": self.lot_counts[lot].get("sim_t") if lot in self.lot_counts else None}

    def metrics(self):
        lat = sorted(self.latency)
        q = lambda p: lat[min(len(lat) - 1, int(p * len(lat)))] if lat else None
        now = time.time()
        stale_after = 2.5 * HEARTBEAT_S / self.clock.speed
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
                "sensors_registered": len(self.spot_lot),
                "sensors_silent": sum(1 for s in self.spots.values() if now - s["t"] > stale_after),
                "gateways": {g: {"status": self.gw_status.get(g), **(self.gw_stats.get(g) or {})}
                             for g in set(self.gw_status) | set(self.gw_stats)},
                "fleet": fleet}


def create_app(clock: SimClock, mqtt_addr: str) -> FastAPI:
    state = State(clock)
    clients: set[WebSocket] = set()

    async def pusher():
        while True:
            await asyncio.sleep(1)
            state.flush_db()
            if not clients:
                state.dirty.clear()
                continue
            payload = json.dumps({"lots": {k: state.lot_view(k) for k in state.dirty if k in state.reg_lots},
                                  "metrics": state.metrics()})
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
        await mq.subscribe("parksync/v1/#", 1)
        mq.start()
        app.state.mqtt = mq
        task = asyncio.create_task(pusher())
        yield
        task.cancel()
        state.flush_db()
        await mq.stop()

    app = FastAPI(title="ParkSync Cluj", lifespan=lifespan)
    app.state.parksync = state
    geo = json.loads((DATA / "parking_lots.geojson").read_text(encoding="utf-8"))
    geo["features"] = [f for f in geo["features"] if f["properties"]["id"] in state.reg_lots]
    for f in geo["features"]:
        f["properties"]["src"] = state.reg_lots[f["properties"]["id"]]["src"]

    @app.get("/")
    def index():
        return FileResponse(ROOT / "web" / "live.html")

    @app.get("/api/geo")
    def api_geo():
        return JSONResponse(geo)

    @app.get("/api/lots")
    def api_lots():
        return {k: state.lot_view(k) for k in state.reg_lots}

    @app.get("/api/metrics")
    def api_metrics():
        m = state.metrics()
        m["mqtt_connected"] = app.state.mqtt.connected.is_set()
        return m

    @app.get("/api/spots")
    def api_spots():
        return {sid: s["occ"] for sid, s in state.spots.items()}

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
        await sock.send_text(json.dumps({"lots": {k: state.lot_view(k) for k in state.reg_lots}, "metrics": state.metrics()}))
        try:
            while True:
                await sock.receive_text()
        except WebSocketDisconnect:
            clients.discard(sock)

    return app


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--mqtt", default="127.0.0.1:1883")
    SimClock.add_args(ap)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    uvicorn.run(create_app(SimClock.from_args(a), a.mqtt), host="127.0.0.1", port=a.port, log_level="warning")


if __name__ == "__main__":
    main()
