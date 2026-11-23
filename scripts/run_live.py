"""Pornește tot sistemul ParkSync live și, opțional, rulează experimentul cu defecte.

  python scripts/run_live.py                         # demo: deschide http://127.0.0.1:8080
  python scripts/run_live.py --experiment            # fazele: normal -> atac -> pană broker -> crash gateway
  python scripts/run_live.py --experiment --loss 0.2 # același experiment pe radio cu 20% pierderi

Procese: broker MQTT (:1883), backend (:8080), gateway (UDP :1700), feeds (barieră + CubeSat), flota de senzori,
senzorii locurilor private (timp real).
Logurile fiecărui proces: logs/<nume>.log. Rezultatul experimentului: results/live_report_loss<X>.md (+ .json).
"""
from __future__ import annotations
import argparse, json, pathlib, subprocess, sys, time, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from parksync_live import attack                      # noqa: E402
from parksync_live.common import REGISTRY, build_registry  # noqa: E402

PY = sys.executable
LOGS = ROOT / "logs"
API = "http://127.0.0.1:{port}"


class Proc:
    def __init__(self, name, args):
        self.name, self.args, self.p = name, args, None

    def start(self):
        LOGS.mkdir(exist_ok=True)
        log = open(LOGS / f"{self.name}.log", "a", encoding="utf-8")
        self.p = subprocess.Popen([PY, "-X", "utf8", "-m", *self.args], cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
        return self

    def kill(self):
        if self.p and self.p.poll() is None:
            if sys.platform == "win32":
                # python.exe din venv e un stub care pornește interpretorul real ca proces copil:
                # omorâm tot arborele, altfel procesul real rămâne viu și ține portul ocupat
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(self.p.pid)], capture_output=True)
            else:
                self.p.kill()
            self.p.wait(5)


def port_busy(port, udp=False):
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM if udp else socket.SOCK_STREAM)
    try:
        s.bind(("127.0.0.1", port))
        return False
    except OSError:
        return True
    finally:
        s.close()


def lan_ip():
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))          # nu trimite nimic; doar alege interfața de ieșire
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def get(url, method="GET"):
    req = urllib.request.Request(url, method=method)
    return json.load(urllib.request.urlopen(req, timeout=5))


def wait_http(url, timeout=30):
    t = time.time()
    while time.time() - t < timeout:
        try:
            return get(url)
        except OSError:
            time.sleep(0.5)
    raise RuntimeError(f"{url} nu răspunde")


def accuracy(api):
    """Fracțiunea senzorilor pentru care backend-ul are aceeași stare ca senzorul (instantaneu)."""
    path = ROOT / "results" / "live_truth.json"
    truth = None
    for _ in range(60):                       # așteptăm un „adevăr” proaspăt (< 0.25 s), apoi citim harta
        try:
            truth = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):         # fișier în curs de înlocuire
            time.sleep(0.05)
            continue
        if time.time() - truth["real_t"] < 0.25:
            break
        time.sleep(0.05)
    spots = get(api + "/api/sensors/state")
    st = truth["state"]
    valid = {sid: s for sid, s in st.items() if s is not None}      # senzorii obturați nu au „adevăr” măsurabil
    match = sum(1 for sid, s in valid.items() if spots.get(sid) == s)
    return match / max(1, len(valid)), time.time() - truth["real_t"]


