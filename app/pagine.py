"""HTML delle pagine, scritto con le f-string. Grafica volutamente essenziale."""
from html import escape

from app.money import format_eur

STILE = """
<style>
  body { font-family: system-ui, sans-serif; max-width: 960px; margin: 2rem auto; padding: 0 1rem; }
  table { border-collapse: collapse; margin: .5rem 0 1.5rem; }
  th, td { border: 1px solid #ccc; padding: .3rem .6rem; text-align: left; }
  td.num, th.num { text-align: right; }
  tr.totale td { font-weight: bold; }
  .msg { padding: .6rem 1rem; background: #eef; border-left: 4px solid #44a; }
  .errore { background: #fee; border-color: #a44; }
  .avviso { color: #a44; font-weight: bold; }
</style>
"""


def e(testo) -> str:
    """Escape dei dati: un nome come '<script>' viene mostrato come testo, non eseguito."""
    return escape(str(testo))


def data_it(iso: str) -> str:
    """'2026-12-15' -> '15/12/2026'."""
    anno, mese, giorno = iso.split("-")
    return f"{giorno}/{mese}/{anno}"


def _pagina(titolo: str, corpo: str) -> str:
    return f"<!doctype html><html lang='it'><head><meta charset='utf-8'><title>{e(titolo)}</title>{STILE}</head><body>{corpo}</body></html>"


def pagina_home(pratiche: list[dict], messaggi: list[str] | None = None, errore: bool = False) -> str:
    box = ""
    if messaggi:
        box = f"<div class='msg {'errore' if errore else ''}'>{'<br>'.join(e(m) for m in messaggi)}</div>"
    righe = "".join(
        f"<li><a href='/pratiche/{e(p['codice'])}'>{e(p['codice'])}</a> – {e(p['destinazione'] or '')}</li>"
        for p in pratiche
    ) or "<li>Nessuna pratica: importa la pratica demo.</li>"
    return _pagina("InVibe – Pratiche", f"""
<h1>InVibe – Gestionale pratiche</h1>
{box}
<h2>Import file demo</h2>
<form method="post" action="/importa/pratica" style="display:inline"><button>Importa pratica demo (JSON)</button></form>
<form method="post" action="/importa/bonifici" style="display:inline"><button>Importa bonifici demo (CSV)</button></form>
<h2>Pratiche</h2>
<ul>{righe}</ul>
<p><a href="/docs">API (documentazione interattiva)</a></p>
""")


def _tabella_rate(rate: list[dict], totale: dict) -> str:
    righe = "".join(
        f"<tr><td>Rata {r['numero']}</td><td>{data_it(r['scadenza'])}</td>"
        f"<td class='num'>{format_eur(r['importo_cent'])}</td>"
        f"<td class='num'>{format_eur(r['incassato_cent'])}</td>"
        f"<td class='num'>{format_eur(r['residuo_cent'])}</td></tr>"
        for r in rate
    )
    return f"""<table>
<tr><th>Rata</th><th>Scadenza</th><th class='num'>Importo</th><th class='num'>Incassato</th><th class='num'>Residuo</th></tr>
{righe}
<tr class='totale'><td colspan='2'>Totale</td><td class='num'>{format_eur(totale['quota_cent'])}</td>
<td class='num'>{format_eur(totale['incassato_cent'])}</td><td class='num'>{format_eur(totale['residuo_cent'])}</td></tr>
</table>"""


def _eccedenza(cent: int) -> str:
    return f"<p class='avviso'>Eccedenza non imputata: {format_eur(cent)} (da rimborsare o accreditare)</p>" if cent else ""


def _riga_movimento(m: dict) -> str:
    imputato = ", ".join("rata %s: %s" % (i["rata"], format_eur(i["importo_cent"])) for i in m["imputazioni"])
    if m["eccedenza_cent"]:
        imputato += " + eccedenza " + format_eur(m["eccedenza_cent"])
    return (
        f"<tr><td>{e(m['id_movimento'])}</td><td>{data_it(m['data'])}</td><td>{e(m['partecipante'])}</td>"
        f"<td class='num'>{format_eur(m['importo_cent'])}</td><td>{imputato}</td><td>{e(m['causale'])}</td></tr>"
    )


def pagina_pratica(d: dict) -> str:
    blocchi_partecipanti = ""
    for p in d["partecipanti"]:
        servizi = " + ".join(f"{e(s['nome'])} {format_eur(s['importo_cent'])}" for s in p["servizi"])
        blocchi_partecipanti += f"""
<h3>{e(p['nome'])} {e(p['cognome'])} <small>({e(p['codice'])})</small></h3>
<p>Quota {format_eur(p['quota_cent'])} = {servizi}</p>
{_tabella_rate(p['rate'], p)}
{_eccedenza(p['eccedenza_cent'])}"""

    righe_mov = "".join(_riga_movimento(m) for m in d["movimenti"]) \
        or "<tr><td colspan='6'>Nessun bonifico registrato.</td></tr>"

    t = d["totali"]
    return _pagina(f"Pratica {d['codice']}", f"""
<p><a href="/">← Tutte le pratiche</a></p>
<h1>Pratica {e(d['codice'])}</h1>
<p>IBAN virtuale: <b>{e(d['virtual_iban'])}</b> · {e(d['destinazione'] or '')}
 · {data_it(d['data_inizio'])} – {data_it(d['data_fine'])}</p>

<h2>Partecipanti</h2>
{blocchi_partecipanti}

<h2>Movimenti attribuiti</h2>
<table>
<tr><th>Movimento</th><th>Data</th><th>Partecipante</th><th class='num'>Importo</th><th>Imputato su</th><th>Causale</th></tr>
{righe_mov}
</table>

<h2>Totali pratica</h2>
{_tabella_rate(t['rate'], t)}
{_eccedenza(t['eccedenza_cent'])}
""")
