"""Tiny database layer. Everything lives in one SQLite file on the phone (set by local_api.init)."""
import re
import sqlite3
from pathlib import Path

from schema_text import TEXT

PG = False            # kept so older code paths still read it
ON_VERCEL = False
URL = ""
ROOT = Path(__file__).parent
SQLITE_PATH = Path("finora.db")
_ready = False
# columns added after the first release. Existing databases get them here; new ones already have them (the error is ignored).
MIGRATIONS = ["ALTER TABLE ledger ADD COLUMN emi REAL DEFAULT 0", "ALTER TABLE ledger ADD COLUMN emi_first TEXT",
              "ALTER TABLE users ADD COLUMN tv INTEGER DEFAULT 0", "ALTER TABLE cards ADD COLUMN carry REAL DEFAULT 0",
              "ALTER TABLE people ADD COLUMN phone TEXT DEFAULT ''", "ALTER TABLE people ADD COLUMN auto_remind INTEGER DEFAULT 0",
              "ALTER TABLE users ADD COLUMN remind_msg TEXT DEFAULT ''",
              "ALTER TABLE people ADD COLUMN remind_every INTEGER DEFAULT 0", "ALTER TABLE people ADD COLUMN last_reminded TEXT",
              "ALTER TABLE people ADD COLUMN remind_tone TEXT DEFAULT ''", "ALTER TABLE users ADD COLUMN remind_tone TEXT DEFAULT 'pro'",
              "ALTER TABLE people ADD COLUMN remind_hours INTEGER DEFAULT 0", "ALTER TABLE people ADD COLUMN last_reminded_at TEXT"]


def set_path(p):
    """Point the app at its database file (and make sure it is set up again)."""
    global SQLITE_PATH, _ready
    SQLITE_PATH = Path(p)
    SQLITE_PATH.parent.mkdir(parents=True, exist_ok=True)
    _ready = False


def usable():
    return True


def _conn():
    c = sqlite3.connect(str(SQLITE_PATH), timeout=20)
    c.row_factory = sqlite3.Row
    return c


def q(sql, args=(), one=False):
    init()
    c = _conn()
    try:
        rows = [dict(r) for r in c.execute(sql, args).fetchall()]
    finally:
        c.close()
    return (rows[0] if rows else None) if one else rows


def run(sql, args=()):
    """Run a write. Nothing returned."""
    init()
    c = _conn()
    try:
        with c:
            c.execute(sql, args)
    finally:
        c.close()


def ins(sql, args=()):
    """INSERT that returns the new row id (works on every Android version)."""
    init()
    c = _conn()
    try:
        with c:
            return c.execute(sql, args).lastrowid
    finally:
        c.close()


def init():
    global _ready
    if _ready:
        return
    _ready = True
    text = re.sub(r"--[^\n]*", "", TEXT)
    c = _conn()
    try:
        for stmt in [s.strip() for s in text.split(";") if s.strip()] + MIGRATIONS:
            try:
                with c:
                    c.execute(stmt)
            except sqlite3.OperationalError:
                if stmt.startswith("ALTER"):
                    continue                      # column already there
                raise
    finally:
        c.close()
