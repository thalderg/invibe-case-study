# Note di lavoro: rischi e limiti

Appunti raccolti durante lo sviluppo. Alla fine diventano la tabella della Parte B
(5 rischi) e la sezione "Limiti noti" del README.

## Parte B — Tabella finale (da copiare nel README)

| # | Rischio | Conseguenza concreta per InVibe | Probabilità | Impatto | Contromisura proposta |
|---|---|---|---|---|---|
| 1 | **Pagamenti** – bonifico attribuito al partecipante sbagliato o non attribuibile (causale scritta male, omonimi, un genitore che paga con il proprio nome) | Chi ha pagato risulta in debito e riceve solleciti sbagliati, mentre la rata di un altro risulta saldata; i conti del gestionale non tornano con la banca | Alta | Alto | Mai attribuire "indovinando": coda "da verificare" salvata e assegnata a un operatore; riconciliazione giornaliera (incassato in banca per IBAN = bonifici registrati + da verificare); istruzioni di pagamento con causale precompilata per partecipante. *Nel prototipo: i bonifici non attribuibili vanno in "da verificare" e non vengono salvati (3 test).* |
| 2 | **Accesso ai dati dei partecipanti** – un partecipante, o chiunque, vede i dati degli altri (i codici pratica sono prevedibili: basta cambiare CASE-1001 in CASE-1002 nell'indirizzo) | Violazione GDPR su nomi, importi e in futuro documenti d'identità: notifica al Garante, sanzioni, danno di reputazione, più grave in presenza di minorenni | Alta (senza controlli) | Alto | Login e ruoli (operatore / partecipante); controllo lato server che ognuno veda solo i propri dati; identificatori non indovinabili; HTTPS; log degli accessi; minimizzazione dei dati esposti. *Nel prototipo: nessun login (fuori scope), escape dell'HTML contro XSS (testato).* |
| 3 | **Modifiche alla pratica a pagamenti iniziati** – ritiro di un partecipante, cambio di servizio, aggiunta di una persona | Rate ricalcolate che "cancellano" quanto già pagato, rimborsi dimenticati, totali della pratica che non corrispondono più alla banca | Alta | Alto | Mai cancellare: stato "ritirato"; ricalcolo solo del residuo sulle rate future; eccedenze trasformate in credito o rimborso con approvazione; ogni modifica tracciata. *Nel prototipo: la pratica non è modificabile dopo l'import e il database rifiuta la cancellazione di un partecipante che ha rate o bonifici (test sulle chiavi esterne).* |
| 4 | **Rate scadute non segnalate** – nessuno si accorge per tempo che una rata non è stata pagata | Il viaggio parte con quote non incassate mentre InVibe ha già pagato fornitori (hotel, voli); recuperare il credito dopo il viaggio è difficile | Alta | Alto | Stato della rata calcolato dalla data (da pagare / scaduta / saldata); vista "rate scadute" per l'operatore; promemoria automatici prima della scadenza e solleciti dopo (es. workflow n8n schedulato che interroga l'API); regola: documenti di viaggio solo a saldo avvenuto |
| 5 | **Eventi persi verso i sistemi esterni** – fattura o email non partita perché n8n o il sistema di fatturazione non era raggiungibile | Bonifico registrato ma fattura elettronica mai emessa (problema fiscale); cliente senza conferma che chiama l'assistenza; con retry ingenui, fatture doppie | Media | Alto | Pattern *outbox*: l'evento ("pagamento registrato") si salva nella stessa transazione del pagamento e un processo lo invia con retry finché il destinatario conferma; invio idempotente (id evento come chiave, niente doppioni); allarme se ci sono eventi non inviati da troppo tempo |

**Spunto aggiuntivo – Storico delle operazioni (audit).** Oggi non si sa chi ha importato, attribuito o
modificato cosa, quindi un errore o una contestazione non si possono ricostruire. Piccola soluzione:
una tabella `evento (id, quando, utente, azione, dettaglio)` scritta nella stessa transazione di ogni
import o modifica, mai cancellata. La stessa tabella può fare da *outbox* per il rischio 5: un solo
meccanismo copre sia lo storico sia l'invio affidabile verso n8n.

## Candidati rischi (Parte B)

