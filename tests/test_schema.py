"""Il database stesso protegge i collegamenti (richiede PRAGMA foreign_keys = ON in db.py)."""
import json
import sqlite3

import pytest

from app.db import ROOT, connect, init_db
from app.importers import importa_bonifici, importa_pratica, leggi_csv


@pytest.fixture
def conn():
    c = connect(":memory:")
    init_db(c)
    importa_pratica(c, json.loads((ROOT / "data" / "prenotazione_demo_conforme_word.json").read_text()))
    importa_bonifici(c, leggi_csv(ROOT / "data" / "movimenti_bancari_demo_conforme_word.csv"))
    return c


def test_rata_per_partecipante_inesistente_rifiutata(conn):
    with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
        conn.execute(
            "INSERT INTO rata (partecipante_id, numero, percentuale, scadenza, importo_cent)"
            " VALUES (99, 1, 40, '2026-12-15', 10000)"
        )


def test_non_si_cancella_un_partecipante_che_ha_pagato(conn):
    # Giulia ha rate e un bonifico da 100 EUR: cancellarla lascerebbe quei dati "orfani"
    with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
        conn.execute("DELETE FROM partecipante WHERE nome = 'Giulia'")
