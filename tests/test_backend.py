"""Teste pentru logica backend-ului: numărarea locurilor, senzori obturați, deduplicare, alerte."""
import json, time

from parksync_live import mqtt_codec as m
from parksync_live.backend import State
from parksync_live.common import SimClock


def make_state(tmp_path):
    st = State(SimClock(time.time(), 8, 60), db_path=tmp_path / "t.db")
    lot = next(l for l, sids in st.lot_sensors.items() if len(sids) >= 3)
    return st, lot, st.lot_sensors[lot][:3]


def spot(st, sid, seq, occ, obstructed=False, retain=False):
    s = st.sensors[sid]
    payload = {"sid": sid, "lot": s["lot"], "n": s["n"], "occ": occ, "seq": seq, "type": 1, "bat": 3500,
               "ts_s": 0, "ts_gw": 0, "gw": "gw", "dist": 3 if obstructed else 30, "obstructed": obstructed}
    st.on_message(m.Publish(f"parksync/v1/spot/{s['lot']}/{s['n']}", json.dumps(payload).encode(), 1, retain))


def test_counts_free_and_occupied(tmp_path):
    st, lot, (a, b, c) = make_state(tmp_path)
    spot(st, a, 1, 1)
    spot(st, b, 1, 0)
    spot(st, c, 1, 0)
    v = st.lot_view(lot)
    assert v["live"] and v["free"] == 2 and v["unknown"] == v["cap"] - 3
    spot(st, b, 2, 1)
    assert st.lot_view(lot)["free"] == 1


def test_duplicates_and_old_seq_are_ignored(tmp_path):
    st, lot, (a, _, _) = make_state(tmp_path)
    spot(st, a, 5, 1)
    spot(st, a, 5, 0)          # duplicat
    spot(st, a, 3, 0)          # mesaj vechi întârziat
    assert st.spots[a]["occ"] == 1 and st.st["dup"] == 2


def test_obstructed_sensor_is_excluded_and_alerted(tmp_path):
    st, lot, (a, b, _) = make_state(tmp_path)
    spot(st, a, 1, 0)
    spot(st, b, 1, 0)
    assert st.lot_view(lot)["free"] == 2
    spot(st, a, 2, 0, obstructed=True)
    v = st.lot_view(lot)
    assert v["free"] == 1 and v["defect"] == 1          # locul acoperit nu mai e promis ca liber
    alerts = [x for x in st.alerts() if x["type"] == "obturat"]
    assert len(alerts) == 1 and alerts[0]["sid"] == a
    spot(st, a, 3, 0)                                   # curățat -> revine
    assert st.lot_view(lot)["free"] == 2 and not [x for x in st.alerts() if x["type"] == "obturat"]


def test_gateway_last_will_raises_alert(tmp_path):
    st, _, _ = make_state(tmp_path)
    st.on_message(m.Publish("parksync/v1/gateway/gw-centru/status", b"offline", 1, True))
    assert any(x["type"] == "gateway" for x in st.alerts())
    assert st.summary()["alerts"] >= 1


def test_lot_full_has_distance(tmp_path):
    st, lot, _ = make_state(tmp_path)
    info = st.reg_lots[lot]
    full = st.lot_full(lot, info["lat"] + 0.001, info["lon"])
    assert 100 < full["dist_m"] < 125                  # 0.001° latitudine ≈ 111 m
