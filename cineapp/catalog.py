"""Catálogo de películas: TMDB si hay clave, cartelera incluida si no."""
import json
import logging
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from flask import Blueprint, current_app, jsonify, request

from . import clock
from .auth import current_user, login_required
from .booking import ensure_showtimes, movie_showtimes
from .db import connect, get_db, transaction
from .errors import ApiError
from .seed import MOVIES

bp = Blueprint("catalog", __name__, url_prefix="/api")
log = logging.getLogger(__name__)

API = "https://api.themoviedb.org/3"
IMG = "https://image.tmdb.org/t/p/"
STRANGER_THINGS = 66732
REFRESH_SECONDS = 6 * 3600
RETRY_SECONDS = 10 * 60
FIELDS = ("id", "kind", "title", "original_title", "overview", "genres", "director", "cast_names",
          "runtime", "score", "release_date", "poster", "backdrop", "trailer")
_lock = threading.Lock()
_next_try = {}


def _tmdb(config, path, **params):
    key = config["TMDB_API_KEY"]
    headers = {"Accept": "application/json"}
    params["language"] = config["TMDB_LANGUAGE"]
    if key.startswith("ey"):  # token de lectura (v4)
        headers["Authorization"] = "Bearer " + key
    else:  # clave corta (v3)
        params["api_key"] = key
    req = urllib.request.Request(f"{API}{path}?{urllib.parse.urlencode(params)}", headers=headers)
    with urllib.request.urlopen(req, timeout=12) as res:
        return json.load(res)


def _convert(kind, d):
    credits = d.get("credits") or {}
    if kind == "movie":
        makers = [c["name"] for c in credits.get("crew", []) if c.get("job") == "Director"]
    else:
        makers = [c["name"] for c in d.get("created_by", [])]
    videos = [v for v in (d.get("videos") or {}).get("results", []) if v.get("site") == "YouTube"]
    videos.sort(key=lambda v: v.get("type") != "Trailer")
    return {
        "id": f"tmdb-{kind}-{d['id']}", "kind": kind,
        "title": d.get("title") or d.get("name") or "",
        "original_title": d.get("original_title") or d.get("original_name") or "",
        "overview": d.get("overview") or "",
        "genres": ", ".join(g["name"] for g in d.get("genres", [])[:3]),
        "director": ", ".join(makers[:2]),
        "cast_names": ", ".join(c["name"] for c in credits.get("cast", [])[:5]),
        "runtime": d.get("runtime") or None,
        "score": round(d["vote_average"], 1) if d.get("vote_count", 0) >= 20 else None,
        "release_date": d.get("release_date") or d.get("first_air_date") or "",
        "poster": f"{IMG}w500{d['poster_path']}" if d.get("poster_path") else "",
        "backdrop": f"{IMG}w1280{d['backdrop_path']}" if d.get("backdrop_path") else "",
        "trailer": "https://www.youtube.com/watch?v=" + urllib.parse.quote(videos[0]["key"]) if videos else "",
    }


def fetch_tmdb(config):
    region, today = config["TMDB_REGION"], clock.today().isoformat()
    now = _tmdb(config, "/movie/now_playing", region=region)["results"][:12]
    showing = {m["id"] for m in now}
    soon = [
        m for m in _tmdb(config, "/movie/upcoming", region=region)["results"]
        if m["id"] not in showing and (m.get("release_date") or "") > today
    ][:8]
    shows = [s["id"] for s in _tmdb(config, "/trending/tv/week")["results"] if s["id"] != STRANGER_THINGS][:7]
    wanted = [("movie", m["id"], "now") for m in now] + [("movie", m["id"], "soon") for m in soon]
    wanted += [("tv", i, "now") for i in [STRANGER_THINGS, *shows]]

    def detail(item):
        path, ident, status = item
        data = _tmdb(config, f"/{path}/{ident}", append_to_response="credits,videos")
        return {**_convert("movie" if path == "movie" else "series", data), "status": status}

    with ThreadPoolExecutor(5) as pool:
        movies = list(pool.map(detail, wanted))
    if not now:
        raise ValueError("TMDB devolvió una cartelera vacía")
    return movies


def _set_meta(con, key, value):
    con.execute(
        "INSERT INTO meta(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value)
    )


