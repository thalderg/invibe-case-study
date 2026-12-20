-- Schema del database InVibe (SQLite).
-- Importi sempre in centesimi interi: 35000 = 350,00 EUR.
-- Incassato e residuo NON sono colonne: si calcolano dalla tabella imputazione.

CREATE TABLE IF NOT EXISTS pratica (
    id            INTEGER PRIMARY KEY,
    codice        TEXT NOT NULL UNIQUE,         -- CASE-1001 (practice_id nel JSON)
    virtual_iban  TEXT NOT NULL UNIQUE,         -- un solo IBAN per pratica
    destinazione  TEXT,
    data_inizio   TEXT,                         -- date in formato ISO: 2027-07-12
    data_fine     TEXT
);

CREATE TABLE IF NOT EXISTS partecipante (
    id           INTEGER PRIMARY KEY,
    pratica_id   INTEGER NOT NULL REFERENCES pratica(id),
    codice       TEXT NOT NULL,                 -- P-001 (dal JSON)
    nome         TEXT NOT NULL,
    cognome      TEXT NOT NULL,
    UNIQUE (pratica_id, codice)
);

CREATE TABLE IF NOT EXISTS servizio (
    id               INTEGER PRIMARY KEY,
    partecipante_id  INTEGER NOT NULL REFERENCES partecipante(id),
    codice           TEXT NOT NULL,             -- PACKAGE, NAVETTA
    nome             TEXT NOT NULL,
    importo_cent     INTEGER NOT NULL CHECK (importo_cent >= 0)
);

CREATE TABLE IF NOT EXISTS rata (
    id               INTEGER PRIMARY KEY,
    partecipante_id  INTEGER NOT NULL REFERENCES partecipante(id),
    numero           INTEGER NOT NULL CHECK (numero BETWEEN 1 AND 3),
    percentuale      INTEGER NOT NULL CHECK (percentuale BETWEEN 0 AND 100),
    scadenza         TEXT NOT NULL,
    importo_cent     INTEGER NOT NULL CHECK (importo_cent >= 0),
    UNIQUE (partecipante_id, numero)
);

CREATE TABLE IF NOT EXISTS pagamento (
    id               INTEGER PRIMARY KEY,
    id_movimento     TEXT NOT NULL UNIQUE,      -- TX-001: impedisce doppi import
    pratica_id       INTEGER NOT NULL REFERENCES pratica(id),
    partecipante_id  INTEGER NOT NULL REFERENCES partecipante(id),
    data             TEXT NOT NULL,
    iban_virtuale    TEXT NOT NULL,
    importo_cent     INTEGER NOT NULL CHECK (importo_cent > 0),
    causale          TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS imputazione (
    id            INTEGER PRIMARY KEY,
    pagamento_id  INTEGER NOT NULL REFERENCES pagamento(id),
    rata_id       INTEGER NOT NULL REFERENCES rata(id),
    importo_cent  INTEGER NOT NULL CHECK (importo_cent > 0)
);
