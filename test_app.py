# tests app on separate game_store_test databases
# run: python -m unittest -v
import os
import subprocess
import sys
import unittest
from datetime import datetime
from unittest.mock import patch

# set before importing db, so real game_store is never touched
os.environ["MYSQL_DB"] = "game_store_test"
os.environ["MONGO_DB"] = "game_store_test"

from pymongo import MongoClient

import db
import init_db
from app import app

GAME = {"game_id": "999", "title": "Test Game", "genre": "Puzzle", "price": "9.99",
        "monthly_player_count": "", "developer_id": "1"}
REVIEW = {"game_id": "730", "customer_id": "1", "rating": "4", "text": "Test review",
          "tags": "co-op, hard"}
PURCHASED_ID = 570940  # has purchase, no reviews


# runs select query, returns rows
def rows(sql, params=()):
    conn = db.mysql_conn()
    cur = conn.cursor(dictionary=True)
    cur.execute(sql, params)
    result = cur.fetchall()
    conn.close()
    return result


# counts rows in table
def count(table):
    return rows(f"SELECT COUNT(*) AS n FROM {table}")[0]["n"]


# finds game by id, none if missing
def game(game_id):
    found = rows("SELECT * FROM Game WHERE game_id = %s", (game_id,))
    return found[0] if found else None


unittest.addModuleCleanup(db.mongo.close)


# tests sample data and setup
class DatabaseTest(unittest.TestCase):
    def setUp(self):
        init_db.init(reset=True)

    def test_seed(self):
        self.assertEqual(count("Developer"), 16)
        self.assertEqual(count("Game"), 20)
        self.assertEqual(count("Customer"), 8)
        self.assertEqual(count("Purchase"), 12)
        self.assertEqual(db.reviews().count_documents({}), 15)

    def test_seed_totals_match_prices(self):
        wrong = rows("""SELECT purchase_id FROM Purchase JOIN Game USING (game_id)
                        WHERE price = 0 OR total_price <> ROUND(price * (1 - discount_rate), 2)""")
        self.assertEqual(wrong, [])

    def test_seed_reviews_point_to_real_rows(self):
        games = {r["game_id"] for r in rows("SELECT game_id FROM Game")}
        customers = {r["customer_id"] for r in rows("SELECT customer_id FROM Customer")}
        for r in db.reviews().find():
            self.assertIn(r["game_id"], games)
            self.assertIn(r["customer_id"], customers)

    def test_review_types(self):
        r = db.reviews().find_one()
        self.assertIsInstance(r["rating"], int)
        self.assertIsInstance(r["tags"], list)
        self.assertIsInstance(r["created_at"], datetime)

    def test_init_refuses_to_overwrite(self):
        with self.assertRaises(SystemExit):
            init_db.init()

    def test_init_explains_connection_problems(self):
        for broken in ({"MYSQL_PORT": "1"}, {"MONGO_URI": "mongodb://127.0.0.1:1"}):
            with self.subTest(broken=broken):
                result = subprocess.run([sys.executable, init_db.__file__], text=True,
                                        capture_output=True, env={**os.environ, **broken})
                self.assertEqual(result.returncode, 1)
                self.assertIn("Check that", result.stderr)
                self.assertNotIn("Traceback", result.stderr)


# resets test databases before each test, sends requests to app
class PageTest(unittest.TestCase):
    def setUp(self):
        init_db.init(reset=True)
        self.client = app.test_client()

    def get(self, url):
        return self.client.get(url, follow_redirects=True).get_data(as_text=True)

    def post(self, url, form=None):
        return self.client.post(url, data=form, follow_redirects=True).get_data(as_text=True)


# tests create, read, update, delete and errors on games page
class GamesTest(PageTest):
    def test_home_shows_games(self):
        self.assertIn("Counter-Strike 2", self.get("/"))

    def test_game_create_update_delete(self):
        self.assertIn("was added", self.post("/games/new", GAME))
        self.assertEqual(game(999)["title"], "Test Game")
        self.assertIsNone(game(999)["monthly_player_count"])
        self.assertIn("was updated", self.post("/games/999/edit", {**GAME, "title": "Renamed"}))
        self.assertEqual(game(999)["title"], "Renamed")
        self.assertIn("was deleted", self.post("/games/999/delete"))
        self.assertIsNone(game(999))

    def test_game_id_cannot_change_on_edit(self):
        self.post("/games/new", GAME)
        self.post("/games/999/edit", {**GAME, "game_id": "1000"})
        self.assertIsNotNone(game(999))
        self.assertIsNone(game(1000))

    def test_game_search_and_filter(self):
        self.assertIn("Cuphead", self.get("/games?q=cup"))
        self.assertNotIn("Deadlock", self.get("/games?q=cup"))
        self.assertIn("Deadlock", self.get("/games?q=valve"))
        self.assertIn("Deadlock", self.get("/games?genre=MOBA"))
        self.assertNotIn("Cuphead", self.get("/games?genre=MOBA"))
        self.assertNotIn("Cuphead", self.get("/games?q=%25"))

    def test_game_bad_price(self):
        for price in ("", "abc", "-1", "NaN", "10000", "1.999"):
            with self.subTest(price=price):
                self.assertIn("Price must be", self.post("/games/new", {**GAME, "price": price}))
                self.assertIsNone(game(999))

    def test_game_other_invalid_fields(self):
        for bad in ({"game_id": "0"}, {"game_id": "9" * 5000}, {"title": " "}, {"title": "x" * 101},
                    {"genre": "x" * 51}, {"monthly_player_count": "-5"}, {"developer_id": "77"}):
            with self.subTest(bad=str(bad)[:40]):
                self.assertIn("Please correct", self.post("/games/new", {**GAME, **bad}))
        self.assertEqual(count("Game"), 20)

    def test_game_number_errors_name_the_limit(self):
        page = self.post("/games/new", {**GAME, "game_id": "9999999999", "monthly_player_count": "9999999999"})
        self.assertEqual(page.count("2147483647"), 2)

    def test_game_duplicate_id(self):
        page = self.post("/games/new", {**GAME, "game_id": "730"})
        self.assertIn("already exists", page)
        self.assertIn("Test Game", page)

    def test_game_with_purchases_not_deleted(self):
        self.assertIn("has purchases", self.post(f"/games/{PURCHASED_ID}/delete"))
        self.assertIsNotNone(game(PURCHASED_ID))

    def test_missing_game_is_404(self):
        self.assertEqual(self.client.get("/games/999/edit").status_code, 404)
        self.assertEqual(self.client.post("/games/999/delete").status_code, 404)

    def test_mysql_down(self):
        with patch.dict(os.environ, {"MYSQL_PORT": "1"}):
            response = self.client.get("/games")
        self.assertEqual(response.status_code, 503)
        self.assertIn("MySQL", response.get_data(as_text=True))


