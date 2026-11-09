"""Surse agregate ParkSync, publicate direct pe MQTT (au conexiune cu fir / stație de sol):

  bariera - controller la intrarea parkingurilor supraetajate/subterane: publică numărul de mașini
            la fiecare schimbare (verificat la fiecare minut simulat)
  satelit - stație de sol care primește de la un CubeSat numărătoarea de mașini din imagini; publică doar
            la trecerile satelitului (fereastră de contact la fiecare 95 min simulate), deci datele pot fi vechi

Rulare: python -m parksync_live.feeds --mqtt 127.0.0.1:1883
"""
from __future__ import annotations
import argparse, asyncio, json, logging

import numpy as np

from .common import T_LOT_COUNT, SimClock, load_registry, now_ms
from .mqtt_client import MQTTClient
from parksync_sim.sim import MEAN_DWELL_S, occupancy_target

log = logging.getLogger("feeds")
SAT_PASS_S, SAT_FIRST_S = 95 * 60, 10 * 60


async def amain(a):
    clock = SimClock.from_args(a)
    reg = load_registry()
    lots = [(k, v) for k, v in reg["lots"].items() if v["src"] in ("bariera", "satelit")]
    cap = np.array([v["cap"] for _, v in lots])
    zones = [v["zone"] for _, v in lots]
    mu = np.array([60 / MEAN_DWELL_S[z] for z in zones])
    rng = np.random.default_rng(3)
    bias = rng.normal(0, 0.08, len(lots))
    t = clock.now()
    occ = rng.binomial(cap, np.clip([occupancy_target(z, t) for z in zones] + bias, .01, .99))
    host, port = a.mqtt.split(":")
    mq = MQTTClient("feeds", host, int(port), keepalive=10).start()
    await mq.connected.wait()
    last_pub = np.full(len(lots), -1)
    next_pass = SAT_FIRST_S + ((t - SAT_FIRST_S) // SAT_PASS_S + 1) * SAT_PASS_S
    first = True
    log.info("%d parcări cu barieră, %d cu satelit; următoarea trecere la t_sim=%.0f",
             sum(v['src'] == 'bariera' for _, v in lots), sum(v['src'] == 'satelit' for _, v in lots), next_pass)
    while True:
        await asyncio.sleep(clock.real_delay(t + 60))
        t += 60
        p = np.clip(np.array([occupancy_target(z, t) for z in zones]) + bias, .01, .985)
        occ = np.clip(occ + rng.binomial(cap - occ, 1 - np.exp(-mu * p / (1 - p))) - rng.binomial(occ, 1 - np.exp(-mu)), 0, cap)
        sat_pass = t >= next_pass
        for i, (lot, v) in enumerate(lots):
            if v["src"] == "bariera" and (occ[i] != last_pub[i] or first):
                val = int(occ[i])
            elif v["src"] == "satelit" and (sat_pass or first):
                val = int(np.clip(round(occ[i] * rng.normal(1, 0.05)), 0, cap[i]))   # eroare detecție ~5%
            else:
                continue
            last_pub[i] = occ[i]
            await mq.publish(T_LOT_COUNT.format(lot=lot), json.dumps(
                {"lot": lot, "occ": val, "cap": int(cap[i]), "src": v["src"], "ts": now_ms(), "sim_t": t}), qos=1, retain=True)
        if sat_pass:
            log.info("trecere CubeSat la t_sim=%.0f: %d parcări actualizate", t, sum(v['src'] == 'satelit' for _, v in lots))
            next_pass += SAT_PASS_S
        first = False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mqtt", default="127.0.0.1:1883")
    SimClock.add_args(ap)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    try:
        asyncio.run(amain(a))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
