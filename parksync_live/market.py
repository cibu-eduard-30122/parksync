"""ParkSync Market: conturi, locuri private închiriate pe un orar, rezervări, abonamente, plăți în lei.

Tot ce ține de timp primește `now` explicit (secunde Unix), ca aceeași logică să ruleze atât în backend
(ceas real), cât și în simularea cu mii de utilizatori (ceas simulat).

Reguli:
  - un loc privat are ferestre săptămânale în care proprietarul e plecat (ex. L-V 08:00-17:00)
  - o rezervare trebuie să se termine cu o MARJĂ înainte de sfârșitul ferestrei; marja depinde de
    punctualitatea dovedită a șoferului (vezi trust.py), nu e aceeași pentru toți
  - plata e în lei: suma se blochează pe card (sau din sold) la rezervare și se încasează la plecare; gazda
    primește prețul minus comisionul de 10%, șoferul plătește în plus o taxă de serviciu de 7% (vezi pricing.py)
  - prețul pe oră îl alege gazda într-un interval calculat din tarifele publice; peste 6 ore se plătește cel mult
    prețul a 6 ore (plafon zilnic)
  - abonament: același loc în aceleași zile și ore, plătit la 4 săptămâni, cu reducere; o zi lipsă nu scade scorul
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
from .payments import PaymentError, SimulatedGateway
from .pricing import SCHEMA as PRICING_SCHEMA, Pricing
from .trust import DriverStats, HostStats

TZ = ZoneInfo("Europe/Bucharest")
SIGNUP_CREDITS_C = 10_00           # credit de bun venit: 10 lei în sold (sume în bani: 1 leu = 100)
SUB_WEEKS = 4                      # un abonament se plătește pe 4 săptămâni
SUB_MIN_OCCURRENCES = 4
MIN_PAYOUT_C = 20_00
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
CREATE TABLE IF NOT EXISTS spot_photos (key TEXT PRIMARY KEY, spot_id INTEGER NOT NULL, ord INTEGER NOT NULL,
  w INTEGER NOT NULL, h INTEGER NOT NULL, data BLOB NOT NULL, created REAL NOT NULL);
CREATE INDEX IF NOT EXISTS spot_photos_spot ON spot_photos(spot_id, ord);
CREATE TABLE IF NOT EXISTS subscriptions (id INTEGER PRIMARY KEY, driver_id INTEGER NOT NULL, spot_id INTEGER NOT NULL,
  host_id INTEGER NOT NULL, days TEXT NOT NULL, start_min INTEGER NOT NULL, end_min INTEGER NOT NULL,
  pay_method TEXT NOT NULL, method_id INTEGER, status TEXT NOT NULL, period_start REAL NOT NULL, period_end REAL NOT NULL,
  period_c INTEGER NOT NULL, driver_fee_c INTEGER NOT NULL, created REAL NOT NULL, cancelled_at REAL);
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


PHOTO_MAX = 8                    # poze pe loc
PHOTO_MAX_BYTES = 2_500_000      # după micșorarea din aplicație o poză are ~200-400 KB
PHOTO_MIN_SIDE = 320


def jpeg_clean(data: bytes) -> tuple[bytes, int, int]:
    """Verifică un JPEG și scoate metadatele (EXIF cu coordonatele GPS, XMP, IPTC, comentarii).

    Coordonatele din EXIF ar arăta adresa exactă a locului, pe care aplicația o ascunde până la rezervare.
    Se păstrează doar segmentele necesare desenării (APP0 JFIF, APP2 profil de culoare, APP14 Adobe, tabelele).
    Întoarce (jpeg_curat, lățime, înălțime)."""
    if len(data) < 4 or data[:2] != b"\xff\xd8":
        raise MarketError("Poza trebuie să fie JPEG.")
    out, i, size = bytearray(b"\xff\xd8"), 2, None
    while i < len(data):
        if data[i] != 0xFF:
            raise MarketError("Poza nu se poate citi.")
        while i < len(data) and data[i] == 0xFF:      # octeți de umplutură între segmente
            i += 1
        if i >= len(data):
            break
        m = data[i]
        i += 1
        if m == 0xD9:                                   # sfârșitul imaginii fără date: fișier greșit
            break
        if 0xD0 <= m <= 0xD7 or m == 0x01:
            continue
        if i + 2 > len(data):
            raise MarketError("Poza nu se poate citi.")
        seg_len = int.from_bytes(data[i:i + 2], "big")
        if seg_len < 2 or i + seg_len > len(data):
            raise MarketError("Poza nu se poate citi.")
        seg = data[i - 2:i + seg_len]
        if m in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF) and seg_len >= 7:
            h, w = int.from_bytes(data[i + 3:i + 5], "big"), int.from_bytes(data[i + 5:i + 7], "big")
            size = (w, h)
        if m == 0xDA:
            # pixelii comprimați, până la primul FFD9 (în date, FF apare doar ca FF00 sau FFD0-D7); ce vine după
            # (imagini anexate de unele telefoane, „motion photo”) se aruncă
            end = data.find(b"\xff\xd9", i)
            if end < 0:
                raise MarketError("Poza e incompletă.")
            out += data[i - 2:end + 2]
            break
        if not (0xE0 <= m <= 0xEF and m not in (0xE0, 0xE2, 0xEE)) and m != 0xFE:
            out += seg
        i += seg_len
    if not size:
        raise MarketError("Poza nu se poate citi.")
    w, h = size
    if min(w, h) < PHOTO_MIN_SIDE:
        raise MarketError(f"Poza e prea mică. Folosește una de cel puțin {PHOTO_MIN_SIDE} px pe latura mică.")
    return bytes(out), w, h


class Market:
    def __init__(self, db_path=":memory:", pricing: Pricing | None = None):
        self.db = sqlite3.connect(str(db_path), check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.pricing = pricing or Pricing()
        self.pricing.db = self.db                 # observațiile de preț și căutările stau în aceeași bază
        self.db.executescript(PRICING_SCHEMA)
        self.fees = self.pricing.fees
        self.pay = SimulatedGateway(self.db)
        self._migrate()
        self._fails: dict[str, list[float]] = {}

    def _migrate(self):
        """Baze de date create înainte de senzorii locurilor private: adaugă coloanele și dă fiecărui loc un senzor."""
        for table, col, typ in (("spots", "sensor_id", "INTEGER"), ("bookings", "checkin_src", "TEXT"),
                                ("bookings", "checkout_src", "TEXT"), ("bookings", "driver_fee_c", "INTEGER DEFAULT 0"),
                                ("bookings", "host_fee_c", "INTEGER DEFAULT 0"), ("bookings", "pay_method", "TEXT DEFAULT 'sold'"),
                                ("bookings", "payment_id", "TEXT"), ("bookings", "subscription_id", "INTEGER"),
                                ("spots", "subs", "INTEGER DEFAULT 1"), ("spots", "sub_discount", "REAL DEFAULT 0.4")):
            if col not in {r[1] for r in self.db.execute(f"PRAGMA table_info({table})")}:
                self.db.execute(f"ALTER TABLE {table} ADD COLUMN {col} {typ}")
        self.db.execute("CREATE UNIQUE INDEX IF NOT EXISTS spots_sensor ON spots(sensor_id)")
        for r in self.db.execute("SELECT id FROM spots WHERE sensor_id IS NULL ORDER BY id").fetchall():
            self.db.execute("UPDATE spots SET sensor_id=? WHERE id=?", (self._next_sensor_id(), r["id"]))
        if self.db.execute("PRAGMA user_version").fetchone()[0] < 2:
            # trecerea de la credite la lei: prețurile vechi se aduc în intervalul permis de piață
            for r in self.db.execute("SELECT id, lat, lon, price_c FROM spots").fetchall():
                lo, hi, _ = self.pricing.bounds(r["lat"], r["lon"], self.pricing.typical_time(self.windows_of(r["id"])))
                self.db.execute("UPDATE spots SET price_c=? WHERE id=?", (round(min(hi, max(lo, r["price_c"] / 100)) * 100), r["id"]))
            self.db.execute("PRAGMA user_version=2")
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

    # ------------------------------------------------------------------ sold (lei)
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

    def payout(self, uid: int, now: float | None = None) -> dict:
        """Gazda cere virarea soldului în cont. Simulat: în producție ar fi un transfer Stripe Connect / bancar."""
        now = now or time.time()
        u = self._user(uid)
        if u["wallet_c"] < MIN_PAYOUT_C:
            raise MarketError(f"Poți retrage de la {MIN_PAYOUT_C / 100:.0f} lei în sus.", 409)
        amount = u["wallet_c"]
        self._move(uid, -amount, "virare în cont (simulat)", None, now)
        self.db.execute("INSERT INTO payouts (user_id,amount_c,iban_last4,status,created) VALUES (?,?,?,?,?)",
                        (uid, amount, None, "simulat", now))
        self.db.commit()
        return {"amount": amount / 100, "status": "simulat"}

    # ------------------------------------------------------------------ prețuri și plată
    def quote_c(self, price_h_c: int, minutes: float) -> dict:
        """Costul unei șederi (cu plafonul zilnic), împărțit în taxă șofer, comision gazdă și ce primește gazda."""
        return self.fees.split(self.pricing.charge_c(price_h_c, minutes))

    @staticmethod
    def money(split: dict) -> dict:
        return {k.removesuffix("_c"): v / 100 for k, v in split.items()}

    def _pay_in(self, uid: int, method_id: int | None, amount_c: int, purpose: str, now: float, booking_id: int | None = None,
                authorize: bool = True) -> tuple[str, str | None]:
        """Încasează (sau blochează) o sumă de la șofer: din sold dacă nu alege o metodă, altfel prin procesator.
        Întoarce (metoda, id-ul plății)."""
        if method_id is None:
            bal = self._user(uid)["wallet_c"]
            if bal < amount_c:
                raise MarketError(f"Nu ai destui bani în sold ({bal / 100:.2f} lei din {amount_c / 100:.2f}). "
                                  "Alege un card, Google Pay sau Apple Pay.", 402)
            self._move(uid, -amount_c, purpose, booking_id, now)
            return "sold", None
        try:
            m = self.pay.method(uid, method_id)
            fn = self.pay.authorize if authorize else self.pay.charge
            pid = fn(uid, method_id, amount_c, purpose, now, booking_id)
        except PaymentError as e:
            raise MarketError(e.message, e.code)
        return m["kind"], pid

    def _method_of(self, b) -> int | None:
        if b["pay_method"] == "abonament":
            sub = self.db.execute("SELECT method_id FROM subscriptions WHERE id=?", (b["subscription_id"],)).fetchone()
            return sub["method_id"] if sub else None
        if b["payment_id"]:
            return self.db.execute("SELECT method_id FROM payments WHERE id=?", (b["payment_id"],)).fetchone()[0]
        return None

    def _charge_extra(self, b, amount_c: int, purpose: str, now: float):
        """Plată în plus pe o rezervare existentă (depășire), cu aceeași metodă ca rezervarea."""
        if amount_c <= 0:
            return
        method_id = self._method_of(b)
        if method_id is None:
            self._move(b["driver_id"], -amount_c, purpose, b["id"], now)       # soldul poate intra pe minus: datorie
        else:
            self.pay.charge(b["driver_id"], method_id, amount_c, purpose, now, b["id"])

    def _settle(self, b, driver_pays_c: int, host_gross_c: int, reason: str, now: float):
        """Închide plata unei rezervări: șoferul plătește `driver_pays_c` din suma blocată (restul i se eliberează),
        gazda primește `host_gross_c` minus comision. Rezervările din abonament sunt deja plătite."""
        if b["pay_method"] == "sold":
            back = b["price_c"] + b["driver_fee_c"] - driver_pays_c
            if back > 0:
                self._move(b["driver_id"], back, "restituit în sold", b["id"], now)
        elif b["payment_id"]:
            if driver_pays_c > 0:
                self.pay.capture(b["payment_id"], driver_pays_c, now)
            else:
                self.pay.void(b["payment_id"], now)
        host_fee = round(host_gross_c * self.fees.host)
        if host_gross_c:
            self._move(b["host_id"], host_gross_c - host_fee, reason, b["id"], now)
        self.db.execute("UPDATE bookings SET host_fee_c=? WHERE id=?", (host_fee, b["id"]))

    # ------------------------------------------------------------------ locuri
    def create_spot(self, owner_id: int, title: str, address: str, lat: float, lon: float, kind: str, price: float,
                    windows: list[dict], covered: bool = False, ev: bool = False, min_trust: int = 0,
                    access_notes: str = "", subs: bool = True, sub_discount: float = 0.4, now: float | None = None) -> dict:
        now = now or time.time()
        rows = self._parse_windows(windows)
        self._validate_spot(title, address, lat, lon, kind, price, min_trust, windows, sub_discount)
        # Fiecare loc primește un senzor. În producție, gazda ar scana codul de pe dispozitiv; în prototip îl alocăm noi.
        cur = self.db.execute(
            "INSERT INTO spots (owner_id,title,address,lat,lon,kind,covered,ev,price_c,min_trust,access_notes,created,sensor_id,"
            "subs,sub_discount) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (owner_id, title.strip(), address.strip(), lat, lon, kind, int(covered), int(ev), round(price * 100),
             int(min_trust), access_notes.strip(), now, self._next_sensor_id(), int(subs), float(sub_discount)))
        self.db.executemany("INSERT INTO windows VALUES (?,?,?,?)", [(cur.lastrowid, *r) for r in rows])
        self.db.commit()
        return self.spot_view(cur.lastrowid, viewer=owner_id)

    def update_spot(self, owner_id: int, spot_id: int, **f) -> dict:
        s = self._spot(spot_id)
        if s["owner_id"] != owner_id:
            raise MarketError("Nu e locul tău.", 403)
        merged = {k: f.get(k) if f.get(k) is not None else s[k] for k in ("title", "address", "lat", "lon", "kind", "min_trust")}
        price = f["price"] if f.get("price") is not None else s["price_c"] / 100
        windows = f["windows"] if f.get("windows") is not None else self.windows_of(spot_id)
        sub_discount = f["sub_discount"] if f.get("sub_discount") is not None else s["sub_discount"]
        self._validate_spot(merged["title"], merged["address"], merged["lat"], merged["lon"], merged["kind"], price,
                            merged["min_trust"], windows, sub_discount)
        self.db.execute("UPDATE spots SET subs=?, sub_discount=? WHERE id=?",
                        (int(f["subs"]) if f.get("subs") is not None else s["subs"], float(sub_discount), spot_id))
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

    def _validate_spot(self, title, address, lat, lon, kind, price, min_trust, windows=None, sub_discount=0.4):
        if len(title.strip()) < 3:
            raise MarketError("Dă-i locului un nume scurt (ex. „Curte pe Dorobanților”).")
        if len(address.strip()) < 4:
            raise MarketError("Adaugă adresa locului.")
        if not (46.6 < lat < 46.9 and 23.4 < lon < 23.8):
            raise MarketError("Deocamdată ParkSync funcționează doar în Cluj-Napoca.")
        if kind not in SPOT_KINDS:
            raise MarketError("Tip de loc necunoscut.")
        lo, hi, ref = self.pricing.bounds(lat, lon, self.pricing.typical_time(windows))
        if not (lo - 1e-9 <= price <= hi + 1e-9):
            raise MarketError(f"În zona asta prețul trebuie să fie între {lo:.2f} și {hi:.2f} lei pe oră, ca șoferii să "
                              f"plătească mai puțin decât la {ref['name']}.")
        if not (0 <= float(sub_discount) <= 0.6):
            raise MarketError("Reducerea pentru abonament poate fi între 0 și 60%.")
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

    # ------------------------------------------------------------------ poze
    def photos_of(self, spot_id: int) -> list[dict]:
        return [{"key": r["key"], "url": f"/api/photos/{r['key']}.jpg", "w": r["w"], "h": r["h"]}
                for r in self.db.execute("SELECT key, w, h FROM spot_photos WHERE spot_id=? ORDER BY ord, created", (spot_id,))]

    def cover_of(self, spot_id: int) -> str | None:
        r = self.db.execute("SELECT key FROM spot_photos WHERE spot_id=? ORDER BY ord, created LIMIT 1", (spot_id,)).fetchone()
        return f"/api/photos/{r['key']}.jpg" if r else None

    def _own_spot(self, owner_id: int, spot_id: int):
        s = self._spot(spot_id)
        if s["owner_id"] != owner_id:
            raise MarketError("Locul nu e al tău.", 403)
        return s

    def add_photo(self, owner_id: int, spot_id: int, data: bytes, now: float | None = None) -> dict:
        self._own_spot(owner_id, spot_id)
        if len(data) > PHOTO_MAX_BYTES:
            raise MarketError("Poza e prea mare (maximum 2,5 MB).")
        n = self.db.execute("SELECT COUNT(*) FROM spot_photos WHERE spot_id=?", (spot_id,)).fetchone()[0]
        if n >= PHOTO_MAX:
            raise MarketError(f"Un loc poate avea cel mult {PHOTO_MAX} poze.")
        clean, w, h = jpeg_clean(data)
        key = secrets.token_urlsafe(12)
        self.db.execute("INSERT INTO spot_photos VALUES (?,?,?,?,?,?,?)", (key, spot_id, n, w, h, clean, now or time.time()))
        self.db.commit()
        return {"photos": self.photos_of(spot_id)}

    def remove_photo(self, owner_id: int, spot_id: int, key: str) -> dict:
        self._own_spot(owner_id, spot_id)
        if not self.db.execute("DELETE FROM spot_photos WHERE spot_id=? AND key=?", (spot_id, key)).rowcount:
            raise MarketError("Poza nu există.", 404)
        self._renumber(spot_id, [p["key"] for p in self.photos_of(spot_id)])
        return {"photos": self.photos_of(spot_id)}

    def order_photos(self, owner_id: int, spot_id: int, keys: list[str]) -> dict:
        """Ordinea nouă a pozelor; prima e coperta din listă."""
        self._own_spot(owner_id, spot_id)
        have = [p["key"] for p in self.photos_of(spot_id)]
        if sorted(keys) != sorted(have):
            raise MarketError("Lista de poze nu se potrivește cu pozele locului.")
        self._renumber(spot_id, keys)
        return {"photos": self.photos_of(spot_id)}

    def _renumber(self, spot_id: int, keys: list[str]):
        for i, k in enumerate(keys):
            self.db.execute("UPDATE spot_photos SET ord=? WHERE spot_id=? AND key=?", (i, spot_id, k))
        self.db.commit()

    def photo_data(self, key: str) -> bytes | None:
        r = self.db.execute("SELECT p.data FROM spot_photos p JOIN spots s ON s.id=p.spot_id WHERE p.key=?", (key,)).fetchone()
        return r["data"] if r else None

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
                "subs": bool(s["subs"]), "sub_discount": s["sub_discount"], "day_cap_hours": self.pricing.day_cap_hours,
                "lat": lat, "lon": lon, "exact": full,
                "address": s["address"] if full else self._area(s["address"]),
                "access_notes": s["access_notes"] if full else None,
                "windows": self.windows_of(spot_id),
                "photos": self.photos_of(spot_id),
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
                "SELECT COUNT(*) n, COALESCE(SUM(price_c+late_fee_c-host_fee_c),0) c FROM bookings WHERE spot_id=? "
                "AND status IN ('completed','no_show','skipped')", (r["id"],)).fetchone()
            subs = self.db.execute("SELECT COUNT(*) FROM subscriptions WHERE spot_id=? AND status='active'", (r["id"],)).fetchone()[0]
            nxt = self.db.execute(
                "SELECT b.*, u.name driver_name FROM bookings b JOIN users u ON u.id=b.driver_id "
                "WHERE spot_id=? AND status IN ('confirmed','active') AND end_ts>? ORDER BY start_ts LIMIT 1",
                (r["id"], now - 3600)).fetchone()
            v |= {"completed": st["n"], "earned": st["c"] / 100, "subscribers": subs,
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
             eps: float = trust.EPS_DEFAULT, fixed_buffer_min: int | None = None, method_id: int | None = None) -> dict:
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
        q = self.quote_c(spot["price_c"], dur)
        cur = self.db.execute(
            "INSERT INTO bookings (spot_id,driver_id,host_id,start_ts,end_ts,window_end_ts,buffer_min,status,price_c,created,"
            "driver_fee_c) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (spot_id, driver_id, spot["owner_id"], start_ts, end_ts, wend, buffer, "confirmed", q["subtotal_c"], now,
             q["driver_fee_c"]))
        try:
            kind, pid = self._pay_in(driver_id, method_id, q["total_c"], "rezervare", now, cur.lastrowid)
        except MarketError:
            self.db.rollback()
            raise
        self.db.execute("UPDATE bookings SET pay_method=?, payment_id=? WHERE id=?", (kind, pid, cur.lastrowid))
        _, _, ref = self.pricing.bounds(spot["lat"], spot["lon"])
        self.pricing.record(spot["lat"], spot["lon"], spot["price_c"] / 100, ref["short_h"], booked=True)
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
        if b["pay_method"] == "abonament" and user_id == b["driver_id"]:
            raise MarketError("Ziua face parte dintr-un abonament: dacă nu vii, locul rămâne al tău și scorul nu scade.", 409)
        if user_id == b["host_id"]:
            if b["pay_method"] == "abonament":
                self._move(b["driver_id"], b["price_c"], "zi de abonament anulată de gazdă (restituit)", bid, now)
            else:
                self._settle(b, 0, 0, "", now)
            self.db.execute("UPDATE users SET h_cancel=h_cancel+1 WHERE id=?", (b["host_id"],))
            status = "cancelled_host"
        elif b["start_ts"] - now >= FREE_CANCEL_MIN * 60:
            self._settle(b, 0, 0, "", now)
            status = "cancelled"
        else:
            half = b["price_c"] // 2
            half_fee = round(half * self.fees.driver)
            self._settle(b, half + half_fee, half, "compensație anulare târzie", now)
            self.db.execute("UPDATE bookings SET price_c=?, driver_fee_c=? WHERE id=?", (half, half_fee, bid))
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
        self._settle(b, b["price_c"] + b["driver_fee_c"], b["price_c"], "loc închiriat", now)
        if fee_c:
            self._charge_extra(b, fee_c, f"depășire {late_min:.0f} min", now)
            late_host_fee = round(fee_c * self.fees.host)
            self._move(b["host_id"], fee_c - late_host_fee, "compensație depășire", b["id"], now)
            self.db.execute("UPDATE bookings SET host_fee_c=host_fee_c+? WHERE id=?", (late_host_fee, b["id"]))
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
        spot = self._spot(b["spot_id"])
        old_min, new_min = (b["end_ts"] - b["start_ts"]) / 60, (new_end - b["start_ts"]) / 60
        extra_c = self.pricing.charge_c(spot["price_c"], new_min) - self.pricing.charge_c(spot["price_c"], old_min)
        extra_fee = round(extra_c * self.fees.driver) if b["pay_method"] != "abonament" else 0
        if b["pay_method"] == "sold":
            if self._user(driver_id)["wallet_c"] < extra_c + extra_fee:
                raise MarketError("Nu ai destui bani în sold pentru prelungire.", 402)
            self._move(driver_id, -(extra_c + extra_fee), f"prelungire {extra_min} min", bid, now)
        elif b["pay_method"] == "abonament":
            self._charge_extra(b, extra_c, f"prelungire {extra_min} min", now)
        else:
            # suma blocată pe card se înlocuiește cu una pentru noul total (autorizare nouă, cea veche se eliberează)
            method_id = self._method_of(b)
            self.pay.void(b["payment_id"], now)
            pid = self.pay.authorize(driver_id, method_id, b["price_c"] + b["driver_fee_c"] + extra_c + extra_fee,
                                     "rezervare prelungită", now, bid)
            self.db.execute("UPDATE bookings SET payment_id=? WHERE id=?", (pid, bid))
        self.db.execute("UPDATE bookings SET end_ts=?, price_c=price_c+?, driver_fee_c=driver_fee_c+? WHERE id=?",
                        (new_end, extra_c if b["pay_method"] != "abonament" else 0, extra_fee, bid))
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
            if b["pay_method"] == "abonament":
                # zi de abonament nefolosită: locul a fost ținut, gazda e plătită, scorul șoferului nu scade
                self.db.execute("UPDATE bookings SET status='skipped' WHERE id=?", (b["id"],))
                self._settle(b, 0, b["price_c"], "abonament (zi nefolosită)", now)
                continue
            self.db.execute("UPDATE bookings SET status='no_show' WHERE id=?", (b["id"],))
            self._settle(b, b["price_c"] + b["driver_fee_c"], b["price_c"], "neprezentare (loc ținut liber)", now)
            self.db.execute("UPDATE users SET d_noshow=d_noshow+1 WHERE id=?", (b["driver_id"],))
        renewed = self._renew_subscriptions(now)
        if rows or renewed:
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
        # înainte de încheiere, comisionul gazdei e cel estimat; după, cel reținut efectiv
        host_fee = b["host_fee_c"] if b["status"] not in ACTIVE else round((b["price_c"] + b["late_fee_c"]) * self.fees.host)
        out = {"id": b["id"], "role": role, "status": b["status"], "phase": phase,
               "start_ts": b["start_ts"], "end_ts": b["end_ts"], "leave_by_ts": b["end_ts"],
               "host_returns_ts": b["window_end_ts"], "buffer_min": b["buffer_min"],
               "price": b["price_c"] / 100, "late_fee": b["late_fee_c"] / 100, "late_min": round(b["late_min"]),
               "driver_fee": b["driver_fee_c"] / 100, "total": (b["price_c"] + b["driver_fee_c"]) / 100,
               "host_fee": host_fee / 100, "payout": (b["price_c"] + b["late_fee_c"] - host_fee) / 100,
               "pay_method": b["pay_method"], "subscription_id": b["subscription_id"],
               "checkin_ts": b["checkin_ts"], "checkout_ts": b["checkout_ts"],
               "checkin_src": b["checkin_src"], "checkout_src": b["checkout_src"],
               "sensor": self.sensor_health(s["id"], now) if (b["status"] in ACTIVE or role == "host") else None,
               "can_review": b["status"] == "completed" and not reviewed,
               "can_cancel": b["status"] == "confirmed" and (b["pay_method"] != "abonament" or role == "host"),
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
            out.append({"id": s["id"], "lat": lat, "lon": lon, "price": s["price_c"] / 100, "kind": s["kind"], "subs": bool(s["subs"]),
                        "until_ts": wend, "covered": bool(s["covered"]), "ev": bool(s["ev"])})
        return out

    # ------------------------------------------------------------------ abonamente
    def _sub_occurrences(self, spot, driver, days: list[int], start_min: int, end_min: int,
                         period_start: float) -> tuple[list[tuple[float, float, float, int]], list[str]]:
        """Zilele din perioada de 4 săptămâni în care locul e liber: (început, sfârșit, sfârșitul ferestrei, marjă).
        Zilele ocupate deja sau în afara orarului gazdei sunt sărite și raportate."""
        out, skipped = [], []
        d0 = datetime.fromtimestamp(period_start, TZ).replace(hour=0, minute=0, second=0, microsecond=0)
        for i in range(SUB_WEEKS * 7):
            day = d0 + timedelta(days=i)
            if day.weekday() not in days:
                continue
            a = (day + timedelta(minutes=start_min)).timestamp()
            e = (day + timedelta(minutes=end_min)).timestamp()
            res = self.check_bookable(spot, driver, a, e)
            if isinstance(res, str):
                skipped.append(f"{day:%d.%m}")
                continue
            out.append((a, e, res[0], res[1]))
        return out, skipped

    @staticmethod
    def _hhmm(m: int) -> str:
        return f"{m // 60:02d}:{m % 60:02d}"

    def quote_subscription(self, driver_id: int, spot_id: int, days: list[int], start: str, end: str,
                           now: float | None = None, period_start: float | None = None) -> dict:
        """Prețul unui abonament pe 4 săptămâni: zilele libere × costul zilei (cu plafon), minus reducerea gazdei,
        plafonat la 85% din chiria lunară mediană a unui loc 24/7 (altfel navetistul ar închiria direct)."""
        now = now or time.time()
        spot, driver = self._spot(spot_id), self._user(driver_id)
        if not spot["subs"]:
            raise MarketError("Gazda nu oferă abonamente pentru acest loc.", 409)
        if spot["owner_id"] == driver_id:
            raise MarketError("E locul tău.", 409)
        if period_start is None and self.db.execute("SELECT 1 FROM subscriptions WHERE driver_id=? AND spot_id=? AND status='active'",
                                                    (driver_id, spot_id)).fetchone():
            raise MarketError("Ai deja un abonament activ la acest loc. Îl găsești la Rezervări.", 409)
        try:
            sh, sm = map(int, start.split(":"))
            eh, em = map(int, end.split(":"))
            days = sorted({int(d) for d in days})
        except (ValueError, AttributeError, TypeError):
            raise MarketError("Orar invalid.")
        a, e = sh * 60 + sm, eh * 60 + em
        if not days or any(d < 0 or d > 6 for d in days) or not (0 <= a < e <= 1440) or e - a < 60:
            raise MarketError("Alege cel puțin o zi și cel puțin o oră pe zi.")
        if period_start is None:
            # perioada începe mâine, ca prima zi să nu fie deja pe jumătate trecută
            period_start = (datetime.fromtimestamp(now, TZ).replace(hour=0, minute=0, second=0, microsecond=0)
                            + timedelta(days=1)).timestamp()
        occ, skipped = self._sub_occurrences(spot, driver, days, a, e, period_start)
        if len(occ) < SUB_MIN_OCCURRENCES:
            raise MarketError("Locul nu e liber în suficiente zile din următoarele 4 săptămâni pentru acest orar."
                              + (f" Indisponibil: {', '.join(skipped[:6])}." if skipped else ""), 409)
        per_day_c = self.pricing.charge_c(spot["price_c"], e - a)
        gross_c = per_day_c * len(occ)
        discounted = round(gross_c * (1 - spot["sub_discount"]))
        # plafonul e pentru o lună întreagă de zile lucrătoare; cu mai puține zile, scade proporțional
        cap = round(self.pricing.monthly_cap_c() * min(1.0, len(occ) / 20))
        subtotal = min(discounted, cap)
        split = self.fees.split(subtotal)
        return {"spot_id": spot_id, "days": days, "start": start, "end": end, "occurrences": len(occ), "skipped": skipped,
                "first_ts": occ[0][0], "period_start": period_start, "period_end": period_start + SUB_WEEKS * 7 * 86400,
                "per_day": per_day_c / 100, "gross": gross_c / 100, "discount": spot["sub_discount"],
                "capped": subtotal < discounted, "cap": cap / 100, **self.money(split),
                "vs_hourly": round(gross_c * (1 + self.fees.driver)) / 100}

    def subscribe(self, driver_id: int, spot_id: int, days: list[int], start: str, end: str, method_id: int | None = None,
                  now: float | None = None) -> dict:
        now = now or time.time()
        if not self._user(driver_id)["plate"]:
            raise MarketError("Adaugă numărul de înmatriculare în profil, ca gazda să-ți recunoască mașina.")
        q = self.quote_subscription(driver_id, spot_id, days, start, end, now)
        spot = self._spot(spot_id)
        sh, sm = map(int, start.split(":"))
        eh, em = map(int, end.split(":"))
        cur = self.db.execute(
            "INSERT INTO subscriptions (driver_id,spot_id,host_id,days,start_min,end_min,pay_method,method_id,status,"
            "period_start,period_end,period_c,driver_fee_c,created) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (driver_id, spot_id, spot["owner_id"], ",".join(map(str, q["days"])), sh * 60 + sm, eh * 60 + em,
             "sold", method_id, "active", q["period_start"], q["period_end"], round(q["subtotal"] * 100),
             round(q["driver_fee"] * 100), now))
        sid = cur.lastrowid
        try:
            kind, pid = self._pay_in(driver_id, method_id, round(q["total"] * 100), "abonament (4 săptămâni)", now,
                                     authorize=False)
        except MarketError:
            self.db.rollback()
            raise
        self.db.execute("UPDATE subscriptions SET pay_method=? WHERE id=?", (kind, sid))
        if pid:
            self.db.execute("UPDATE payments SET subscription_id=? WHERE id=?", (sid, pid))
        self._create_sub_bookings(sid, now)
        self.db.commit()
        return self.subscription_view(sid, driver_id, now)

    def _create_sub_bookings(self, sid: int, now: float) -> int:
        sub = self.db.execute("SELECT * FROM subscriptions WHERE id=?", (sid,)).fetchone()
        spot, driver = self._spot(sub["spot_id"]), self._user(sub["driver_id"])
        days = [int(x) for x in sub["days"].split(",")]
        occ, _ = self._sub_occurrences(spot, driver, days, sub["start_min"], sub["end_min"], sub["period_start"])
        if not occ:
            return 0
        share = sub["period_c"] // len(occ)
        rest = sub["period_c"] - share * len(occ)
        for i, (a, e, wend, buffer) in enumerate(occ):
            self.db.execute(
                "INSERT INTO bookings (spot_id,driver_id,host_id,start_ts,end_ts,window_end_ts,buffer_min,status,price_c,created,"
                "driver_fee_c,pay_method,subscription_id) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (spot["id"], driver["id"], spot["owner_id"], a, e, wend, buffer, "confirmed",
                 share + (rest if i == 0 else 0), now, 0, "abonament", sid))
        return len(occ)

    def _renew_subscriptions(self, now: float) -> int:
        """Abonamentele active a căror perioadă s-a terminat se reînnoiesc: preț nou, plată nouă, zile noi rezervate."""
        n = 0
        for sub in self.db.execute("SELECT * FROM subscriptions WHERE status='active' AND period_end<=?", (now,)).fetchall():
            days = [int(x) for x in sub["days"].split(",")]
            try:
                q = self.quote_subscription(sub["driver_id"], sub["spot_id"], days, self._hhmm(sub["start_min"]),
                                            self._hhmm(sub["end_min"]), now, period_start=sub["period_end"])
                _, pid = self._pay_in(sub["driver_id"], sub["method_id"], round(q["total"] * 100), "abonament (reînnoire)",
                                      now, authorize=False)
            except MarketError:
                self.db.execute("UPDATE subscriptions SET status='ended' WHERE id=?", (sub["id"],))
                continue
            if pid:
                self.db.execute("UPDATE payments SET subscription_id=? WHERE id=?", (sub["id"], pid))
            self.db.execute("UPDATE subscriptions SET period_start=?, period_end=?, period_c=?, driver_fee_c=? WHERE id=?",
                            (q["period_start"], q["period_end"], round(q["subtotal"] * 100), round(q["driver_fee"] * 100), sub["id"]))
            self._create_sub_bookings(sub["id"], now)
            n += 1
        return n

    def cancel_subscription(self, driver_id: int, sid: int, now: float | None = None) -> dict:
        """Oprește reînnoirea. Zilele deja plătite din perioada curentă rămân rezervate."""
        now = now or time.time()
        sub = self.db.execute("SELECT * FROM subscriptions WHERE id=?", (sid,)).fetchone()
        if not sub or sub["driver_id"] != driver_id:
            raise MarketError("Abonament inexistent.", 404)
        if sub["status"] != "active":
            raise MarketError("Abonamentul nu mai e activ.", 409)
        self.db.execute("UPDATE subscriptions SET status='cancelled', cancelled_at=? WHERE id=?", (now, sid))
        self.db.commit()
        return self.subscription_view(sid, driver_id, now)

    def subscription_view(self, sid: int, viewer: int, now: float | None = None) -> dict:
        now = now or time.time()
        sub = self.db.execute("SELECT * FROM subscriptions WHERE id=?", (sid,)).fetchone()
        if not sub or viewer not in (sub["driver_id"], sub["host_id"]):
            raise MarketError("Abonament inexistent.", 404)
        s = self._spot(sub["spot_id"])
        role = "driver" if viewer == sub["driver_id"] else "host"
        other = self._user(sub["host_id"] if role == "driver" else sub["driver_id"])
        nxt = self.db.execute("SELECT id, start_ts FROM bookings WHERE subscription_id=? AND status IN ('confirmed','active') "
                              "AND end_ts>? ORDER BY start_ts LIMIT 1", (sid, now)).fetchone()
        left = self.db.execute("SELECT COUNT(*) FROM bookings WHERE subscription_id=? AND status IN ('confirmed','active') "
                               "AND end_ts>?", (sid, now)).fetchone()[0]
        host_fee = round(sub["period_c"] * self.fees.host)
        return {"id": sid, "role": role, "status": sub["status"], "days": [int(x) for x in sub["days"].split(",")],
                "start": self._hhmm(sub["start_min"]), "end": self._hhmm(sub["end_min"]),
                "period_start": sub["period_start"], "period_end": sub["period_end"], "renews": sub["status"] == "active",
                "price": sub["period_c"] / 100, "driver_fee": sub["driver_fee_c"] / 100,
                "total": (sub["period_c"] + sub["driver_fee_c"]) / 100, "payout": (sub["period_c"] - host_fee) / 100,
                "pay_method": sub["pay_method"], "next_booking_id": nxt["id"] if nxt else None,
                "next_ts": nxt["start_ts"] if nxt else None, "days_left": left,
                "spot": {"id": s["id"], "title": s["title"], "address": s["address"], "kind": s["kind"],
                         "lat": s["lat"], "lon": s["lon"]},
                "other": {"id": other["id"], "name": other["name"]},
                "plate": other["plate"] if role == "host" else None}

    def my_subscriptions(self, uid: int, now: float | None = None) -> dict:
        now = now or time.time()
        rows = self.db.execute("SELECT id FROM subscriptions WHERE (driver_id=? OR host_id=?) AND "
                               "(status='active' OR period_end>?) ORDER BY created DESC", (uid, uid, now)).fetchall()
        views = [self.subscription_view(r["id"], uid, now) for r in rows]
        return {"as_driver": [v for v in views if v["role"] == "driver"], "as_host": [v for v in views if v["role"] == "host"]}

    # ------------------------------------------------------------------ cifrele platformei
    def platform_stats(self) -> dict:
        b = self.db.execute("SELECT COUNT(*) n, COALESCE(SUM(price_c),0) gmv, COALESCE(SUM(driver_fee_c),0) df, "
                            "COALESCE(SUM(host_fee_c),0) hf FROM bookings WHERE status IN ('completed','no_show','skipped') "
                            "AND pay_method!='abonament'").fetchone()
        s = self.db.execute("SELECT COUNT(*) n, COALESCE(SUM(period_c),0) p, COALESCE(SUM(driver_fee_c),0) df FROM subscriptions "
                            "WHERE status='active'").fetchone()
        return {"bookings": b["n"], "gmv": b["gmv"] / 100, "revenue": (b["df"] + b["hf"]) / 100,
                "active_subscriptions": s["n"], "subscriptions_gmv": s["p"] / 100,
                "subscriptions_revenue": round(s["df"] + s["p"] * self.fees.host) / 100}
