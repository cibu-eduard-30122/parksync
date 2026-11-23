"""ParkSync Market: conturi, locuri private împrumutate pe un orar, rezervări, portofel de credite.

Tot ce ține de timp primește `now` explicit (secunde Unix), ca aceeași logică să ruleze atât în backend
(ceas real), cât și în simularea cu mii de utilizatori (ceas simulat).

Reguli:
  - un loc privat are ferestre săptămânale în care proprietarul e plecat (ex. L-V 08:00-17:00)
  - o rezervare trebuie să se termine cu o MARJĂ înainte de sfârșitul ferestrei; marja depinde de
    punctualitatea dovedită a șoferului (vezi trust.py), nu e aceeași pentru toți
  - plata se face în credite: se blochează la rezervare, ajung la gazdă la plecare
  - anulare gratuită până la 30 min înainte; după aceea gazda primește jumătate
  - neprezentare (fără check-in în 30 min): gazda primește tot, șoferul pierde din scor
  - întârziere la plecare: taxă dublă pe minutele depășite + efect asupra scorului și a marjei viitoare
  - adresa exactă și instrucțiunile de acces se văd doar după rezervare
  - fiecare loc are un senzor ultrasonic propriu: sosirea și plecarea se detectează automat (vezi sensor_event),
    deci întârzierea se măsoară de senzor, nu se declară de șofer. Butoanele din aplicație rămân doar ca rezervă
    pentru când senzorul nu răspunde.
"""
from __future__ import annotations
import hashlib, hmac, math, re, secrets, sqlite3, time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from . import trust
from .trust import DriverStats, HostStats

TZ = ZoneInfo("Europe/Bucharest")
SIGNUP_CREDITS_C = 30_00           # 30 de credite la înscriere (1 credit = 100 de unități)
TURNOVER_MIN = 10                  # pauză între două rezervări pe același loc
MIN_DURATION_MIN, MAX_DURATION_MIN = 30, 12 * 60
FREE_CANCEL_MIN = 30
NOSHOW_AFTER_MIN = 30
CHECKIN_EARLY_MIN = 10
LATE_FEE_FACTOR = 2.0
SESSION_DAYS = 30
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")
SPOT_KINDS = ("curte", "garaj", "bloc", "subteran", "firma")
ACTIVE = ("confirmed", "active")
PRIVATE_SENSOR_BASE = 900_001      # ID-urile senzorilor locurilor private (cei publici sunt sub 900 000)
SENSOR_STALE_S = 180               # un senzor privat trimite heartbeat la 60 s; după 3 minute fără mesaj e „tăcut”

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE, pw_salt BLOB, pw_hash BLOB,
  plate TEXT, phone TEXT, created REAL NOT NULL, wallet_c INTEGER NOT NULL DEFAULT 0,
  v_email INTEGER DEFAULT 0, v_phone INTEGER DEFAULT 0, v_plate INTEGER DEFAULT 0,
  d_done INTEGER DEFAULT 0, d_late INTEGER DEFAULT 0, d_late_min REAL DEFAULT 0, d_noshow INTEGER DEFAULT 0,
  d_cancel_late INTEGER DEFAULT 0, d_rating_sum REAL DEFAULT 0, d_rating_n INTEGER DEFAULT 0,
  h_done INTEGER DEFAULT 0, h_cancel INTEGER DEFAULT 0, h_rating_sum REAL DEFAULT 0, h_rating_n INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS sessions (token_hash BLOB PRIMARY KEY, user_id INTEGER NOT NULL, expires REAL NOT NULL);
CREATE TABLE IF NOT EXISTS spots (
  id INTEGER PRIMARY KEY, owner_id INTEGER NOT NULL, title TEXT NOT NULL, address TEXT NOT NULL,
  lat REAL NOT NULL, lon REAL NOT NULL, kind TEXT NOT NULL, covered INTEGER DEFAULT 0, ev INTEGER DEFAULT 0,
  price_c INTEGER NOT NULL, min_trust INTEGER DEFAULT 0, access_notes TEXT DEFAULT '', active INTEGER DEFAULT 1,
  created REAL NOT NULL, sensor_id INTEGER);
