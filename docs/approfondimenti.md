# Approfondimenti

Dettagli che completano il [README](../README.md): tecnologie, scelte tecniche, verifica,
spiegazione dei rischi della Parte B e possibili estensioni. Diagrammi del modello dati in
[diagrammi.md](diagrammi.md).

## 1. Tecnologie e motivazioni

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

## 2. Scelte tecniche principali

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

## 3. Verifica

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

## 4. Rischi della Parte B spiegati

La tabella è nel README; qui il ragionamento dietro ogni rischio.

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
XSS · chiavi esterne non controllate da SQLite. Dettagli nelle sezioni 2 e 3; appunti di lavoro in [note-rischi.md](note-rischi.md).

## 5. Possibili estensioni (architettura)

Il gestionale resta l'**unica fonte di verità** (pratiche, rate, pagamenti, calcoli, in Python con
test). Le integrazioni verso l'esterno (PDF di estratto conto, email di conferma e promemoria,
documenti, fatturazione elettronica tramite un sistema esterno) sono affidate a un livello separato,
per esempio **n8n**:

- **eventi** ("pagamento registrato") inviati dal gestionale via webhook, con outbox e idempotenza;
- **controlli periodici** ("rate in scadenza") fatti da n8n interrogando l'API su schedulazione;
- **API** come base anche per l'area riservata dei partecipanti.
