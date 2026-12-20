# InVibe – Mini gestionale pratiche, rate e bonifici

Prototipo per l'assessment InVibe. Importa una pratica di viaggio di gruppo da JSON, calcola quote
e rate di ogni partecipante, importa i bonifici bancari da CSV, li attribuisce e li imputa alle rate,
e mostra la situazione della pratica (pagina web + API).

Dati **interamente fittizi**. Nessun servizio esterno, nessun account, nessuna dipendenza a pagamento.

---

## 1. Avvio rapido

Requisiti: **Python 3.10 o superiore**. Il database (SQLite) è incluso in Python: non va installato nulla.

```bash
git clone https://github.com/thalderg/invibe-case-study.git
cd invibe-case-study
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

**Importare i dati demo** (oppure con i pulsanti nella pagina, vedi sotto):

```bash
.venv/bin/python -m app.importa pratica  data/prenotazione_demo_conforme_word.json
.venv/bin/python -m app.importa bonifici data/movimenti_bancari_demo_conforme_word.csv
```

**Avviare l'app**:

```bash
.venv/bin/uvicorn app.main:app
```

Poi aprire:

| Indirizzo | Cosa mostra |
|---|---|
| http://127.0.0.1:8000 | Home: elenco pratiche e pulsanti "Importa pratica demo" / "Importa bonifici demo" |
| http://127.0.0.1:8000/pratiche/CASE-1001 | Consultazione della pratica (A4) |
| http://127.0.0.1:8000/docs | API documentate e provabili dal browser |

**Eseguire i test**:

```bash
.venv/bin/pytest -v
```

**Ripartire da zero**: cancellare `data/invibe.db` (viene ricreato al primo uso).
I dati restano salvati su file: sopravvivono a refresh della pagina e riavvio dell'app.

---

## 2. Funzionalità completate

| Requisito | Dove | Come |
|---|---|---|
| **A1** Entità e rapporti | questo README, §4 | Diagramma ER con chiavi, diagramma del flusso, descrizione delle entità |
| **A2** Creazione pratica | `app/importers.py` → `importa_pratica` | Legge il JSON, salva pratica con `practice_id` e IBAN virtuale unico, partecipanti, servizi; quota = somma dei servizi; 3 rate 40/30/30 con le scadenze del JSON, prime due arrotondate al centesimo, terza per differenza |
| **A3** Registrazione bonifici | `app/importers.py` → `importa_bonifici` | IBAN → pratica, causale → partecipante; bonifico imputato alle rate in ordine di scadenza (rata 1, poi 2, poi 3) |
| **A4** Consultazione | `app/consulta.py` + pagina e API | Pratica, partecipanti con servizi e quote, rate con scadenza / incassato / residuo, saldi per partecipante, movimenti attribuiti, totali della pratica |

**Comandi e indirizzi disponibili**

| Tipo | Comando / endpoint | Descrizione |
|---|---|---|
| Terminale | `python -m app.importa pratica <file.json>` | Import pratica (A2) |
| Terminale | `python -m app.importa bonifici <file.csv>` | Import bonifici (A3), con resoconto importati / già importati / da verificare |
| API | `GET /api/pratiche` | Elenco pratiche |
| API | `GET /api/pratiche/{codice}` | Dettaglio completo della pratica (A4) · 404 se non esiste |
| API | `POST /api/importa/pratica` | Import della pratica demo · 201 creata · 409 già esistente · 400 dati non validi |
| API | `POST /api/importa/bonifici` | Import dei bonifici demo · resoconto in JSON |
| Pagina | `/` e `/pratiche/{codice}` | Interfaccia web essenziale |

Gli importi nelle API sono in **centesimi** (`18000` = 180,00 €); la pagina li mostra in euro.

---

## 3. Tecnologie e motivazioni

| Tecnologia | Ruolo | Perché |
|---|---|---|
| **Python 3** | Linguaggio | Leggibile, diffuso, `Decimal` e `sqlite3` già inclusi |
| **SQLite** | Database | Un file, zero installazione, vero database relazionale con transazioni, vincoli e chiavi esterne |
| **SQL scritto a mano** (`schema.sql`) | Schema | Nessun ORM: lo schema è leggibile in un file e i vincoli sono espliciti |
| **FastAPI** | API e pagine | Poco codice, validazione automatica, documentazione interattiva `/docs` gratuita |
| **uvicorn** | Server web locale | Il server che fa girare l'app FastAPI su `127.0.0.1:8000` |
| **pytest** (+ httpx) | Test | Test leggibili; httpx serve al client di test di FastAPI |

Volutamente **4 dipendenze in tutto** (`requirements.txt`): l'obiettivo è che chiunque possa avviare il
progetto con tre comandi. Niente Docker, niente servizi esterni, niente motori di template: l'HTML è
generato con le f-string di Python.

### Struttura del progetto

```
app/
  db.py          connessione SQLite + creazione tabelle (attiva le chiavi esterne)
  money.py       centesimi, formattazione in euro, calcolo delle rate
  importers.py   A2 import pratica · A3 import bonifici, attribuzione, imputazione
  importa.py     comandi da terminale
  consulta.py    A4: tutti i numeri della pratica, calcolati in un solo punto
  pagine.py      HTML delle pagine (con escape dei dati)
  main.py        app FastAPI: API documentate + pagine
