import os

import psycopg
from psycopg.rows import dict_row

DATABASE_URL = os.getenv("DATABASE_URL", "").strip()


def connect():
    if not DATABASE_URL:
        raise RuntimeError("Chua cau hinh DATABASE_URL.")
    url = DATABASE_URL
    if "sslmode=" not in url:
        url += ("&" if "?" in url else "?") + "sslmode=require"
    return psycopg.connect(url, row_factory=dict_row)


def fetch_all(query, params=()):
    with connect() as conn, conn.cursor() as cur:
        cur.execute(query, params)
        return cur.fetchall()


def fetch_one(query, params=()):
    with connect() as conn, conn.cursor() as cur:
        cur.execute(query, params)
        return cur.fetchone() if cur.description is not None else None


def execute(query, params=()):
    with connect() as conn, conn.cursor() as cur:
        cur.execute(query, params)
        return cur.fetchone() if cur.description is not None else None
