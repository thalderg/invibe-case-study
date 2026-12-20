"""Connessione al database SQLite e creazione delle tabelle."""
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "invibe.db"
SCHEMA_PATH = ROOT / "schema.sql"


def connect(path=DB_PATH):
    # check_same_thread=False: FastAPI puo' usare la connessione da thread diversi
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row             # righe leggibili per nome colonna
    conn.execute("PRAGMA foreign_keys = ON")   # in SQLite le FK vanno attivate
    return conn


def init_db(conn):
    """Crea le tabelle se non esistono (si puo' lanciare piu' volte)."""
    conn.executescript(SCHEMA_PATH.read_text())
