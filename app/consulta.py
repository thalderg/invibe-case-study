"""A4: tutti i numeri della pratica, calcolati in un solo punto.

API e pagina HTML usano entrambe consulta_pratica(), quindi mostrano sempre gli stessi valori.
Importi in centesimi. Incassato, residuo e totali sono calcolati, mai salvati.
"""


def elenco_pratiche(conn) -> list[dict]:
    return [dict(r) for r in conn.execute("SELECT codice, destinazione FROM pratica ORDER BY codice")]


def consulta_pratica(conn, codice: str) -> dict | None:
    pratica = conn.execute("SELECT * FROM pratica WHERE codice = ?", (codice,)).fetchone()
    if pratica is None:
        return None

    partecipanti = []
    for p in conn.execute(
        "SELECT * FROM partecipante WHERE pratica_id = ? ORDER BY codice", (pratica["id"],)
    ).fetchall():
        servizi = [dict(s) for s in conn.execute(
            "SELECT codice, nome, importo_cent FROM servizio WHERE partecipante_id = ? ORDER BY id",
            (p["id"],),
        )]
        rate = [dict(r) for r in conn.execute(
            "SELECT r.numero, r.percentuale, r.scadenza, r.importo_cent,"
            "       COALESCE(SUM(i.importo_cent), 0) AS incassato_cent"
            " FROM rata r LEFT JOIN imputazione i ON i.rata_id = r.id"
            " WHERE r.partecipante_id = ? GROUP BY r.id ORDER BY r.numero",
            (p["id"],),
        )]
        for r in rate:
            r["residuo_cent"] = r["importo_cent"] - r["incassato_cent"]

        pagato = conn.execute(
            "SELECT COALESCE(SUM(importo_cent), 0) FROM pagamento WHERE partecipante_id = ?", (p["id"],)
        ).fetchone()[0]
        quota = sum(s["importo_cent"] for s in servizi)
        incassato = sum(r["incassato_cent"] for r in rate)

        partecipanti.append({
            "codice": p["codice"], "nome": p["nome"], "cognome": p["cognome"],
            "servizi": servizi,
            "quota_cent": quota,
            "rate": rate,
            "incassato_cent": incassato,
            "residuo_cent": quota - incassato,
            "eccedenza_cent": pagato - incassato,   # pagato oltre la quota, da rimborsare o accreditare
        })

    movimenti = []
    for m in conn.execute(
        "SELECT g.*, p.nome, p.cognome FROM pagamento g JOIN partecipante p ON p.id = g.partecipante_id"
        " WHERE g.pratica_id = ? ORDER BY g.data, g.id_movimento",
        (pratica["id"],),
    ).fetchall():
        imputazioni = [dict(i) for i in conn.execute(
            "SELECT r.numero AS rata, i.importo_cent FROM imputazione i JOIN rata r ON r.id = i.rata_id"
            " WHERE i.pagamento_id = ? ORDER BY r.numero",
            (m["id"],),
        )]
        movimenti.append({
            "id_movimento": m["id_movimento"], "data": m["data"], "importo_cent": m["importo_cent"],
            "causale": m["causale"], "partecipante": f"{m['nome']} {m['cognome']}",
            "imputazioni": imputazioni,
            "eccedenza_cent": m["importo_cent"] - sum(i["importo_cent"] for i in imputazioni),
        })

    # Totali della pratica: sempre somma dei valori individuali
    rate_pratica = []
    for numero in sorted({r["numero"] for p in partecipanti for r in p["rate"]}):
        rate_n = [r for p in partecipanti for r in p["rate"] if r["numero"] == numero]
        rate_pratica.append({
            "numero": numero,
            "scadenza": rate_n[0]["scadenza"],
            "importo_cent": sum(r["importo_cent"] for r in rate_n),
            "incassato_cent": sum(r["incassato_cent"] for r in rate_n),
            "residuo_cent": sum(r["residuo_cent"] for r in rate_n),
        })

    return {
        "codice": pratica["codice"],
        "virtual_iban": pratica["virtual_iban"],
        "destinazione": pratica["destinazione"],
        "data_inizio": pratica["data_inizio"],
        "data_fine": pratica["data_fine"],
        "partecipanti": partecipanti,
        "movimenti": movimenti,
        "totali": {
            "quota_cent": sum(p["quota_cent"] for p in partecipanti),
            "incassato_cent": sum(p["incassato_cent"] for p in partecipanti),
            "residuo_cent": sum(p["residuo_cent"] for p in partecipanti),
            "eccedenza_cent": sum(p["eccedenza_cent"] for p in partecipanti),
            "rate": rate_pratica,
        },
    }
