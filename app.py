"""Game store web app: games are stored in MySQL, reviews in MongoDB."""
import os
import re
from datetime import datetime, timezone
from decimal import Decimal

import mysql.connector
from bson import ObjectId
from flask import Flask, abort, flash, redirect, render_template, request, url_for
from pymongo.errors import PyMongoError

import db

app = Flask(__name__)
app.secret_key = os.urandom(16)  # signs the success and error messages

MAX_INT = 2147483647  # largest value a MySQL INT can hold
DUPLICATE_KEY = 1062  # MySQL error numbers
ROW_IS_REFERENCED = 1451


# ---------- helpers ----------

def query(sql, params=()):
    """Run a SELECT in MySQL and return the rows as dictionaries."""
    conn = db.mysql_conn()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(sql, params)
        return cursor.fetchall()
    finally:
        conn.close()


def execute(sql, params):
    """Run an INSERT, UPDATE or DELETE in MySQL and save the change."""
    conn = db.mysql_conn()
    try:
        conn.cursor().execute(sql, params)
        conn.commit()
    finally:
        conn.close()


def whole_number(text, low, high):
    """Turn text into an int between low and high, or return None."""
    text = text.strip()
    if re.fullmatch(r"[0-9]{1,10}", text) and low <= int(text) <= high:
        return int(text)
    return None


# ---------- games (MySQL) ----------

def all_developers():
    return query("SELECT developer_id, name FROM Developer ORDER BY name")


def all_genres():
    rows = query("SELECT DISTINCT genre FROM Game WHERE genre IS NOT NULL ORDER BY genre")
    return [row["genre"] for row in rows]


def get_game(game_id):
    rows = query("SELECT * FROM Game WHERE game_id = %s", (game_id,))
    if not rows:
        abort(404)
    return rows[0]


def parse_game(form):
    """Check the game form. Returns (values ready for MySQL, list of errors)."""
    errors = []
    title = form.get("title", "").strip()
    genre = form.get("genre", "").strip()
    price = form.get("price", "").strip()
    players = form.get("monthly_player_count", "").strip()

    game_id = whole_number(form.get("game_id", ""), 1, MAX_INT)
    if game_id is None:
        errors.append(f"Game ID must be a whole number from 1 to {MAX_INT}.")
    if not 1 <= len(title) <= 100:
        errors.append("Title is required and can have at most 100 characters.")
    if len(genre) > 50:
        errors.append("Genre can have at most 50 characters.")
    if not re.fullmatch(r"[0-9]{1,4}(\.[0-9]{1,2})?", price):
        errors.append("Price must be between 0 and 9999.99, with at most 2 decimals.")
    if players and whole_number(players, 0, MAX_INT) is None:
        errors.append(f"Monthly players must be empty or a whole number from 0 to {MAX_INT}.")
    developer_id = whole_number(form.get("developer_id", ""), 1, MAX_INT)
    if developer_id not in [d["developer_id"] for d in all_developers()]:
        errors.append("Choose a developer from the list.")

    if errors:
        return {}, errors
    return {
        "game_id": game_id,
        "title": title,
        "genre": genre or None,
        "price": Decimal(price),
        "monthly_player_count": int(players) if players else None,
        "developer_id": developer_id,
    }, []


def game_form(form, errors=(), editing=False):
    page = render_template("game_form.html", form=form, errors=errors, editing=editing,
                           developers=all_developers(), genres=all_genres())
    return page, 400 if errors else 200


@app.get("/")
def home():
    return redirect(url_for("games"))


@app.get("/games")
def games():
    q = request.args.get("q", "").strip()
    genre = request.args.get("genre", "")
    # LOCATE finds plain text, so % and _ in a search have no special meaning.
    rows = query(
        """SELECT g.*, d.name AS developer
           FROM Game g JOIN Developer d ON g.developer_id = d.developer_id
           WHERE (LOCATE(%s, g.title) > 0 OR LOCATE(%s, d.name) > 0)
             AND (%s = '' OR g.genre = %s)
           ORDER BY g.title""",
        (q, q, genre, genre),
    )
    return render_template("games.html", games=rows, genres=all_genres(), q=q, genre=genre)


@app.route("/games/new", methods=["GET", "POST"])
def new_game():
    if request.method == "GET":
        return game_form({})
    values, errors = parse_game(request.form)
    if errors:
        return game_form(request.form, errors)
    try:
        execute(
            """INSERT INTO Game (game_id, title, genre, price, monthly_player_count, developer_id)
               VALUES (%(game_id)s, %(title)s, %(genre)s, %(price)s,
                       %(monthly_player_count)s, %(developer_id)s)""",
            values,
        )
    except mysql.connector.IntegrityError as error:
        if error.errno != DUPLICATE_KEY:
            raise
        return game_form(request.form, [f"Game ID {values['game_id']} already exists."])
    flash(f"{values['title']} was added.", "success")
    return redirect(url_for("games"))


@app.route("/games/<int:game_id>/edit", methods=["GET", "POST"])
def edit_game(game_id):
    game = get_game(game_id)
    if request.method == "GET":
        return game_form(game, editing=True)
    # The ID always comes from the URL, so editing can never change it.
    form = {**request.form.to_dict(), "game_id": str(game_id)}
    values, errors = parse_game(form)
    if errors:
        return game_form(form, errors, editing=True)
    execute(
        """UPDATE Game SET title = %(title)s, genre = %(genre)s, price = %(price)s,
                  monthly_player_count = %(monthly_player_count)s, developer_id = %(developer_id)s
           WHERE game_id = %(game_id)s""",
        values,
    )
    flash(f"{values['title']} was updated.", "success")
    return redirect(url_for("games"))


