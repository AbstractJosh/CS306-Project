# connects to both databases, settings from .env
import os
from pathlib import Path

import mysql.connector
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv(Path(__file__).with_name(".env"))

MYSQL_DB = os.getenv("MYSQL_DB", "game_store")
MONGO_DB = os.getenv("MONGO_DB", "game_store")

# one client shared by whole app, connects on first use
mongo = MongoClient(
    os.getenv("MONGO_URI", "mongodb://127.0.0.1:27017"),
    serverSelectionTimeoutMS=3000,
)


# opens new mysql connection, closed by caller
def mysql_conn(database=MYSQL_DB):
    return mysql.connector.connect(
        host=os.getenv("MYSQL_HOST", "127.0.0.1"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        user=os.getenv("MYSQL_USER", "root"),
        password=os.getenv("MYSQL_PASSWORD", ""),
        database=database,
    )


# returns mongodb collection that stores reviews
def reviews():
    return mongo[MONGO_DB]["reviews"]
