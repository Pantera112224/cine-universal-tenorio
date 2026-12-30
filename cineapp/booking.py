"""Funciones, asientos, cobro y entradas."""
import json
import re
import secrets
from datetime import datetime, timedelta

from flask import Blueprint, jsonify

from . import clock, payments
from .auth import body, current_user, login_required, text
from .db import get_db, transaction
from .errors import ApiError

bp = Blueprint("booking", __name__, url_prefix="/api")

ROWS, COLS = "ABCDEFGH", 12
SEAT = re.compile(rf"([{ROWS}])([1-9]|1[0-2])")
MAX_SEATS = 8
HOLD = timedelta(minutes=10)
REFUND_LIMIT = timedelta(hours=2)
FEE_CENTS = 50  # cargo por servicio, por entrada
DAYS_ON_SALE = 7
ROOMS = 12
BLOCKS = ["11:30", "15:10", "18:50", "22:20"]
FORMATS = [("2D", 650), ("3D", 850), ("IMAX", 1100)]
SNACKS = {
    "combo": ("Combo clásico", "Palomitas grandes y dos refrescos", 990),
    "palomitas": ("Palomitas medianas", "Saladas o con mantequilla", 450),
    "nachos": ("Nachos con queso", "Con jalapeños aparte", 520),
    "refresco": ("Refresco grande", "Un litro", 320),
}


def stamp(moment):
    return moment.isoformat(timespec="seconds")


def _seconds_left(until):
    # Segundos y no una hora: el reloj del visitante puede ser distinto.
    return max(0, int((datetime.fromisoformat(until) - clock.now()).total_seconds())) if until else 0


def ensure_showtimes(con):
    """Crea las funciones de los próximos días que todavía falten."""
    movies = con.execute(
        "SELECT id FROM movies WHERE kind='movie' AND status='now' ORDER BY position LIMIT ?", (ROOMS,)
    ).fetchall()
    start = clock.today()
    new = []
    with transaction(con):
        for offset in range(DAYS_ON_SALE):
            day = (start + timedelta(days=offset)).isoformat()
            rows = con.execute("SELECT movie_id,block,room FROM showtimes WHERE day=?", (day,)).fetchall()
            done = {(r["movie_id"], r["block"]) for r in rows}
            used = {(r["block"], r["room"]) for r in rows}
            for index, movie in enumerate(movies):
                for block, hour in enumerate(BLOCKS):
                    if (movie["id"], block) in done:
                        continue
                    room = next((r for r in range(1, ROOMS + 1) if (block, r) not in used), None)
                    if room is None:
                        continue
                    used.add((block, room))
                    begins = datetime.fromisoformat(f"{day}T{hour}:00") + timedelta(minutes=5 * (index % 5))
                    name, price = FORMATS[(index + block) % len(FORMATS)]
                    language = "Subtitulada" if (index + block) % 2 else "Doblada"
                    new.append((movie["id"], day, block, room, stamp(begins), name, language, price))
        if new:
            con.executemany(
                "INSERT INTO showtimes(movie_id,day,block,room,starts_at,format,language,price_cents)"
                " VALUES(?,?,?,?,?,?,?,?)",
                new,
            )


def movie_showtimes(con, movie_id):
    now = clock.now()
    rows = con.execute(
        """SELECT s.*, (SELECT COUNT(*) FROM seats x WHERE x.showtime_id=s.id
             AND (x.order_id IS NOT NULL OR x.hold_until>?)) AS taken
           FROM showtimes s JOIN movies m ON m.id=s.movie_id
           WHERE s.movie_id=? AND m.status='now' AND s.starts_at>? ORDER BY s.starts_at""",
        (stamp(now), movie_id, stamp(now)),
    ).fetchall()
    total = len(ROWS) * COLS
    return [
        {
            "id": r["id"], "day": r["day"], "startsAt": r["starts_at"], "room": r["room"],
            "format": r["format"], "language": r["language"], "price": r["price_cents"],
            "free": total - r["taken"],
        }
        for r in rows
    ]


def _showtime(con, showtime_id):
    row = con.execute(
        "SELECT s.*,m.title,m.poster FROM showtimes s JOIN movies m ON m.id=s.movie_id WHERE s.id=?",
        (showtime_id,),
    ).fetchone()
    if row is None:
        raise ApiError("Esa función no existe.", 404)
    return row


