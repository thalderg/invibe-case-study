"""A4 + verifica finale: confronto con la tabella "Risultati attesi" dell'assessment."""
import json

import pytest
from fastapi.testclient import TestClient

from app.consulta import consulta_pratica
from app.db import ROOT, connect, init_db
from app.importers import importa_bonifici, importa_pratica, leggi_csv
from app.main import app, get_conn

JSON_DEMO = ROOT / "data" / "prenotazione_demo_conforme_word.json"
CSV_DEMO = ROOT / "data" / "movimenti_bancari_demo_conforme_word.csv"


@pytest.fixture
def conn():
    c = connect(":memory:")
    init_db(c)
    return c


@pytest.fixture
def conn_demo(conn):
    """Pratica demo + bonifici demo importati."""
    importa_pratica(conn, json.loads(JSON_DEMO.read_text()))
    importa_bonifici(conn, leggi_csv(CSV_DEMO))
    return conn


@pytest.fixture
def client(conn):
    """Client HTTP che usa il database di test invece di data/invibe.db."""
    app.dependency_overrides[get_conn] = lambda: conn
    yield TestClient(app)
    app.dependency_overrides.clear()


def rate(d):
    return [(r["importo_cent"], r["incassato_cent"], r["residuo_cent"]) for r in d["rate"]]


def test_risultati_attesi_assessment(conn_demo):
    d = consulta_pratica(conn_demo, "CASE-1001")
    mario, giulia = d["partecipanti"]

    # Pratica / IBAN virtuale unico
    assert (d["codice"], d["virtual_iban"]) == ("CASE-1001", "DEMO-IBAN-1001")

    # Mario: quota 450 (350 + 100), rate 180/135/135
    assert (mario["nome"], mario["quota_cent"]) == ("Mario", 45000)
    assert [s["importo_cent"] for s in mario["servizi"]] == [35000, 10000]
    # Giulia: quota 350, rate 140/105/105
    assert (giulia["nome"], giulia["quota_cent"]) == ("Giulia", 35000)

    # Totali pratica: 800, rate complessive 320/240/240
    assert d["totali"]["quota_cent"] == 80000

    # Scadenze
    assert [r["scadenza"] for r in d["totali"]["rate"]] == ["2026-12-15", "2027-02-15", "2027-04-15"]

    # Movimenti: TX-001 150 a Mario, TX-002 100 a Giulia
    assert [(m["id_movimento"], m["importo_cent"], m["partecipante"]) for m in d["movimenti"]] == [
        ("TX-001", 15000, "Mario Rossi"), ("TX-002", 10000, "Giulia Bianchi")]

    # Saldo e rate Mario: 150 incassati, 300 residui; rata 1: 150 / 30
    assert (mario["incassato_cent"], mario["residuo_cent"]) == (15000, 30000)
    assert rate(mario) == [(18000, 15000, 3000), (13500, 0, 13500), (13500, 0, 13500)]

    # Saldo e rate Giulia: 100 incassati, 250 residui; rata 1: 100 / 40
    assert (giulia["incassato_cent"], giulia["residuo_cent"]) == (10000, 25000)
    assert rate(giulia) == [(14000, 10000, 4000), (10500, 0, 10500), (10500, 0, 10500)]

    # Saldo pratica: 250 incassati, 550 residui
    assert (d["totali"]["incassato_cent"], d["totali"]["residuo_cent"]) == (25000, 55000)
    # Rate pratica: rata 1 250 / 70; rate 2 e 3: 480 da pagare
    assert rate(d["totali"]) == [(32000, 25000, 7000), (24000, 0, 24000), (24000, 0, 24000)]
    assert sum(r["residuo_cent"] for r in d["totali"]["rate"][1:]) == 48000

    assert d["totali"]["eccedenza_cent"] == 0


def test_pratica_inesistente(conn):
    assert consulta_pratica(conn, "CASE-9999") is None


# --- API e pagine ---------------------------------------------------------

def test_api_pratica(client, conn_demo):
    r = client.get("/api/pratiche/CASE-1001")
    assert r.status_code == 200
    assert r.json()["totali"]["incassato_cent"] == 25000


def test_api_pratica_inesistente_404(client):
    assert client.get("/api/pratiche/CASE-9999").status_code == 404


def test_api_importa_pratica_201_poi_409(client):
    r = client.post("/api/importa/pratica")
    assert r.status_code == 201 and r.json() == {"esito": "creata", "pratica": "CASE-1001"}
    r = client.post("/api/importa/pratica")
    assert r.status_code == 409 and "esiste già" in r.json()["detail"]


def test_api_importa_bonifici_json(client):
    client.post("/api/importa/pratica")
    assert client.post("/api/importa/bonifici").json()["importati"] == ["TX-001", "TX-002"]
    assert client.post("/api/importa/bonifici").json()["gia_importati"] == ["TX-001", "TX-002"]


def test_docs_mostrano_solo_le_api(client):
    percorsi = set(client.get("/openapi.json").json()["paths"])
    assert percorsi == {"/api/pratiche", "/api/pratiche/{codice}", "/api/importa/pratica", "/api/importa/bonifici"}


def test_pagina_pratica_mostra_i_numeri(client, conn_demo):
    html = client.get("/pratiche/CASE-1001").text
    for testo in ["CASE-1001", "DEMO-IBAN-1001", "Mario", "Giulia", "450,00 €", "550,00 €", "15/12/2026", "TX-001"]:
        assert testo in html


def test_pulsanti_import_e_errore_pratica_esistente(client):
    assert "OK: pratica importata" in client.post("/importa/pratica").text
    assert "esiste già" in client.post("/importa/pratica").text
    assert "Importati (2)" in client.post("/importa/bonifici").text
    assert "Già importati (2)" in client.post("/importa/bonifici").text


def test_nomi_con_html_vengono_neutralizzati(client, conn):
    dati = json.loads(JSON_DEMO.read_text())
    dati["participants"][0]["first_name"] = "<script>alert(1)</script>"
    importa_pratica(conn, dati)
    html = client.get("/pratiche/CASE-1001").text
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html
