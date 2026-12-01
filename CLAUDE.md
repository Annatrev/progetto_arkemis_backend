# CLAUDE.md · backend dell'organizzatore di giornate in cucina

## Prima di tutto
- Leggi `docs/DECISIONI.md` (stato, decisioni, prossimi passi) e `docs/DATABASE.md` (schema, regole del solutore, promemoria).
- Il riferimento per ogni scelta è il repository del corso: https://github.com/davelista/corso-coding-arkemis. Per il backend il modello è `giorno-11/agrabah` (struttura dei file, nomi, test). Se una scelta non è coperta, chiedi.

## Come lavoriamo
- **Prima proponi, poi scrivi.** Per ogni compito: spiega cosa farai e quali file toccherai, aspetta l'ok, poi scrivi.
- Compiti piccoli. Un commit prima di ogni compito.
- **Test prima della rotta** (sviluppo a fette verticali). I criteri di accettazione delle user stories (`docs/USER_STORIES.md`) sono i test.
- **Non inventare dati**: se manca un'informazione (tempi, quantità, regole), chiedi.
- Sii critico: se una richiesta ha un punto debole, dillo prima di eseguirla.
- Quando prendiamo una decisione nuova, aggiorna `docs/DECISIONI.md` (e `docs/DATABASE.md` se riguarda dati o solutore).

## Stack (quello del corso)
FastAPI · PostgreSQL · SQLAlchemy 2 (`Mapped`, `mapped_column`) · Pydantic · pytest + httpx · psycopg 3 · pwdlib[argon2] + pyjwt · python-dotenv · OR-Tools (CP-SAT) per il solutore · Ruff per i controlli.

## Struttura
- `db/schema.sql`: **fonte di verità** dello schema. Si cambia lì, mai solo nei modelli.
- `db/ricette.json`: **fonte delle ricette**. Le correzioni si fanno qui. I campi che iniziano con `_` (`_stimati`, `_nota`) sono per la revisione e il seed li ignora. L'ordine dei passaggi è la loro posizione nell'elenco.
- `db/cucinata_esempio.sql`: i dati di test (utente `anna`, 6 ricette). Si usano in ogni fase: DB, solutore, API, demo.
- `database.py`: come in Agrabah (`engine`, `Base`, `get_db`); il nome del DB arriva da una variabile d'ambiente (`CUCINA_DB`, predefinito `cucina`).
- `modelli.py`: classi SQLAlchemy con suffisso `DB` (`RicettaDB`, `PassaggioDB`, …). Gli schemi Pydantic senza suffisso.
- `sicurezza.py`: `calcola_hash`, `password_giusta`, `crea_token`, `utente_corrente`.
- `seed.py`: legge `db/ricette.json`, lo valida con Pydantic e lo inserisce.
- `solutore/`: modulo Python **isolato** (niente DB, niente HTTP), testato da solo.
- `test_*.py`: lavorano su `cucina_test`, rifatto da schema + seed + cucinata di esempio.
- `.env` con `SECRET_KEY`: **mai su Git**. Su Git va `.env.example`.

## Convenzioni
- Nomi in italiano, `snake_case`, tabelle al plurale.
- Valori fissi: `TEXT ... CHECK (col IN (...))` nel DB e `Literal[...]` in Pydantic, con gli stessi valori.
- Username senza distinzione tra maiuscole e minuscole: il login cerca con `lower(...)`.

## Promemoria per il backend
1. `ricette_ingredienti.quantita` è `NUMERIC`: in Pydantic va `Decimal`, non `float`.
2. `passo_corrente` è l'indice nell'array del piano (da 0): il backend controlla che non superi il numero di passi.
3. Il piano salvato è una **fotografia**: ogni passo con testo, ricetta, orari. Non solo gli id dei passaggi.
4. La cucinata si salva solo se il piano riesce (una sola per utente, la nuova sostituisce la vecchia, in una transazione).
5. Ognuno vede solo la sua cucinata: filtro sull'utente del token in ogni query.
6. Test sul seed (sul DB `cucina_test`, dopo il seed): `ordine` senza buchi; attesa vuota solo sull'ultimo passaggio di una ricetta; cotture in forno con attesa 0; ingredienti delle azioni presenti nella ricetta.
7. **Prima di scrivere il solutore** va fissato il contratto con il backend: cosa riceve e la forma del piano.
8. Locale o online (Vercel) è da chiarire col docente: se online, cambiano `DATABASE_URL`, fuso orario e limiti di OR-Tools. Per ora tutto in locale, niente `DATABASE_URL`.
9. I DB `cucina` e `cucina_test` si creano solo dopo aver definito il solutore. Alla creazione, riprovare lo schema su PostgreSQL 18 (Claude AI l'ha provato su 16).

## Git
- `main` funziona sempre: mai commit diretti, si passa da una pull request.
- Un branch per filone di lavoro, nomi corti in italiano con trattini (`solutore`, `configurazione-backend`).
- Commit piccoli, messaggio in italiano come nel corso ("Aggiungo i controlli").
- Prima di ogni push: `pytest` e `ruff check .` verdi.
- La PR la apre e la unisce l'utente; poi `git switch main && git pull`. L'altro branch si aggiorna con `git merge main`.
- `DECISIONI.md` e `DATABASE.md` sono condivisi tra i branch: si cambiano con PR piccole e unite presto, per non accumulare conflitti.
- Claude dice quando fare commit, push o PR e scrive i comandi; li lancia l'utente.

## Comandi
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
createdb cucina && psql -d cucina -f db/schema.sql && python seed.py
psql -d cucina -f db/cucinata_esempio.sql
createdb cucina_test
fastapi dev main.py      # http://127.0.0.1:8000/docs
pytest -v
ruff check .
```