def _seat_list(data):
    seats = data.get("seats")
    if not isinstance(seats, list) or not all(isinstance(s, str) and SEAT.fullmatch(s) for s in seats):
        raise ApiError("La selección de asientos no es válida.")
    seats = sorted(set(seats), key=lambda s: (s[0], int(s[1:])))
    if not 1 <= len(seats) <= MAX_SEATS:
        raise ApiError(f"Elige entre 1 y {MAX_SEATS} asientos.")
    return seats


def _snack_list(data):
    chosen = data.get("snacks") or {}
    if not isinstance(chosen, dict):
        raise ApiError("La selección de dulcería no es válida.")
    items = []
    for key, amount in chosen.items():
        if key not in SNACKS or type(amount) is not int or not 0 <= amount <= 10:
            raise ApiError("La selección de dulcería no es válida.")
        if amount:
            items.append({"id": key, "name": SNACKS[key][0], "qty": amount, "price": SNACKS[key][2]})
    return items


@bp.get("/showtimes/<int:showtime_id>")
def showtime(showtime_id):
    con, user = get_db(), current_user()
    row = _showtime(con, showtime_id)
    uid, now = (user["id"] if user else None), stamp(clock.now())
    taken, mine, until = [], [], None
    for seat in con.execute(
        "SELECT * FROM seats WHERE showtime_id=? AND (order_id IS NOT NULL OR hold_until>?)",
        (showtime_id, now),
    ):
        if seat["order_id"] is None and seat["user_id"] == uid:
            mine.append(seat["seat"])
            until = seat["hold_until"]
        else:
            taken.append(seat["seat"])
    return jsonify(
        id=row["id"], movieId=row["movie_id"], title=row["title"], poster=row["poster"],
        startsAt=row["starts_at"], room=row["room"], format=row["format"], language=row["language"],
        price=row["price_cents"], fee=FEE_CENTS, rows=ROWS, cols=COLS, maxSeats=MAX_SEATS,
        taken=taken, mine=mine, holdSeconds=_seconds_left(until), expired=row["starts_at"] <= now,
        snacks=[{"id": k, "name": v[0], "detail": v[1], "price": v[2]} for k, v in SNACKS.items()],
    )


@bp.post("/showtimes/<int:showtime_id>/hold")
@login_required
def hold(showtime_id):
    """Aparta los asientos 10 minutos mientras la persona paga."""
    seats, uid, now = _seat_list(body()), current_user()["id"], clock.now()
    con = get_db()
    with transaction(con):
        if _showtime(con, showtime_id)["starts_at"] <= stamp(now):
            raise ApiError("Esa función ya empezó.", 409)
        con.execute(
            "DELETE FROM seats WHERE showtime_id=? AND order_id IS NULL AND (hold_until<=? OR user_id=?)",
            (showtime_id, stamp(now), uid),
        )
        marks = ",".join("?" * len(seats))
        busy = [
            r["seat"]
            for r in con.execute(
                f"SELECT seat FROM seats WHERE showtime_id=? AND seat IN({marks})", (showtime_id, *seats)
            )
        ]
        if busy:
            raise ApiError(f"Ya no está disponible: {', '.join(busy)}. Elige otro asiento.", 409)
        until = stamp(now + HOLD)
        con.executemany(
            "INSERT INTO seats(showtime_id,seat,user_id,hold_until) VALUES(?,?,?,?)",
            [(showtime_id, s, uid, until) for s in seats],
        )
    return jsonify(seats=seats, holdSeconds=int(HOLD.total_seconds()))


