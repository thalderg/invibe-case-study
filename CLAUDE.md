# CLAUDE.md

Prototipo per un assessment di selezione (InVibe): gestionale di pratiche di viaggio di gruppo con
quote, rate e bonifici. Python + SQLite + FastAPI. Dati solo fittizi. Il requisito ufficiale è in
`docs/Assessment_InVibe.docx`; il README contiene solo ciò che l'assessment richiede; i dettagli (scelte, test, rischi spiegati)
sono in `docs/approfondimenti.md`, i diagrammi in `docs/diagrammi.md`.

## Note locali (facoltative)

La cartella `locale/` non è versionata. Se esiste, i file seguenti contengono preferenze di lavoro e
stato del progetto e hanno la precedenza sulle indicazioni generiche; se manca, si procede con il
resto di questo file.

- @locale/come-lavorare.md
- @locale/stato-progetto.md

## Comandi

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt   # setup (Python >= 3.10)
.venv/bin/pytest -v                                                  # 36 test, devono passare tutti
.venv/bin/uvicorn app.main:app                                       # app su http://127.0.0.1:8000 (/docs per le API)
.venv/bin/python -m app.importa pratica  data/prenotazione_demo_conforme_word.json
.venv/bin/python -m app.importa bonifici data/movimenti_bancari_demo_conforme_word.csv
rm -f data/invibe.db                                                 # ripartire da zero
```

## Architettura

- `schema.sql`: 6 tabelle (pratica, partecipante, servizio, rata, pagamento, imputazione). Niente ORM.
- `app/db.py`: `connect()` (attiva le chiavi esterne) e `init_db()`.
- `app/money.py`: centesimi, formattazione in euro, `calcola_rate`.
- `app/importers.py`: A2 `importa_pratica`; A3 `importa_bonifici` → `_attribuisci` → `imputa`.
- `app/consulta.py`: `consulta_pratica` è l'**unico** punto in cui si calcolano i numeri mostrati.
- `app/main.py`: API JSON (`/api/...`, documentate) e pagine HTML (nascoste da `/docs`).
- `app/pagine.py`: HTML con f-string; mostra solo le colonne scritte esplicitamente.

## Regole del codice

- Importi **sempre in centesimi interi** (`importo_cent`). Mai `float` per i soldi; `Decimal` solo dentro `calcola_rate`.
- L'ultima rata si calcola **per differenza** (quota meno le precedenti), mai con la percentuale.
- Incassato, residuo, eccedenza e totali sono **calcolati**, mai salvati in colonne.
- Chiavi: `id INTEGER PRIMARY KEY` in ogni tabella, FK `<tabella>_id`, codici esterni (`CASE-1001`, `TX-001`) come `UNIQUE`.
- Scritture multiple in una transazione (`with conn:`): tutto o niente.
- SQL sempre con segnaposto `?`, mai valori concatenati nella stringa.
- Ogni dato mostrato nell'HTML passa da `e()` (escape contro XSS).
- Un nuovo calcolo va in `consulta.py` (appare da solo nell'API); per vederlo nella pagina si aggiunge la colonna in `pagine.py`. Nessun meccanismo automatico tra i due: è una scelta voluta.
- Nuovi endpoint API: `summary`, `description` e `responses` con i codici di stato reali.
- Nomi di variabili, funzioni, tabelle e messaggi in italiano, come il resto del codice.

## Attenzione

- SQLite non controlla le chiavi esterne se non c'è `PRAGMA foreign_keys = ON` (in `connect`): non toglierlo, `tests/test_schema.py` lo verifica.
- Lo schema usa `CREATE TABLE IF NOT EXISTS`: dopo una modifica a `schema.sql` bisogna cancellare `data/invibe.db`.
- I test usano `connect(":memory:")` e `app.dependency_overrides[get_conn]`: non devono mai toccare `data/invibe.db`.
- Compatibilità Python 3.10: niente f-string con virgolette annidate dello stesso tipo (sintassi solo 3.12).
- `.venv/`, `*.db`, `.claude/`, `locale/` e `history/` sono esclusi da git (`history/` conserva versioni precedenti, es. il primo README).
- Mantenere 4 dipendenze in `requirements.txt`: aggiungerne una va discusso prima.
- Ogni modifica alla logica va accompagnata da un test; verificare che il test fallisca se la logica viene rotta.
- Rischi e limiti nuovi vanno annotati in `docs/note-rischi.md`.
