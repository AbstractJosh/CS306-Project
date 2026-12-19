# game store web app, games in mysql, reviews in mongodb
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
app.secret_key = os.urandom(16)  # signs success and error messages

MAX_INT = 2147483647  # largest value mysql int can hold
DUPLICATE_KEY = 1062  # mysql error codes, checked to show clear messages
ROW_IS_REFERENCED = 1451


# ---------- helpers ----------

# runs select query in mysql, returns rows as dictionaries
def query(sql, params=()):
    conn = db.mysql_conn()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(sql, params)
        return cursor.fetchall()
    finally:
        conn.close()


# runs insert, update or delete in mysql and saves change
def execute(sql, params):
    conn = db.mysql_conn()
    try:
        conn.cursor().execute(sql, params)
        conn.commit()
    finally:
        conn.close()


# converts text to whole number between low and high, returns none if invalid
def whole_number(text, low, high):
    text = text.strip()
    if re.fullmatch(r"[0-9]{1,10}", text) and low <= int(text) <= high:
        return int(text)
    return None


# ---------- games (mysql) ----------

# lists all developers for dropdown
def all_developers():
    return query("SELECT developer_id, name FROM Developer ORDER BY name")


# lists genres already used by games
def all_genres():
    rows = query("SELECT DISTINCT genre FROM Game WHERE genre IS NOT NULL ORDER BY genre")
    return [row["genre"] for row in rows]


# finds game by id, shows 404 page if missing
def get_game(game_id):
    rows = query("SELECT * FROM Game WHERE game_id = %s", (game_id,))
    if not rows:
        abort(404)
    return rows[0]


# checks every field of game form, returns clean values and list of errors
def parse_game(form):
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


# shows add or edit game form, with errors if any
def game_form(form, errors=(), editing=False):
    page = render_template("game_form.html", form=form, errors=errors, editing=editing,
                           developers=all_developers(), genres=all_genres())
    return page, 400 if errors else 200


# sends home page to games page
@app.get("/")
def home():
    return redirect(url_for("games"))


# lists games, filtered by search text and genre
@app.get("/games")
def games():
    q = request.args.get("q", "").strip()
    genre = request.args.get("genre", "")
    # locate treats % and _ as normal text, unlike like
    rows = query(
        """SELECT g.*, d.name AS developer
           FROM Game g JOIN Developer d ON g.developer_id = d.developer_id
           WHERE (LOCATE(%s, g.title) > 0 OR LOCATE(%s, d.name) > 0)
             AND (%s = '' OR g.genre = %s)
           ORDER BY g.title""",
        (q, q, genre, genre),
    )
    return render_template("games.html", games=rows, genres=all_genres(), q=q, genre=genre)


# adds new game to mysql, rejects id already in use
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


# updates existing game in mysql
@app.route("/games/<int:game_id>/edit", methods=["GET", "POST"])
def edit_game(game_id):
    game = get_game(game_id)
    if request.method == "GET":
        return game_form(game, editing=True)
    # takes id from url, so id cannot be changed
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


# deletes game, blocked if it has purchases or reviews
@app.post("/games/<int:game_id>/delete")
def delete_game(game_id):
    title = get_game(game_id)["title"]
    # foreign key blocks games with purchases, reviews are in mongodb so checked here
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


# ---------- reviews (mongodb) ----------

# maps game ids to titles, reviews store only ids
def game_titles():
    return {row["game_id"]: row["title"]
            for row in query("SELECT game_id, title FROM Game ORDER BY title")}


# maps customer ids to names, reviews store only ids
def customer_names():
    return {row["customer_id"]: row["name"]
            for row in query("SELECT customer_id, name FROM Customer ORDER BY name")}


# finds review by id, shows 404 page if missing or invalid
def get_review(review_id):
    review = None
    if ObjectId.is_valid(review_id):
        review = db.reviews().find_one({"_id": ObjectId(review_id)})
    return review or abort(404)


# checks every field of review form, returns clean values and list of errors
def parse_review(form):
    errors = []
    game_id = whole_number(form.get("game_id", ""), 1, MAX_INT)
    customer_id = whole_number(form.get("customer_id", ""), 1, MAX_INT)
    rating = whole_number(form.get("rating", ""), 1, 5)
    # stores browser line breaks as one character
    text = form.get("text", "").replace("\r\n", "\n").strip()
    tags = [tag.strip() for tag in form.get("tags", "").split(",") if tag.strip()]

    # mongodb has no foreign keys, so checks both ids exist in mysql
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


# shows add or edit review form, with errors if any
def review_form(form, errors=(), editing=False):
    page = render_template("review_form.html", form=form, errors=errors, editing=editing,
                           titles=game_titles(), customers=customer_names())
    return page, 400 if errors else 200


# lists reviews newest first, filtered by search text, game and rating
@app.get("/reviews")
def reviews():
    q = request.args.get("q", "").strip()
    game_id = whole_number(request.args.get("game_id", ""), 1, MAX_INT)
    rating = whole_number(request.args.get("rating", ""), 1, 5)

    conditions = {}
    if q:
        # escapes special characters, so ( or * is searched as normal text
        contains = {"$regex": re.escape(q), "$options": "i"}
        conditions["$or"] = [{"text": contains}, {"tags": contains}]
    if game_id:
        conditions["game_id"] = game_id
    if rating:
        conditions["rating"] = rating

    found = list(db.reviews().find(conditions).sort("created_at", -1))
    return render_template("reviews.html", reviews=found, titles=game_titles(),
                           customers=customer_names(), q=q, game_id=game_id, rating=rating)


# adds new review to mongodb with current date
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


# updates existing review in mongodb
@app.route("/reviews/<review_id>/edit", methods=["GET", "POST"])
def edit_review(review_id):
    review = get_review(review_id)
    if request.method == "GET":
        review["tags"] = ", ".join(review["tags"])
        return review_form(review, editing=True)
    values, errors = parse_review(request.form)
    if errors:
        return review_form(request.form, errors, editing=True)
    # set changes only these fields, so created_at stays same
    db.reviews().update_one({"_id": review["_id"]}, {"$set": values})
    flash("The review was updated.", "success")
    return redirect(url_for("reviews"))


# deletes review from mongodb
@app.post("/reviews/<review_id>/delete")
def delete_review(review_id):
    review = get_review(review_id)
    db.reviews().delete_one({"_id": review["_id"]})
    flash("The review was deleted.", "success")
    return redirect(url_for("reviews"))


# ---------- error pages ----------

# shows error page for missing record
@app.errorhandler(404)
def not_found(error):
    return render_template("error.html", title="Not found",
                           message="This record does not exist. It may have been deleted."), 404


# shows error page when mysql fails
@app.errorhandler(mysql.connector.Error)
def mysql_error(error):
    app.logger.error("MySQL error: %s", error)
    return render_template("error.html", title="MySQL problem",
                           message="The app could not use the MySQL database. Check that MySQL is "
                                   "running, .env is correct and init_db.py has been run."), 503


# shows error page when mongodb fails
@app.errorhandler(PyMongoError)
def mongo_error(error):
    app.logger.error("MongoDB error: %s", error)
    return render_template("error.html", title="MongoDB problem",
                           message="The app could not use the MongoDB database. Check that the "
                                   "MongoDB service is running and .env is correct."), 503


if __name__ == "__main__":
    app.run()