@bp.post("/showtimes/<int:showtime_id>/pay")
@login_required
def pay(showtime_id):
    data, uid, now = body(), current_user()["id"], clock.now()
    seats, snacks, key = _seat_list(data), _snack_list(data), text(data, "requestKey", 64)
    if len(key) < 8:
        raise ApiError("Falta el identificador de la compra.")
    con = get_db()
    with transaction(con):
        # Si se repite el mismo envío (doble clic, mala conexión) no se cobra otra vez.
        previous = con.execute("SELECT code FROM orders WHERE user_id=? AND request_key=?", (uid, key)).fetchone()
        if previous:
            return jsonify(code=previous["code"])
        row = _showtime(con, showtime_id)
        if row["starts_at"] <= stamp(now):
            raise ApiError("Esa función ya empezó.", 409)
        held = {
            r["seat"]
            for r in con.execute(
                "SELECT seat FROM seats WHERE showtime_id=? AND user_id=? AND order_id IS NULL AND hold_until>?",
                (showtime_id, uid, stamp(now)),
            )
        }
        if held != set(seats):
            raise ApiError("Se acabó el tiempo para pagar. Vuelve a elegir tus asientos.", 409)
        # El precio siempre se calcula aquí, nunca se toma del navegador.
        tickets = row["price_cents"] * len(seats)
        food = sum(i["price"] * i["qty"] for i in snacks)
        fee = FEE_CENTS * len(seats)
        payment = payments.charge(data.get("card"), tickets + food + fee)
        code = "".join(secrets.choice("ABCDEFGHJKMNPQRSTUVWXYZ23456789") for _ in range(8))
        order_id = con.execute(
            """INSERT INTO orders(code,user_id,showtime_id,request_key,seats,snacks,tickets_cents,
               snacks_cents,fee_cents,total_cents,status,payment_ref,card_brand,card_last4,created_at)
               VALUES(?,?,?,?,?,?,?,?,?,?,'paid',?,?,?,?) RETURNING id""",
            (code, uid, showtime_id, key, json.dumps(seats), json.dumps(snacks), tickets, food, fee,
             tickets + food + fee, payment["ref"], payment["brand"], payment["last4"], stamp(now)),
        ).fetchall()[0]["id"]
        con.execute(
            "UPDATE seats SET order_id=?,hold_until=NULL WHERE showtime_id=? AND user_id=? AND order_id IS NULL",
            (order_id, showtime_id, uid),
        )
    return jsonify(code=code), 201


@bp.get("/orders")
@login_required
def orders():
    now = clock.now()
    rows = get_db().execute(
        """SELECT o.*,s.starts_at,s.room,s.format,s.language,m.title,m.poster,m.id AS movie_id
           FROM orders o JOIN showtimes s ON s.id=o.showtime_id JOIN movies m ON m.id=s.movie_id
           WHERE o.user_id=? ORDER BY o.id DESC""",
        (current_user()["id"],),
    )
    return jsonify(orders=[
        {
            "code": r["code"], "movieId": r["movie_id"], "title": r["title"], "poster": r["poster"],
            "startsAt": r["starts_at"], "room": r["room"], "format": r["format"], "language": r["language"],
            "seats": json.loads(r["seats"]), "snacks": json.loads(r["snacks"]),
            "tickets": r["tickets_cents"], "food": r["snacks_cents"], "fee": r["fee_cents"],
            "total": r["total_cents"], "status": r["status"], "card": f"{r['card_brand']} ····{r['card_last4']}",
            "createdAt": r["created_at"], "past": r["starts_at"] <= stamp(now),
            "refundable": r["status"] == "paid" and r["starts_at"] > stamp(now + REFUND_LIMIT),
        }
        for r in rows
    ])


@bp.post("/orders/<code>/refund")
@login_required
def refund(code):
    con = get_db()
    with transaction(con):
        row = con.execute(
            "SELECT o.*,s.starts_at FROM orders o JOIN showtimes s ON s.id=o.showtime_id"
            " WHERE o.code=? AND o.user_id=?",
            (code, current_user()["id"]),
        ).fetchone()
        if row is None:
            raise ApiError("No encontramos esa compra.", 404)
        if row["status"] == "refunded":
            raise ApiError("Esa compra ya fue reembolsada.", 409)
        if row["starts_at"] <= stamp(clock.now() + REFUND_LIMIT):
            raise ApiError("Solo se puede cancelar hasta 2 horas antes de la función.", 409)
        payments.refund(row["payment_ref"])
        con.execute("UPDATE orders SET status='refunded' WHERE id=?", (row["id"],))
        con.execute("DELETE FROM seats WHERE order_id=?", (row["id"],))
    return jsonify(ok=True)