schema.sql       le 6 tabelle con vincoli
data/            file di input demo (JSON, CSV); qui nasce anche invibe.db (escluso da git)
tests/           36 test automatici
docs/            assessment, diagrammi, note di lavoro sui rischi
```

---

## 4. Modello dati (A1)

### Entità e rapporti

| Entità | Cosa rappresenta | Rapporti |
|---|---|---|
| **Pratica** | Una prenotazione di gruppo (es. CASE-1001, Zante), con **un solo IBAN virtuale** su cui pagano tutti | ha 1+ partecipanti; riceve 0+ pagamenti |
| **Partecipante** | Una persona del gruppo | appartiene a 1 pratica; ha 1+ servizi e 3 rate; ha 0+ pagamenti |
| **Servizio** | Una voce acquistata dal partecipante, con il suo prezzo (pacchetto, navetta) | appartiene a 1 partecipante. **Quota del partecipante = somma dei suoi servizi** |
| **Rata** | Una scadenza di pagamento del partecipante: numero, percentuale, **importo e scadenza** | appartiene a 1 partecipante; coperta da 0+ imputazioni |
| **Pagamento** | Un bonifico arrivato in banca, come compare nell'estratto conto | appartiene a 1 pratica (dall'IBAN) e a 1 partecipante (dalla causale); si divide in 1+ imputazioni |
| **Imputazione** | La parte di un bonifico assegnata a una rata (tabella ponte molti-a-molti tra pagamento e rata) | 1 pagamento può coprire più rate; 1 rata può essere coperta da più pagamenti |
| **Utente** | L'operatore InVibe che usa il gestionale | **Solo descritto**: login e permessi non sono richiesti, quindi non c'è una tabella |

**Regola delle chiavi**: ogni tabella ha una chiave primaria `id` intera generata dal database; le
chiavi esterne si chiamano sempre `<tabella>_id`; i codici che arrivano dai file (`CASE-1001`,
`TX-001`) sono colonne `UNIQUE`. Così l'identità interna non cambia mai, anche se un codice esterno va
corretto, e i duplicati restano impossibili.

**Incassato e residuo non sono salvati**: si calcolano ogni volta sommando le imputazioni.
Bonifici e imputazioni sono uno storico che si aggiunge e non si riscrive, e i saldi ne derivano
sempre: non possono andare fuori sincrono.

### Diagramma tecnico (ER)

Legenda: `||` esattamente uno · `|{` uno o più · `o{` zero o più. Schema completo in [`schema.sql`](schema.sql).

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

### Flusso dei dati

```mermaid
flowchart LR
    JSON[/"prenotazione JSON"/] -->|crea| PR["Pratica<br/>CASE-1001<br/>1 IBAN virtuale"]
    PR --> P1["Partecipante<br/>Mario Rossi"]
    PR --> P2["Partecipante<br/>Giulia Bianchi"]
    P1 --> S1["Servizi<br/>pacchetto + navetta<br/>quota 450 EUR"]
    P2 --> S2["Servizi<br/>pacchetto<br/>quota 350 EUR"]
    S1 --> R1["3 rate<br/>40% / 30% / 30%"]
    S2 --> R2["3 rate<br/>40% / 30% / 30%"]

    CSV[/"movimenti bancari CSV"/] -->|importa| PG["Bonifici"]
    PG -->|IBAN -> pratica<br/>causale -> partecipante| IMP["Imputazione<br/>rata 1, poi 2, poi 3"]
    IMP --> R1
    IMP --> R2

    R1 & R2 --> V["Consultazione pratica<br/>incassato / residuo<br/>per rata, partecipante, pratica"]
```

---

## 5. Scelte tecniche principali

| Scelta | Motivo |
|---|---|
| **Importi in centesimi interi** (`35000` = 350,00 €); `Decimal` solo per il calcolo delle percentuali | I numeri con la virgola non sono esatti in un computer (`0.1 + 0.2 = 0.30000000000000004`) e SQLite non ha un tipo decimale esatto. Un importo con mezzo centesimo (`10.005`) viene rifiutato, non arrotondato in silenzio |
| **Terza rata per differenza**, arrotondamento al centesimo "a metà in su" per le prime due | La somma delle rate è sempre uguale alla quota (es. 100,01 € → 40,00 / 30,00 / **30,01**) |
| **Import della pratica in transazione** | Tutto o niente: un errore a metà (es. un importo non valido del secondo partecipante) non lascia una pratica salvata per metà |
| **Pratica già esistente → errore** | Un import non sovrascrive mai una pratica che potrebbe avere già pagamenti |
| **Bonifici già importati → saltati** | Gli estratti conto spesso si sovrappongono: reimportare lo stesso file deve essere sicuro |
| **Bonifico non attribuibile → "da verificare", non salvato** | IBAN sconosciuto, nome non trovato, codice pratica incoerente o omonimi: meglio fermarsi che attribuire alla persona sbagliata |
| **Eccedenza registrata e mostrata** | Se un bonifico supera tutto il dovuto, i soldi sono comunque in banca: si salva, si imputa fino al saldo e l'avanzo è visibile come "eccedenza da rimborsare o accreditare" |
| **Un solo punto di calcolo** (`consulta_pratica`) | API e pagina usano la stessa funzione: non possono mostrare numeri diversi |
| **Chiavi esterne attivate** (`PRAGMA foreign_keys = ON`) | SQLite di default **non** le controlla: senza questa riga si potrebbe cancellare un partecipante che ha pagato, lasciando rate e bonifici "orfani" |
| **Escape dell'HTML** | Nomi e causali arrivano da file esterni: un nome come `<script>` viene mostrato come testo, non eseguito (XSS) |

---

## 6. Verifica

### Risultati sui dati di esempio

Il test `test_risultati_attesi_assessment` (in `tests/test_consulta.py`) controlla **ogni riga** della
tabella "Risultati attesi" dell'assessment. Lo stesso risultato si vede nella pagina della pratica:

| Elemento | Risultato |
|---|---|
| Pratica / IBAN | CASE-1001 / DEMO-IBAN-1001 |
| Mario Rossi | Quota 450,00 € (350 + 100) · Rate 180 / 135 / 135 · Incassati 150, residui 300 · Rata 1: 150 incassati, 30 residui |
| Giulia Bianchi | Quota 350,00 € · Rate 140 / 105 / 105 · Incassati 100, residui 250 · Rata 1: 100 incassati, 40 residui |
| Movimenti | TX-001 150,00 € a Mario · TX-002 100,00 € a Giulia |
| Totali pratica | 800,00 € · Rate 320 / 240 / 240 · Incassati 250, residui 550 · Rata 1: 250 incassati, 70 residui · Rate 2 e 3: 480 da pagare |

### Cosa coprono i 36 test

| File | Cosa verifica |
|---|---|
| `test_money.py` | Conversione in centesimi, rifiuto del terzo decimale, rate di Mario e Giulia, centesimo sulla terza rata, **somma rate = quota su 14.287 quote diverse**, percentuali che non sommano 100 |
| `test_importers.py` | Import della pratica demo, secondo import rifiutato, minimo 2 partecipanti, **errore a metà → database vuoto** (transazione) |
| `test_bonifici.py` | Dati demo; bonifico pari alla rata 1, oltre la rata 1, 80% della quota, tutto in una volta, due bonifici che si sommano, eccedenza; **200 bonifici casuali**: residui mai negativi e nessun centesimo perso; reimport senza doppioni; i 3 casi non attribuibili; causale tollerante su maiuscole e spazi |
| `test_consulta.py` | **Tabella dei risultati attesi**; API 200 / 404; import via API 201 poi 409; `/docs` mostra solo le API; pagina con i numeri giusti; pulsanti e messaggio "esiste già"; escape dell'HTML |
| `test_schema.py` | Il database rifiuta una rata per un partecipante inesistente e la cancellazione di un partecipante che ha pagato |

**I test sono stati verificati "rompendo" il codice**: togliendo il `min` nell'imputazione, invertendo
l'ordine delle scadenze o spegnendo le chiavi esterne, i test corrispondenti falliscono. Quindi
segnalano davvero un errore, non passano per caso.

---

## 7. Semplificazioni e limiti noti

- **Nessun login né permessi**: l'utente (operatore InVibe) è solo descritto; chiunque raggiunga l'app vede tutto. L'app gira solo in locale (`127.0.0.1`).
- **La pratica non è modificabile dopo l'import**: non si possono aggiungere o ritirare partecipanti né cambiare servizi (vedi rischio 3).
- **Import solo dei file demo** dalla pagina e dalle API; da terminale si può indicare qualsiasi file. Nessun caricamento di file dal browser.
- **Attribuzione dei bonifici semplice**: la causale deve contenere il codice pratica e "nome cognome"; tollerati solo maiuscole e spazi. I bonifici "da verificare" vengono elencati a fine import ma **non salvati** in una coda di lavoro.
- **Nessun pagamento cumulativo** (una persona che paga per altri), come indicato nel testo.
- **Esattamente 3 rate** per partecipante (vincolo nello schema); la funzione di calcolo funzionerebbe con qualsiasi numero di rate.
- **Solo euro**, importi con al massimo 2 decimali.
- **Nessuna gestione delle scadenze passate**: la rata non diventa "scaduta" (vedi rischio 4).
- **SQLite locale, pensato per un singolo utente**: in produzione servirebbe un database gestito (es. Postgres) con backup.
- I nomi dei file demo sono quelli ricevuti (`..._conforme_word`); il testo dell'assessment li chiama `prenotazione_demo.json` e `movimenti_bancari_demo.csv`.

---

## 8. Parte B – Analisi dei rischi

| # | Rischio | Conseguenza concreta per InVibe | Probabilità | Impatto | Contromisura proposta |
|---|---|---|---|---|---|
| 1 | **Pagamenti** – bonifico attribuito al partecipante sbagliato o non attribuibile (causale scritta male, omonimi, un genitore che paga con il proprio nome) | Chi ha pagato risulta in debito e riceve solleciti sbagliati, mentre la rata di un altro risulta saldata; i conti del gestionale non tornano con la banca | Alta | Alto | Mai attribuire "indovinando": coda "da verificare" salvata e assegnata a un operatore; riconciliazione giornaliera (incassato in banca per IBAN = bonifici registrati + da verificare); istruzioni di pagamento con causale precompilata per partecipante |
| 2 | **Accesso ai dati dei partecipanti** – un partecipante, o chiunque, vede i dati degli altri | Violazione GDPR su nomi, importi e in futuro documenti d'identità: notifica al Garante, sanzioni, danno di reputazione, più grave in presenza di minorenni | Alta (senza controlli) | Alto | Login e ruoli (operatore / partecipante); controllo lato server che ognuno veda solo i propri dati; identificatori non indovinabili; HTTPS; log degli accessi; minimizzazione dei dati esposti |
| 3 | **Modifiche alla pratica a pagamenti iniziati** – ritiro di un partecipante, cambio di servizio, aggiunta di una persona | Rate ricalcolate che "cancellano" quanto già pagato, rimborsi dimenticati, totali della pratica che non corrispondono più alla banca | Alta | Alto | Mai cancellare: stato "ritirato"; ricalcolo solo del residuo sulle rate future; eccedenze trasformate in credito o rimborso con approvazione; ogni modifica tracciata |
| 4 | **Rate scadute non segnalate** – nessuno si accorge per tempo che una rata non è stata pagata | Il viaggio parte con quote non incassate mentre InVibe ha già pagato i fornitori (hotel, voli); recuperare il credito dopo il viaggio è difficile | Alta | Alto | Stato della rata calcolato dalla data (da pagare / scaduta / saldata); vista "rate scadute" per l'operatore; promemoria prima della scadenza e solleciti dopo (es. workflow n8n schedulato che interroga l'API); documenti di viaggio solo a saldo avvenuto |
| 5 | **Eventi persi verso i sistemi esterni** – fattura o email non partita perché n8n o il sistema di fatturazione non era raggiungibile | Bonifico registrato ma fattura elettronica mai emessa (problema fiscale); cliente senza conferma che chiama l'assistenza; con retry ingenui, fatture doppie | Media | Alto | Pattern *outbox* con retry, invio idempotente, allarme sugli eventi in coda (dettagli sotto) |

### I rischi spiegati

**1 – Attribuzione dei pagamenti.** L'IBAN virtuale è uno solo per tutta la pratica: individua la
pratica ma non la persona. La persona si ricava dalla causale, che è testo libero scritto da chi paga.
Il rischio non è solo "non riconoscere" un bonifico, ma soprattutto **riconoscerlo male**: un sistema
che indovina sbaglia in silenzio. *Nel prototipo*: tre controlli (IBAN → pratica, codice pratica nella
causale coerente con l'IBAN, esattamente un partecipante riconosciuto); in caso di dubbio il bonifico
va in "da verificare" e non viene salvato. Manca una coda persistente con presa in carico, prima della
produzione servirebbe insieme alla riconciliazione con la banca.

**2 – Accesso ai dati.** Il prototipo non ha login: è accettabile solo perché gira in locale con dati
fittizi. In produzione, con un'area riservata per i partecipanti, il controllo decisivo è
l'**autorizzazione lato server**: non basta nascondere un link, il server deve verificare a ogni
richiesta che la pratica o il partecipante richiesto appartengano a chi è autenticato. I codici come
CASE-1001 sono sequenziali e quindi indovinabili. *Nel prototipo*: escape di tutto l'HTML contro
l'esecuzione di codice nei nomi (XSS), con test.

**3 – Modifiche a pagamenti iniziati.** Esempio: Giulia ha versato 100 € e si ritira. Se venisse
semplicemente cancellata, i suoi 100 € sparirebbero dai totali della pratica mentre in banca ci sono
ancora, e nessuno ricorderebbe di rimborsarla. Anche aggiungere un partecipante cambia i totali, e
cambiare un servizio cambia la quota e quindi le rate, che però sono in parte già pagate. Regola:
i dati contabili non si cancellano, si correggono con operazioni esplicite e tracciate.
*Nel prototipo*: la pratica non è modificabile dopo l'import e il database stesso rifiuta la
cancellazione di un partecipante che ha rate o bonifici (chiavi esterne, con test).

**4 – Rate scadute.** Il gestionale sa quanto manca, ma non avvisa nessuno. Per InVibe il problema è
di cassa: i fornitori si pagano prima della partenza. Il controllo è semplice da calcolare (scadenza
passata e residuo > 0) ed è un buon candidato per un'automazione esterna.

**5 – Eventi persi (outbox e idempotenza).** Quando arriva un bonifico, il gestionale deve
registrarlo **e** avvisare un sistema esterno (es. n8n, che emette la fattura e invia l'email). Sono
due sistemi diversi, quindi può riuscire una cosa e fallire l'altra:

- *messaggio perso*: il bonifico è salvato, ma n8n è spento e nessuno riprova → fattura mai emessa;
- *messaggio doppio*: n8n emette la fattura, la risposta si perde in rete, il gestionale riprova → due fatture.

Contromisure:

- **Outbox** (contro il messaggio perso): nella stessa transazione in cui si salva il bonifico si
  salva anche l'evento in una tabella "posta in uscita" con stato `da_inviare`. O esistono entrambi o
  nessuno. Un processo separato invia gli eventi e li segna `inviato` solo quando il destinatario
  risponde OK, altrimenti riprova.
- **Idempotenza** (contro il messaggio doppio): ogni evento ha un id. Il destinatario controlla "ho
  già gestito questo id?" e, se sì, non rifà nulla ma risponde comunque OK. Per chiudere anche il caso
  in cui n8n si blocca dopo aver emesso la fattura, l'id va passato fino al sistema di fatturazione
  come riferimento o chiave di idempotenza.
- **Allarme**: un evento rimasto `da_inviare` troppo a lungo segnala un guasto (es. credenziali scadute).

In sintesi: il mittente garantisce "almeno una volta", il destinatario garantisce "una volta sola".

### Spunto aggiuntivo – Storico delle operazioni (audit)

Oggi non si sa chi ha importato, attribuito o modificato cosa: un errore o una contestazione non si
possono ricostruire. Piccola soluzione: una tabella `evento (id, quando, utente, azione, dettaglio)`
scritta nella stessa transazione di ogni import o modifica, mai cancellata. La stessa tabella può fare
da outbox per il rischio 5: un solo meccanismo copre sia lo storico sia l'invio affidabile verso n8n.

### Già mitigati nel prototipo (con test)

Errori di arrotondamento · pratica salvata a metà · pratica o bonifico importati due volte ·
attribuzione dubbia di un bonifico · bonifico oltre il dovuto · residui negativi o centesimi persi ·
XSS · chiavi esterne non controllate da SQLite. Dettagli in §5 e §6; appunti di lavoro in
[`docs/note-rischi.md`](docs/note-rischi.md).

---

## 9. Possibili estensioni (architettura)

Il gestionale resta l'**unica fonte di verità** (pratiche, rate, pagamenti, calcoli, in Python con
test). Le integrazioni verso l'esterno (PDF di estratto conto, email di conferma e promemoria,
documenti, fatturazione elettronica tramite un sistema esterno) sono affidate a un livello separato,
per esempio **n8n**:

- **eventi** ("pagamento registrato") inviati dal gestionale via webhook, con outbox e idempotenza;
- **controlli periodici** ("rate in scadenza") fatti da n8n interrogando l'API su schedulazione;
- **API** come base anche per l'area riservata dei partecipanti.

---

## 10. Come ho usato l'AI


- **Strumenti**: Claude Code (Anthropic), usato per analizzare i requisiti, discutere le scelte di progetto, generare codice e test, preparare diagrammi e documentazione.
- **Mie decisioni**: stack (Python + SQLite) e semplicità di installazione; chiavi primarie intere ovunque dopo aver notato l'incoerenza dei nomi delle chiavi; errore su pratica duplicata e salto dei bonifici già importati; separazione tra API (codici di stato corretti) e pagine; scelta e valutazione dei 5 rischi.
- **Generato con l'AI e rivisto da me**: codice in `app/`, test, diagrammi Mermaid, bozza di questo README.
- **Verifica**: test automatici confrontati con la tabella dei risultati attesi; test sui casi limite e su sequenze casuali di bonifici; "mutazioni" del codice per controllare che i test falliscano davvero; prova manuale di comandi, pagina e `/docs`.
- **Problemi trovati e risolti**: nomi delle chiavi incoerenti nello schema; import dei moduli in pytest; una sintassi valida solo da Python 3.12; gli endpoint di import restituivano HTML con status 200 anche in caso di errore (ora 201/409/400); la protezione delle chiavi esterne non era coperta da un test.
- **Limiti e ipotesi**: vedi §7.
- **Tempo impiegato: circa 5 ore**
  - *~2 ore* – comprensione della richiesta e della terminologia gestionale (pratica, quota, rata, imputazione, incassato e residuo) e pianificazione del lavoro.
  - *~3 ore* – sviluppo con l'AI e verifica di ogni passo: decisioni di progetto prima di ogni parte (schema e chiavi, gestione di duplicati, bonifici non attribuibili ed eccedenze); ripasso del codice generato; controllo che i test fossero esaustivi (casi limite, test che falliscono davvero quando il codice viene rotto); prova manuale di comandi, pagina e API, con le correzioni emerse (codici di stato delle API, resoconti più chiari); analisi dei rischi della Parte B e revisione del README.
