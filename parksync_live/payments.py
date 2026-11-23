"""Plăți: metodele de plată ale șoferului și un procesator simulat cu aceleași etape ca unul real.

Ciclul unei plăți (ca la Stripe PaymentIntents cu captură manuală):
  authorize  -> banii sunt blocați pe card la rezervare
  capture    -> se încasează suma finală la plecare (poate fi mai mică decât cea blocată)
  void       -> anulare fără încasare (anulare gratuită)
  charge     -> plată separată, fără autorizare prealabilă (taxa de depășire, reînnoirea abonamentului)
  refund     -> restituire după încasare

Serverul nu vede și nu păstrează niciodată date de card. În prototip, o „metodă” e doar o etichetă
(„Visa •••• 4242, de test”, „Google Pay”); cu Stripe ar fi un PaymentMethod id creat de PaymentSheet pe telefon.
Procesatorul simulat nu mută bani reali: păstrează doar starea fiecărei plăți, pentru demo și teste.
"""
from __future__ import annotations
import secrets, sqlite3, time

METHOD_KINDS = {"card": "Card", "google_pay": "Google Pay", "apple_pay": "Apple Pay"}
TEST_CARDS = {"visa": ("Visa", "4242"), "mastercard": ("Mastercard", "4444")}

SCHEMA = """
CREATE TABLE IF NOT EXISTS pay_methods (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, kind TEXT NOT NULL,
  brand TEXT, last4 TEXT, label TEXT NOT NULL, is_default INTEGER NOT NULL DEFAULT 0, removed INTEGER NOT NULL DEFAULT 0,
  created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS payments (id TEXT PRIMARY KEY, user_id INTEGER NOT NULL, method_id INTEGER, booking_id INTEGER,
  subscription_id INTEGER, purpose TEXT NOT NULL, authorized_c INTEGER NOT NULL DEFAULT 0, captured_c INTEGER NOT NULL DEFAULT 0,
  refunded_c INTEGER NOT NULL DEFAULT 0, status TEXT NOT NULL, created REAL NOT NULL, updated REAL NOT NULL);
CREATE INDEX IF NOT EXISTS payments_user ON payments(user_id, created);
CREATE TABLE IF NOT EXISTS payouts (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, amount_c INTEGER NOT NULL,
  iban_last4 TEXT, status TEXT NOT NULL, created REAL NOT NULL);
"""


class PaymentError(Exception):
    def __init__(self, message: str, code: int = 402):
        super().__init__(message)
        self.message, self.code = message, code


