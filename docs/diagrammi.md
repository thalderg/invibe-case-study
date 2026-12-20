# Diagrammi del modello dati

## 1. Diagramma tecnico (ER) — chiavi e relazioni

Legenda cardinalità: `||` = esattamente uno · `|{` = uno o più · `o{` = zero o più.
Importi salvati in **centesimi (INTEGER)** per evitare errori di arrotondamento dei float.
`incassato` e `residuo` non sono colonne: si calcolano sommando le righe di `IMPUTAZIONE`.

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

## 2. Diagramma high-level (per il README)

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
