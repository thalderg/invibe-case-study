import json
import random

import pytest

from app.db import ROOT, connect, init_db
from app.importers import importa_bonifici, importa_pratica, leggi_csv

CSV_DEMO = ROOT / "data" / "movimenti_bancari_demo_conforme_word.csv"
JSON_DEMO = ROOT / "data" / "prenotazione_demo_conforme_word.json"


@pytest.fixture
def conn():
    """Database nuovo con la pratica demo gia' importata (rate Mario 180/135/135)."""
    c = connect(":memory:")
    init_db(c)
    importa_pratica(c, json.loads(JSON_DEMO.read_text()))
    return c


_contatore = 0


def bonifico(importo, causale="CASE-1001 Mario Rossi", iban="DEMO-IBAN-1001"):
    global _contatore
    _contatore += 1
    return {"id_movimento": f"TX-T{_contatore}", "data": "2026-11-20",
            "iban_virtuale": iban, "importo": importo, "causale": causale}


def rate(conn, nome="Mario"):
    """[(incassato, residuo), ...] per rata 1, 2, 3 in centesimi."""
    return [
        (r["incassato"], r["importo_cent"] - r["incassato"])
        for r in conn.execute(
            "SELECT r.importo_cent, COALESCE(SUM(i.importo_cent), 0) AS incassato"
            " FROM rata r JOIN partecipante p ON p.id = r.partecipante_id"
            " LEFT JOIN imputazione i ON i.rata_id = r.id"
            " WHERE p.nome = ? GROUP BY r.id ORDER BY r.numero",
            (nome,),
        )
    ]


def eccedenza_totale(conn):
    pagato = conn.execute("SELECT COALESCE(SUM(importo_cent), 0) FROM pagamento").fetchone()[0]
    imputato = conn.execute("SELECT COALESCE(SUM(importo_cent), 0) FROM imputazione").fetchone()[0]
    return pagato - imputato


def conta_pagamenti(conn):
    return conn.execute("SELECT COUNT(*) FROM pagamento").fetchone()[0]


# --- Dati demo: valori attesi dal documento -------------------------------

def test_csv_demo(conn):
    esito = importa_bonifici(conn, leggi_csv(CSV_DEMO))
    assert esito["importati"] == ["TX-001", "TX-002"]
    assert rate(conn, "Mario") == [(15000, 3000), (0, 13500), (0, 13500)]
    assert rate(conn, "Giulia") == [(10000, 4000), (0, 10500), (0, 10500)]


# --- Imputazione: casi limite ---------------------------------------------

@pytest.mark.parametrize("importo, attese", [
    ("180.00", [(18000, 0), (0, 13500), (0, 13500)]),       # esattamente la rata 1
    ("200.00", [(18000, 0), (2000, 11500), (0, 13500)]),    # supera la rata 1
    ("360.00", [(18000, 0), (13500, 0), (4500, 9000)]),     # 80% della quota
    ("450.00", [(18000, 0), (13500, 0), (13500, 0)]),       # tutto in una volta
])
def test_imputazione_in_ordine_di_scadenza(conn, importo, attese):
    importa_bonifici(conn, [bonifico(importo)])
    assert rate(conn) == attese
    assert eccedenza_totale(conn) == 0


def test_due_bonifici_si_sommano(conn):
    importa_bonifici(conn, [bonifico("150.00"), bonifico("100.00")])
    assert rate(conn) == [(18000, 0), (7000, 6500), (0, 13500)]


def test_bonifico_oltre_la_quota_genera_eccedenza(conn):
    esito = importa_bonifici(conn, [bonifico("500.00")])
    assert esito["importati"]                      # salvato comunque: i soldi sono in banca
    assert rate(conn) == [(18000, 0), (13500, 0), (13500, 0)]
    assert eccedenza_totale(conn) == 5000


def test_regola_su_bonifici_casuali(conn):
    """Qualunque sequenza di bonifici: residui mai negativi, nessun centesimo perso."""
    caso = random.Random(42)
    righe = [bonifico(f"{caso.randint(1, 9000) / 100:.2f}", causale=caso.choice(
        ["CASE-1001 Mario Rossi", "CASE-1001 Giulia Bianchi"])) for _ in range(200)]
    importa_bonifici(conn, righe)

    for nome in ("Mario", "Giulia"):
        for incassato, residuo in rate(conn, nome):
            assert incassato >= 0 and residuo >= 0
    pagato = sum(int(round(float(r["importo"]) * 100)) for r in righe)
    imputato = conn.execute("SELECT SUM(importo_cent) FROM imputazione").fetchone()[0]
    assert imputato + eccedenza_totale(conn) == pagato


# --- Reimport -------------------------------------------------------------

def test_reimport_non_crea_doppioni(conn):
    importa_bonifici(conn, leggi_csv(CSV_DEMO))
    esito = importa_bonifici(conn, leggi_csv(CSV_DEMO))
    assert esito["gia_importati"] == ["TX-001", "TX-002"]
    assert conta_pagamenti(conn) == 2
    assert rate(conn, "Mario") == [(15000, 3000), (0, 13500), (0, 13500)]


# --- Bonifici non attribuibili --------------------------------------------

@pytest.mark.parametrize("riga, motivo", [
    (bonifico("100.00", iban="DEMO-IBAN-9999"), "nessuna pratica con IBAN"),
    (bonifico("100.00", causale="CASE-1001 Mario Rosi"), "nessun partecipante"),
    (bonifico("100.00", causale="CASE-2002 Mario Rossi"), "non contiene il codice"),
])
def test_non_attribuibile_va_in_da_verificare(conn, riga, motivo):
    esito = importa_bonifici(conn, [riga])
    assert esito["importati"] == []
    assert motivo in esito["da_verificare"][0][1]
    assert conta_pagamenti(conn) == 0


def test_causale_tollerante_su_maiuscole_e_spazi(conn):
    esito = importa_bonifici(conn, [bonifico("10.00", causale="  case-1001   mario ROSSI ")])
    assert len(esito["importati"]) == 1
