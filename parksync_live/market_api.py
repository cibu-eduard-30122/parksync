"""API-ul ParkSync Market (conturi, locuri private, rezervări, potrivire), montat în backend.py.

Autentificare: `Authorization: Bearer <token>`. Tokenul se obține la înregistrare/login și e păstrat pe
server doar ca hash SHA-256. Parolele sunt păstrate ca hash scrypt cu salt per cont.
Endpoint-urile sunt `async` și rulează pe bucla asyncio, deci accesul la SQLite e serializat.
"""
from __future__ import annotations
import base64, binascii, json, math, random, time
from datetime import datetime, timedelta

from fastapi import APIRouter, Header, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

from . import trust
from .common import DATA, T_ENROLL, T_SIM_CAR
from .market import TZ, Market, MarketError, haversine_m
from .matching import rank
from .payments import PaymentError
from .search import PlaceSearch, hood_of  # noqa: F401  (hood_of e folosit și de backend.py)
from parksync_sim.sim import occupancy_target

DEMO_EMAIL = "demo@parksync.local"


class RegisterIn(BaseModel):
    name: str
    email: str
    password: str
    plate: str = ""


class LoginIn(BaseModel):
    email: str
    password: str


class MeIn(BaseModel):
    name: str | None = None
    plate: str | None = None
    phone: str | None = None
    verify: list[str] | None = None


class WindowIn(BaseModel):
    days: list[int]
    start: str
    end: str


class SpotIn(BaseModel):
    title: str
    address: str
    lat: float
    lon: float
    kind: str = "curte"
    price: float = 4
    windows: list[WindowIn]
    covered: bool = False
    ev: bool = False
    min_trust: int = 0
    access_notes: str = ""
    subs: bool = True
    sub_discount: float = Field(0.4, ge=0, le=0.6)


class PhotoIn(BaseModel):
    data: str = Field(max_length=3_500_000)   # JPEG în base64 (~2,5 MB)


class PhotoOrderIn(BaseModel):
    keys: list[str] = Field(max_length=20)


class SpotPatch(BaseModel):
    title: str | None = None
    address: str | None = None
    lat: float | None = None
    lon: float | None = None
    kind: str | None = None
    price: float | None = None
    windows: list[WindowIn] | None = None
    covered: bool | None = None
    ev: bool | None = None
    min_trust: int | None = None
    access_notes: str | None = None
    active: bool | None = None
    subs: bool | None = None
    sub_discount: float | None = Field(None, ge=0, le=0.6)


class MatchIn(BaseModel):
    lat: float
    lon: float
    start_ts: float | None = None
    duration_min: int = Field(120, ge=30, le=720)
    priority: float = Field(0.5, ge=0, le=1)
    max_walk_min: float = Field(12, ge=2, le=30)
    covered: bool = False
    ev: bool = False


class BookIn(BaseModel):
    spot_id: int
    start_ts: float
    duration_min: int = Field(..., ge=30, le=720)
    method_id: int | None = None          # None = din sold


class MethodIn(BaseModel):
    kind: str                             # card | google_pay | apple_pay
    brand: str = "visa"                   # doar pentru cardurile de test


class SubIn(BaseModel):
    spot_id: int
    days: list[int]
    start: str
    end: str
    method_id: int | None = None


class ExtendIn(BaseModel):
    minutes: int


class DemoCarIn(BaseModel):
    booking_id: int
    action: str


class ReviewIn(BaseModel):
    stars: int
    comment: str = ""


