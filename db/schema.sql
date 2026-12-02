-- ============================================================
--  ORGANIZZATORE DI GIORNATE IN CUCINA · lo schema del database
--  Fonte di verità · v0.3 · 01/12/2026 (le scelte sono spiegate in DATABASE.md)
--
--      createdb cucina
--      psql -d cucina -f db/schema.sql
-- ============================================================

SET client_min_messages = warning;
DROP TABLE IF EXISTS cucinate_ricette, cucinate, passaggi, ricette_ingredienti,
                     utensili, ingredienti, ricette, utenti CASCADE;

-- Chi ha un account. La password NON c'è: c'è solo la sua impronta.
-- Lo username non distingue maiuscole e minuscole: "Anna" e "anna" sono la stessa persona.
CREATE TABLE utenti (
    id             SERIAL PRIMARY KEY,
    username       TEXT NOT NULL CHECK (length(username) >= 3),
    nome           TEXT NOT NULL,
    password_hash  TEXT NOT NULL,
    creato_il      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX utenti_username_unico ON utenti (lower(username));

-- Le ricette. Sono le stesse per tutti e nell'MVP arrivano solo da db/ricette.json (carica_ricette.py).
CREATE TABLE ricette (
    id             SERIAL PRIMARY KEY,
    nome           TEXT NOT NULL UNIQUE,
    porzioni_base  INTEGER NOT NULL CHECK (porzioni_base >= 1)
);

-- Gli ingredienti, senza quantità: la quantità dipende dalla ricetta.
CREATE TABLE ingredienti (
    id    SERIAL PRIMARY KEY,
    nome  TEXT NOT NULL UNIQUE
);

-- Quali ingredienti servono a una ricetta, e quanto. Una riga per coppia ricetta + ingrediente.
CREATE TABLE ricette_ingredienti (
    ricetta_id      INTEGER NOT NULL REFERENCES ricette(id) ON DELETE CASCADE,
    ingrediente_id  INTEGER NOT NULL REFERENCES ingredienti(id),
    quantita        NUMERIC(8, 2) NOT NULL CHECK (quantita > 0),
    unita           TEXT NOT NULL CHECK (unita IN ('g', 'kg', 'ml', 'l', 'pz', 'cucchiaio',
                                                   'cucchiaino', 'pizzico', 'filo', 'spicchio')),
    PRIMARY KEY (ricetta_id, ingrediente_id)
);

-- Gli utensili della cucina, uguali per tutti. Una riga per tipo:
-- quantita = quanti di quel tipo si possono usare nello stesso momento.
CREATE TABLE utensili (
    id        SERIAL PRIMARY KEY,
    tipo      TEXT NOT NULL UNIQUE,
    quantita  INTEGER NOT NULL CHECK (quantita >= 1)
);

-- I passaggi di una ricetta, da fare in ordine (1, 2, 3...).
-- È la tabella che legge l'ottimizzatore: ogni colonna gli serve per costruire il piano.
CREATE TABLE passaggi (
    id               SERIAL PRIMARY KEY,
    ricetta_id       INTEGER NOT NULL REFERENCES ricette(id) ON DELETE CASCADE,
    ordine           INTEGER NOT NULL CHECK (ordine >= 1),
    descrizione      TEXT NOT NULL,
    -- solo sulle preparazioni al banco che si possono accorpare tra ricette diverse
    azione           TEXT CHECK (azione IN ('lava', 'pela', 'taglia', 'trita', 'grattugia')),
    durata_min       INTEGER NOT NULL CHECK (durata_min > 0),
    impegno          TEXT NOT NULL CHECK (impegno IN ('esclusivo', 'interrompibile', 'passivo')),
    luogo            TEXT NOT NULL CHECK (luogo IN ('banco', 'fornello', 'forno')),
    temperatura_min  INTEGER CHECK (temperatura_min BETWEEN 50 AND 300 AND temperatura_min % 5 = 0),
    temperatura_max  INTEGER CHECK (temperatura_max BETWEEN 50 AND 300 AND temperatura_max % 5 = 0),
    utensile_id      INTEGER REFERENCES utensili(id),
    ingrediente_id   INTEGER,
    -- quanto il risultato può aspettare il passaggio dopo; sull'ultimo, quanto il piatto
    -- può aspettare l'orario "alle". Vuota = senza limite.
    attesa_max_min   INTEGER CHECK (attesa_max_min >= 0),

    UNIQUE (ricetta_id, ordine),
    -- l'ingrediente dell'azione deve essere un ingrediente di questa ricetta
    FOREIGN KEY (ricetta_id, ingrediente_id) REFERENCES ricette_ingredienti (ricetta_id, ingrediente_id),

    -- forno: temperature obbligatorie (min <= max), passivo, nessun utensile (le teglie sono una costante)
    CHECK ((luogo = 'forno') = (temperatura_min IS NOT NULL AND temperatura_max IS NOT NULL)),
    CHECK (luogo <> 'forno' OR (impegno = 'passivo' AND temperatura_min <= temperatura_max
                                AND utensile_id IS NULL)),
    -- fornello: serve un utensile
    CHECK (luogo <> 'fornello' OR utensile_id IS NOT NULL),
    -- azione e ingrediente vanno insieme, e solo al banco
    CHECK ((azione IS NULL) = (ingrediente_id IS NULL)),
    CHECK (azione IS NULL OR luogo = 'banco')
);

-- La cucinata di un utente: una sola per utente, sostituita da quella nuova.
-- Si salva solo se il piano è riuscito, quindi il piano c'è sempre.
CREATE TABLE cucinate (
    id              SERIAL PRIMARY KEY,
    utente_id       INTEGER NOT NULL UNIQUE REFERENCES utenti(id) ON DELETE CASCADE,
    giorno          DATE NOT NULL,
    stato           TEXT NOT NULL DEFAULT 'pianificata'
                    CHECK (stato IN ('pianificata', 'iniziata', 'finita')),
    piano           JSONB NOT NULL,
    passo_corrente  INTEGER CHECK (passo_corrente >= 0),
    -- il passo corrente esiste solo da quando hai iniziato
    CHECK ((stato = 'pianificata') = (passo_corrente IS NULL))
);

-- Le ricette di una cucinata e quando devono essere pronte.
CREATE TABLE cucinate_ricette (
    cucinata_id  INTEGER NOT NULL REFERENCES cucinate(id) ON DELETE CASCADE,
    ricetta_id   INTEGER NOT NULL REFERENCES ricette(id),
    prontezza    TEXT NOT NULL CHECK (prontezza IN ('alle', 'entro_le')),
    ora          TIME NOT NULL
                 CHECK (EXTRACT(MINUTE FROM ora)::int % 15 = 0 AND EXTRACT(SECOND FROM ora) = 0),
    PRIMARY KEY (cucinata_id, ricetta_id)
);
