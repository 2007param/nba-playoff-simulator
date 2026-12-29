"""Optional demo accounts and form submissions, stored in a small local SQLite file."""
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path(os.environ.get("NBA_APP_DB", str(Path(__file__).with_name("app_data.sqlite3"))))


def connect():
    conn = sqlite3.connect(DB_PATH, timeout=5)
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY, password_hash TEXT NOT NULL,
            name TEXT, email TEXT, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS submissions (
            id INTEGER PRIMARY KEY, kind TEXT NOT NULL,
            name TEXT, email TEXT, message TEXT, created_at TEXT NOT NULL);
    """)
    return conn


def now():
    return datetime.now(timezone.utc).isoformat()


def hash_password(password, salt=None):
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 200_000)
    return salt.hex() + ":" + digest.hex()


def is_valid_email(email):
    return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email or "")) and len(email) <= 254


def register(username, password, name="", email=""):
    """Return True if created, False if the username is taken."""
    try:
        with closing(connect()) as conn, conn:
            conn.execute("INSERT INTO users VALUES (?, ?, ?, ?, ?)",
                         (username, hash_password(password), name[:100], email, now()))
        return True
    except sqlite3.IntegrityError:
        return False


def authenticate(username, password):
    if not username or not password or len(password) > 128:
        return False
    with closing(connect()) as conn:
        row = conn.execute("SELECT password_hash FROM users WHERE username = ?",
                           (username,)).fetchone()
    if not row:
        return False
    salt = bytes.fromhex(row[0].split(":")[0])
    return hmac.compare_digest(hash_password(password, salt), row[0])


def save(kind, name="", email="", message=""):
    with closing(connect()) as conn, conn:
        conn.execute("INSERT INTO submissions (kind, name, email, message, created_at) "
                     "VALUES (?, ?, ?, ?, ?)", (kind, name[:100], email, message[:2000], now()))


def unsubscribe(email):
    with closing(connect()) as conn, conn:
        conn.execute("DELETE FROM submissions WHERE kind = 'newsletter' AND email = ?", (email,))
