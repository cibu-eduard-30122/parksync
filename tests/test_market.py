"""Teste pentru piața de locuri private: conturi, orar, marja de încredere, rezervări, credite, potrivire."""
from datetime import datetime, timedelta

import pytest

from parksync_live import trust
from parksync_live.market import TZ, Market, MarketError, SIGNUP_CREDITS_C
from parksync_live.matching import rank, value_of_time
from parksync_live.trust import DriverStats

UNIRII = (46.7694, 23.5899)


def monday(hour: int, minute: int = 0) -> float:
    """O zi de luni fixă (2026-11-16), la ora locală dată."""
    return datetime(2026, 11, 16, hour, minute, tzinfo=TZ).timestamp()


def setup(price=4.0, min_trust=0, windows=None):
    m = Market()
    host = m.register("Ana Gazdă", "ana@test.local", None, now=monday(6))
    driver = m.register("Dan Șofer", "dan@test.local", None, plate="CJ 01 TST", now=monday(6))
    spot = m.create_spot(host["id"], "Curte Dorobanților", "Calea Dorobanților 14", 46.7712, 23.5990, "curte", price,
                         windows or [{"days": [0, 1, 2, 3, 4], "start": "08:00", "end": "17:00"}],
                         min_trust=min_trust, access_notes="Poarta verde, cod 1234", now=monday(6))
    return m, host["id"], driver["id"], spot["id"]


# ---------------------------------------------------------------- încredere
def test_buffer_shrinks_as_driver_proves_punctual():
    new = trust.required_buffer_min(DriverStats())
    proven = trust.required_buffer_min(DriverStats(done=20, late=0))
    chronic = trust.required_buffer_min(DriverStats(done=10, late=5, late_min=175))
    assert new == 40 and proven <= 10 and chronic >= 75
    assert trust.overstay_risk(DriverStats(), new) <= trust.EPS_DEFAULT + 1e-9


def test_score_orders_drivers_sensibly():
    new = trust.driver_score(DriverStats())
    good = trust.driver_score(DriverStats(done=30, late=1, late_min=6, rating_sum=145, rating_n=30, verified=3))
    bad = trust.driver_score(DriverStats(done=10, late=6, late_min=240, noshow=3, rating_sum=20, rating_n=8))
    assert bad < new < good and good >= 85 and bad < 50
    assert trust.level(good) == "Exemplar"


# ---------------------------------------------------------------- conturi
def test_register_login_and_sessions():
    m = Market()
    u = m.register("Ioana", "Ioana@Example.com ", "o-parola-lunga", now=monday(6))
    assert u["email"] == "ioana@example.com" and u["wallet"] == SIGNUP_CREDITS_C / 100
    with pytest.raises(MarketError) as e:
        m.register("Ioana 2", "ioana@example.com", "alta-parola-lunga")
    assert e.value.code == 409
    with pytest.raises(MarketError):
        m.register("X", "nu-e-email", "parola-lunga-1")
    with pytest.raises(MarketError):
        m.register("Scurt", "s@example.com", "scurta")
    token = m.login("ioana@example.com", "o-parola-lunga")
    assert m.user_for_token(token) == u["id"] and m.user_for_token("fals") is None
    m.logout(token)
    assert m.user_for_token(token) is None


def test_login_is_throttled_and_passwords_are_not_stored():
    m = Market()
    m.register("Ioana", "i@example.com", "o-parola-lunga")
    for _ in range(5):
        with pytest.raises(MarketError) as e:
            m.login("i@example.com", "gresit-gresit")
        assert e.value.code == 401
    with pytest.raises(MarketError) as e:
        m.login("i@example.com", "o-parola-lunga")
    assert e.value.code == 429
    row = m.db.execute("SELECT pw_hash FROM users").fetchone()
    assert b"o-parola-lunga" not in row["pw_hash"] and len(row["pw_hash"]) == 32


def test_passwordless_account_cannot_log_in():
    m = Market()
    m.register("Demo", "demo@test.local", None)
    with pytest.raises(MarketError) as e:
        m.login("demo@test.local", "")
    assert e.value.code == 401