# tests create, read, update, delete and errors on reviews page
class ReviewsTest(PageTest):
    def test_review_create_update_delete(self):
        self.assertIn("was added", self.post("/reviews/new", REVIEW))
        r = db.reviews().find_one({"text": "Test review"})
        self.assertEqual((r["game_id"], r["customer_id"], r["rating"]), (730, 1, 4))
        self.assertEqual(r["tags"], ["co-op", "hard"])
        self.assertIsInstance(r["created_at"], datetime)
        self.assertIn("was updated", self.post(f"/reviews/{r['_id']}/edit", {**REVIEW, "rating": "2"}))
        after = db.reviews().find_one({"_id": r["_id"]})
        self.assertEqual((after["rating"], after["created_at"]), (2, r["created_at"]))
        self.assertIn("was deleted", self.post(f"/reviews/{r['_id']}/delete"))
        self.assertIsNone(db.reviews().find_one({"_id": r["_id"]}))

    def test_review_page_shows_names_from_mysql(self):
        page = self.get("/reviews?game_id=292030")
        self.assertIn("Pawel Nowicki", page)
        self.assertIn("proper stories", page)

    def test_review_filters(self):
        self.assertIn("cheaters", self.get("/reviews?game_id=730"))
        self.assertNotIn("1930s cartoon", self.get("/reviews?game_id=730"))
        self.assertIn("cheaters", self.get("/reviews?rating=3"))
        self.assertNotIn("1930s cartoon", self.get("/reviews?rating=3"))
        self.assertIn("1930s cartoon", self.get("/reviews?q=CARTOON"))
        self.assertNotIn("cheaters", self.get("/reviews?q=CARTOON"))
        self.assertIn("swinging is fun", self.get("/reviews?q=performance").lower())  # matches tag

    def test_review_search_is_literal(self):
        self.post("/reviews/new", {**REVIEW, "text": "fun (mostly)"})
        self.assertIn("fun (mostly)", self.get("/reviews?q=("))
        self.assertNotIn("fun (mostly)", self.get("/reviews?q=.*"))

    def test_review_invalid(self):
        before = db.reviews().count_documents({})
        for bad in ({"rating": "6"}, {"rating": ""}, {"text": " "}, {"text": "x" * 1001},
                    {"game_id": "1"}, {"customer_id": "x"}):
            with self.subTest(bad=str(bad)[:40]):
                page = self.post("/reviews/new", {**REVIEW, **bad})
                self.assertIn("Please correct", page)
                self.assertIn("co-op, hard", page)
        self.assertEqual(db.reviews().count_documents({}), before)

    def test_review_line_breaks_count_once(self):
        # browser line breaks, \r\n
        self.assertIn("was added", self.post("/reviews/new", {**REVIEW, "text": "a" * 989 + "\r\n" * 10 + "b"}))
        self.assertIsNotNone(db.reviews().find_one({"text": "a" * 989 + "\n" * 10 + "b"}))

    def test_review_edit_form_is_filled_in(self):
        r = db.reviews().find_one({"game_id": 292030})
        page = self.get(f"/reviews/{r['_id']}/edit")
        self.assertIn("proper stories", page)
        self.assertIn("story, open world, long", page)

    def test_review_bad_id(self):
        for rid in ("nope", "0" * 24):
            self.assertEqual(self.client.get(f"/reviews/{rid}/edit").status_code, 404)
            self.assertEqual(self.client.post(f"/reviews/{rid}/delete").status_code, 404)

    def test_game_with_reviews_not_deleted(self):
        self.post("/games/new", GAME)
        self.post("/reviews/new", {**REVIEW, "game_id": "999"})
        self.assertIn("has reviews", self.post("/games/999/delete"))
        self.assertIsNotNone(game(999))

    def test_mongo_down(self):
        dead = MongoClient("mongodb://127.0.0.1:1", serverSelectionTimeoutMS=200)
        self.addCleanup(dead.close)
        with patch.object(db, "mongo", dead):
            response = self.client.get("/reviews")
            blocked = self.client.post("/games/2424420/delete")
        self.assertEqual((response.status_code, blocked.status_code), (503, 503))
        self.assertIn("MongoDB", response.get_data(as_text=True))
        self.assertIsNotNone(game(2424420))


if __name__ == "__main__":
    unittest.main()
