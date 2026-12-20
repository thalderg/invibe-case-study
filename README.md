# InVibe – Mini gestionale pratiche, rate e bonifici

Prototipo per l'assessment InVibe: importa una pratica di viaggio di gruppo (JSON), calcola quote e
rate, importa i bonifici (CSV), li imputa alle rate e mostra la situazione della pratica.
Python + SQLite + FastAPI. Dati interamente fittizi, nessun servizio esterno.

Dettagli su tecnologie, scelte tecniche, test e spiegazione dei rischi:
[docs/approfondimenti.md](docs/approfondimenti.md) · Diagrammi del modello dati: [docs/diagrammi.md](docs/diagrammi.md)

## 1. Avvio

Requisiti: **Python 3.10+** (SQLite è incluso in Python).

```bash
git clone https://github.com/thalderg/invibe-case-study.git
cd invibe-case-study
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# import dei dati demo (in alternativa: pulsanti nella home)
.venv/bin/python -m app.importa pratica  data/prenotazione_demo_conforme_word.json
.venv/bin/python -m app.importa bonifici data/movimenti_bancari_demo_conforme_word.csv

.venv/bin/uvicorn app.main:app     # avvio
.venv/bin/pytest -v                # 36 test
```

- http://127.0.0.1:8000 – home con elenco pratiche e pulsanti di import
- http://127.0.0.1:8000/pratiche/CASE-1001 – consultazione della pratica
- http://127.0.0.1:8000/docs – API documentate e provabili

Lo schema del database è in [`schema.sql`](schema.sql); le tabelle vengono create al primo avvio.
I dati restano nel file `data/invibe.db` (cancellarlo per ripartire da zero).

## 2. Funzionalità completate

| Requisito | Implementazione |
|---|---|
| **A1** Struttura dei dati | Sezione 3 di questo README; schema in `schema.sql` |
| **A2** Creazione pratica | `importa_pratica`: pratica con `practice_id` e un solo IBAN virtuale, partecipanti e servizi; quota = somma dei servizi; rate 40/30/30 con le scadenze del JSON, prime due arrotondate al centesimo, terza per differenza. Import in transazione; pratica già esistente → errore |
| **A3** Registrazione bonifici | `importa_bonifici`: IBAN → pratica, causale → partecipante; imputazione alle rate in ordine di scadenza; bonifici già importati saltati; bonifici non attribuibili segnalati come "da verificare" e non salvati |
| **A4** Consultazione | Pagina `/pratiche/{codice}` e API `GET /api/pratiche/{codice}`: partecipanti con servizi e quote, rate con scadenza / incassato / residuo, saldi per partecipante, movimenti attribuiti, totali della pratica |

API: `GET /api/pratiche`, `GET /api/pratiche/{codice}` (404 se non esiste),
`POST /api/importa/pratica` (201 / 409 già esistente / 400), `POST /api/importa/bonifici`.
Importi nelle API in centesimi (`18000` = 180,00 €).

I risultati sui dati di esempio coincidono con la tabella "Risultati attesi" dell'assessment,
verificata riga per riga dal test `test_risultati_attesi_assessment`.

## 3. Entità e rapporti (A1)

| Entità | Cosa rappresenta | Rapporti |
|---|---|---|
| **Pratica** | La prenotazione di gruppo (es. CASE-1001), con **un solo IBAN virtuale** | ha 1+ partecipanti; riceve 0+ pagamenti |
| **Partecipante** | Una persona del gruppo | appartiene a 1 pratica; ha 1+ servizi, 3 rate, 0+ pagamenti |
| **Servizio** | Una voce acquistata con il suo prezzo (pacchetto, navetta) | appartiene a 1 partecipante; quota = somma dei servizi |
| **Rata** | Una scadenza del partecipante, con **importo e scadenza** | appartiene a 1 partecipante; coperta da 0+ imputazioni |
| **Pagamento** | Un bonifico ricevuto, come da estratto conto | appartiene a 1 pratica (IBAN) e 1 partecipante (causale) |
| **Imputazione** | La parte di un bonifico assegnata a una rata (tabella ponte pagamento ↔ rata) | un bonifico può coprire più rate e una rata più bonifici |
| **Utente** | L'operatore InVibe che usa il gestionale | **solo descritto**: login e permessi non richiesti, nessuna tabella |