# ---------------------------------------------------------------- locuri și orar
def test_schedule_validation():
    m, host, _, _ = setup()
    for bad in ([], [{"days": [0], "start": "10:00", "end": "10:30"}], [{"days": [7], "start": "08:00", "end": "12:00"}],
                [{"days": [0], "start": "08:00", "end": "12:00"}, {"days": [0], "start": "11:00", "end": "15:00"}]):
        with pytest.raises(MarketError):
            m.create_spot(host, "Alt loc", "Str. Test 1", 46.77, 23.59, "curte", 3, bad)
    with pytest.raises(MarketError):
        m.create_spot(host, "București", "Str. Test 1", 44.43, 26.10, "curte", 3, [{"days": [0], "start": "08:00", "end": "12:00"}])


def test_exact_address_only_after_booking():
    m, host, driver, spot = setup()
    before = m.spot_view(spot, viewer=driver, now=monday(9))
    assert not before["exact"] and before["access_notes"] is None and "14" not in before["address"]
    assert (before["lat"], before["lon"]) != (46.7712, 23.5990)
    m.book(driver, spot, monday(10), monday(12), now=monday(9))
    after = m.spot_view(spot, viewer=driver, now=monday(9))
    assert after["exact"] and after["access_notes"] == "Poarta verde, cod 1234" and after["lat"] == 46.7712
    assert m.spot_view(spot, viewer=host)["mine"]


# ---------------------------------------------------------------- rezervări
def test_new_driver_needs_buffer_before_host_returns():
    m, _, driver, spot = setup()
    with pytest.raises(MarketError) as e:                       # 16:30 + 40 min marjă > 17:00
        m.book(driver, spot, monday(14), monday(16, 30), now=monday(9))
    assert e.value.code == 409 and "16:20" in e.value.message   # i se spune până când poate rămâne
    b = m.book(driver, spot, monday(14), monday(16, 15), now=monday(9))
    assert b["buffer_min"] == 40 and b["status"] == "confirmed"


def test_proven_driver_can_stay_closer_to_the_end():
    m, _, driver, spot = setup()
    m.db.execute("UPDATE users SET d_done=20 WHERE id=?", (driver,))
    b = m.book(driver, spot, monday(14), monday(16, 45), now=monday(9))
    assert b["buffer_min"] <= 10


def test_outside_window_weekend_and_overlap_are_refused():
    m, _, driver, spot = setup()
    other = m.register("Eva", "eva@test.local", None, plate="CJ02EVA", now=monday(6))["id"]
    with pytest.raises(MarketError):
        m.book(driver, spot, monday(7), monday(9), now=monday(6))                  # începe înaintea ferestrei
    sat = monday(10) + 5 * 86400
    with pytest.raises(MarketError):
        m.book(driver, spot, sat, sat + 3600, now=monday(9))                       # sâmbăta nu e în orar
    m.book(driver, spot, monday(10), monday(12), now=monday(9))
    with pytest.raises(MarketError):
        m.book(other, spot, monday(11), monday(13), now=monday(9))                 # suprapunere
    with pytest.raises(MarketError):
        m.book(other, spot, monday(12, 5), monday(13), now=monday(9))              # fără pauza de 10 min
    assert m.book(other, spot, monday(12, 10), monday(13, 10), now=monday(9))["status"] == "confirmed"


def test_host_minimum_trust_and_missing_plate():
    m, _, driver, spot = setup(min_trust=80)
    with pytest.raises(MarketError) as e:
        m.book(driver, spot, monday(10), monday(11), now=monday(9))
    assert "80" in e.value.message
    m2, _, _, spot2 = setup()
    noplate = m2.register("Fără Număr", "fn@test.local", None, now=monday(6))["id"]
    with pytest.raises(MarketError) as e:
        m2.book(noplate, spot2, monday(10), monday(11), now=monday(9))
    assert "înmatriculare" in e.value.message


def test_credits_flow_on_time_checkout():
    m, host, driver, spot = setup(price=4.0)
    b = m.book(driver, spot, monday(10), monday(12), now=monday(9))
    assert b["price"] == 8.0 and m.user_public(driver, True)["wallet"] == 22.0
    with pytest.raises(MarketError):
        m.checkin(driver, b["id"], now=monday(9, 30))                # prea devreme
    m.checkin(driver, b["id"], now=monday(9, 55))
    done = m.checkout(driver, b["id"], now=monday(11, 58))
    assert done["status"] == "completed" and done["late_fee"] == 0
    assert m.user_public(host, True)["wallet"] == 38.0
    assert m.user_public(driver, True)["trust"]["on_time_pct"] == 100


