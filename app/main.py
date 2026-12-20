"""App web: API (documentate in /docs) + pagine HTML. Avvio: .venv/bin/uvicorn app.main:app"""
import json
import sqlite3

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import HTMLResponse

from app.consulta import consulta_pratica, elenco_pratiche
from app.db import ROOT, connect, init_db
from app.importers import ErroreImport, PraticaEsistente, importa_bonifici, importa_pratica, leggi_csv
from app.pagine import pagina_home, pagina_pratica

JSON_DEMO = ROOT / "data" / "prenotazione_demo_conforme_word.json"
CSV_DEMO = ROOT / "data" / "movimenti_bancari_demo_conforme_word.csv"

app = FastAPI(
    title="InVibe – Gestionale pratiche",
    description="Prototipo: pratiche di viaggio di gruppo, rate e bonifici. "
                "Tutti gli importi sono in **centesimi** (18000 = 180,00 €).",
)

NON_TROVATA = {404: {"description": "Nessuna pratica con questo codice"}}


def get_conn():
    """Una connessione per richiesta. Nei test viene sostituita con un database in memoria."""
    conn = connect()
    init_db(conn)
    try:
        yield conn
    finally:
        conn.close()


# ================================================================== API (JSON)

@app.get(
    "/api/pratiche", tags=["Consultazione"],
    summary="Elenco delle pratiche",
    description="Restituisce codice e destinazione di tutte le pratiche salvate. Lista vuota se non ne è stata importata nessuna.",
)
def api_elenco(conn=Depends(get_conn)):
    return elenco_pratiche(conn)


@app.get(
    "/api/pratiche/{codice}", tags=["Consultazione"],
    summary="Dettaglio di una pratica (A4)",
    description="Per il codice indicato (es. `CASE-1001`) restituisce: partecipanti con servizi e quota, "
                "le rate di ciascuno con scadenza, incassato e residuo, i bonifici attribuiti con le rate "
                "su cui sono stati imputati, e i totali della pratica. Incassato e residuo sono calcolati "
                "al momento dai bonifici registrati.",
    responses={**NON_TROVATA, 200: {"description": "La pratica con tutti i saldi"}},
)
def api_pratica(codice: str, conn=Depends(get_conn)):
    dati = consulta_pratica(conn, codice)
    if dati is None:
        raise HTTPException(status_code=404, detail=f"Pratica {codice} non trovata")
    return dati


@app.post(
    "/api/importa/pratica", tags=["Import"], status_code=201,
    summary="Importa la pratica demo dal JSON (A2)",
    description="Legge `data/prenotazione_demo_conforme_word.json` e crea pratica, partecipanti, servizi "
                "e rate (40/30/30, la terza per differenza). Tutto o niente: se c'è un errore non viene salvato nulla.",
    responses={
        201: {"description": "Pratica creata"},
        400: {"description": "Dati del JSON non validi (es. meno di 2 partecipanti, importi con 3 decimali)"},
        409: {"description": "La pratica esiste già: non viene sovrascritta"},
    },
)
def api_importa_pratica(conn=Depends(get_conn)):
    dati = json.loads(JSON_DEMO.read_text(encoding="utf-8"))
    try:
        importa_pratica(conn, dati)
    except PraticaEsistente as ex:
        raise HTTPException(status_code=409, detail=str(ex))
    except (ErroreImport, ValueError, sqlite3.IntegrityError) as ex:
        raise HTTPException(status_code=400, detail=str(ex))
    return {"esito": "creata", "pratica": dati["practice_id"]}


@app.post(
    "/api/importa/bonifici", tags=["Import"],
    summary="Importa i bonifici demo dal CSV (A3)",
    description="Legge `data/movimenti_bancari_demo_conforme_word.csv`. Ogni bonifico viene attribuito "
                "(IBAN → pratica, causale → partecipante) e imputato alle rate in ordine di scadenza. "
                "Si può rilanciare senza rischi: i bonifici già registrati vengono saltati. "
                "La risposta elenca `importati`, `gia_importati` e `da_verificare` (bonifici non attribuibili, "
                "con il motivo: non vengono salvati).",
    responses={200: {"description": "Resoconto dell'import, anche se nessun bonifico è nuovo"}},
)
def api_importa_bonifici(conn=Depends(get_conn)):
    esito = importa_bonifici(conn, leggi_csv(CSV_DEMO))
    esito["da_verificare"] = [{"id_movimento": i, "motivo": m} for i, m in esito["da_verificare"]]
    return esito


# ================================================================== Pagine (HTML)
# include_in_schema=False: sono pagine per il browser, non API, quindi non compaiono in /docs.

@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def home(conn=Depends(get_conn)):
    return pagina_home(elenco_pratiche(conn))


@app.get("/pratiche/{codice}", response_class=HTMLResponse, include_in_schema=False)
def pratica(codice: str, conn=Depends(get_conn)):
    dati = consulta_pratica(conn, codice)
    if dati is None:
        raise HTTPException(status_code=404, detail=f"Pratica {codice} non trovata")
    return pagina_pratica(dati)


@app.post("/importa/pratica", response_class=HTMLResponse, include_in_schema=False)
def pulsante_importa_pratica(conn=Depends(get_conn)):
    try:
        importa_pratica(conn, json.loads(JSON_DEMO.read_text(encoding="utf-8")))
        messaggi, errore = ["OK: pratica importata"], False
    except (ErroreImport, ValueError, sqlite3.IntegrityError) as ex:
        messaggi, errore = [f"ERRORE: {ex}"], True
    return pagina_home(elenco_pratiche(conn), messaggi, errore)


@app.post("/importa/bonifici", response_class=HTMLResponse, include_in_schema=False)
def pulsante_importa_bonifici(conn=Depends(get_conn)):
    esito = importa_bonifici(conn, leggi_csv(CSV_DEMO))
    messaggi = [
        f"Importati ({len(esito['importati'])}): {', '.join(esito['importati']) or 'nessuno'}",
        f"Già importati ({len(esito['gia_importati'])}): {', '.join(esito['gia_importati']) or 'nessuno'}",
        f"Da verificare ({len(esito['da_verificare'])}): "
        + (", ".join(f"{i} – {m}" for i, m in esito["da_verificare"]) or "nessuno"),
    ]
    return pagina_home(elenco_pratiche(conn), messaggi, bool(esito["da_verificare"]))
