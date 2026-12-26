import sqlite3
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent.parent
DATABASE_PATH = PROJECT_DIR / "database" / "travel.db"


def get_connection():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def fetch_all(sql, parameters=()):
    connection = get_connection()

    try:
        cursor = connection.execute(sql, parameters)
        return cursor.fetchall()
    finally:
        connection.close()


def fetch_one(sql, parameters=()):
    connection = get_connection()

    try:
        cursor = connection.execute(sql, parameters)
        return cursor.fetchone()
    finally:
        connection.close()


def execute(sql, parameters=()):
    connection = get_connection()

    try:
        cursor = connection.execute(sql, parameters)
        connection.commit()
        return cursor.lastrowid
    finally:
        connection.close()