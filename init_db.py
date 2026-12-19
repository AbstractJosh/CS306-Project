# creates both databases with sample data
# python init_db.py           first setup, stops if database exists
# python init_db.py --reset   deletes and rebuilds both
import json
import sys
from datetime import datetime
from pathlib import Path

import mysql.connector
from pymongo.errors import PyMongoError

import db

HERE = Path(__file__).parent


# runs statements in sql file one by one
def run_sql_file(cursor, path):
    # removes comment lines, then splits statements on ;
    lines = path.read_text(encoding="utf-8").splitlines()
    sql = "\n".join(line for line in lines if not line.startswith("--"))
    for statement in sql.split(";"):
        if statement.strip():
            cursor.execute(statement)


# creates and fills both databases, stops if they exist unless reset is true
def init(reset=False):
    conn = db.mysql_conn(database=None)
    cursor = conn.cursor()
    cursor.execute("SHOW DATABASES")
    existing = []
    if db.MYSQL_DB.lower() in [name.lower() for (name,) in cursor.fetchall()]:
        existing.append(f"MySQL database '{db.MYSQL_DB}'")
    if db.MONGO_DB in db.mongo.list_database_names():
        existing.append(f"MongoDB database '{db.MONGO_DB}'")

    if existing and not reset:
        conn.close()
        sys.exit(
            f"Already exists: {', '.join(existing)}. Nothing was changed.\n"
            "To DELETE and rebuild both databases, run: python init_db.py --reset"
        )

    cursor.execute(f"DROP DATABASE IF EXISTS `{db.MYSQL_DB}`")
    cursor.execute(f"CREATE DATABASE `{db.MYSQL_DB}`")
    cursor.execute(f"USE `{db.MYSQL_DB}`")
    run_sql_file(cursor, HERE / "sql" / "schema.sql")
    run_sql_file(cursor, HERE / "sql" / "data.sql")
    conn.commit()
    conn.close()

    db.mongo.drop_database(db.MONGO_DB)
    documents = json.loads((HERE / "reviews.json").read_text(encoding="utf-8"))
    for document in documents:
        # json has no date type, so converts text to date
        document["created_at"] = datetime.fromisoformat(document["created_at"])
    db.reviews().insert_many(documents)


if __name__ == "__main__":
    try:
        init(reset="--reset" in sys.argv)
    except mysql.connector.Error as error:
        sys.exit(f"MySQL problem: {error}\nCheck that MySQL is running and the password in .env is correct.")
    except PyMongoError as error:
        sys.exit(f"MongoDB problem: {str(error)[:150]}\nCheck that the MongoDB service is running.")
    print("Both databases are ready.")