Ogni tabella ha una chiave `id` intera; le chiavi esterne si chiamano `<tabella>_id`; i codici dei
file (`CASE-1001`, `TX-001`) sono `UNIQUE`. Importi in centesimi interi. Incassato e residuo non
sono salvati: si calcolano dalle imputazioni.

Diagramma del database (legenda: `||` esattamente uno · `|{` uno o più · `o{` zero o più):

```mermaid
erDiagram
    PRATICA ||--|{ PARTECIPANTE : "ha"
    PRATICA ||--o{ PAGAMENTO : "riceve (stesso IBAN)"
    PARTECIPANTE ||--|{ SERVIZIO : "acquista"
    PARTECIPANTE ||--|{ RATA : "paga in 3"
    PARTECIPANTE ||--o{ PAGAMENTO : "e' attribuito a"
    PAGAMENTO ||--|{ IMPUTAZIONE : "si divide in"
    RATA ||--o{ IMPUTAZIONE : "viene coperta da"
    UTENTE |o..o{ PAGAMENTO : "registra (non nella demo)"

    PRATICA {
        INTEGER id PK
        TEXT codice UK "CASE-1001"
        TEXT virtual_iban UK "DEMO-IBAN-1001, uno per pratica"
        TEXT destinazione "Zante"
        DATE data_inizio
        DATE data_fine
    }
    PARTECIPANTE {
        INTEGER id PK
        INTEGER pratica_id FK "-> PRATICA"
        TEXT codice "P-001, UNIQUE con pratica_id"
        TEXT nome
        TEXT cognome
    }
    SERVIZIO {
        INTEGER id PK
        INTEGER partecipante_id FK "-> PARTECIPANTE"
        TEXT codice "PACKAGE, NAVETTA"
        TEXT nome
        INTEGER importo_cent "35000 = 350,00 EUR"
    }
    RATA {
        INTEGER id PK
        INTEGER partecipante_id FK "-> PARTECIPANTE"
        INTEGER numero "1..3, UNIQUE con partecipante_id"
        INTEGER percentuale "40, 30, 30"
        DATE scadenza
        INTEGER importo_cent "rata 3 = quota - rata1 - rata2"
    }
    PAGAMENTO {
        INTEGER id PK
        TEXT id_movimento UK "TX-001"
        INTEGER pratica_id FK "-> PRATICA, trovata da iban_virtuale"
        INTEGER partecipante_id FK "-> PARTECIPANTE, trovato da causale"
        DATE data
        TEXT iban_virtuale
        INTEGER importo_cent
        TEXT causale "CASE-1001 Mario Rossi"
    }
    IMPUTAZIONE {
        INTEGER id PK
        INTEGER pagamento_id FK "-> PAGAMENTO"
        INTEGER rata_id FK "-> RATA"
        INTEGER importo_cent "quota del bonifico su quella rata"
    }
    UTENTE {
        INTEGER id PK
        TEXT nome "operatore InVibe"
        TEXT ruolo "solo descritto, niente login"
    }
```

**Semplificazioni per la demo**: nessun utente né login; esattamente 3 rate per partecipante;
servizi registrati per partecipante (nessun catalogo); un solo database locale SQLite.

## 4. Limiti noti

- Nessun login né permessi: chiunque raggiunga l'app vede tutto (gira solo in locale).
- La pratica non è modificabile dopo l'import (né partecipanti né servizi).
- La causale deve contenere codice pratica e "nome cognome" (tolleranza solo su maiuscole e spazi); i bonifici "da verificare" sono elencati ma non salvati in una coda.
- Pulsanti e API importano solo i file demo in `data/`; da terminale qualsiasi file. Nessun caricamento dal browser.
- Nessun pagamento cumulativo (come da testo); solo euro, massimo 2 decimali.
- Le rate scadute non vengono evidenziate.
- I file demo hanno i nomi ricevuti (`..._conforme_word`), diversi da quelli citati nel testo.