def test_late_checkout_costs_credits_and_trust():
    m, host, driver, spot = setup(price=6.0)
    before = m.user_public(driver)["driver_score"]
    b = m.book(driver, spot, monday(10), monday(11), now=monday(9))
    m.checkin(driver, b["id"], now=monday(10))
    assert m.booking_view(b["id"], driver, now=monday(11, 20))["phase"] == "overdue"
    done = m.checkout(driver, b["id"], now=monday(11, 30))            # 30 min întârziere -> taxă dublă: 6 credite
    assert done["late_min"] == 30 and done["late_fee"] == 6.0
    assert m.user_public(driver, True)["wallet"] == 30 - 6 - 6
    assert m.user_public(host, True)["wallet"] == 30 + 6 + 6
    after = m.user_public(driver, True)
    assert after["driver_score"] < before and after["trust"]["buffer_min"] > 40


def test_cancellation_policy_and_no_show():
    m, host, driver, spot = setup(price=4.0)
    b1 = m.book(driver, spot, monday(10), monday(12), now=monday(8))
    assert b1["free_cancel"]
    m.cancel(driver, b1["id"], now=monday(9))                          # cu o oră înainte: gratuit
    assert m.user_public(driver, True)["wallet"] == 30.0
    b2 = m.book(driver, spot, monday(10), monday(12), now=monday(9))
    m.cancel(driver, b2["id"], now=monday(9, 50))                      # cu 10 min înainte: jumătate la gazdă
    assert m.user_public(driver, True)["wallet"] == 26.0 and m.user_public(host, True)["wallet"] == 34.0
    b3 = m.book(driver, spot, monday(13), monday(14), now=monday(12))
    m.cancel(host, b3["id"], now=monday(12, 30))                       # gazda anulează: restituire completă
    assert m.user_public(driver, True)["wallet"] == 26.0
    assert m.db.execute("SELECT h_cancel FROM users WHERE id=?", (host,)).fetchone()[0] == 1
    b4 = m.book(driver, spot, monday(14), monday(15), now=monday(13))
    assert m.sweep(now=monday(14, 20)) == 0 and m.sweep(now=monday(14, 31)) == 1
    assert m.booking_view(b4["id"], driver)["status"] == "no_show"
    assert m.user_public(driver, True)["trust"]["noshow"] == 1


def test_extend_respects_host_return_and_next_booking():
    m, _, driver, spot = setup()
    m.db.execute("UPDATE users SET d_done=20 WHERE id=?", (driver,))    # marjă 10 min
    b = m.book(driver, spot, monday(15), monday(16), now=monday(9))
    assert m.extend(driver, b["id"], 30, now=monday(15, 30))["end_ts"] == monday(16, 30)
    with pytest.raises(MarketError) as e:
        m.extend(driver, b["id"], 30, now=monday(15, 40))               # 17:00 + marjă > întoarcerea gazdei
    assert "16:50" in e.value.message


def test_reviews_once_per_side_and_feed_ratings():
    m, host, driver, spot = setup()
    b = m.book(driver, spot, monday(10), monday(11), now=monday(9))
    with pytest.raises(MarketError):
        m.review(driver, b["id"], 5)                                    # încă neîncheiată
    m.checkin(driver, b["id"], now=monday(10))
    m.checkout(driver, b["id"], now=monday(11))
    assert m.booking_view(b["id"], driver)["can_review"]
    m.review(driver, b["id"], 5, "Totul ok")
    m.review(host, b["id"], 4)
    with pytest.raises(MarketError):
        m.review(driver, b["id"], 1)
    assert m.user_public(host)["host_rating"] == 5.0 and not m.booking_view(b["id"], driver)["can_review"]