CREATE INDEX IF NOT EXISTS spots_geo ON spots(lat, lon);
CREATE TABLE IF NOT EXISTS windows (spot_id INTEGER NOT NULL, weekday INTEGER NOT NULL, start_min INTEGER NOT NULL,
  end_min INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS windows_spot ON windows(spot_id, weekday);
CREATE TABLE IF NOT EXISTS bookings (
  id INTEGER PRIMARY KEY, spot_id INTEGER NOT NULL, driver_id INTEGER NOT NULL, host_id INTEGER NOT NULL,
  start_ts REAL NOT NULL, end_ts REAL NOT NULL, window_end_ts REAL NOT NULL, buffer_min INTEGER NOT NULL,
  status TEXT NOT NULL, price_c INTEGER NOT NULL, late_fee_c INTEGER DEFAULT 0, late_min REAL DEFAULT 0,
  checkin_ts REAL, checkout_ts REAL, created REAL NOT NULL, checkin_src TEXT, checkout_src TEXT);
CREATE INDEX IF NOT EXISTS bookings_spot ON bookings(spot_id, start_ts);
CREATE INDEX IF NOT EXISTS bookings_driver ON bookings(driver_id, start_ts);
CREATE TABLE IF NOT EXISTS reviews (booking_id INTEGER NOT NULL, from_id INTEGER NOT NULL, to_id INTEGER NOT NULL,
  role TEXT NOT NULL, stars INTEGER NOT NULL, comment TEXT DEFAULT '', created REAL NOT NULL,
  PRIMARY KEY (booking_id, from_id));
CREATE TABLE IF NOT EXISTS ledger (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, amount_c INTEGER NOT NULL,
  reason TEXT NOT NULL, booking_id INTEGER, ts REAL NOT NULL);
CREATE TABLE IF NOT EXISTS sensor_state (sensor_id INTEGER PRIMARY KEY, spot_id INTEGER NOT NULL, occupied INTEGER NOT NULL,
  obstructed INTEGER NOT NULL DEFAULT 0, last_ts REAL NOT NULL, last_change_ts REAL NOT NULL);
CREATE TABLE IF NOT EXISTS spot_events (id INTEGER PRIMARY KEY, spot_id INTEGER NOT NULL, booking_id INTEGER, kind TEXT NOT NULL,
  ts REAL NOT NULL, text TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS spot_events_spot ON spot_events(spot_id, ts);
"""


class MarketError(Exception):
    """Eroare de validare / regulă de business, cu mesaj afișabil utilizatorului."""

    def __init__(self, message: str, code: int = 400):
        super().__init__(message)
        self.message, self.code = message, code


def haversine_m(lat1, lon1, lat2, lon2):
    r = 6_371_000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _hash_pw(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2 ** 14, r=8, p=1, dklen=32)


def fuzz(lat: float, lon: float, spot_id: int) -> tuple[float, float]:
    """Poziție aproximativă (deplasată determinist cu ~60-90 m) pentru cine nu are încă rezervare."""
    h = hashlib.sha256(f"parksync-fuzz-{spot_id}".encode()).digest()
    ang, r = h[0] / 255 * 2 * math.pi, 60 + h[1] / 255 * 30
    return (round(lat + r * math.cos(ang) / 110_540, 5),
            round(lon + r * math.sin(ang) / (111_320 * math.cos(math.radians(lat))), 5))


class Market:
    def __init__(self, db_path=":memory:"):
        self.db = sqlite3.connect(str(db_path), check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self._migrate()
        self._fails: dict[str, list[float]] = {}

    def _migrate(self):
        """Baze de date create înainte de senzorii locurilor private: adaugă coloanele și dă fiecărui loc un senzor."""
        for table, col, typ in (("spots", "sensor_id", "INTEGER"), ("bookings", "checkin_src", "TEXT"),
                                ("bookings", "checkout_src", "TEXT")):
            if col not in {r[1] for r in self.db.execute(f"PRAGMA table_info({table})")}:
                self.db.execute(f"ALTER TABLE {table} ADD COLUMN {col} {typ}")
        self.db.execute("CREATE UNIQUE INDEX IF NOT EXISTS spots_sensor ON spots(sensor_id)")
        for r in self.db.execute("SELECT id FROM spots WHERE sensor_id IS NULL ORDER BY id").fetchall():
            self.db.execute("UPDATE spots SET sensor_id=? WHERE id=?", (self._next_sensor_id(), r["id"]))
        self.db.commit()

    def _next_sensor_id(self) -> int:
        top = self.db.execute("SELECT MAX(sensor_id) FROM spots").fetchone()[0]
        return max(PRIVATE_SENSOR_BASE, (top or 0) + 1)

    # ------------------------------------------------------------------ conturi
    def register(self, name: str, email: str, password: str | None, plate: str = "", now: float | None = None) -> dict:
        now = now or time.time()
        name, email, plate = name.strip(), email.strip().lower(), plate.strip().upper().replace(" ", "")
        if len(name) < 2:
            raise MarketError("Scrie-ți numele (minimum 2 caractere).")
        if not EMAIL_RE.match(email):
            raise MarketError("Adresa de email nu pare validă.")
        if password is not None and len(password) < 8:
            raise MarketError("Parola trebuie să aibă cel puțin 8 caractere.")
        if self.db.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone():
            raise MarketError("Există deja un cont cu acest email.", 409)
        salt = secrets.token_bytes(16)
        # password=None -> cont fără parolă (conturi demo/simulate): nu se poate face login cu el, doar sesiune directă
        pw = _hash_pw(password, salt) if password is not None else None
        cur = self.db.execute(
            "INSERT INTO users (name,email,pw_salt,pw_hash,plate,created,wallet_c,v_plate) VALUES (?,?,?,?,?,?,?,?)",
            (name, email, salt, pw, plate, now, SIGNUP_CREDITS_C, 0))
        self._ledger(cur.lastrowid, SIGNUP_CREDITS_C, "bonus la înscriere", None, now)
        self.db.commit()
        return self.user_public(cur.lastrowid, private=True)

    def login(self, email: str, password: str, now: float | None = None) -> str:
        now = now or time.time()
        email = email.strip().lower()
        fails = [t for t in self._fails.get(email, []) if now - t < 300]
        if len(fails) >= 5:
            raise MarketError("Prea multe încercări. Încearcă din nou peste câteva minute.", 429)
        row = self.db.execute("SELECT id,pw_salt,pw_hash FROM users WHERE email=?", (email,)).fetchone()
        ok = bool(row and row["pw_hash"]) and hmac.compare_digest(_hash_pw(password, row["pw_salt"]), row["pw_hash"])
        if not ok:
            self._fails[email] = fails + [now]
            raise MarketError("Email sau parolă greșită.", 401)
        self._fails.pop(email, None)
        return self.new_session(row["id"], now)

    def new_session(self, user_id: int, now: float | None = None) -> str:
        now = now or time.time()
        token = secrets.token_urlsafe(32)
        self.db.execute("INSERT INTO sessions VALUES (?,?,?)",
                        (hashlib.sha256(token.encode()).digest(), user_id, now + SESSION_DAYS * 86400))
        self.db.commit()
        return token

    def user_for_token(self, token: str, now: float | None = None) -> int | None:
        now = now or time.time()
        row = self.db.execute("SELECT user_id FROM sessions WHERE token_hash=? AND expires>?",
                              (hashlib.sha256(token.encode()).digest(), now)).fetchone()
        return row["user_id"] if row else None

    def logout(self, token: str):
        self.db.execute("DELETE FROM sessions WHERE token_hash=?", (hashlib.sha256(token.encode()).digest(),))
        self.db.commit()

    def update_user(self, uid: int, name: str | None = None, plate: str | None = None, phone: str | None = None,
                    verify: list[str] | None = None) -> dict:
        if name is not None:
            if len(name.strip()) < 2:
                raise MarketError("Numele e prea scurt.")
            self.db.execute("UPDATE users SET name=? WHERE id=?", (name.strip(), uid))
        if plate is not None:
            self.db.execute("UPDATE users SET plate=?, v_plate=0 WHERE id=?", (plate.strip().upper().replace(" ", ""), uid))
        if phone is not None:
            self.db.execute("UPDATE users SET phone=?, v_phone=0 WHERE id=?", (phone.strip(), uid))
        for v in verify or []:
            # În prototip verificarea e simulată (un singur pas). În producție: cod pe email/SMS, talon auto.
            if v in ("email", "phone", "plate"):
                u = self._user(uid)
                if v == "email" or u[v]:
                    self.db.execute(f"UPDATE users SET v_{v}=1 WHERE id=?", (uid,))
                else:
                    raise MarketError("Completează întâi câmpul pe care vrei să-l verifici.")
        self.db.commit()
        return self.user_public(uid, private=True)

    def _user(self, uid: int) -> sqlite3.Row:
        row = self.db.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        if not row:
            raise MarketError("Utilizator inexistent.", 404)
        return row

    @staticmethod
    def driver_stats(u) -> DriverStats:
        return DriverStats(u["d_done"], u["d_late"], u["d_late_min"], u["d_noshow"], u["d_cancel_late"],
                           u["d_rating_sum"], u["d_rating_n"], u["v_email"] + u["v_phone"] + u["v_plate"])

    @staticmethod
    def host_stats(u) -> HostStats:
        return HostStats(u["h_done"], u["h_cancel"], u["h_rating_sum"], u["h_rating_n"],
                         u["v_email"] + u["v_phone"] + u["v_plate"])

    def user_public(self, uid: int, private: bool = False) -> dict:
        u = self._user(uid)
        ds, hs = self.driver_stats(u), self.host_stats(u)
        out = {"id": u["id"], "name": u["name"], "member_since": u["created"],
               "driver_score": trust.driver_score(ds), "driver_level": trust.level(trust.driver_score(ds)),
               "host_score": trust.host_score(hs),
               "host_rating": round(u["h_rating_sum"] / u["h_rating_n"], 2) if u["h_rating_n"] else None,
               "host_rating_n": u["h_rating_n"], "hosted": u["h_done"], "trips": u["d_done"],
               "verified": {"email": bool(u["v_email"]), "phone": bool(u["v_phone"]), "plate": bool(u["v_plate"])}}
        if private:
            out |= {"email": u["email"], "plate": u["plate"] or "", "phone": u["phone"] or "",
                    "wallet": u["wallet_c"] / 100, "trust": trust.driver_breakdown(ds)}
        return out

    # ------------------------------------------------------------------ portofel
    def _ledger(self, uid: int, amount_c: int, reason: str, booking_id: int | None, now: float):
        self.db.execute("INSERT INTO ledger (user_id,amount_c,reason,booking_id,ts) VALUES (?,?,?,?,?)",
                        (uid, amount_c, reason, booking_id, now))

    def _move(self, uid: int, amount_c: int, reason: str, booking_id: int | None, now: float):
        if amount_c:
            self.db.execute("UPDATE users SET wallet_c=wallet_c+? WHERE id=?", (amount_c, uid))
            self._ledger(uid, amount_c, reason, booking_id, now)

    def wallet_history(self, uid: int, limit: int = 30) -> list[dict]:
        return [{"amount": r["amount_c"] / 100, "reason": r["reason"], "ts": r["ts"], "booking_id": r["booking_id"]}
                for r in self.db.execute("SELECT * FROM ledger WHERE user_id=? ORDER BY id DESC LIMIT ?", (uid, limit))]

    # ------------------------------------------------------------------ locuri
    def create_spot(self, owner_id: int, title: str, address: str, lat: float, lon: float, kind: str, price: float,
                    windows: list[dict], covered: bool = False, ev: bool = False, min_trust: int = 0,
                    access_notes: str = "", now: float | None = None) -> dict:
        now = now or time.time()
        self._validate_spot(title, address, lat, lon, kind, price, min_trust)
        rows = self._parse_windows(windows)
        # Fiecare loc primește un senzor. În producție, gazda ar scana codul de pe dispozitiv; în prototip îl alocăm noi.
        cur = self.db.execute(
            "INSERT INTO spots (owner_id,title,address,lat,lon,kind,covered,ev,price_c,min_trust,access_notes,created,sensor_id) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (owner_id, title.strip(), address.strip(), lat, lon, kind, int(covered), int(ev), round(price * 100),
             int(min_trust), access_notes.strip(), now, self._next_sensor_id()))
        self.db.executemany("INSERT INTO windows VALUES (?,?,?,?)", [(cur.lastrowid, *r) for r in rows])
        self.db.commit()
        return self.spot_view(cur.lastrowid, viewer=owner_id)

    def update_spot(self, owner_id: int, spot_id: int, **f) -> dict:
        s = self._spot(spot_id)
        if s["owner_id"] != owner_id:
            raise MarketError("Nu e locul tău.", 403)
        merged = {k: f.get(k) if f.get(k) is not None else s[k] for k in ("title", "address", "lat", "lon", "kind", "min_trust")}
        price = f["price"] if f.get("price") is not None else s["price_c"] / 100
        self._validate_spot(merged["title"], merged["address"], merged["lat"], merged["lon"], merged["kind"], price,
                            merged["min_trust"])
        self.db.execute(
            "UPDATE spots SET title=?,address=?,lat=?,lon=?,kind=?,min_trust=?,price_c=?,covered=?,ev=?,access_notes=?,active=? WHERE id=?",
            (merged["title"].strip(), merged["address"].strip(), merged["lat"], merged["lon"], merged["kind"],
             int(merged["min_trust"]), round(price * 100),
             int(f["covered"]) if f.get("covered") is not None else s["covered"],
             int(f["ev"]) if f.get("ev") is not None else s["ev"],
             f["access_notes"].strip() if f.get("access_notes") is not None else s["access_notes"],
             int(f["active"]) if f.get("active") is not None else s["active"], spot_id))
        if f.get("windows") is not None:
            rows = self._parse_windows(f["windows"])
            self.db.execute("DELETE FROM windows WHERE spot_id=?", (spot_id,))
            self.db.executemany("INSERT INTO windows VALUES (?,?,?,?)", [(spot_id, *r) for r in rows])
        self.db.commit()
        return self.spot_view(spot_id, viewer=owner_id)

    @staticmethod
    def _validate_spot(title, address, lat, lon, kind, price, min_trust):
        if len(title.strip()) < 3:
            raise MarketError("Dă-i locului un nume scurt (ex. „Curte pe Dorobanților”).")
        if len(address.strip()) < 4:
            raise MarketError("Adaugă adresa locului.")
        if not (46.6 < lat < 46.9 and 23.4 < lon < 23.8):
            raise MarketError("Deocamdată ParkSync funcționează doar în Cluj-Napoca.")
        if kind not in SPOT_KINDS:
            raise MarketError("Tip de loc necunoscut.")
        if not (0 <= price <= 50):
            raise MarketError("Prețul trebuie să fie între 0 și 50 de credite pe oră.")
        if not (0 <= int(min_trust) <= 90):
            raise MarketError("Scorul minim cerut trebuie să fie între 0 și 90.")

    @staticmethod
    def _parse_windows(windows: list[dict]) -> list[tuple[int, int, int]]:
        """[{days:[0..6], start:'08:00', end:'17:00'}] -> rânduri (zi, minut început, minut sfârșit). 0 = luni."""
        rows = []
        for w in windows or []:
            try:
                sh, sm = map(int, w["start"].split(":"))
                eh, em = map(int, w["end"].split(":"))
                a, b = sh * 60 + sm, eh * 60 + em
                days = sorted({int(d) for d in w["days"]})
            except (KeyError, ValueError, TypeError, AttributeError):
                raise MarketError("Orar invalid.")
            if not days or any(d < 0 or d > 6 for d in days) or not (0 <= a < b <= 1440) or b - a < 60:
                raise MarketError("Fiecare interval trebuie să aibă cel puțin o oră, în aceeași zi.")
            rows += [(d, a, b) for d in days]
        if not rows:
            raise MarketError("Adaugă cel puțin un interval în care locul e liber.")
        by_day: dict[int, list[tuple[int, int]]] = {}
        for d, a, b in rows:
            if any(a < y and x < b for x, y in by_day.get(d, [])):
                raise MarketError("Două intervale din aceeași zi se suprapun.")
            by_day.setdefault(d, []).append((a, b))
        return rows

    def _spot(self, spot_id: int) -> sqlite3.Row:
        s = self.db.execute("SELECT * FROM spots WHERE id=?", (spot_id,)).fetchone()
        if not s:
            raise MarketError("Loc inexistent.", 404)
        return s

    def windows_of(self, spot_id: int) -> list[dict]:
        """Orarul grupat pentru afișare: intervalele identice din mai multe zile devin un singur rând."""
        groups: dict[tuple[int, int], list[int]] = {}
        for r in self.db.execute("SELECT weekday,start_min,end_min FROM windows WHERE spot_id=? ORDER BY weekday", (spot_id,)):
            groups.setdefault((r["start_min"], r["end_min"]), []).append(r["weekday"])
        return [{"days": d, "start": f"{a // 60:02d}:{a % 60:02d}", "end": f"{b // 60:02d}:{b % 60:02d}"}
                for (a, b), d in sorted(groups.items(), key=lambda x: (x[1][0], x[0]))]

    def spot_view(self, spot_id: int, viewer: int | None = None, now: float | None = None) -> dict:
        s = self._spot(spot_id)
        now = now or time.time()
        owner = self.user_public(s["owner_id"])
        full = viewer == s["owner_id"] or bool(viewer and self.db.execute(
            "SELECT 1 FROM bookings WHERE spot_id=? AND driver_id=? AND status IN ('confirmed','active') AND end_ts>?",
            (spot_id, viewer, now - 3600)).fetchone())
        lat, lon = (s["lat"], s["lon"]) if full else fuzz(s["lat"], s["lon"], spot_id)
        return {"id": s["id"], "title": s["title"], "kind": s["kind"], "covered": bool(s["covered"]), "ev": bool(s["ev"]),
                "price": s["price_c"] / 100, "min_trust": s["min_trust"], "active": bool(s["active"]),
                "lat": lat, "lon": lon, "exact": full,
                "address": s["address"] if full else self._area(s["address"]),
                "access_notes": s["access_notes"] if full else None,
                "windows": self.windows_of(spot_id),
                "host": {k: owner[k] for k in ("id", "name", "host_score", "host_rating", "host_rating_n", "hosted", "verified", "member_since")},
                "mine": viewer == s["owner_id"]}

    @staticmethod
    def _area(address: str) -> str:
        """Strada fără număr: destul ca să te orientezi, nu destul ca să găsești locul fără rezervare."""
        return re.sub(r"\s*(nr\.?\s*)?\d+[A-Za-z]?(\s*[-/]\s*\d+[A-Za-z]?)?\s*$", "", address.split(",")[0]).strip() or "Cluj-Napoca"

    def my_spots(self, owner_id: int, now: float | None = None) -> list[dict]:
        now = now or time.time()
        out = []
        for r in self.db.execute("SELECT id FROM spots WHERE owner_id=? ORDER BY id", (owner_id,)):
            v = self.spot_view(r["id"], viewer=owner_id, now=now)
            st = self.db.execute(
                "SELECT COUNT(*) n, COALESCE(SUM(price_c+late_fee_c),0) c FROM bookings WHERE spot_id=? AND status='completed'",
                (r["id"],)).fetchone()
            nxt = self.db.execute(
                "SELECT b.*, u.name driver_name FROM bookings b JOIN users u ON u.id=b.driver_id "
                "WHERE spot_id=? AND status IN ('confirmed','active') AND end_ts>? ORDER BY start_ts LIMIT 1",
                (r["id"], now - 3600)).fetchone()
            v |= {"completed": st["n"], "earned": st["c"] / 100,
                  "next_booking": self.booking_view(nxt["id"], owner_id, now) if nxt else None,
                  "sensor": self.sensor_health(r["id"], now), "events": self.spot_events(r["id"], 4)}
            out.append(v)
        return out

    # ------------------------------------------------------------------ disponibilitate
    def window_end(self, spot_id: int, start_ts: float, end_ts: float) -> float | None:
        """Sfârșitul ferestrei care acoperă [start, end] (timp Unix), sau None dacă niciuna nu acoperă."""
        a = datetime.fromtimestamp(start_ts, TZ)
        b = datetime.fromtimestamp(end_ts, TZ)
        if a.date() != b.date():
            return None
        am, bm = a.hour * 60 + a.minute, b.hour * 60 + b.minute + (1 if b.second else 0)
        row = self.db.execute("SELECT end_min FROM windows WHERE spot_id=? AND weekday=? AND start_min<=? AND end_min>=?",
                              (spot_id, a.weekday(), am, bm)).fetchone()
        if not row:
            return None
        midnight = a.replace(hour=0, minute=0, second=0, microsecond=0)
        return (midnight + timedelta(minutes=row["end_min"])).timestamp()

    def next_busy(self, spot_id: int, after_ts: float) -> float | None:
        r = self.db.execute("SELECT MIN(start_ts) m FROM bookings WHERE spot_id=? AND status IN ('confirmed','active') AND start_ts>=?",
                            (spot_id, after_ts)).fetchone()
        return r["m"]

    def conflict(self, spot_id: int, start_ts: float, end_ts: float) -> bool:
        gap = TURNOVER_MIN * 60
        return bool(self.db.execute(
            "SELECT 1 FROM bookings WHERE spot_id=? AND status IN ('confirmed','active') AND start_ts<? AND end_ts>?",
            (spot_id, end_ts + gap, start_ts - gap)).fetchone())

    def check_bookable(self, spot, driver, start_ts: float, end_ts: float, eps: float = trust.EPS_DEFAULT,
                       fixed_buffer_min: int | None = None) -> tuple[float, int] | str:
        """Întoarce (sfârșitul ferestrei, marja aplicată) dacă se poate rezerva, altfel motivul refuzului."""
        ds = self.driver_stats(driver)
        if spot["owner_id"] == driver["id"]:
            return "E locul tău."
        if not spot["active"]:
            return "Locul nu mai e disponibil."
        if trust.driver_score(ds) < spot["min_trust"]:
            return f"Gazda cere un scor de încredere de cel puțin {spot['min_trust']}."
        buffer = fixed_buffer_min if fixed_buffer_min is not None else trust.required_buffer_min(ds, eps)
        wend = self.window_end(spot["id"], start_ts, end_ts + buffer * 60)
        if wend is None:
            wend_plain = self.window_end(spot["id"], start_ts, end_ts)
            if wend_plain is not None:
                latest = datetime.fromtimestamp(wend_plain - buffer * 60, TZ)
                return f"Cu marja ta de {buffer} min, poți rămâne aici cel mult până la {latest:%H:%M}."
            return "Locul nu e liber în tot intervalul cerut."
        if self.conflict(spot["id"], start_ts, end_ts):
            return "Altcineva a rezervat deja o parte din interval."
        return wend, buffer

    # ------------------------------------------------------------------ rezervări
    def book(self, driver_id: int, spot_id: int, start_ts: float, end_ts: float, now: float | None = None,
             eps: float = trust.EPS_DEFAULT, fixed_buffer_min: int | None = None) -> dict:
        now = now or time.time()
        spot, driver = self._spot(spot_id), self._user(driver_id)
        dur = (end_ts - start_ts) / 60
        if start_ts < now - 300:
            raise MarketError("Ora de început a trecut deja.")
        if not (MIN_DURATION_MIN <= dur <= MAX_DURATION_MIN):
            raise MarketError("O rezervare durează între 30 de minute și 12 ore.")
        if not driver["plate"]:
            raise MarketError("Adaugă numărul de înmatriculare în profil, ca gazda să-ți recunoască mașina.")
        res = self.check_bookable(spot, driver, start_ts, end_ts, eps, fixed_buffer_min)
        if isinstance(res, str):
            raise MarketError(res, 409)
        wend, buffer = res
        if self.db.execute("SELECT 1 FROM bookings WHERE driver_id=? AND status IN ('confirmed','active') AND start_ts<? AND end_ts>?",
                           (driver_id, end_ts, start_ts)).fetchone():
            raise MarketError("Ai deja o rezervare în acest interval.", 409)
        price_c = round(spot["price_c"] * dur / 60)
        if driver["wallet_c"] < price_c:
            raise MarketError(f"Nu ai destule credite ({driver['wallet_c'] / 100:.0f} din {price_c / 100:.0f}). "
                              "Câștigi credite împrumutându-ți locul.", 402)
        cur = self.db.execute(
            "INSERT INTO bookings (spot_id,driver_id,host_id,start_ts,end_ts,window_end_ts,buffer_min,status,price_c,created) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            (spot_id, driver_id, spot["owner_id"], start_ts, end_ts, wend, buffer, "confirmed", price_c, now))
        self._move(driver_id, -price_c, "rezervare (blocat)", cur.lastrowid, now)
        self.db.commit()
        return self.booking_view(cur.lastrowid, driver_id, now)

    def _booking(self, bid: int) -> sqlite3.Row:
        b = self.db.execute("SELECT * FROM bookings WHERE id=?", (bid,)).fetchone()
        if not b:
            raise MarketError("Rezervare inexistentă.", 404)
        return b

    def cancel(self, user_id: int, bid: int, now: float | None = None) -> dict:
        now = now or time.time()
        b = self._booking(bid)
        if user_id not in (b["driver_id"], b["host_id"]):
            raise MarketError("Nu e rezervarea ta.", 403)
        if b["status"] != "confirmed":
            raise MarketError("Rezervarea nu mai poate fi anulată.", 409)
        if user_id == b["host_id"]:
            self._move(b["driver_id"], b["price_c"], "anulată de gazdă (restituit)", bid, now)
            self.db.execute("UPDATE users SET h_cancel=h_cancel+1 WHERE id=?", (b["host_id"],))
            status = "cancelled_host"
        elif b["start_ts"] - now >= FREE_CANCEL_MIN * 60:
            self._move(b["driver_id"], b["price_c"], "anulare gratuită (restituit)", bid, now)
            status = "cancelled"
        else:
            half = b["price_c"] // 2
            self._move(b["driver_id"], b["price_c"] - half, "anulare târzie (restituit jumătate)", bid, now)
            self._move(b["host_id"], half, "compensație anulare târzie", bid, now)
            self.db.execute("UPDATE users SET d_cancel_late=d_cancel_late+1 WHERE id=?", (b["driver_id"],))
            status = "cancelled"
        self.db.execute("UPDATE bookings SET status=? WHERE id=?", (status, bid))
        self.db.commit()
        return self.booking_view(bid, user_id, now)

    def checkin(self, driver_id: int, bid: int, now: float | None = None) -> dict:
        now = now or time.time()
        b = self._booking(bid)
        if b["driver_id"] != driver_id:
            raise MarketError("Nu e rezervarea ta.", 403)
        if b["status"] != "confirmed":
            raise MarketError("Rezervarea nu e în starea potrivită pentru sosire.", 409)
        if now < b["start_ts"] - CHECKIN_EARLY_MIN * 60:
            raise MarketError(f"Poți ajunge cu cel mult {CHECKIN_EARLY_MIN} minute mai devreme.")
        if now > b["end_ts"]:
            raise MarketError("Intervalul rezervat s-a încheiat.", 409)
        self._activate(b, now, "manual")
        self.db.commit()
        return self.booking_view(bid, driver_id, now)

    def _activate(self, b, ts: float, src: str):
        self.db.execute("UPDATE bookings SET status='active', checkin_ts=?, checkin_src=? WHERE id=?", (ts, src, b["id"]))

    def checkout(self, driver_id: int, bid: int, now: float | None = None) -> dict:
        now = now or time.time()
        b = self._booking(bid)
        if b["driver_id"] != driver_id:
            raise MarketError("Nu e rezervarea ta.", 403)
        if b["status"] != "active":
            raise MarketError("Nu ești parcat pe această rezervare.", 409)
        health = self.sensor_health(b["spot_id"], now)
        if health and health["healthy"] and health["occupied"]:
            # senzorul e sursa de adevăr: nu poți „pleca” din aplicație cât mașina e încă pe loc
            raise MarketError("Senzorul locului încă vede o mașină. Rezervarea se încheie singură când pleci; "
                              "dacă tocmai ai plecat, mai așteaptă câteva secunde.", 409)
        self._complete(b, now, "manual")
        self.db.commit()
        return self.booking_view(bid, driver_id, now)

    def _complete(self, b, now: float, src: str = "manual"):
        late_min = max(0.0, (now - b["end_ts"]) / 60)
        is_late = late_min > trust.GRACE_MIN
        spot = self._spot(b["spot_id"])
        fee_c = round(spot["price_c"] * LATE_FEE_FACTOR * late_min / 60) if is_late else 0
        self.db.execute("UPDATE bookings SET status='completed', checkout_ts=?, checkout_src=?, late_min=?, late_fee_c=? WHERE id=?",
                        (now, src, late_min if is_late else 0, fee_c, b["id"]))
        self._move(b["host_id"], b["price_c"], "loc împrumutat", b["id"], now)
        if fee_c:
            self._move(b["driver_id"], -fee_c, f"întârziere {late_min:.0f} min", b["id"], now)
            self._move(b["host_id"], fee_c, "compensație întârziere", b["id"], now)
        self.db.execute("UPDATE users SET d_done=d_done+1, d_late=d_late+?, d_late_min=d_late_min+? WHERE id=?",
                        (int(is_late), late_min if is_late else 0, b["driver_id"]))
        self.db.execute("UPDATE users SET h_done=h_done+1 WHERE id=?", (b["host_id"],))

    def extend(self, driver_id: int, bid: int, extra_min: int, now: float | None = None,
               eps: float = trust.EPS_DEFAULT) -> dict:
        now = now or time.time()
        b = self._booking(bid)
        if b["driver_id"] != driver_id:
            raise MarketError("Nu e rezervarea ta.", 403)
        if b["status"] not in ACTIVE:
            raise MarketError("Rezervarea nu mai poate fi prelungită.", 409)
        if extra_min not in (15, 30, 60, 120):
            raise MarketError("Poți prelungi cu 15, 30, 60 sau 120 de minute.")
        new_end = b["end_ts"] + extra_min * 60
        if new_end + b["buffer_min"] * 60 > b["window_end_ts"]:
            latest = datetime.fromtimestamp(b["window_end_ts"] - b["buffer_min"] * 60, TZ)
            raise MarketError(f"Gazda se întoarce: poți rămâne cel mult până la {latest:%H:%M}.", 409)
        nb = self.next_busy(b["spot_id"], b["end_ts"])
        if nb is not None and new_end + TURNOVER_MIN * 60 > nb:
            raise MarketError("Următoarea rezervare pe acest loc începe prea curând.", 409)
        spot, driver = self._spot(b["spot_id"]), self._user(driver_id)
        extra_c = round(spot["price_c"] * extra_min / 60)
        if driver["wallet_c"] < extra_c:
            raise MarketError("Nu ai destule credite pentru prelungire.", 402)
        self._move(driver_id, -extra_c, f"prelungire {extra_min} min", bid, now)
        self.db.execute("UPDATE bookings SET end_ts=?, price_c=price_c+? WHERE id=?", (new_end, extra_c, bid))
        self.db.commit()
        return self.booking_view(bid, driver_id, now)

    def review(self, from_id: int, bid: int, stars: int, comment: str = "", now: float | None = None) -> dict:
        now = now or time.time()
        b = self._booking(bid)
        if from_id not in (b["driver_id"], b["host_id"]):
            raise MarketError("Nu e rezervarea ta.", 403)
        if b["status"] != "completed":
            raise MarketError("Poți lăsa o recenzie doar după ce rezervarea s-a încheiat.", 409)
        if not (1 <= int(stars) <= 5):
            raise MarketError("Nota trebuie să fie între 1 și 5.")
        as_driver = from_id == b["driver_id"]
        to_id = b["host_id"] if as_driver else b["driver_id"]
        try:
            self.db.execute("INSERT INTO reviews VALUES (?,?,?,?,?,?,?)",
                            (bid, from_id, to_id, "host" if as_driver else "driver", int(stars), comment.strip()[:500], now))
        except sqlite3.IntegrityError:
            raise MarketError("Ai lăsat deja o recenzie pentru această rezervare.", 409)
        col = "h" if as_driver else "d"
        self.db.execute(f"UPDATE users SET {col}_rating_sum={col}_rating_sum+?, {col}_rating_n={col}_rating_n+1 WHERE id=?",
                        (int(stars), to_id))
        self.db.commit()
        return self.booking_view(bid, from_id, now)

    def sweep(self, now: float | None = None) -> int:
        """Marchează neprezentările. Rulat periodic de backend și la fiecare pas al simulării."""
        now = now or time.time()
        rows = self.db.execute("SELECT * FROM bookings WHERE status='confirmed' AND start_ts<?",
                               (now - NOSHOW_AFTER_MIN * 60,)).fetchall()
        for b in rows:
            self.db.execute("UPDATE bookings SET status='no_show' WHERE id=?", (b["id"],))
            self._move(b["host_id"], b["price_c"], "neprezentare (loc ținut liber)", b["id"], now)
            self.db.execute("UPDATE users SET d_noshow=d_noshow+1 WHERE id=?", (b["driver_id"],))
        if rows:
            self.db.commit()
        return len(rows)

    def booking_view(self, bid: int, viewer: int, now: float | None = None) -> dict:
        now = now or time.time()
        b = self._booking(bid)
        s = self._spot(b["spot_id"])
        role = "driver" if viewer == b["driver_id"] else "host"
        other = self.user_public(b["host_id"] if role == "driver" else b["driver_id"])
        reveal = b["status"] in ACTIVE or role == "host"
        lat, lon = (s["lat"], s["lon"]) if reveal else fuzz(s["lat"], s["lon"], s["id"])
        phase = b["status"]
        if b["status"] == "active" and now > b["end_ts"] + trust.GRACE_MIN * 60:
            phase = "overdue"
        reviewed = bool(self.db.execute("SELECT 1 FROM reviews WHERE booking_id=? AND from_id=?", (bid, viewer)).fetchone())
        out = {"id": b["id"], "role": role, "status": b["status"], "phase": phase,
               "start_ts": b["start_ts"], "end_ts": b["end_ts"], "leave_by_ts": b["end_ts"],
               "host_returns_ts": b["window_end_ts"], "buffer_min": b["buffer_min"],
               "price": b["price_c"] / 100, "late_fee": b["late_fee_c"] / 100, "late_min": round(b["late_min"]),
               "checkin_ts": b["checkin_ts"], "checkout_ts": b["checkout_ts"],
               "checkin_src": b["checkin_src"], "checkout_src": b["checkout_src"],
               "sensor": self.sensor_health(s["id"], now) if (b["status"] in ACTIVE or role == "host") else None,
               "can_review": b["status"] == "completed" and not reviewed,
               "can_cancel": b["status"] == "confirmed",
               "free_cancel": b["status"] == "confirmed" and b["start_ts"] - now >= FREE_CANCEL_MIN * 60,
               "spot": {"id": s["id"], "title": s["title"], "kind": s["kind"], "lat": lat, "lon": lon,
                        "address": s["address"] if reveal else self._area(s["address"]),
                        "access_notes": s["access_notes"] if reveal and role == "driver" else None,
                        "price": s["price_c"] / 100},
               "other": {"id": other["id"], "name": other["name"],
                         "score": other["host_score"] if role == "driver" else other["driver_score"],
                         "rating": other["host_rating"] if role == "driver" else None}}
        if role == "host":
            out["plate"] = self._user(b["driver_id"])["plate"]
        return out

    def my_bookings(self, uid: int, now: float | None = None) -> dict:
        now = now or time.time()
        self.sweep(now)
        d = [self.booking_view(r["id"], uid, now) for r in self.db.execute(
            "SELECT id FROM bookings WHERE driver_id=? ORDER BY start_ts DESC LIMIT 60", (uid,))]
        h = [self.booking_view(r["id"], uid, now) for r in self.db.execute(
            "SELECT id FROM bookings WHERE host_id=? ORDER BY start_ts DESC LIMIT 60", (uid,))]
        return {"as_driver": d, "as_host": h}

    # ------------------------------------------------------------------ senzorii locurilor private
    def enrollments(self) -> list[tuple[int, int]]:
        """(senzor, loc) pentru toate locurile: gateway-ul acceptă doar senzori înrolați."""
        return [(r["sensor_id"], r["id"]) for r in self.db.execute("SELECT id, sensor_id FROM spots WHERE sensor_id IS NOT NULL")]

    def sensor_health(self, spot_id: int, now: float | None = None) -> dict | None:
        now = now or time.time()
        s = self._spot(spot_id)
        if s["sensor_id"] is None:
            return None
        st = self.db.execute("SELECT * FROM sensor_state WHERE sensor_id=?", (s["sensor_id"],)).fetchone()
        base = {"id": s["sensor_id"], "label": f"PS-{s['sensor_id']}"}
        if not st:
            return base | {"occupied": None, "obstructed": False, "age_s": None, "healthy": False, "since_ts": None}
        age = now - st["last_ts"]
        return base | {"occupied": bool(st["occupied"]), "obstructed": bool(st["obstructed"]), "age_s": round(max(0.0, age)),
                       "healthy": age <= SENSOR_STALE_S and not st["obstructed"], "since_ts": st["last_change_ts"]}

    def spot_events(self, spot_id: int, limit: int = 5) -> list[dict]:
        return [{"kind": r["kind"], "ts": r["ts"], "text": r["text"], "booking_id": r["booking_id"]}
                for r in self.db.execute("SELECT * FROM spot_events WHERE spot_id=? ORDER BY ts DESC, id DESC LIMIT ?", (spot_id, limit))]

    def _event(self, spot_id: int, kind: str, ts: float, text: str, booking_id: int | None = None):
        self.db.execute("INSERT INTO spot_events (spot_id,booking_id,kind,ts,text) VALUES (?,?,?,?,?)", (spot_id, booking_id, kind, ts, text))

    def sensor_event(self, sensor_id: int, occupied: bool, ts: float, obstructed: bool = False) -> str | None:
        """O citire a senzorului unui loc privat (deja autentificată de gateway). Întoarce ce s-a întâmplat:
        'checkin', 'checkout', 'intrusion', 'obstructed' sau None (heartbeat, fără schimbare).

        - mașină apărută în timpul unei rezervări confirmate (de la 10 min înainte până la sfârșit) -> sosire
        - loc eliberat în timpul unei rezervări active -> plecare, cu întârzierea măsurată de senzor
        - mașină apărută cât gazda e plecată și nu există rezervare -> alertă pentru gazdă
        """
        spot = self.db.execute("SELECT * FROM spots WHERE sensor_id=?", (sensor_id,)).fetchone()
        if not spot:
            return None
        prev = self.db.execute("SELECT * FROM sensor_state WHERE sensor_id=?", (sensor_id,)).fetchone()
        if prev and ts < prev["last_ts"]:
            return None                                   # mesaj vechi, sosit după unul mai nou
        changed = prev is None or bool(prev["occupied"]) != bool(occupied)
        self.db.execute("INSERT OR REPLACE INTO sensor_state VALUES (?,?,?,?,?,?)",
                        (sensor_id, spot["id"], int(occupied), int(obstructed), ts,
                         ts if changed or prev is None else prev["last_change_ts"]))
        result = None
        if obstructed:
            if not (prev and prev["obstructed"]):
                self._event(spot["id"], "senzor_acoperit", ts, "Senzorul pare acoperit (zăpadă sau murdărie). "
                            "Până se curăță, sosirea și plecarea se confirmă din aplicație.")
                result = "obstructed"
        elif changed and occupied:
            b = self.db.execute("SELECT * FROM bookings WHERE spot_id=? AND status='confirmed' AND start_ts-?<=? AND end_ts>=? "
                                "ORDER BY start_ts LIMIT 1", (spot["id"], CHECKIN_EARLY_MIN * 60, ts, ts)).fetchone()
            active = self.db.execute("SELECT 1 FROM bookings WHERE spot_id=? AND status='active'", (spot["id"],)).fetchone()
            if b:
                self._activate(b, ts, "senzor")
                self._event(spot["id"], "sosire", ts, f"{self._user(b['driver_id'])['name']} a parcat (confirmat de senzor).", b["id"])
                result = "checkin"
            elif not active and self.window_end(spot["id"], ts, ts + 60) is not None:
                self._event(spot["id"], "ocupat_fara_rezervare", ts,
                            "Senzorul vede o mașină pe locul tău, deși nu există nicio rezervare acum.")
                result = "intrusion"
        elif changed and not occupied and prev is not None:
            b = self.db.execute("SELECT * FROM bookings WHERE spot_id=? AND status='active' ORDER BY start_ts LIMIT 1",
                                (spot["id"],)).fetchone()
            if b:
                self._complete(b, ts, "senzor")
                late = max(0.0, (ts - b["end_ts"]) / 60)
                self._event(spot["id"], "plecare", ts, f"{self._user(b['driver_id'])['name']} a plecat"
                            + (f", cu {late:.0f} min întârziere." if late > trust.GRACE_MIN else " la timp."), b["id"])
                result = "checkout"
        self.db.commit()
        return result

    # ------------------------------------------------------------------ căutare
    def candidates(self, driver_id: int | None, lat: float, lon: float, radius_m: float, start_ts: float, end_ts: float,
                   eps: float = trust.EPS_DEFAULT, fixed_buffer_min: int | None = None) -> list[dict]:
        """Locurile private rezervabile de acest șofer în intervalul cerut, în raza dată de destinație."""
        dlat = radius_m / 110_540
        dlon = radius_m / (111_320 * math.cos(math.radians(lat)))
        driver = self._user(driver_id) if driver_id else None
        guest = {"id": -1, **{k: 0 for k in ("d_done", "d_late", "d_late_min", "d_noshow", "d_cancel_late",
                                              "d_rating_sum", "d_rating_n", "v_email", "v_phone", "v_plate")}}
        out = []
        for s in self.db.execute("SELECT * FROM spots WHERE active=1 AND lat BETWEEN ? AND ? AND lon BETWEEN ? AND ?",
                                 (lat - dlat, lat + dlat, lon - dlon, lon + dlon)):
            d = haversine_m(lat, lon, s["lat"], s["lon"])
            if d > radius_m:
                continue
            res = self.check_bookable(s, driver or guest, start_ts, end_ts, eps, fixed_buffer_min)
            if isinstance(res, str):
                continue
            wend, buffer = res
            nb = self.next_busy(s["id"], end_ts)
            latest = min(wend - buffer * 60, nb - TURNOVER_MIN * 60) if nb else wend - buffer * 60
            out.append({"spot": s, "dist_m": d, "window_end_ts": wend, "buffer_min": buffer, "latest_end_ts": latest,
                        "host": self._user(s["owner_id"])})
        return out

    def available_now(self, now: float | None = None, min_minutes: int = 60) -> list[dict]:
        """Pentru hartă: locurile private libere acum pentru cel puțin `min_minutes` (poziții aproximative)."""
        now = now or time.time()
        out = []
        for s in self.db.execute("SELECT * FROM spots WHERE active=1"):
            wend = self.window_end(s["id"], now, now + min_minutes * 60)
            if wend is None or self.conflict(s["id"], now, now + min_minutes * 60):
                continue
            lat, lon = fuzz(s["lat"], s["lon"], s["id"])
            out.append({"id": s["id"], "lat": lat, "lon": lon, "price": s["price_c"] / 100, "kind": s["kind"],
                        "until_ts": wend, "covered": bool(s["covered"]), "ev": bool(s["ev"])})
        return out
