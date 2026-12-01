-- ============================================================
--  CUCINATA DI ESEMPIO · i dati di test usati in ogni fase del progetto
--  Richiede schema.sql + seed delle ricette già caricati.
--
--      psql -d cucina -f db/cucinata_esempio.sql
--
--  Cena a portate: antipasto e primo alle 20:00, secondo e contorni alle 20:30,
--  dolce entro le 20:00. Mette alla prova: forno condiviso (4 teglie con
--  intervallo comune 185-190 °C, limite 3), accorpamento della zucca, brodo sul
--  fuoco, pentola grande, passo interrompibile lungo, "alle" ed "entro le".
-- ============================================================

BEGIN;

-- utente di prova (password_hash finto: il login vero lo crea il backend)
INSERT INTO utenti (username, nome, password_hash)
VALUES ('anna', 'Anna', 'hash-di-prova');

-- il piano vero lo calcolerà l'ottimizzatore: qui un segnaposto con la forma minima
INSERT INTO cucinate (utente_id, giorno, piano)
VALUES ((SELECT id FROM utenti WHERE username = 'anna'), DATE '2026-12-06',
        '[{"n": 0, "inizio": "15:00", "fine": "15:05", "ricetta": "segnaposto", "testo": "piano finto per i test del DB"}]');

INSERT INTO cucinate_ricette (cucinata_id, ricetta_id, prontezza, ora)
SELECT c.id, r.id, v.prontezza, v.ora
FROM cucinate c
JOIN utenti u ON u.id = c.utente_id AND u.username = 'anna'
JOIN (VALUES
    ('Torta salata di zucca',       'alle',     TIME '20:00'),  -- antipasto
    ('Vellutata di zucca',          'alle',     TIME '20:00'),  -- primo
    ('Arrosto di vitello al forno', 'alle',     TIME '20:30'),  -- secondo
    ('Patate al forno',             'alle',     TIME '20:30'),  -- contorno
    ('Polenta',                     'alle',     TIME '20:30'),  -- contorno
    ('Torta rustica di mele',       'entro_le', TIME '20:00')   -- dolce
) AS v (nome, prontezza, ora) ON true
JOIN ricette r ON r.nome = v.nome;

COMMIT;