# ---------------------------------------------------------------- potrivire
def _spots_for_matching():
    m = Market()
    h = m.register("Gazdă", "h@test.local", None, now=monday(6))["id"]
    d = m.register("Șofer", "d@test.local", None, plate="CJ01ABC", now=monday(6))["id"]
    w = [{"days": [0, 1, 2, 3, 4], "start": "08:00", "end": "18:00"}]
    near = m.create_spot(h, "Aproape și scump", "Str. Memorandumului 5", 46.7697, 23.5880, "curte", 12, w, now=monday(6))["id"]
    far = m.create_spot(h, "Departe și ieftin", "Str. Horea 40", 46.7755, 23.5880, "curte", 1, w, now=monday(6))["id"]
    return m, d, near, far


def test_priority_slider_changes_the_winner():
    m, d, near, far = _spots_for_matching()
    close = rank(m, d, UNIRII, monday(10), 120, priority=1.0, max_walk_min=20)
    cheap = rank(m, d, UNIRII, monday(10), 120, priority=0.0, max_walk_min=20)
    assert close[0]["id"] == near and cheap[0]["id"] == far
    assert value_of_time(1.0) == pytest.approx(10 * value_of_time(0.0))
    assert close[0]["badge"] == "Cea mai bună potrivire" and "Loc garantat" in close[0]["reasons"]


def test_matching_filters_unbookable_and_respects_walk_limit():
    m, d, near, far = _spots_for_matching()
    assert [o["id"] for o in rank(m, d, UNIRII, monday(10), 120, max_walk_min=5)] == [near]     # celălalt e prea departe
    m.book(d, near, monday(10), monday(12), now=monday(9))
    other = m.register("Alt", "alt@test.local", None, plate="CJ09ALT", now=monday(6))["id"]
    assert near not in [o["id"] for o in rank(m, other, UNIRII, monday(11), 60, max_walk_min=20)]
    assert rank(m, other, UNIRII, monday(17), 120, max_walk_min=20) == []                       # depășește fereastra
    out = rank(m, other, UNIRII, monday(10), 60, max_walk_min=20)
    assert all(o["lat"] != 46.7755 for o in out)                                                # poziții aproximative


def test_public_lot_competes_by_certainty():
    m, d, near, _ = _spots_for_matching()
    lot = {"id": "P1", "name": "Parking public", "lat": 46.7697, "lon": 23.5880, "live": True, "cap": 100,
           "fee": "no", "zone": "centru", "kind": "surface", "src": "senzor"}
    plenty = rank(m, d, UNIRII, monday(10), 120, public_lots=[{**lot, "free": 40}], max_walk_min=20)
    assert plenty[0]["type"] == "public" and plenty[0]["certainty"] > 0.99          # gratuit și sigur liber -> câștigă
    m.db.execute("UPDATE spots SET price_c=300 WHERE id=?", (near,))
    scarce = rank(m, d, UNIRII, monday(10), 120, public_lots=[{**lot, "free": 1}], priority=0.9, max_walk_min=20)
    assert scarce[0]["type"] == "private"                                           # aproape plin -> locul garantat câștigă
    full = rank(m, d, UNIRII, monday(10), 120, public_lots=[{**lot, "free": 0}], max_walk_min=20)
    assert all(o["type"] == "private" for o in full)


def test_shortlist_keeps_guaranteed_alternatives():
    """Chiar dacă sunt multe parcări publice gratuite, lista scurtă păstrează și locuri private garantate."""
    m, d, near, far = _spots_for_matching()
    lots = [{"id": f"P{i}", "name": f"Public {i}", "lat": 46.7697 + i * 1e-4, "lon": 23.5880, "live": True, "cap": 100, "free": 60,
             "fee": "no", "zone": "centru", "kind": "surface", "src": "senzor"} for i in range(12)]
    out = rank(m, d, UNIRII, monday(10), 120, public_lots=lots, max_walk_min=20, limit=6)
    assert len(out) == 6 and {o["id"] for o in out if o["type"] == "private"} == {near, far}
    assert [o["cost_min"] for o in out] == sorted(o["cost_min"] for o in out)


# ---------------------------------------------------------------- senzorul locului privat
def _sensor_of(m, spot):
    return m._spot(spot)["sensor_id"]


def test_each_spot_gets_a_unique_sensor():
    m, host, _, spot = setup()
    other = m.create_spot(host, "Garaj vecin", "Str. Test 3", 46.77, 23.59, "garaj", 3,
                          [{"days": [0], "start": "08:00", "end": "12:00"}], now=monday(6))["id"]
    a, b = _sensor_of(m, spot), _sensor_of(m, other)
    assert a >= 900_001 and b == a + 1
    assert set(m.enrollments()) == {(a, spot), (b, other)}
    assert m.sensor_health(spot, now=monday(7))["healthy"] is False          # încă nicio citire


