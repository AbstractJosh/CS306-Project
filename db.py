"""Connections to the two databases. Settings come from the .env file."""
import os
from pathlib import Path

import mysql.connector
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv(Path(__file__).with_name(".env"))

MYSQL_DB = os.getenv("MYSQL_DB", "game_store")
MONGO_DB = os.getenv("MONGO_DB", "game_store")

# One MongoClient is shared by the whole app. It connects on first use.
mongo = MongoClient(
    os.getenv("MONGO_URI", "mongodb://127.0.0.1:27017"),
    serverSelectionTimeoutMS=3000,
)


def mysql_conn(database=MYSQL_DB):
    """Open a MySQL connection. The caller closes it."""
    return mysql.connector.connect(
        host=os.getenv("MYSQL_HOST", "127.0.0.1"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        user=os.getenv("MYSQL_USER", "root"),
        password=os.getenv("MYSQL_PASSWORD", ""),
        database=database,
    )


def reviews():
    """The MongoDB collection that stores game reviews."""
    return mongo[MONGO_DB]["reviews"]