def build_router(market: Market, state, demo: bool = True) -> APIRouter:
    r = APIRouter(prefix="/api")
    # Indexul complet (străzi, adrese, toate locurile cu nume) dacă a fost generat; altfel doar lista scurtă de destinații.
    if (DATA / "search_index.json").exists():
        finder = PlaceSearch.load(DATA / "search_index.json")
    else:
        try:
            short = json.loads((DATA / "places.json").read_text(encoding="utf-8"))
        except OSError:
            short = []
        finder = PlaceSearch([{"n": p["name"], "k": p["kind"], "i": 0.8, "lat": p["lat"], "lon": p["lon"]} for p in short], [], {})

    def auth(authorization: str | None, required: bool = True) -> int | None:
        token = authorization[7:] if authorization and authorization.lower().startswith("bearer ") else None
        uid = market.user_for_token(token) if token else None
        if uid is None and required:
            raise MarketError("Autentifică-te ca să continui.", 401)
        return uid

    def public_lots() -> list[dict]:
        return [state.lot_full(k) for k in state.reg_lots]

    def public_occ(lat: float, lon: float, radius_m: float = 700) -> float | None:
        """Ocuparea medie, acum, a parcărilor publice cu senzori din jurul unui punct (None dacă nu e niciuna live)."""
        occ = [1 - l["free"] / l["cap"] for l in public_lots()
               if l.get("live") and l.get("cap") and haversine_m(lat, lon, l["lat"], l["lon"]) <= radius_m]
        return sum(occ) / len(occ) if occ else None

    def supply_near(lat: float, lon: float, radius_m: float = 800) -> int:
        d = radius_m / 110_540
        return market.db.execute("SELECT COUNT(*) FROM spots WHERE active=1 AND lat BETWEEN ? AND ? AND lon BETWEEN ? AND ?",
                                 (lat - d, lat + d, lon - d * 1.45, lon + d * 1.45)).fetchone()[0]

    def drift_for(lead_s: float):
        sim_now = state.clock.now()
        return lambda lot: max(0.0, occupancy_target(lot["zone"], sim_now + lead_s) - occupancy_target(lot["zone"], sim_now))

    # ---- conturi
    @r.post("/auth/register")
    async def register(body: RegisterIn):
        u = market.register(body.name, body.email, body.password, body.plate)
        return {"token": market.new_session(u["id"]), "user": u}

    @r.post("/auth/login")
    async def login(body: LoginIn):
        token = market.login(body.email, body.password)
        return {"token": token, "user": market.user_public(market.user_for_token(token), private=True)}

    @r.post("/auth/demo")
    async def demo_login():
        if not demo:
            raise MarketError("Contul demo e dezactivat pe acest server.", 403)
        row = market.db.execute("SELECT id FROM users WHERE email=?", (DEMO_EMAIL,)).fetchone()
        if not row:
            raise MarketError("Datele demo nu au fost generate.", 503)
        return {"token": market.new_session(row["id"]), "user": market.user_public(row["id"], private=True)}

    @r.post("/auth/logout")
    async def logout(authorization: str | None = Header(None)):
        if authorization and authorization.lower().startswith("bearer "):
            market.logout(authorization[7:])
        return {"ok": True}

    @r.get("/me")
    async def me(authorization: str | None = Header(None)):
        return market.user_public(auth(authorization), private=True)

    @r.patch("/me")
    async def me_patch(body: MeIn, authorization: str | None = Header(None)):
        return market.update_user(auth(authorization), body.name, body.plate, body.phone, body.verify)

    @r.get("/me/wallet")
    async def wallet(authorization: str | None = Header(None)):
        uid = auth(authorization)
        return {"balance": market.user_public(uid, private=True)["wallet"], "history": market.wallet_history(uid)}

    # ---- căutare
    @r.get("/me/methods")
    async def methods(authorization: str | None = Header(None)):
        return market.pay.methods(auth(authorization))

    @r.post("/me/methods")
    async def method_add(body: MethodIn, authorization: str | None = Header(None)):
        return market.pay.add_method(auth(authorization), body.kind, body.brand)

    @r.post("/me/methods/{mid}/default")
    async def method_default(mid: int, authorization: str | None = Header(None)):
        return market.pay.set_default(auth(authorization), mid)

    @r.delete("/me/methods/{mid}")
    async def method_remove(mid: int, authorization: str | None = Header(None)):
        return market.pay.remove_method(auth(authorization), mid)

    @r.get("/me/payments")
    async def payments(authorization: str | None = Header(None)):
        return market.pay.history(auth(authorization))

    @r.post("/me/payout")
    async def payout(authorization: str | None = Header(None)):
        return market.payout(auth(authorization))

    @r.get("/pricing/range")
    async def pricing_range(lat: float, lon: float, authorization: str | None = Header(None)):
        """Intervalul permis și prețul recomandat pentru un loc, cu motivele lui (pentru formularul gazdei)."""
        auth(authorization)
        now = time.time()
        return market.pricing.recommend(lat, lon, public_occ=public_occ(lat, lon), supply=supply_near(lat, lon), now=now)

    @r.get("/platform/stats")
    async def platform_stats():
        return market.platform_stats()

    # ---- abonamente
    @r.post("/subscriptions/quote")
    async def sub_quote(body: SubIn, authorization: str | None = Header(None)):
        return market.quote_subscription(auth(authorization), body.spot_id, body.days, body.start, body.end)

    @r.post("/subscriptions")
    async def sub_create(body: SubIn, authorization: str | None = Header(None)):
        return market.subscribe(auth(authorization), body.spot_id, body.days, body.start, body.end, body.method_id)

    @r.get("/subscriptions")
    async def subs_mine(authorization: str | None = Header(None)):
        return market.my_subscriptions(auth(authorization))

    @r.post("/subscriptions/{sid}/cancel")
    async def sub_cancel(sid: int, authorization: str | None = Header(None)):
        return market.cancel_subscription(auth(authorization), sid)

    @r.get("/places")
    async def search_places(q: str = "", lat: float | None = None, lon: float | None = None, limit: int = 8):
        return finder.search(q, lat, lon, max(1, min(limit, 20)))

    @r.post("/match")
    async def match(body: MatchIn, authorization: str | None = Header(None)):
        uid = auth(authorization, required=False)
        now = time.time()
        start = max(body.start_ts or now, now)
        opts = rank(market, uid, (body.lat, body.lon), start, body.duration_min, public_lots(), body.priority,
                    body.max_walk_min, body.covered, body.ev, drift_for(start - now))
        market.pricing.log_search(body.lat, body.lon, now)
        for o in opts:
            if o["type"] == "private":
                _, _, ref = market.pricing.bounds(o["lat"], o["lon"])
                market.pricing.record(o["lat"], o["lon"], o["price_hour"], ref["short_h"], booked=False)
        market.db.commit()
        buffer = trust.required_buffer_min(market.driver_stats(market._user(uid))) if uid else trust.required_buffer_min(trust.DriverStats())
        return {"start_ts": start, "end_ts": start + body.duration_min * 60, "options": opts, "your_buffer_min": buffer,
                "private_count": sum(o["type"] == "private" for o in opts)}

    @r.get("/market/spots")
    async def market_spots():
        return market.available_now()

    # ---- locuri
    @r.get("/spots/mine")
    async def spots_mine(authorization: str | None = Header(None)):
        return market.my_spots(auth(authorization))

    @r.post("/spots")
    async def spot_create(body: SpotIn, request: Request, authorization: str | None = Header(None)):
        d = body.model_dump()
        spot = market.create_spot(auth(authorization), **d)
        mq = getattr(request.app.state, "mqtt", None)
        sid = market._spot(spot["id"])["sensor_id"]
        if mq is not None and sid is not None:
            # înrolare: de acum gateway-ul acceptă cadrele senzorului acestui loc
            await mq.publish(T_ENROLL.format(sid=sid), json.dumps({"sid": sid, "lot": f"S{spot['id']}", "n": 1, "mount": "sol"}),
                             qos=1, retain=True)
        return spot

    @r.patch("/spots/{spot_id}")
    async def spot_patch(spot_id: int, body: SpotPatch, authorization: str | None = Header(None)):
        return market.update_spot(auth(authorization), spot_id, **body.model_dump())

    # ---- poze (gazda le adaugă din aplicație; oricine le vede)
    @r.post("/spots/{spot_id}/photos")
    async def photo_add(spot_id: int, body: PhotoIn, authorization: str | None = Header(None)):
        raw = body.data.split(",", 1)[1] if body.data.startswith("data:") else body.data
        try:
            data = base64.b64decode(raw, validate=True)
        except (binascii.Error, ValueError):
            raise MarketError("Poza nu se poate citi.")
        return market.add_photo(auth(authorization), spot_id, data)

    @r.delete("/spots/{spot_id}/photos/{key}")
    async def photo_remove(spot_id: int, key: str, authorization: str | None = Header(None)):
        return market.remove_photo(auth(authorization), spot_id, key)

    @r.put("/spots/{spot_id}/photos")
    async def photo_order(spot_id: int, body: PhotoOrderIn, authorization: str | None = Header(None)):
        return market.order_photos(auth(authorization), spot_id, body.keys)

    @r.get("/photos/{name}")
    async def photo_get(name: str):
        data = market.photo_data(name.removesuffix(".jpg"))
        if data is None:
            raise MarketError("Poza nu există.", 404)
        # cheia e aleatorie și o poză nu se schimbă niciodată: se poate păstra în cache oricât
        return Response(data, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=31536000, immutable"})

    @r.get("/spots/{spot_id}")
    async def spot_get(spot_id: int, start_ts: float | None = None, duration_min: int = 120,
                       authorization: str | None = Header(None)):
        uid = auth(authorization, required=False)
        now = time.time()
        v = market.spot_view(spot_id, viewer=uid, now=now)
        start = max(start_ts or now, now)
        end = start + duration_min * 60
        spot = market._spot(spot_id)
        split = market.money(market.quote_c(spot["price_c"], duration_min))
        quote = {"start_ts": start, "end_ts": end, "price": split["subtotal"], "service_fee": split["driver_fee"],
                 "total": split["total"], "capped": duration_min / 60 > market.pricing.day_cap_hours}
        if uid is None:
            quote |= {"ok": False, "reason": "Autentifică-te ca să rezervi."}
        else:
            res = market.check_bookable(spot, market._user(uid), start, end)
            if isinstance(res, str):
                quote |= {"ok": False, "reason": res}
            else:
                quote |= {"ok": True, "host_returns_ts": res[0], "buffer_min": res[1], "latest_end_ts": res[0] - res[1] * 60}
        v["quote"] = quote
        v["reviews"] = [{"stars": x["stars"], "comment": x["comment"], "ts": x["created"], "by": x["name"].split(" ")[0]}
                        for x in market.db.execute(
                            "SELECT r.stars, r.comment, r.created, u.name FROM reviews r JOIN bookings b ON b.id=r.booking_id "
                            "JOIN users u ON u.id=r.from_id WHERE b.spot_id=? AND r.role='host' AND r.comment!='' "
                            "ORDER BY r.created DESC LIMIT 5", (spot_id,))]
        return v

    # ---- rezervări
    @r.post("/bookings")
    async def book(body: BookIn, authorization: str | None = Header(None)):
        return market.book(auth(authorization), body.spot_id, body.start_ts, body.start_ts + body.duration_min * 60,
                           method_id=body.method_id)

    @r.get("/bookings")
    async def bookings(authorization: str | None = Header(None)):
        return market.my_bookings(auth(authorization))

    @r.post("/bookings/{bid}/checkin")
    async def checkin(bid: int, authorization: str | None = Header(None)):
        return market.checkin(auth(authorization), bid)

    @r.post("/bookings/{bid}/checkout")
    async def checkout(bid: int, authorization: str | None = Header(None)):
        return market.checkout(auth(authorization), bid)

    @r.post("/bookings/{bid}/cancel")
    async def cancel(bid: int, authorization: str | None = Header(None)):
        return market.cancel(auth(authorization), bid)

    @r.post("/bookings/{bid}/extend")
    async def extend(bid: int, body: ExtendIn, authorization: str | None = Header(None)):
        return market.extend(auth(authorization), bid, body.minutes)

    @r.post("/demo/car")
    async def demo_car(body: DemoCarIn, request: Request, authorization: str | None = Header(None)):
        """DOAR DEMO: mută mașina simulată pe sau de pe locul unei rezervări. Comanda trece prin aceeași rețea ca un
        senzor real: backend -> MQTT -> nodul senzorului -> radio (UDP) -> gateway -> MQTT -> backend -> piață."""
        if not demo:
            raise MarketError("Simularea e dezactivată pe acest server.", 403)
        uid = auth(authorization)
        b = market._booking(body.booking_id)
        if b["driver_id"] != uid:
            raise MarketError("Nu e rezervarea ta.", 403)
        if b["status"] not in ("confirmed", "active") or body.action not in ("arrive", "leave"):
            raise MarketError("Comanda nu se potrivește cu starea rezervării.", 409)
        sid = market._spot(b["spot_id"])["sensor_id"]
        mq = getattr(request.app.state, "mqtt", None)
        if mq is None or not await mq.publish(T_SIM_CAR.format(sid=sid), body.action, qos=1):
            raise MarketError("Brokerul MQTT nu răspunde; senzorul nu poate primi comanda.", 503)
        return {"ok": True, "sensor": f"PS-{sid}"}

    @r.post("/bookings/{bid}/review")
    async def review(bid: int, body: ReviewIn, authorization: str | None = Header(None)):
        return market.review(auth(authorization), bid, body.stars, body.comment)

    return r


async def market_error_handler(request: Request, exc: MarketError | PaymentError):
    return JSONResponse({"error": exc.message}, status_code=exc.code)


# ---------------------------------------------------------------------------- date demo
FIRST = ["Andrei", "Maria", "Ioana", "Mihai", "Elena", "Radu", "Alexandra", "Vlad", "Diana", "Cristian", "Raluca", "Bogdan",
         "Anca", "Sergiu", "Teodora", "Paul", "Oana", "Tudor", "Irina", "Dragoș", "Bianca", "Călin", "Simona", "Horia",
         "Larisa", "Marius", "Adina", "Ovidiu", "Roxana", "Cosmin"]
LAST = ["Pop", "Mureșan", "Moldovan", "Rus", "Crișan", "Suciu", "Câmpean", "Bota", "Chiș", "Pașca", "Oltean", "Sabău",
        "Morar", "Lazăr", "Todea", "Cîmpian", "Bălan", "Vancea", "Hossu", "Marian"]
KIND_TITLE = {"curte": "Curte", "bloc": "Loc la bloc", "garaj": "Garaj", "subteran": "Loc subteran", "firma": "Parcare de firmă"}
NOTES = {"curte": "Poarta gri se deschide manual. Parchează pe partea dreaptă, lângă gard.",
         "bloc": "Locul e marcat cu numărul apartamentului, în spatele blocului.",
         "garaj": "Ușa garajului se ridică manual; trage de mânerul de jos.",
         "subteran": "Bariera se deschide cu codul primit în aplicație. Locul e la nivelul -1.",
         "firma": "Intrarea e prin spate; portarul are lista cu numerele de înmatriculare."}
COMMENTS = ["Exact cum era descris, am găsit ușor.", "Gazdă punctuală, loc curat.", "Foarte aproape de centru, recomand.",
            "Intrarea e puțin îngustă, dar a fost ok.", "Am prelungit o jumătate de oră fără probleme.", "Totul în regulă."]


def seed_demo(market: Market, n_hosts: int = 160, seed: int = 21, now: float | None = None) -> bool:
    """Populează piața cu gazde, locuri și istoric plauzibil + contul demo. Nu face nimic dacă există deja locuri.
    Conturile generate nu au parolă (nu se poate face login cu ele); contul demo se folosește prin /api/auth/demo."""
    if market.db.execute("SELECT 1 FROM spots LIMIT 1").fetchone():
        # baze de date generate cu o versiune mai veche: titlurile demo foloseau „·” ca separator
        market.db.execute("UPDATE spots SET title = REPLACE(REPLACE(title, 'Locul meu · ', 'Locul meu din '), ' · ', ' în ') "
                          "WHERE title LIKE '% · %'")
        _upgrade_demo(market)
        market.db.commit()
        return False
    now = now or time.time()
    rng = random.Random(seed)
    feats = json.loads((DATA / "parking_lots.geojson").read_text(encoding="utf-8"))["features"]
    private = [f["properties"] for f in feats if not f["properties"]["public"]]
    private.sort(key=lambda p: (p["lat"] - 46.770) ** 2 + ((p["lon"] - 23.5895) * 0.69) ** 2)
    pool = private[:220]
    spot_ids = []
    for i in range(n_hosts):
        p = rng.choice(pool)
        lat, lon = p["lat"] + rng.gauss(0, 0.0005), p["lon"] + rng.gauss(0, 0.0007)
        name = f"{rng.choice(FIRST)} {rng.choice(LAST)[0]}."
        u = market.register(name, f"gazda{i}@seed.parksync.local", None, now=now - rng.uniform(40, 400) * 86400)
        done = rng.choice([0, 0, 2, 5, 9, 14, 22, 40, 65])
        n_r = int(done * rng.uniform(0.4, 0.8))
        stars = sum(rng.choices([5, 4, 3], [0.74, 0.21, 0.05])[0] for _ in range(n_r))
        market.db.execute("UPDATE users SET h_done=?, h_cancel=?, h_rating_sum=?, h_rating_n=?, v_email=1, v_phone=? WHERE id=?",
                          (done, rng.choice([0, 0, 0, 1]) if done > 5 else 0, stars, n_r, int(rng.random() < 0.7), u["id"]))
        kind = rng.choices(["curte", "bloc", "garaj", "subteran", "firma"], [0.34, 0.3, 0.16, 0.12, 0.08])[0]
        q = lambda x: int(round(x / 30) * 30)
        t = rng.random()
        if kind == "firma":
            win = [{"days": [0, 1, 2, 3, 4], "start": "18:00", "end": "23:00"}, {"days": [5, 6], "start": "08:00", "end": "22:00"}]
        elif t < 0.55:
            a = max(390, q(rng.gauss(8 * 60, 35)))
            win = [{"days": [0, 1, 2, 3, 4], "start": f"{a // 60:02d}:{a % 60:02d}",
                    "end": (lambda b: f"{b // 60:02d}:{b % 60:02d}")(min(1260, max(a + 300, q(rng.gauss(17 * 60 + 15, 45)))))}]
        elif t < 0.72:
            win = [{"days": list(range(7)), "start": "07:00", "end": "22:00"}]
        elif t < 0.84:
            win = [{"days": list(range(7)), "start": "00:00", "end": "24:00"}]
        elif t < 0.92:
            win = [{"days": [5, 6], "start": "09:00", "end": "21:00"}, {"days": [4], "start": "17:00", "end": "23:00"}]
        else:
            win = [{"days": list(range(7)), "start": "13:30", "end": "22:30"}]
        hood = hood_of(lat, lon)
        lo, hi, _ = market.pricing.bounds(lat, lon, market.pricing.typical_time(win))
        price = round((lo + (hi - lo) * rng.uniform(0.3, 0.95)) * 2) / 2        # gazdele aleg în intervalul permis
        s = market.create_spot(u["id"], f"{KIND_TITLE[kind]} în {hood}", f"Zona {hood} {rng.randint(1, 60)}, Cluj-Napoca", lat, lon,
                               kind, price, win, covered=kind in ("garaj", "subteran"), ev=rng.random() < 0.08,
                               min_trust=rng.choices([0, 55, 70], [0.72, 0.2, 0.08])[0], access_notes=NOTES[kind],
                               subs=rng.random() < 0.8, sub_discount=rng.choice([0.3, 0.4, 0.4, 0.5]), now=now - 86400 * 20)
        spot_ids.append(s["id"])
    # câțiva șoferi cu istoric, ca recenziile să aibă autori
    drivers = []
    for i in range(24):
        u = market.register(f"{rng.choice(FIRST)} {rng.choice(LAST)[0]}.", f"sofer{i}@seed.parksync.local", None,
                            plate=f"CJ{rng.randint(10, 99)}{''.join(rng.choices('ABCDEFGHJKLMNPRSTVXYZ', k=3))}", now=now - 86400 * 90)
        market.db.execute("UPDATE users SET wallet_c=500000 WHERE id=?", (u["id"],))
        drivers.append(u["id"])
    market.db.commit()
    _seed_history(market, rng, spot_ids, drivers, now)

    demo = market.register("Alex Demo", DEMO_EMAIL, None, plate="CJ10PSY", now=now - 86400 * 45)
    market.db.execute("UPDATE users SET v_email=1, v_plate=1, d_done=6, d_late=1, d_late_min=9, "
                      "d_rating_sum=24, d_rating_n=5 WHERE id=?", (demo["id"],))
    market._move(demo["id"], 4000, "sold demo", None, now - 86400 * 44)   # prin registru, ca soldul să se lege
    market.db.commit()
    market.create_spot(demo["id"], "Locul meu din Zorilor", "Strada Observatorului 34, Cluj-Napoca", 46.7556, 23.5873, "bloc", 2,
                       [{"days": [0, 1, 2, 3, 4], "start": "08:30", "end": "17:30"}], min_trust=55,
                       access_notes="Locul 12, în spatele blocului, lângă centrala termică.", now=now - 86400 * 30)
    _seed_demo_bookings(market, rng, demo["id"], drivers, now)
    _upgrade_demo(market, now)
    market.db.commit()
    return True


def _upgrade_demo(market: Market, now: float | None = None):
    """Contul demo are un card de test, Google Pay și un abonament la un loc din centru (și pe baze mai vechi)."""
    now = now or time.time()
    demo = market.db.execute("SELECT id FROM users WHERE email=?", (DEMO_EMAIL,)).fetchone()
    if not demo or market.pay.methods(demo["id"]):
        return
    card = market.pay.add_method(demo["id"], "card", "visa", now=now)
    market.pay.add_method(demo["id"], "google_pay", now=now)
    spots = market.db.execute(
        "SELECT s.id FROM spots s JOIN windows w ON w.spot_id=s.id WHERE s.subs=1 AND s.min_trust=0 AND s.owner_id!=? "
        "AND w.weekday=0 AND w.start_min<=480 AND w.end_min>=1050 ORDER BY (s.lat-46.7700)*(s.lat-46.7700)+"
        "(s.lon-23.5895)*(s.lon-23.5895)*0.48 LIMIT 8", (demo["id"],)).fetchall()
    for r in spots:
        try:
            market.subscribe(demo["id"], r["id"], [0, 1, 2, 3, 4], "08:00", "16:00", method_id=card["id"], now=now)
            return
        except MarketError:
            continue


def _past_slot(market: Market, spot_id: int, days_ago: int, rng) -> tuple[float, float] | None:
    """Un interval de 1-3 ore dintr-o zi trecută, în interiorul unei ferestre a locului."""
    day = datetime.fromtimestamp(time.time(), TZ).replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=days_ago)
    row = market.db.execute("SELECT start_min, end_min FROM windows WHERE spot_id=? AND weekday=?", (spot_id, day.weekday())).fetchone()
    if not row or row["end_min"] - row["start_min"] < 300:
        return None
    dur = rng.choice([60, 90, 120, 180])
    a = row["start_min"] + rng.randrange(0, max(1, row["end_min"] - row["start_min"] - dur - 120), 15)
    start = (day + timedelta(minutes=a)).timestamp()
    return start, start + dur * 60


