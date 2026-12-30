import os
import tempfile
import threading
import unittest
import uuid
from datetime import timedelta
from pathlib import Path
from unittest import mock

from cineapp import catalog, clock, create_app
from cineapp.db import connect

CARD = {"number": "4242 4242 4242 4242", "expiry": "12/40", "cvc": "123"}


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.app = self.make()

    def make(self, **extra):
        url = os.environ.get("TEST_DATABASE_URL")
        if url:  # cada prueba usa un esquema nuevo y no toca nada que ya exista
            schema = "prueba_" + uuid.uuid4().hex
            con = connect(url)
            con.execute(f"CREATE SCHEMA {schema}")
            con.close()
            extra["DATABASE"] = f"{url}{'&' if '?' in url else '?'}options=-csearch_path%3D{schema}"
        return create_app({"TESTING": True, "SECRET_KEY": "prueba", "TMDB_API_KEY": "",
                           "DATABASE": str(Path(self.dir.name) / "t.db"), **extra})

    def client(self, email=None):
        c = self.app.test_client()
        if email:
            r = c.post("/api/register", json={"name": "Ana", "email": email, "password": "clave-segura"})
            self.assertEqual(r.status_code, 201)
        return c

    def sql(self, query, args=()):
        con = connect(self.app.config["DATABASE"])
        try:
            cur = con.execute(query, args)
            return cur.fetchall() if cur.description else []
        finally:
            con.close()

    def show(self):
        """Una función de mañana, para no depender de la hora actual."""
        self.client().get("/api/movies")
        tomorrow = (clock.now() + timedelta(days=1)).date().isoformat()
        return self.sql("SELECT * FROM showtimes WHERE day=? ORDER BY id LIMIT 1", (tomorrow,))[0]

    def buy(self, c, show, seats, key="compra-001", card=CARD, **extra):
        c.post(f"/api/showtimes/{show}/hold", json={"seats": seats})
        return c.post(f"/api/showtimes/{show}/pay",
                      json={"seats": seats, "card": card, "requestKey": key, **extra})


class AccountTest(Base):
    def test_register_login_logout(self):
        c = self.client("ana@example.com")
        self.assertEqual(c.get("/api/me").json["user"]["email"], "ana@example.com")
        c.post("/api/logout", json={})
        self.assertIsNone(c.get("/api/me").json["user"])
        r = c.post("/api/login", json={"email": "ANA@example.com", "password": "clave-segura"})
        self.assertEqual(r.status_code, 200)

    def test_register_rejects_bad_data(self):
        c = self.client("ana@example.com")
        for data, field in (
            ({"name": "Ana", "email": "malo", "password": "clave-segura"}, "email"),
            ({"name": "Ana", "email": "b@example.com", "password": "corta"}, "password"),
            ({"name": "Ana", "email": "Ana@Example.com", "password": "clave-segura"}, "email"),
        ):
            self.assertEqual(c.post("/api/register", json=data).json["field"], field)

    def test_password_is_hashed(self):
        self.client("ana@example.com")
        self.assertNotIn("clave-segura", self.sql("SELECT password_hash FROM users")[0]["password_hash"])

    def test_login_is_rate_limited(self):
        c = self.client("ana@example.com")
        bad = {"email": "ana@example.com", "password": "equivocada"}
        codes = [c.post("/api/login", json=bad).status_code for _ in range(6)]
        self.assertEqual(codes, [401] * 5 + [429])

    def test_other_origin_is_rejected(self):
        r = self.client().post("/api/logout", json={}, headers={"Origin": "https://otra.example"})
        self.assertEqual(r.status_code, 403)


class CatalogTest(Base):
    def test_catalog_and_showtimes(self):
        c = self.client()
        data = c.get("/api/movies").json
        titles = {m["title"] for m in data["movies"]}
        self.assertLessEqual({"Avengers: Doomsday", "Stranger Things"}, titles)
        self.assertTrue(all(m["poster"] and m["trailer"] for m in data["movies"]))
        film = next(m for m in data["movies"] if m["title"] == "Avengers: Doomsday")
        self.assertTrue(c.get(f"/api/movies/{film['id']}").json["showtimes"])
        self.assertEqual(c.get("/api/movies/no-existe").status_code, 404)

    def test_tmdb_catalog(self):
        def fake(config, path, **params):
            if path == "/movie/now_playing":
                return {"results": [{"id": 1}]}
            if path == "/movie/upcoming":
                return {"results": [{"id": 1, "release_date": "2999-01-01"}, {"id": 2, "release_date": "2999-01-01"},
                                    {"id": 3, "release_date": "2000-01-01"}]}
            if path == "/trending/tv/week":
                return {"results": [{"id": 9}]}
            kind, ident = path.strip("/").split("/")
            return {"id": int(ident), "title" if kind == "movie" else "name": f"T{ident}", "genres": [],
                    "poster_path": "/p.jpg", "vote_average": 7.26, "vote_count": 100,
                    "credits": {"crew": [{"job": "Director", "name": "Dir"}], "cast": []},
                    "videos": {"results": [{"site": "YouTube", "type": "Trailer", "key": "abc"}]}}

        self.app = self.make(TMDB_API_KEY="x", DATABASE=str(Path(self.dir.name) / "tmdb.db"))
        with mock.patch.object(catalog, "_tmdb", fake):
            data = self.client().get("/api/movies").json
        self.assertEqual(data["source"], "tmdb")
        self.assertEqual([(m["title"], m["status"]) for m in data["movies"]],
                         [("T1", "now"), ("T2", "soon"), ("T66732", "now"), ("T9", "now")])
        self.assertEqual((data["movies"][0]["director"], data["movies"][0]["score"]), ("Dir", 7.3))

        # Si TMDB deja de responder, se conserva lo último que funcionó.
        with mock.patch.object(catalog, "_tmdb", side_effect=OSError), self.assertLogs(catalog.log):
            catalog.refresh(dict(self.app.config))
        self.assertEqual(self.client().get("/api/movies").json["source"], "tmdb")

    def test_tmdb_failure_falls_back(self):
        self.app = self.make(TMDB_API_KEY="x", DATABASE=str(Path(self.dir.name) / "falla.db"))
        with mock.patch.object(catalog, "_tmdb", side_effect=OSError), self.assertLogs(catalog.log):
            data = self.client().get("/api/movies").json
        self.assertEqual(data["source"], "local")

    def test_favorites(self):
        c = self.client("ana@example.com")
        film = c.get("/api/movies").json["movies"][0]["id"]
        c.put(f"/api/favorites/{film}", json={})
        self.assertTrue(c.get("/api/movies").json["movies"][0]["favorite"])
        c.delete(f"/api/favorites/{film}", json={})
        self.assertFalse(c.get("/api/movies").json["movies"][0]["favorite"])


