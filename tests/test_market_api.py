"""Teste end-to-end pentru API-ul pieței: flux complet prin HTTP, pe o bază de date temporară cu date demo."""
import secrets
import time

import pytest
from fastapi.testclient import TestClient

from parksync_live.backend import create_app
from parksync_live.common import SimClock


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    app = create_app(SimClock(time.time(), 8, 60), "127.0.0.1:1", demo=True,
                     market_db=tmp_path_factory.mktemp("m") / "market.db")
    return TestClient(app)          # fără lifespan: nu pornim clientul MQTT


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def test_demo_seed_and_demo_login(client):
    r = client.post("/api/auth/demo")
    assert r.status_code == 200
    u = r.json()["user"]
    assert u["name"] == "Alex Demo" and u["wallet"] > 0 and u["trust"]["completed"] >= 6
    assert len(client.get("/api/spots/mine", headers=bearer(r.json()["token"])).json()) == 1


def test_auth_is_required_and_errors_are_readable(client):
    assert client.get("/api/me").status_code == 401
    assert client.get("/api/me", headers=bearer("token-fals")).status_code == 401
    r = client.post("/api/auth/register", json={"name": "A", "email": "x", "password": "scurt"})
    assert r.status_code == 400 and "error" in r.json()


def test_full_flow_register_match_book_checkin_checkout_review(client):
    pw = secrets.token_urlsafe(12)                       # parolă de test generată, nu scrisă nicăieri
    email = f"test-{secrets.token_hex(4)}@test.local"
    r = client.post("/api/auth/register", json={"name": "Test Șofer", "email": email, "password": pw, "plate": "cj 77 tst"})
    assert r.status_code == 200
    h = bearer(r.json()["token"])
    assert r.json()["user"]["plate"] == "CJ77TST"
    assert client.post("/api/auth/login", json={"email": email, "password": pw}).status_code == 200
    assert client.post("/api/auth/login", json={"email": email, "password": pw + "x"}).status_code == 401

    places = client.get("/api/places", params={"q": "piata unirii"}).json()        # căutare fără diacritice
    assert places and places[0]["name"] == "Piața Unirii"

    # Căutăm în mai multe intervale până găsim un loc privat rezervabil (depinde de ora la care rulează testul).
    found = None
    for lead_h in (0.1, 2, 6, 12, 18, 24, 30, 36, 42, 48):
        start = time.time() + lead_h * 3600
        m = client.post("/api/match", headers=h, json={"lat": places[0]["lat"], "lon": places[0]["lon"], "start_ts": start,
                                                       "duration_min": 60, "max_walk_min": 25}).json()
        priv = [o for o in m["options"] if o["type"] == "private"]
        if priv:
            found = (m, priv[0])
            break
    assert found, "niciun loc privat rezervabil în următoarele 48 h"
    m, opt = found
    assert m["your_buffer_min"] == 40 and opt["reasons"][0] == "Loc garantat" and m["options"][0]["badge"]
    assert [o["cost_min"] for o in m["options"]] == sorted(o["cost_min"] for o in m["options"])

    spot = client.get(f"/api/spots/{opt['id']}", headers=h, params={"start_ts": m["start_ts"], "duration_min": 60}).json()
    assert spot["quote"]["ok"] and not spot["exact"] and spot["access_notes"] is None

    card = client.post("/api/me/methods", headers=h, json={"kind": "card", "brand": "visa"}).json()
    assert card["label"] == "Visa •••• 4242" and card["default"]
    b = client.post("/api/bookings", headers=h, json={"spot_id": opt["id"], "start_ts": m["start_ts"], "duration_min": 60,
                                                      "method_id": card["id"]})
    assert b.status_code == 200, b.text
    bid = b.json()["id"]
    assert b.json()["spot"]["access_notes"]                                         # după rezervare se văd instrucțiunile
    again = client.post("/api/bookings", headers=h, json={"spot_id": opt["id"], "start_ts": m["start_ts"], "duration_min": 60})
    assert again.status_code == 409
    mine = client.get("/api/bookings", headers=h).json()
    assert mine["as_driver"][0]["id"] == bid and mine["as_driver"][0]["status"] == "confirmed"
    assert b.json()["pay_method"] == "card" and b.json()["total"] == round(b.json()["price"] * 1.07, 2)
    assert client.get("/api/me/payments", headers=h).json()[0]["status"] == "authorized"

    if m["start_ts"] - time.time() < 500:                                            # doar dacă rezervarea începe acum
        assert client.post(f"/api/bookings/{bid}/checkin", headers=h).json()["status"] == "active"
        done = client.post(f"/api/bookings/{bid}/checkout", headers=h).json()
        assert done["status"] == "completed" and done["can_review"]
        assert client.post(f"/api/bookings/{bid}/review", headers=h, json={"stars": 5, "comment": "ok"}).status_code == 200
    else:
        c = client.post(f"/api/bookings/{bid}/cancel", headers=h).json()
        assert c["status"] == "cancelled"
        assert client.get("/api/me/payments", headers=h).json()[0]["status"] == "voided"


