"""
KSP Crime Analytics Platform — Database Layer
"""

import os
import sqlite3
from contextlib import contextmanager

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DB_PATH = os.path.join(BASE_DIR, "data", "crime.db")


def get_connection():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


@contextmanager
def get_db():
    conn = get_connection()
    try:
        yield conn
    finally:
        conn.close()


def query_db(sql: str, params: tuple = (), one: bool = False):
    with get_db() as conn:
        cur = conn.execute(sql, params)
        rows = cur.fetchall()
        result = [dict(r) for r in rows]
        return result[0] if (one and result) else result


def execute_db(sql: str, params: tuple = ()):
    with get_db() as conn:
        conn.execute(sql, params)
        conn.commit()

