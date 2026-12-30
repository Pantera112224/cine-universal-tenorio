"""Registro, inicio y cierre de sesión."""
import hashlib
import re
import time
from functools import wraps

from flask import Blueprint, g, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from .clock import now
from .db import get_db
from .errors import ApiError

bp = Blueprint("auth", __name__, url_prefix="/api")

EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]{2,}")
MAX_FAILS, WINDOW = 5, 15 * 60
# Se compara contra este hash cuando el correo no existe, para que la
# respuesta tarde lo mismo y no revele qué correos están registrados.
_DUMMY = generate_password_hash("no-es-una-cuenta")


def body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError("La petición no es válida.")
    return data


def text(data, key, limit=200):
    value = data.get(key)
    return value.strip()[:limit] if isinstance(value, str) else ""


def current_user():
    if "user" not in g:
        uid = session.get("uid")
        g.user = (
            get_db().execute("SELECT id,name,email FROM users WHERE id=?", (uid,)).fetchone()
            if uid
            else None
        )
    return g.user


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if current_user() is None:
            raise ApiError("Inicia sesión para continuar.", 401)
        return view(*args, **kwargs)

    return wrapper


def public(user):
    return {"name": user["name"], "email": user["email"]} if user else None


def _start_session(uid):
    session.clear()
    session["uid"] = uid
    session.permanent = True


def _recent_fails(con, key):
    con.execute("DELETE FROM login_fails WHERE at<?", (int(time.time()) - WINDOW,))
    return con.execute("SELECT COUNT(*) AS n FROM login_fails WHERE key=?", (key,)).fetchone()["n"]


@bp.get("/me")
def me():
    return jsonify(user=public(current_user()))


@bp.post("/register")
def register():
    data = body()
    name, email = text(data, "name", 60), text(data, "email", 254).lower()
    password = data.get("password")
    if len(name) < 2:
        raise ApiError("Escribe tu nombre.", field="name")
    if not EMAIL.fullmatch(email):
        raise ApiError("Escribe un correo válido, como nombre@correo.com.", field="email")
    if not isinstance(password, str) or not 8 <= len(password) <= 128:
        raise ApiError("La contraseña debe tener al menos 8 caracteres.", field="password")
    created = get_db().execute(
        "INSERT INTO users(name,email,password_hash,created_at) VALUES(?,?,?,?)"
        " ON CONFLICT(email) DO NOTHING RETURNING id",
        (name, email, generate_password_hash(password), now().isoformat(timespec="seconds")),
    ).fetchall()
    if not created:
        raise ApiError("Ya existe una cuenta con ese correo. Inicia sesión.", 409, "email")
    _start_session(created[0]["id"])
    return jsonify(user={"name": name, "email": email}), 201


@bp.post("/login")
def login():
    data = body()
    email, password = text(data, "email", 254).lower(), data.get("password")
    password = password[:128] if isinstance(password, str) else ""
    # En la base de datos solo queda una huella, no la dirección ni el correo.
    key = hashlib.sha256(f"{request.remote_addr}|{email}".encode()).hexdigest()
    con = get_db()
    if _recent_fails(con, key) >= MAX_FAILS:
        raise ApiError("Demasiados intentos. Espera 15 minutos y prueba otra vez.", 429)
    user = con.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    valid = check_password_hash(user["password_hash"] if user else _DUMMY, password)
    if not user or not valid:
        con.execute("INSERT INTO login_fails(key,at) VALUES(?,?)", (key, int(time.time())))
        raise ApiError("El correo o la contraseña no coinciden.", 401, "password")
    con.execute("DELETE FROM login_fails WHERE key=?", (key,))
    _start_session(user["id"])
    return jsonify(user=public(user))


@bp.post("/logout")
def logout():
    session.clear()
    return jsonify(ok=True)