Obbligatori: almeno uno su **pagamenti**, uno su **accesso ai dati dei partecipanti**,
uno su **modifiche alla pratica a pagamenti iniziati**.

| # | Rischio | Tipo | Idee di contromisura | Già mitigato nel prototipo? |
|---|---|---|---|---|
| 1 | Modifica di una pratica con pagamenti già iniziati (aggiunta, ritiro, cambio servizio) | modifiche (obbligatorio) | mai cancellare (stato "ritirato"); ricalcolare solo le rate future; eccedenze come credito/rimborso esplicito; storico modifiche | No: la pratica non è modificabile dopo l'import |
| 2 | Bonifico attribuito al partecipante sbagliato o non attribuibile (causale scritta male, omonimi, IBAN errato) | pagamenti (obbligatorio) | coda "da verificare" per l'operatore invece di attribuzione automatica; mai indovinare | **In parte**: IBAN sconosciuto, nome non trovato, codice incoerente o omonimi → "da verificare", non salvato. Manca una coda persistente con presa in carico dell'operatore |
| 2b | Bonifico superiore al dovuto (eccedenza) | pagamenti | eccedenza visibile + procedura di rimborso o credito | **In parte**: salvato e mostrato come eccedenza; la gestione del rimborso è fuori scope |
| 3 | Dati personali dei partecipanti accessibili a chiunque (nessun login) | accesso dati (obbligatorio) | login + ruoli; ogni partecipante vede solo i propri dati nell'area riservata; log degli accessi; GDPR | No: login fuori scope |
| 4 | Errori di arrotondamento: somma delle rate diversa dalla quota | calcolo | importi in centesimi interi; ultima rata per differenza; test | **Sì** (money.py + test) |
| 5 | Import a metà: pratica salvata parzialmente dopo un errore | integrità dati | transazione tutto-o-niente; vincoli nel database | **Sì** (transazione + test) |
| 6 | Stesso bonifico importato due volte (incassato gonfiato) | pagamenti | id_movimento UNIQUE | **Sì** (vincolo nello schema) |
| 6b | Dati inseriti (nomi, causali) eseguiti come codice nella pagina (XSS) | sicurezza / accesso dati | escape di tutto l'output HTML | **Sì** (escape in pagine.py + test) |
| 7 | Evento verso sistemi esterni perso (fattura/email non partita se n8n è giù) | integrazioni | pattern outbox + retry | No: integrazioni fuori scope |

### Altri candidati, emersi nel riepilogo (non ancora discussi)

| # | Rischio | Tipo | Idee di contromisura | Già mitigato nel prototipo? |
|---|---|---|---|---|
| 8 | Nessuno storico di chi ha fatto cosa (import, attribuzioni, future modifiche) | audit / pagamenti | tabella di audit log con utente, azione, data; dati contabili mai cancellati | No |
| 9 | Rate scadute non segnalate: InVibe se ne accorge tardi e il viaggio parte con quote non pagate | pagamenti / operativo | stato "scaduta" calcolato dalla data; promemoria e solleciti automatici (n8n) | No |
| 10 | Perdita del database (file SQLite cancellato o corrotto) | continuità | database gestito (es. Postgres) con backup automatici e test di ripristino | No |
| 11 | Conservazione dei dati personali oltre il necessario (GDPR) | accesso dati | tempi di conservazione, minimizzazione, cancellazione/anonimizzazione a fine viaggio | No |

## Limiti noti (README)

- Nessun login né permessi: l'utente (operatore InVibe) è solo descritto.
- La pratica non si può modificare dopo l'import (né partecipanti né servizi).
- Import da terminale o con i pulsanti della pagina, che importano solo i file demo in data/ (niente caricamento di file arbitrari dal browser).
- Richiede Python 3.10 o superiore.
- Solo euro; importi con al massimo 2 decimali.
- Attribuzione dei bonifici: la causale deve contenere codice pratica e "nome cognome" (tolleranza solo su maiuscole e spazi). I bonifici "da verificare" vengono solo elencati a fine import, non salvati in una coda.
- Nessun pagamento cumulativo (uno che paga per altri): escluso dal testo.
- Database SQLite locale, pensato per un singolo utente.