def _save(con, movies, source):
    columns = (*FIELDS, "status", "source", "position")
    updates = ",".join(f"{c}=excluded.{c}" for c in columns[1:])
    with transaction(con):
        # Se archivan, no se borran: las entradas ya compradas las necesitan.
        con.execute("UPDATE movies SET status='archived'")
        con.executemany(
            f"INSERT INTO movies({','.join(columns)}) VALUES({','.join('?' * len(columns))})"
            f" ON CONFLICT(id) DO UPDATE SET {updates}",
            [(*(m[f] for f in FIELDS), m["status"], source, i) for i, m in enumerate(movies)],
        )
        for key, value in (("source", source), ("updated_at", clock.now().isoformat(timespec="seconds"))):
            _set_meta(con, key, value)


def _local():
    today = clock.today().isoformat()
    return [
        {**m, "status": "soon" if m["kind"] == "movie" and m["release_date"] > today else "now"} for m in MOVIES
    ]


def refresh(config, first=False):
    """Actualiza el catálogo. Si TMDB falla se conserva lo último que funcionó."""
    con = connect(config["DATABASE"])
    try:
        meta = {r["key"]: r["value"] for r in con.execute("SELECT * FROM meta")}
        saved_until = int(meta.get("fresh_until", 0))
        if not config["TMDB_API_KEY"]:
            _save(con, _local(), "local")
            until = int(time.time()) + REFRESH_SECONDS
        elif first and meta.get("source") == "tmdb" and saved_until > time.time():
            until = saved_until  # otra copia del servidor ya la actualizó hace poco
        else:
            try:
                _save(con, fetch_tmdb(config), "tmdb")
                until = int(time.time()) + REFRESH_SECONDS
            except Exception as exc:
                # Solo el tipo de error: el texto podría incluir la dirección con la clave.
                log.warning("No se pudo actualizar desde TMDB (%s)", type(exc).__name__)
                until = int(time.time()) + RETRY_SECONDS
                if meta.get("source") != "tmdb":
                    _save(con, _local(), "local")
            _set_meta(con, "fresh_until", str(until))
        ensure_showtimes(con)
        _next_try[config["DATABASE"]] = (until, clock.today())
    finally:
        con.close()


def refresh_if_needed(app):
    """La primera carga espera; las siguientes se hacen de fondo."""
    state = _next_try.get(app.config["DATABASE"])
    if state and time.time() < state[0] and state[1] == clock.today():
        return
    config = dict(app.config)

    def work():
        try:
            refresh(config, first=state is None)
        except Exception:
            log.exception("Falló la actualización del catálogo")
        finally:
            _lock.release()

    if state is None:
        _lock.acquire()
        if _next_try.get(app.config["DATABASE"]):
            _lock.release()
            return
        work()
    elif _lock.acquire(blocking=False):
        if config["REFRESH_IN_REQUEST"]:
            work()
        else:
            threading.Thread(target=work, daemon=True).start()


def _public(row, favorites=()):
    data = {f: row[f] for f in FIELDS}
    data.update(status=row["status"], favorite=row["id"] in favorites)
    return data


def _favorites(con):
    user = current_user()
    if not user:
        return set()
    return {r["movie_id"] for r in con.execute("SELECT movie_id FROM favorites WHERE user_id=?", (user["id"],))}


@bp.get("/movies")
def movies():
    refresh_if_needed(current_app)
    con = get_db()
    favorites = _favorites(con)
    rows = con.execute("SELECT * FROM movies WHERE status<>'archived' ORDER BY position")
    meta = {r["key"]: r["value"] for r in con.execute("SELECT * FROM meta")}
    return jsonify(
        movies=[_public(r, favorites) for r in rows],
        source=meta.get("source"), updatedAt=meta.get("updated_at"),
    )


def _find(con, movie_id):
    row = con.execute("SELECT * FROM movies WHERE id=?", (movie_id,)).fetchone()
    if row is None:
        raise ApiError("No encontramos ese título.", 404)
    return row


@bp.get("/movies/<movie_id>")
def movie(movie_id):
    refresh_if_needed(current_app)
    con = get_db()
    return jsonify(
        movie=_public(_find(con, movie_id), _favorites(con)), showtimes=movie_showtimes(con, movie_id)
    )


@bp.route("/favorites/<movie_id>", methods=["PUT", "DELETE"])
@login_required
def favorite(movie_id):
    con, uid = get_db(), current_user()["id"]
    _find(con, movie_id)
    if request.method == "PUT":
        con.execute("INSERT INTO favorites(user_id,movie_id) VALUES(?,?) ON CONFLICT DO NOTHING", (uid, movie_id))
    else:
        con.execute("DELETE FROM favorites WHERE user_id=? AND movie_id=?", (uid, movie_id))
    return jsonify(favorite=request.method == "PUT")