def _seed_history(market, rng, spot_ids, drivers, now):
    made = 0
    for _ in range(400):
        if made >= 90:
            break
        sid, did = rng.choice(spot_ids), rng.choice(drivers)
        slot = _past_slot(market, sid, rng.randint(1, 20), rng)
        if not slot or slot[1] > now - 3600:
            continue
        try:
            b = market.book(did, sid, slot[0], slot[1], now=slot[0] - 3600, fixed_buffer_min=10)
        except MarketError:
            continue
        market.checkin(did, b["id"], now=slot[0])
        late = rng.random() < 0.12
        market.checkout(did, b["id"], now=slot[1] + (rng.uniform(6, 30) * 60 if late else -rng.uniform(0, 600)))
        if rng.random() < 0.7:
            market.review(did, b["id"], rng.choices([5, 4, 3], [0.75, 0.2, 0.05])[0], rng.choice(COMMENTS), now=slot[1] + 3600)
        made += 1


def _seed_demo_bookings(market, rng, demo_id, drivers, now):
    """Istoric pentru contul demo: o rezervare primită ca gazdă și una încheiată ca șofer (de evaluat)."""
    spot = market.db.execute("SELECT id FROM spots WHERE owner_id=?", (demo_id,)).fetchone()["id"]
    for days_ago in range(1, 10):
        slot = _past_slot(market, spot, days_ago, rng)
        if slot and slot[1] < now - 3600:
            did = rng.choice(drivers)
            try:
                b = market.book(did, spot, slot[0], slot[1], now=slot[0] - 7200, fixed_buffer_min=10)
            except MarketError:
                continue
            market.checkin(did, b["id"], now=slot[0])
            market.checkout(did, b["id"], now=slot[1] - 120)
            market.review(did, b["id"], 5, "Loc ușor de găsit, mulțumesc!", now=slot[1] + 600)
            break
    for sid in rng.sample([r["id"] for r in market.db.execute("SELECT id FROM spots WHERE owner_id!=? AND min_trust=0", (demo_id,))], 40):
        slot = _past_slot(market, sid, rng.randint(1, 4), rng)
        if slot and slot[1] < now - 1800:
            try:
                b = market.book(demo_id, sid, slot[0], slot[1], now=slot[0] - 3600)
            except MarketError:
                continue
            market.checkin(demo_id, b["id"], now=slot[0])
            market.checkout(demo_id, b["id"], now=slot[1] - 60)
            break
