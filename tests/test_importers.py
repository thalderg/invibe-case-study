import copy
import json

import pytest

from app.db import ROOT, connect, init_db
from app.importers import ErroreImport, importa_pratica

JSON_DEMO = ROOT / "data" / "prenotazione_demo_conforme_word.json"


@pytest.fixture
def conn():
    """Database nuovo e vuoto per ogni test."""
    c = connect(":memory:")
    init_db(c)
    return c


@pytest.fixture
def dati():
    return json.loads(JSON_DEMO.read_text())


def conta(conn, tabella):
    return conn.execute(f"SELECT COUNT(*) FROM {tabella}").fetchone()[0]


def rate_di(conn, nome):
    return [
        (r["numero"], r["scadenza"], r["importo_cent"])
        for r in conn.execute(
            "SELECT r.* FROM rata r JOIN partecipante p ON p.id = r.partecipante_id"
            " WHERE p.nome = ? ORDER BY r.numero",
            (nome,),
        )
    ]


def test_import_demo(conn, dati):
    importa_pratica(conn, dati)

    pratica = conn.execute("SELECT * FROM pratica").fetchone()
    assert (pratica["codice"], pratica["virtual_iban"]) == ("CASE-1001", "DEMO-IBAN-1001")
    assert conta(conn, "partecipante") == 2
    assert conta(conn, "servizio") == 3

    # Valori attesi dal documento dell'assessment
    assert rate_di(conn, "Mario") == [
        (1, "2026-12-15", 18000), (2, "2027-02-15", 13500), (3, "2027-04-15", 13500)]
    assert rate_di(conn, "Giulia") == [
        (1, "2026-12-15", 14000), (2, "2027-02-15", 10500), (3, "2027-04-15", 10500)]


def test_secondo_import_rifiutato(conn, dati):
    importa_pratica(conn, dati)
    with pytest.raises(ErroreImport, match="esiste già"):
        importa_pratica(conn, dati)
    assert conta(conn, "pratica") == 1


def test_un_solo_partecipante_rifiutato(conn, dati):
    dati["participants"] = dati["participants"][:1]
    with pytest.raises(ErroreImport, match="almeno 2"):
        importa_pratica(conn, dati)
    assert conta(conn, "pratica") == 0


def test_errore_a_meta_annulla_tutto(conn, dati):
    # Giulia (seconda) ha un importo con 3 decimali: l'errore arriva DOPO
    # che pratica e Mario sono gia' stati inseriti -> la transazione li annulla.
    dati = copy.deepcopy(dati)
    dati["participants"][1]["services"][0]["amount_eur"] = "350.005"
    with pytest.raises(ValueError):
        importa_pratica(conn, dati)
    for tabella in ["pratica", "partecipante", "servizio", "rata"]:
        assert conta(conn, tabella) == 0