@app.post("/games/<int:game_id>/delete")
def delete_game(game_id):
    title = get_game(game_id)["title"]
    # MySQL blocks the delete when purchases exist (foreign key), but it cannot
    # see MongoDB, so the app has to check the reviews itself.
    if db.reviews().find_one({"game_id": game_id}):
        flash(f"{title} has reviews and cannot be deleted.", "error")
        return redirect(url_for("games"))
    try:
        execute("DELETE FROM Game WHERE game_id = %s", (game_id,))
        flash(f"{title} was deleted.", "success")
    except mysql.connector.IntegrityError as error:
        if error.errno != ROW_IS_REFERENCED:
            raise
        flash(f"{title} has purchases and cannot be deleted.", "error")
    return redirect(url_for("games"))


# ---------- reviews (MongoDB) ----------

def game_titles():
    """{game_id: title} from MySQL. Reviews store only the ID."""
    return {row["game_id"]: row["title"]
            for row in query("SELECT game_id, title FROM Game ORDER BY title")}


def customer_names():
    return {row["customer_id"]: row["name"]
            for row in query("SELECT customer_id, name FROM Customer ORDER BY name")}


def get_review(review_id):
    review = None
    if ObjectId.is_valid(review_id):
        review = db.reviews().find_one({"_id": ObjectId(review_id)})
    return review or abort(404)


def parse_review(form):
    """Check the review form. Returns (values ready for MongoDB, list of errors)."""
    errors = []
    game_id = whole_number(form.get("game_id", ""), 1, MAX_INT)
    customer_id = whole_number(form.get("customer_id", ""), 1, MAX_INT)
    rating = whole_number(form.get("rating", ""), 1, 5)
    # Browsers send a line break as \r\n. Store it as one character.
    text = form.get("text", "").replace("\r\n", "\n").strip()
    tags = [tag.strip() for tag in form.get("tags", "").split(",") if tag.strip()]

    # MongoDB has no foreign keys, so check that both IDs exist in MySQL.
    if game_id not in game_titles():
        errors.append("Choose a game from the list.")
    if customer_id not in customer_names():
        errors.append("Choose a customer from the list.")
    if rating is None:
        errors.append("Choose a rating from 1 to 5.")
    if not 1 <= len(text) <= 1000:
        errors.append("Review text is required and can have at most 1000 characters.")

    if errors:
        return {}, errors
    return {"game_id": game_id, "customer_id": customer_id, "rating": rating,
            "text": text, "tags": tags}, []


def review_form(form, errors=(), editing=False):
    page = render_template("review_form.html", form=form, errors=errors, editing=editing,
                           titles=game_titles(), customers=customer_names())
    return page, 400 if errors else 200


@app.get("/reviews")
def reviews():
    q = request.args.get("q", "").strip()
    game_id = whole_number(request.args.get("game_id", ""), 1, MAX_INT)
    rating = whole_number(request.args.get("rating", ""), 1, 5)

    conditions = {}
    if q:
        # re.escape makes characters like ( and * match themselves.
        contains = {"$regex": re.escape(q), "$options": "i"}
        conditions["$or"] = [{"text": contains}, {"tags": contains}]
    if game_id:
        conditions["game_id"] = game_id
    if rating:
        conditions["rating"] = rating

    found = list(db.reviews().find(conditions).sort("created_at", -1))
    return render_template("reviews.html", reviews=found, titles=game_titles(),
                           customers=customer_names(), q=q, game_id=game_id, rating=rating)


@app.route("/reviews/new", methods=["GET", "POST"])
def new_review():
    if request.method == "GET":
        return review_form({})
    values, errors = parse_review(request.form)
    if errors:
        return review_form(request.form, errors)
    values["created_at"] = datetime.now(timezone.utc)
    db.reviews().insert_one(values)
    flash("The review was added.", "success")
    return redirect(url_for("reviews"))


@app.route("/reviews/<review_id>/edit", methods=["GET", "POST"])
def edit_review(review_id):
    review = get_review(review_id)
    if request.method == "GET":
        review["tags"] = ", ".join(review["tags"])
        return review_form(review, editing=True)
    values, errors = parse_review(request.form)
    if errors:
        return review_form(request.form, errors, editing=True)
    # $set changes only these fields, so created_at keeps its first value.
    db.reviews().update_one({"_id": review["_id"]}, {"$set": values})
    flash("The review was updated.", "success")
    return redirect(url_for("reviews"))


@app.post("/reviews/<review_id>/delete")
def delete_review(review_id):
    review = get_review(review_id)
    db.reviews().delete_one({"_id": review["_id"]})
    flash("The review was deleted.", "success")
    return redirect(url_for("reviews"))


# ---------- error pages ----------

@app.errorhandler(404)
def not_found(error):
    return render_template("error.html", title="Not found",
                           message="This record does not exist. It may have been deleted."), 404


@app.errorhandler(mysql.connector.Error)
def mysql_error(error):
    app.logger.error("MySQL error: %s", error)
    return render_template("error.html", title="MySQL problem",
                           message="The app could not use the MySQL database. Check that MySQL is "
                                   "running, .env is correct and init_db.py has been run."), 503


@app.errorhandler(PyMongoError)
def mongo_error(error):
    app.logger.error("MongoDB error: %s", error)
    return render_template("error.html", title="MongoDB problem",
                           message="The app could not use the MongoDB database. Check that the "
                                   "MongoDB service is running and .env is correct."), 503


if __name__ == "__main__":
    app.run()