class SimulatedGateway:
    """Procesator de plăți simulat. Aceeași interfață ar avea un adaptor Stripe / Netopia."""

    name = "simulat"

    def __init__(self, db: sqlite3.Connection):
        self.db = db
        db.executescript(SCHEMA)

    # ------------------------------------------------------------------ metode de plată
    def add_method(self, user_id: int, kind: str, brand: str = "visa", now: float | None = None) -> dict:
        now = now or time.time()
        if kind not in METHOD_KINDS:
            raise PaymentError("Metodă de plată necunoscută.", 400)
        if kind == "card":
            b, last4 = TEST_CARDS.get(brand, TEST_CARDS["visa"])
            label = f"{b} •••• {last4}"
        else:
            b, last4, label = None, None, METHOD_KINDS[kind]
            if self.db.execute("SELECT 1 FROM pay_methods WHERE user_id=? AND kind=? AND removed=0", (user_id, kind)).fetchone():
                raise PaymentError(f"{label} e deja adăugat.", 409)
        first = not self.db.execute("SELECT 1 FROM pay_methods WHERE user_id=? AND removed=0", (user_id,)).fetchone()
        cur = self.db.execute("INSERT INTO pay_methods (user_id,kind,brand,last4,label,is_default,created) VALUES (?,?,?,?,?,?,?)",
                              (user_id, kind, b, last4, label, int(first), now))
        self.db.commit()
        return self.method(user_id, cur.lastrowid)

    def methods(self, user_id: int) -> list[dict]:
        return [self._view(r) for r in self.db.execute(
            "SELECT * FROM pay_methods WHERE user_id=? AND removed=0 ORDER BY is_default DESC, id", (user_id,))]

    def method(self, user_id: int, method_id: int) -> dict:
        r = self.db.execute("SELECT * FROM pay_methods WHERE id=? AND user_id=? AND removed=0", (method_id, user_id)).fetchone()
        if not r:
            raise PaymentError("Metoda de plată nu mai există.", 404)
        return self._view(r)

    def default_method(self, user_id: int) -> dict | None:
        r = self.db.execute("SELECT * FROM pay_methods WHERE user_id=? AND removed=0 ORDER BY is_default DESC, id LIMIT 1",
                            (user_id,)).fetchone()
        return self._view(r) if r else None

    def set_default(self, user_id: int, method_id: int) -> list[dict]:
        self.method(user_id, method_id)
        self.db.execute("UPDATE pay_methods SET is_default=(id=?) WHERE user_id=?", (method_id, user_id))
        self.db.commit()
        return self.methods(user_id)

    def remove_method(self, user_id: int, method_id: int) -> list[dict]:
        m = self.method(user_id, method_id)
        self.db.execute("UPDATE pay_methods SET removed=1, is_default=0 WHERE id=?", (method_id,))
        if m["default"]:
            nxt = self.db.execute("SELECT id FROM pay_methods WHERE user_id=? AND removed=0 ORDER BY id LIMIT 1", (user_id,)).fetchone()
            if nxt:
                self.db.execute("UPDATE pay_methods SET is_default=1 WHERE id=?", (nxt["id"],))
        self.db.commit()
        return self.methods(user_id)

    @staticmethod
    def _view(r) -> dict:
        return {"id": r["id"], "kind": r["kind"], "brand": r["brand"], "last4": r["last4"], "label": r["label"],
                "default": bool(r["is_default"]), "test": True}

    # ------------------------------------------------------------------ plăți
    def _new(self, user_id: int, method_id: int, purpose: str, auth_c: int, cap_c: int, status: str, now: float,
             booking_id: int | None = None, subscription_id: int | None = None) -> str:
        self.method(user_id, method_id)
        pid = "pay_" + secrets.token_hex(8)
        self.db.execute("INSERT INTO payments VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                        (pid, user_id, method_id, booking_id, subscription_id, purpose, auth_c, cap_c, 0, status, now, now))
        return pid

    def authorize(self, user_id: int, method_id: int, amount_c: int, purpose: str, now: float, booking_id: int | None = None) -> str:
        return self._new(user_id, method_id, purpose, amount_c, 0, "authorized", now, booking_id=booking_id)

    def charge(self, user_id: int, method_id: int, amount_c: int, purpose: str, now: float, booking_id: int | None = None,
               subscription_id: int | None = None) -> str:
        return self._new(user_id, method_id, purpose, amount_c, amount_c, "captured", now, booking_id, subscription_id)

    def _payment(self, pid: str):
        r = self.db.execute("SELECT * FROM payments WHERE id=?", (pid,)).fetchone()
        if not r:
            raise PaymentError("Plată inexistentă.", 404)
        return r

    def capture(self, pid: str, amount_c: int, now: float):
        p = self._payment(pid)
        if p["status"] != "authorized":
            raise PaymentError("Plata nu mai poate fi încasată.", 409)
        if amount_c > p["authorized_c"]:
            raise PaymentError("Nu se poate încasa mai mult decât s-a blocat.", 409)
        self.db.execute("UPDATE payments SET captured_c=?, status='captured', updated=? WHERE id=?", (amount_c, now, pid))

    def void(self, pid: str, now: float):
        if self._payment(pid)["status"] == "authorized":
            self.db.execute("UPDATE payments SET status='voided', updated=? WHERE id=?", (now, pid))

    def refund(self, pid: str, amount_c: int, now: float):
        p = self._payment(pid)
        left = p["captured_c"] - p["refunded_c"]
        if p["status"] not in ("captured", "partially_refunded") or amount_c > left:
            raise PaymentError("Restituirea depășește suma încasată.", 409)
        self.db.execute("UPDATE payments SET refunded_c=refunded_c+?, status=?, updated=? WHERE id=?",
                        (amount_c, "refunded" if amount_c == left else "partially_refunded", now, pid))

    def history(self, user_id: int, limit: int = 30) -> list[dict]:
        out = []
        for r in self.db.execute("SELECT p.*, m.label FROM payments p LEFT JOIN pay_methods m ON m.id=p.method_id "
                                 "WHERE p.user_id=? ORDER BY p.created DESC LIMIT ?", (user_id, limit)):
            out.append({"id": r["id"], "purpose": r["purpose"], "method": r["label"], "status": r["status"],
                        "authorized": r["authorized_c"] / 100, "captured": r["captured_c"] / 100,
                        "refunded": r["refunded_c"] / 100, "ts": r["created"], "booking_id": r["booking_id"],
                        "subscription_id": r["subscription_id"]})
        return out