def snapshot(api, label):
    m = get(api + "/api/metrics")
    acc, truth_age = accuracy(api)
    gw = next(iter(m["gateways"].values()), {})
    return {"phase": label, "accuracy": acc, "truth_age_s": round(truth_age, 1), "lat": m["latency_ms"],
            "msgs_per_s": m["msgs_per_s"], "silent": m["sensors_silent"], "seen": m["sensors_seen"],
            "gw": {k: gw.get(k) for k in ("status", "rx", "accepted", "bad_crc", "bad_mac", "unknown", "duplicate",
                                          "replay", "coalesced", "max_buffer", "buffer", "published", "reconnects")},
            "fleet": m["fleet"], "backend": m["backend"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--speed", type=float, default=60)
    ap.add_argument("--start-h", type=float, default=7.5)
    ap.add_argument("--loss", type=float, default=0.02)
    ap.add_argument("--max-sensors", type=int, default=4000)
    ap.add_argument("--policy", choices=["coalesce", "fifo"], default="coalesce")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--lan", action="store_true", help="backend pe 0.0.0.0, pentru aplicația de pe telefon")
    ap.add_argument("--experiment", action="store_true")
    a = ap.parse_args()

    busy = [f"{p}/{'udp' if u else 'tcp'}" for p, u in ((1883, False), (a.port, False), (1700, True)) if port_busy(p, u)]
    if busy:
        sys.exit(f"porturi ocupate: {busy} - probabil rulează deja o instanță ParkSync (sau Mosquitto pe 1883)")
    reg = json.loads(REGISTRY.read_text()) if REGISTRY.exists() else None
    if reg is None or len(reg["sensors"]) != a.max_sensors:
        build_registry(a.max_sensors)
    for f in ("live_truth.json", "live_fleet.json"):
        (ROOT / "results" / f).unlink(missing_ok=True)

    epoch = time.time() + 2
    clk = ["--epoch", str(epoch), "--start-h", str(a.start_h), "--speed", str(a.speed)]
    broker = Proc("broker", ["parksync_live.broker", "--port", "1883"])
    backend = Proc("backend", ["parksync_live.backend", "--port", str(a.port), *clk,
                               *(["--host", "0.0.0.0"] if a.lan else [])])
    gateway = Proc("gateway", ["parksync_live.gateway", "--policy", a.policy])
    feeds = Proc("feeds", ["parksync_live.feeds", *clk])
    private = Proc("private_nodes", ["parksync_live.private_nodes"])   # senzorii locurilor private, timp real
    sensors = Proc("sensors", ["parksync_live.sensors", "--loss", str(a.loss), *clk])
    procs = [broker, backend, gateway, feeds, sensors, private]
    api = API.format(port=a.port)
    try:
        broker.start()
        time.sleep(1)
        for p in procs[1:]:
            p.start()
        wait_http(api + "/api/metrics")
        print(f"ParkSync live: {api}  (loguri în logs/, Ctrl+C pentru oprire)")
        if a.lan:
            print(f"Pentru telefon (aceeași rețea Wi-Fi): http://{lan_ip()}:{a.port}  -> pune adresa în Setări în aplicație")
        if not a.experiment:
            while all(p.p.poll() is None for p in procs):
                time.sleep(1)
            print("un proces s-a oprit; vezi logs/")
            return

        phases = []

        def phase(label, seconds, reset=True):
            if reset:
                get(api + "/api/metrics/reset", "POST")
            time.sleep(seconds)
            s = snapshot(api, label)
            # procesele oprite: cele omorâte intenționat apar aici normal; oricare altul = experiment invalid
            s["down"] = [p.name for p in procs if p.p.poll() is not None]
            phases.append(s)
            print(f"[{label}] acuratețe {s['accuracy']*100:.2f}%  latență p50/p95/max {s['lat']['p50']}/{s['lat']['p95']}/{s['lat']['max']} ms  "
                  f"msg/s {s['msgs_per_s']:.0f}  tăcuți {s['silent']}  gw {s['gw']['status']}"
                  + (f"  OPRITE: {s['down']}" if s["down"] else ""))

        print("încălzire (boot senzori + primul heartbeat)...")
        time.sleep(30)
        phase("1 normal", 30)

        sent = attack.run("127.0.0.1:1700", 50)
        print("atac trimis:", sent)
        phase("2 atac radio", 5)

        broker.kill()
        print("broker oprit (pană uplink) ...")
        phase("3a broker căzut (15 s)", 15)
        time.sleep(5)
        broker.start()
        print("broker repornit")
        phase("3 după pana de broker (20 s)", 15)
        phase("3b revenire completă", 25)

        gateway.kill()
        print("gateway căzut ...")
        phase("4 gateway căzut (10 s)", 10, reset=False)
        gateway.start()
        phase("4b după repornire gateway (10 s)", 10)
        phase("4c după un heartbeat (25 s)", 15)

        out = ROOT / "results" / f"live_report_{a.policy}_loss{int(a.loss*100)}"
        out.with_suffix(".json").write_text(json.dumps({"args": vars(a), "attack": sent, "phases": phases}, indent=1), encoding="utf-8")
        write_md(out.with_suffix(".md"), a, sent, phases)
        print("raport:", out.with_suffix(".md"))
    except KeyboardInterrupt:
        pass
    finally:
        for p in reversed(procs):
            p.kill()


def write_md(path, a, sent, phases):
    f = phases[-1]["fleet"]
    rows = []
    for s in phases:
        L = s["lat"]
        rows.append(f"| {s['phase']} | {s['accuracy']*100:.2f}% | {L['p50'] if L['p50'] is not None else '–'} | "
                    f"{L['p95'] if L['p95'] is not None else '–'} | {L['max'] if L['max'] is not None else '–'} | "
                    f"{s['msgs_per_s']:.0f} | {s['silent']} | {s['gw']['status']} | {s['gw']['max_buffer']} | "
                    f"{', '.join(s.get('down', [])) or '–'} |")
    g = phases[-1]["gw"]
    atk = phases[1]["gw"]
    md = f"""# ParkSync live - experiment cu defecte (pierderi radio {a.loss:.0%})

Rețea reală pe localhost: {a.max_sensors} senzori (UDP) -> gateway -> broker MQTT -> backend; timp simulat x{a.speed:.0f}
(1 s real = {a.speed:.0f} s simulate; heartbeat 20 min sim = {1200/a.speed:.0f} s reale). Politică buffer gateway: {a.policy}.
Acuratețe = fracțiunea senzorilor pentru care backend-ul arată aceeași stare ca senzorul, măsurată instantaneu
(include mesajele încă în zbor, deci 100% nu e atins nici în regim normal).

| Fază | Acuratețe hartă | Latență p50 (ms) | p95 (ms) | max (ms) | Mesaje/s | Senzori tăcuți | Gateway | Buffer max | Procese oprite |
|---|---|---|---|---|---|---|---|---|---|
{chr(10).join(rows)}

## Atac pe canalul radio
Trimise: {sent}.
Respinse de gateway: MAC invalid {atk['bad_mac']}, ID neînrolat {atk['unknown']}, CRC {atk['bad_crc']}; replay detectat {atk['replay']}.

## Flota de senzori (total)
Mesaje {f.get('msgs')}, încercări TX {f.get('attempts')}, confirmate {100*f.get('ack_ratio', 0):.2f}%, eșuate după 3 retransmisii {f.get('failed')},
pierdute pe radio uplink/ACK {f.get('dropped_up')}/{f.get('dropped_ack')}, încercări/senzor/zi {f.get('attempts_per_sensor_day')}
-> baterie estimată {f.get('battery_years_est')} ani.

## Gateway (total)
Recepționate {g['rx']}, acceptate {g['accepted']}, duplicate {g['duplicate']}, coalescate {g['coalesced']},
publicate {g['published']}, reconectări MQTT {g['reconnects']}.
"""
    path.write_text(md, encoding="utf-8")


if __name__ == "__main__":
    main()