def test_sensor_checks_in_and_out_and_measures_lateness():
    m, host, driver, spot = setup(price=6.0)
    sid = _sensor_of(m, spot)
    b = m.book(driver, spot, monday(10), monday(11), now=monday(9))
    assert m.sensor_event(sid, False, monday(9, 50)) is None                  # prima citire: locul e liber
    assert m.sensor_event(sid, True, monday(9, 58)) == "checkin"              # mașina apare, rezervarea pornește singură
    v = m.booking_view(b["id"], driver, now=monday(10))
    assert v["status"] == "active" and v["checkin_src"] == "senzor" and v["checkin_ts"] == monday(9, 58)
    assert m.sensor_event(sid, True, monday(10, 30)) is None                  # heartbeat: nimic nou
    assert m.sensor_event(sid, False, monday(11, 20)) == "checkout"           # pleacă cu 20 min întârziere
    done = m.booking_view(b["id"], driver, now=monday(11, 30))
    assert done["status"] == "completed" and done["checkout_src"] == "senzor" and done["late_min"] == 20
    assert done["late_fee"] == 4.0                                            # 20 min x 6 cr/h x 2
    kinds = [e["kind"] for e in m.spot_events(spot)]
    assert kinds == ["plecare", "sosire"] and "20 min" in m.spot_events(spot)[0]["text"]


def test_manual_checkout_is_refused_while_the_sensor_still_sees_the_car():
    m, _, driver, spot = setup()
    sid = _sensor_of(m, spot)
    b = m.book(driver, spot, monday(10), monday(11), now=monday(9))
    m.sensor_event(sid, False, monday(9, 55))
    m.sensor_event(sid, True, monday(10))
    m.sensor_event(sid, True, monday(10, 29))                                 # heartbeat: senzorul e viu
    with pytest.raises(MarketError) as e:
        m.checkout(driver, b["id"], now=monday(10, 30))
    assert e.value.code == 409 and "Senzorul" in e.value.message
    # senzorul tace de peste 3 minute: aplicația poate încheia manual, ca rezervă
    done = m.checkout(driver, b["id"], now=monday(10, 40))
    assert done["status"] == "completed" and done["checkout_src"] == "manual"


def test_obstructed_sensor_allows_manual_flow_and_alerts_host():
    m, _, driver, spot = setup()
    sid = _sensor_of(m, spot)
    b = m.book(driver, spot, monday(10), monday(11), now=monday(9))
    m.checkin(driver, b["id"], now=monday(10))
    assert m.sensor_event(sid, True, monday(10, 5), obstructed=True) == "obstructed"
    assert m.sensor_health(spot, now=monday(10, 6))["healthy"] is False
    assert m.checkout(driver, b["id"], now=monday(10, 30))["status"] == "completed"
    assert m.spot_events(spot)[0]["kind"] == "senzor_acoperit"


def test_car_without_booking_while_host_is_away_raises_an_alert():
    m, _, _, spot = setup()
    sid = _sensor_of(m, spot)
    m.sensor_event(sid, False, monday(9))
    assert m.sensor_event(sid, True, monday(12)) == "intrusion"               # luni la 12: gazda e plecată
    assert m.spot_events(spot)[0]["kind"] == "ocupat_fara_rezervare"
    m.sensor_event(sid, False, monday(13))
    assert m.sensor_event(sid, True, monday(19)) is None                      # seara: e mașina gazdei, nu e alertă


def test_late_or_unknown_sensor_messages_are_ignored():
    m, _, driver, spot = setup()
    sid = _sensor_of(m, spot)
    assert m.sensor_event(123, True, monday(10)) is None                      # senzor fără loc
    m.book(driver, spot, monday(10), monday(11), now=monday(9))
    m.sensor_event(sid, False, monday(10, 5))
    assert m.sensor_event(sid, True, monday(10)) is None                      # citire mai veche decât ultima
    assert m.sensor_health(spot, now=monday(10, 6))["occupied"] is False
