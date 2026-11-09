"""Test de securitate: un atacator pe canalul radio încearcă să injecteze date false în gateway.

  forged   - cadre cu ID-uri valide dar fără cheia nodului (MAC greșit)  -> trebuie respinse (bad_mac)
  unknown  - cadre corecte ca format, de la noduri neînrolate             -> respinse (unknown)
  corrupt  - cadre cu biți inversați (zgomot radio)                       -> respinse (bad_crc)
  replay   - cadre autentice înregistrate mai devreme (seq vechi)         -> ACK, dar nepublicate (replay)
Rulare: python -m parksync_live.attack --gateway 127.0.0.1:1700
"""
from __future__ import annotations
import argparse, random, socket

from . import frame as fr
from .common import load_registry, now_ms


def run(gateway: str, n: int = 50) -> dict:
    host, port = gateway.split(":")
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sids = [s["sid"] for s in load_registry()["sensors"]]
    rng = random.Random(99)
    sent = {"forged": 0, "unknown": 0, "corrupt": 0, "replay": 0}
    attacker_key = b"cheie-ghicita-de-atacator"
    for _ in range(n):
        sid = rng.choice(sids)
        # 1) falsificare: atacatorul nu are cheia nodului
        sock.sendto(fr.Frame(sid, rng.randint(30000, 60000), False, 3600, now_ms()).encode(attacker_key), (host, int(port)))
        sent["forged"] += 1
        # 2) nod neînrolat
        sock.sendto(fr.Frame(9_000_000 + rng.randint(0, 999), 1, False, 3600, now_ms()).encode(attacker_key), (host, int(port)))
        sent["unknown"] += 1
        # 3) zgomot: cadru autentic cu un bit inversat
        good = bytearray(fr.Frame(sid, 1, True, 3600, now_ms()).encode(fr.node_key(fr.DEMO_MASTER_KEY, sid)))
        good[rng.randint(0, fr.HDR_LEN - 1)] ^= 1 << rng.randint(0, 7)
        sock.sendto(bytes(good), (host, int(port)))
        sent["corrupt"] += 1
        # 4) replay: un cadru autentic vechi (seq=1, deja văzut la boot) retrimis
        sock.sendto(fr.Frame(sid, 1, True, 3600, now_ms()).encode(fr.node_key(fr.DEMO_MASTER_KEY, sid)), (host, int(port)))
        sent["replay"] += 1
    return sent


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--gateway", default="127.0.0.1:1700")
    ap.add_argument("-n", type=int, default=50)
    print(run(**{"gateway": ap.parse_args().gateway, "n": ap.parse_args().n}))