class BookingTest(Base):
    def test_purchase_total_and_no_double_charge(self):
        show, c = self.show(), self.client("ana@example.com")
        first = self.buy(c, show["id"], ["C4", "C5"], snacks={"combo": 1})
        self.assertEqual(first.status_code, 201)
        again = c.post(f"/api/showtimes/{show['id']}/pay",
                       json={"seats": ["C4", "C5"], "card": CARD, "requestKey": "compra-001"})
        self.assertEqual(again.json["code"], first.json["code"])
        orders = c.get("/api/orders").json["orders"]
        self.assertEqual(len(orders), 1)
        self.assertEqual(orders[0]["total"], show["price_cents"] * 2 + 100 + 990)
        self.assertNotIn("4242424242424242", str([dict(r) for r in self.sql("SELECT * FROM orders")]))

    def test_cards(self):
        show, c = self.show(), self.client("ana@example.com")
        for number in ("4000000000000002", "4111111111111111", ""):
            r = self.buy(c, show["id"], ["A1"], card={**CARD, "number": number})
            self.assertEqual(r.status_code, 402)
        self.assertEqual(self.buy(c, show["id"], ["A1"], card={**CARD, "expiry": "01/20"}).json["field"], "expiry")
        self.assertEqual(c.get("/api/orders").json["orders"], [])

    def test_seat_cannot_be_sold_twice(self):
        show, ana, luis = self.show(), self.client("ana@example.com"), self.client("luis@example.com")
        self.assertEqual(self.buy(ana, show["id"], ["D6"]).status_code, 201)
        self.assertEqual(luis.post(f"/api/showtimes/{show['id']}/hold", json={"seats": ["D6"]}).status_code, 409)
        self.assertEqual(self.buy(luis, show["id"], ["D6"]).status_code, 409)

    def test_simultaneous_holds_have_one_winner(self):
        show = self.show()["id"]
        clients = [self.client(f"u{i}@example.com") for i in range(6)]
        barrier, codes = threading.Barrier(6), []

        def go(c):
            barrier.wait()
            codes.append(c.post(f"/api/showtimes/{show}/hold", json={"seats": ["E5"]}).status_code)

        threads = [threading.Thread(target=go, args=(c,)) for c in clients]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(sorted(codes), [200] + [409] * 5)

    def test_expired_hold(self):
        show, ana, luis = self.show()["id"], self.client("ana@example.com"), self.client("luis@example.com")
        ana.post(f"/api/showtimes/{show}/hold", json={"seats": ["B2"]})
        self.sql("UPDATE seats SET hold_until='2000-01-01T00:00:00'")
        r = ana.post(f"/api/showtimes/{show}/pay", json={"seats": ["B2"], "card": CARD, "requestKey": "tarde-0001"})
        self.assertEqual(r.status_code, 409)
        self.assertEqual(luis.post(f"/api/showtimes/{show}/hold", json={"seats": ["B2"]}).status_code, 200)

    def test_bad_seats(self):
        show, c = self.show()["id"], self.client("ana@example.com")
        for seats in ([], ["Z9"], ["A13"], [f"A{i}" for i in range(1, 10)], "A1", [1]):
            self.assertEqual(c.post(f"/api/showtimes/{show}/hold", json={"seats": seats}).status_code, 400)

    def test_refund_frees_seat_and_is_private(self):
        self.show()
        show = self.sql("SELECT id FROM showtimes ORDER BY starts_at DESC LIMIT 1")[0]["id"]
        ana, luis = self.client("ana@example.com"), self.client("luis@example.com")
        code = self.buy(ana, show, ["F7"]).json["code"]
        self.assertEqual(luis.post(f"/api/orders/{code}/refund", json={}).status_code, 404)
        self.assertEqual(ana.post(f"/api/orders/{code}/refund", json={}).status_code, 200)
        self.assertEqual(ana.post(f"/api/orders/{code}/refund", json={}).status_code, 409)
        self.assertEqual(self.buy(luis, show, ["F7"]).status_code, 201)

    def test_login_needed_to_buy(self):
        show = self.show()["id"]
        self.assertEqual(self.client().post(f"/api/showtimes/{show}/hold", json={"seats": ["A1"]}).status_code, 401)


if __name__ == "__main__":
    unittest.main()