## 5. Parte B – Rischi

| # | Rischio | Conseguenza concreta per InVibe | Probabilità | Impatto | Contromisura proposta |
|---|---|---|---|---|---|
| 1 | **Pagamenti** – bonifico attribuito al partecipante sbagliato o non attribuibile (causale scritta male, omonimi, un genitore che paga con il proprio nome) | Chi ha pagato risulta in debito e riceve solleciti sbagliati, mentre la rata di un altro risulta saldata; i conti non tornano con la banca | Alta | Alto | Mai attribuire "indovinando": coda "da verificare" assegnata a un operatore; riconciliazione giornaliera con la banca; istruzioni di pagamento con causale precompilata per partecipante |
| 2 | **Accesso ai dati dei partecipanti** – un partecipante, o chiunque, vede i dati degli altri | Violazione GDPR su nomi, importi e documenti: notifica al Garante, sanzioni, danno di reputazione | Alta (senza controlli) | Alto | Login e ruoli; controllo lato server che ognuno veda solo i propri dati; identificatori non indovinabili; HTTPS; log degli accessi |
| 3 | **Modifiche alla pratica a pagamenti iniziati** – ritiro, cambio di servizio, aggiunta di una persona | Rate ricalcolate che "cancellano" quanto già pagato, rimborsi dimenticati, totali che non corrispondono più alla banca | Alta | Alto | Mai cancellare (stato "ritirato"); ricalcolo solo del residuo sulle rate future; eccedenze come credito o rimborso con approvazione; modifiche tracciate |
| 4 | **Rate scadute non segnalate** | Il viaggio parte con quote non incassate mentre i fornitori sono già stati pagati | Alta | Alto | Stato della rata calcolato dalla data; vista delle rate scadute; promemoria e solleciti automatici; documenti di viaggio solo a saldo avvenuto |
| 5 | **Eventi persi verso i sistemi esterni** – fattura o email non partita perché il sistema esterno non era raggiungibile | Bonifico registrato ma fattura mai emessa (problema fiscale), oppure fatture doppie con retry ingenui | Media | Alto | Pattern *outbox* con retry, invio idempotente, allarme sugli eventi rimasti in coda |

Spiegazione dei rischi, spunto sull'audit e rischi già mitigati nel prototipo:
[docs/approfondimenti.md](docs/approfondimenti.md#4-rischi-della-parte-b-spiegati).

## 6. Come ho usato l'AI

- **Strumenti**: Claude Code (Anthropic), per analisi dei requisiti, discussione delle scelte, codice, test, diagrammi e documentazione.
- **Mie decisioni**: stack (Python + SQLite) e semplicità di installazione; chiavi primarie intere ovunque dopo aver notato l'incoerenza dei nomi delle chiavi; errore su pratica duplicata e salto dei bonifici già importati; separazione tra API (codici di stato corretti) e pagine; scelta e valutazione dei 5 rischi.
- **Generato con l'AI e rivisto da me**: codice in `app/`, test, diagrammi Mermaid, bozza di questo README.
- **Verifica**: test confrontati con la tabella dei risultati attesi; casi limite e sequenze casuali di bonifici; codice "rotto" di proposito per controllare che i test falliscano davvero; prova manuale di comandi, pagina e `/docs`.
- **Problemi trovati e risolti**: nomi delle chiavi incoerenti nello schema; una sintassi valida solo da Python 3.12; endpoint di import che restituivano HTML con status 200 anche in caso di errore (ora 201/409/400); protezione delle chiavi esterne non coperta da un test.
- **Limiti e ipotesi**: vedi sezione 4.
- **Tempo impiegato: circa 5 ore**
  - *~2 ore* – comprensione della richiesta e della terminologia gestionale e pianificazione del lavoro.
  - *~3 ore* – sviluppo con l'AI e verifica di ogni passo, analisi dei rischi e revisione del README.
