"""Import dei file: pratica dal JSON (A2), bonifici dal CSV (A3)."""
import csv

from app.money import calcola_rate, to_cent


class ErroreImport(Exception):
    """Dati non importabili: il messaggio spiega il motivo."""


class PraticaEsistente(ErroreImport):
    """La pratica e' gia' stata importata (nell'API: 409 Conflict)."""


def importa_pratica(conn, dati: dict) -> int:
    """Crea pratica, partecipanti, servizi e rate. Restituisce l'id della pratica.

    Tutto in una transazione: se qualcosa fallisce non viene salvato niente.
    """
    codice = dati["practice_id"]
    partecipanti = dati["participants"]

    # 1. Controlli prima di scrivere qualsiasi cosa
    if len(partecipanti) < 2:
        raise ErroreImport(f"La pratica {codice} deve avere almeno 2 partecipanti")
    for p in partecipanti:
        if not p["services"]:
            raise ErroreImport(f"{p['first_name']} {p['last_name']} non ha servizi")
    if conn.execute("SELECT 1 FROM pratica WHERE codice = ?", (codice,)).fetchone():
        raise PraticaEsistente(f"La pratica {codice} esiste già")

    piano_rate = sorted(dati["installments"], key=lambda r: r["number"])
    percentuali = [r["percent"] for r in piano_rate]

    # 2. Scrittura: "with conn" = transazione (commit se va tutto bene, altrimenti annulla)
    with conn:
        pratica_id = conn.execute(
            "INSERT INTO pratica (codice, virtual_iban, destinazione, data_inizio, data_fine)"
            " VALUES (?, ?, ?, ?, ?)",
            (codice, dati["virtual_iban"], dati.get("destination"),
             dati["turn"]["start_date"], dati["turn"]["end_date"]),
        ).lastrowid

        for p in partecipanti:
            partecipante_id = conn.execute(
                "INSERT INTO partecipante (pratica_id, codice, nome, cognome) VALUES (?, ?, ?, ?)",
                (pratica_id, p["participant_id"], p["first_name"], p["last_name"]),
            ).lastrowid

            # Quota = somma dei servizi del partecipante
            quota = 0
            for s in p["services"]:
                importo = to_cent(s["amount_eur"])
                quota += importo
                conn.execute(
                    "INSERT INTO servizio (partecipante_id, codice, nome, importo_cent) VALUES (?, ?, ?, ?)",
                    (partecipante_id, s["code"], s["name"], importo),
                )

            # Rate: percentuali e scadenze dal JSON, importi da calcola_rate
            for piano, importo in zip(piano_rate, calcola_rate(quota, percentuali)):
                conn.execute(
                    "INSERT INTO rata (partecipante_id, numero, percentuale, scadenza, importo_cent)"
                    " VALUES (?, ?, ?, ?, ?)",
                    (partecipante_id, piano["number"], piano["percent"], piano["due_date"], importo),
                )

    return pratica_id


# ---------------------------------------------------------------- A3: bonifici

def leggi_csv(path) -> list[dict]:
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _normalizza(testo: str) -> str:
    """Minuscole e spazi singoli: 'CASE-1001  Mario ROSSI' -> 'case-1001 mario rossi'."""
    return " ".join(testo.lower().split())


def importa_bonifici(conn, righe: list[dict]) -> dict:
    """Registra i bonifici e li imputa alle rate. Restituisce un resoconto:
    importati, gia_importati, da_verificare (con il motivo).
    """
    esito = {"importati": [], "gia_importati": [], "da_verificare": []}

    for riga in righe:
        id_mov = riga["id_movimento"]

        # Reimport: stesso bonifico gia' registrato -> si salta
        if conn.execute("SELECT 1 FROM pagamento WHERE id_movimento = ?", (id_mov,)).fetchone():
            esito["gia_importati"].append(id_mov)
            continue

        partecipante, motivo = _attribuisci(conn, riga)
        if motivo is None:
            try:
                importo = to_cent(riga["importo"])
                if importo <= 0:
                    motivo = f"importo non valido: {riga['importo']}"
            except ValueError as e:
                motivo = str(e)
        if motivo:
            esito["da_verificare"].append((id_mov, motivo))
            continue

        # Bonifico + imputazioni nella stessa transazione
        with conn:
            pagamento_id = conn.execute(
                "INSERT INTO pagamento (id_movimento, pratica_id, partecipante_id, data,"
                " iban_virtuale, importo_cent, causale) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (id_mov, partecipante["pratica_id"], partecipante["id"], riga["data"],
                 riga["iban_virtuale"], importo, riga["causale"]),
            ).lastrowid
            imputa(conn, pagamento_id, partecipante["id"], importo)
        esito["importati"].append(id_mov)

    return esito


def _attribuisci(conn, riga: dict):
    """IBAN -> pratica, causale -> partecipante. Restituisce (partecipante, None)
    oppure (None, motivo) se il bonifico non e' attribuibile con certezza.
    """
    pratica = conn.execute(
        "SELECT * FROM pratica WHERE virtual_iban = ?", (riga["iban_virtuale"],)
    ).fetchone()
    if pratica is None:
        return None, f"nessuna pratica con IBAN {riga['iban_virtuale']}"

    causale = _normalizza(riga["causale"])
    if _normalizza(pratica["codice"]) not in causale.split():
        return None, f"la causale non contiene il codice {pratica['codice']} della pratica dell'IBAN"

    trovati = [
        p for p in conn.execute("SELECT * FROM partecipante WHERE pratica_id = ?", (pratica["id"],))
        if f" {_normalizza(p['nome'] + ' ' + p['cognome'])} " in f" {causale} "
    ]
    if len(trovati) == 0:
        return None, "nessun partecipante riconosciuto nella causale"
    if len(trovati) > 1:
        return None, "piu' partecipanti riconosciuti nella causale"
    return trovati[0], None


def imputa(conn, pagamento_id: int, partecipante_id: int, importo: int) -> int:
    """Distribuisce il bonifico sulle rate in ordine di scadenza.
    Restituisce l'eccedenza (soldi avanzati dopo aver saldato tutte le rate).
    """
    rate = conn.execute(
        "SELECT r.id, r.importo_cent - COALESCE(SUM(i.importo_cent), 0) AS residuo"
        " FROM rata r LEFT JOIN imputazione i ON i.rata_id = r.id"
        " WHERE r.partecipante_id = ?"
        " GROUP BY r.id ORDER BY r.scadenza, r.numero",
        (partecipante_id,),
    ).fetchall()

    rimanente = importo
    for rata in rate:
        if rimanente == 0:
            break
        quota = min(rata["residuo"], rimanente)   # mai piu' di quanto manca: residuo mai < 0
        if quota > 0:
            conn.execute(
                "INSERT INTO imputazione (pagamento_id, rata_id, importo_cent) VALUES (?, ?, ?)",
                (pagamento_id, rata["id"], quota),
            )
            rimanente -= quota
    return rimanente