def test_host_flow_create_and_edit_spot(client):
    r = client.post("/api/auth/register", json={"name": "Test Gazdă", "email": f"g-{secrets.token_hex(4)}@test.local",
                                                "password": secrets.token_urlsafe(12)})
    h = bearer(r.json()["token"])
    body = {"title": "Curte test", "address": "Str. Republicii 12", "lat": 46.7650, "lon": 23.5920, "kind": "curte", "price": 4,
            "windows": [{"days": [0, 1, 2, 3, 4], "start": "08:00", "end": "17:00"}], "access_notes": "Poarta albă"}
    s = client.post("/api/spots", headers=h, json=body)
    assert s.status_code == 200 and s.json()["mine"] and s.json()["exact"]
    sid = s.json()["id"]
    bad = client.post("/api/spots", headers=h, json={**body, "windows": []})
    assert bad.status_code == 400 and "interval" in bad.json()["error"]
    rng = client.get("/api/pricing/range", headers=h, params={"lat": 46.7650, "lon": 23.5920}).json()
    assert rng["min"] <= rng["recommended"] <= rng["max"] and rng["why"]
    too_much = client.patch(f"/api/spots/{sid}", headers=h, json={"price": rng["max"] + 1})
    assert too_much.status_code == 400 and "lei pe oră" in too_much.json()["error"]
    p = client.patch(f"/api/spots/{sid}", headers=h, json={"price": rng["min"], "windows": [{"days": [5, 6], "start": "10:00", "end": "20:00"}]})
    assert p.json()["price"] == rng["min"] and p.json()["windows"][0]["days"] == [5, 6]
    other = client.post("/api/auth/demo").json()["token"]
    assert client.patch(f"/api/spots/{sid}", headers=bearer(other), json={"price": 1}).status_code == 403
    public = client.get(f"/api/spots/{sid}").json()                                  # vizitator neautentificat
    assert public["address"] == "Str. Republicii" and not public["quote"]["ok"]
    assert client.patch("/api/me", headers=h, json={"plate": "CJ 05 GZD", "verify": ["email", "plate"]}).json()["verified"]["plate"]


def test_subscription_over_http(client):
    r = client.post("/api/auth/register", json={"name": "Navetist", "email": f"n-{secrets.token_hex(4)}@test.local",
                                                "password": secrets.token_urlsafe(12), "plate": "CJ 10 NAV"})
    h = bearer(r.json()["token"])
    g = client.post("/api/auth/register", json={"name": "Gazdă abonamente", "email": f"ga-{secrets.token_hex(4)}@test.local",
                                                "password": secrets.token_urlsafe(12)})
    hg = bearer(g.json()["token"])
    spot = client.post("/api/spots", headers=hg, json={
        "title": "Curte navetiști", "address": "Str. Napoca 5", "lat": 46.7700, "lon": 23.5880, "kind": "curte", "price": 4,
        "windows": [{"days": [0, 1, 2, 3, 4], "start": "07:00", "end": "19:00"}]}).json()
    q = client.post("/api/subscriptions/quote", headers=h, json={"spot_id": spot["id"], "days": [0, 1, 2, 3, 4],
                                                                 "start": "08:00", "end": "17:00"})
    assert q.status_code == 200, q.text
    assert q.json()["occurrences"] >= 16 and q.json()["total"] < q.json()["vs_hourly"]
    gp = client.post("/api/me/methods", headers=h, json={"kind": "google_pay"}).json()
    s = client.post("/api/subscriptions", headers=h, json={"spot_id": spot["id"], "days": [0, 1, 2, 3, 4], "start": "08:00",
                                                           "end": "17:00", "method_id": gp["id"]})
    assert s.status_code == 200, s.text
    assert s.json()["pay_method"] == "google_pay"
    mine = client.get("/api/subscriptions", headers=h).json()
    assert mine["as_driver"][0]["id"] == s.json()["id"]
    assert client.get("/api/subscriptions", headers=hg).json()["as_host"][0]["plate"] == "CJ10NAV"
    c = client.post(f"/api/subscriptions/{s.json()['id']}/cancel", headers=h).json()
    assert c["status"] == "cancelled" and c["days_left"] >= 16
