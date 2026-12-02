# CLAUDE.md · backend dell'organizzatore di giornate in cucina

## Prima di tutto
- Leggi `docs/DECISIONI.md` (stato, decisioni, prossimi passi), `docs/DATABASE.md` (schema, promemoria) e, per l'ottimizzatore, `docs/OTTIMIZZATORE.md` (regole, obiettivo, parametri, contratto).
- Il riferimento per ogni scelta è il repository del corso: https://github.com/davelista/corso-coding-arkemis. Per il backend il modello è `giorno-11/agrabah` (struttura dei file, nomi, test). Se una scelta non è coperta, chiedi.

## Come lavoriamo
- **Prima proponi, poi scrivi.** Per ogni compito: spiega cosa farai e quali file toccherai, aspetta l'ok, poi scrivi.
- Compiti piccoli. Un commit prima di ogni compito.
- **Test prima della rotta** (sviluppo a fette verticali). I criteri di accettazione delle user stories (`docs/USER_STORIES.md`) sono i test.
- **Non inventare dati**: se manca un'informazione (tempi, quantità, regole), chiedi.
- Ogni spiegazione del codice che vediamo insieme va anche in `docs/SPIEGAZIONI.md`, in un capitolo (con indice e glossario aggiornati).
- Sii critico: se una richiesta ha un punto debole, dillo prima di eseguirla.
- Quando prendiamo una decisione nuova, aggiorna `docs/DECISIONI.md` (e `docs/DATABASE.md` se riguarda i dati, `docs/OTTIMIZZATORE.md` se riguarda l'ottimizzatore).

## Stack (quello del corso)
FastAPI · PostgreSQL · SQLAlchemy 2 (`Mapped`, `mapped_column`) · Pydantic · pytest + httpx · psycopg 3 · pwdlib[argon2] + pyjwt · python-dotenv · OR-Tools (CP-SAT) per l'ottimizzatore · Ruff per i controlli.

## Struttura
- `db/schema.sql`: **fonte di verità** dello schema. Si cambia lì, mai solo nei modelli.
- `db/ricette.json`: **fonte delle ricette**. Le correzioni si fanno qui. I campi che iniziano con `_` (`_stimati`, `_nota`) sono per la revisione e `carica_ricette.py` li ignora. L'ordine dei passaggi è la loro posizione nell'elenco.
- `db/cucinata_esempio.sql`: i dati di test (utente `anna`, 6 ricette). Si usano in ogni fase: DB, ottimizzatore, API, demo.
- `database.py`: come in Agrabah (`engine`, `Base`, `get_db`); il nome del DB arriva da una variabile d'ambiente (`CUCINA_DB`, predefinito `cucina`).
- `modelli.py`: classi SQLAlchemy con suffisso `DB` (`RicettaDB`, `PassaggioDB`, …). Gli schemi Pydantic senza suffisso.
- `sicurezza.py`: `calcola_hash`, `password_giusta`, `crea_token`, `utente_corrente`.
- `carica_ricette.py`: legge `db/ricette.json`, lo controlla con Pydantic e lo inserisce ("seed" non è un nome del corso).
- `ottimizzatore/`: modulo Python **isolato** (niente DB, niente HTTP, nessun import dal resto del backend), testato da solo. Il backend importa solo `contratto.py` (classi `Problema` e `Piano`, errori, firma `Ottimizzatore`), `calcola_piano` (`from ottimizzatore import calcola_piano`) e, nei test, `finto.py` (`piano_finto`, `piano_impossibile`, `tempo_scaduto`). Mappa dei file e esempio d'uso in `ottimizzatore/README.md`; scelte in `docs/OTTIMIZZATORE.md` (sezioni 6–7). L'ottimizzatore è **finito e testato**: non modificarlo per far passare un test del backend; se serve, chiedi.
- `test_*.py`: lavorano su `cucina_test`, rifatto prima di ogni test da schema + `carica_ricette` + cucinata di esempio (come `agrabah_come_nuova`).
- `.env` con `SECRET_KEY`: **mai su Git**. Su Git va `.env.example`.

## Convenzioni
- Nomi in italiano, `snake_case`, tabelle al plurale.
- Valori fissi: `TEXT ... CHECK (col IN (...))` nel DB e `Literal[...]` in Pydantic, con gli stessi valori.
- Username senza distinzione tra maiuscole e minuscole: si salva in minuscolo (`dati.username.lower()` nella registrazione) e il login cerca con `.lower()`; l'indice `lower(username)` dello schema resta come protezione.

## Promemoria per il backend
1. `ricette_ingredienti.quantita` è `NUMERIC`: in Pydantic va `Decimal`, non `float`.
2. `passo_corrente` è l'indice nella lista `passi` del piano (da 0): il backend controlla che non superi il numero di passi.
3. Il piano salvato è una **fotografia**: si salva intero con `piano.model_dump()` in `cucinate.piano` e si rilegge con `Piano.model_validate(...)` (forma in `docs/OTTIMIZZATORE.md`, sezione 5).
4. La cucinata si salva solo se il piano riesce (una sola per utente, la nuova sostituisce la vecchia, in una transazione).
5. Ognuno vede solo la sua cucinata: filtro sull'utente del token in ogni query.
6. Test sulle ricette caricate (in `test_cucina.py`): `ordine` senza buchi; attesa vuota solo sull'ultimo passaggio di una ricetta; cotture in forno con attesa 0; ogni cottura in forno preceduta da "Inforna"; ingredienti delle azioni presenti nella ricetta.
7. Nei test delle API usa `piano_finto` con `app.dependency_overrides[get_ottimizzatore]` (risposta immediata); l'ottimizzatore vero ha i suoi test in `test_ottimizzatore.py`.
8. Locale o online (Vercel) è da chiarire col docente: se online, cambiano `DATABASE_URL`, fuso orario e limiti di OR-Tools. Per ora tutto in locale, niente `DATABASE_URL`.
9. Il backend passa all'ottimizzatore l'orario minimo di inizio: adesso (fuso `Europe/Rome`) se la cucinata è oggi, mezzanotte altrimenti.
10. Schema, ricette e cucinata di esempio provati su PostgreSQL 18 il 02/12 (con i test di `test_cucina.py`).
11. La rotta che calcola il piano va scritta con `def`, non `async def`: il calcolo dura fino a 20 s e così non blocca il server.
12. `PianoImpossibile` e `TempoScaduto` sono errori diversi, con messaggi diversi (classe base `ErroreOttimizzatore`): i codici HTTP si decidono con le API.
13. Test dell'ottimizzatore: ricette prese da `db/ricette.json`. Il contratto non ripete i `CHECK` dello schema, quindi i casi scritti a mano vanno controllati a mano (`ottimizzatore/README.md`).

## Git
- `main` funziona sempre: mai commit diretti, si passa da una pull request.
- Due branch di lavoro: `configurazione-backend` e `ottimizzatore`. Nomi corti in italiano con trattini.
- Commit piccoli, uno per compito. Messaggio in italiano al participio passato ("Aggiunto database.py e sistemato la home").
- Push solo quando si apre la PR e a fine giornata (copia di sicurezza su GitHub), non a ogni commit.
- Prima di ogni push: `pytest` e `ruff check .` verdi.
- La PR la apre e la unisce l'utente; poi `git switch main && git pull`. L'altro branch si aggiorna con `git merge main`.
- `DECISIONI.md`, `DATABASE.md` e `OTTIMIZZATORE.md` sono condivisi tra i branch: ogni branch aggiorna solo le sezioni del suo filone, con PR piccole e unite presto.
- Claude dice quando fare commit, push o PR e scrive i comandi; li lancia l'utente. `.env` non va mai su Git.

## Comandi
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
createdb cucina && psql -d cucina -f db/schema.sql && python carica_ricette.py
psql -d cucina -f db/cucinata_esempio.sql
createdb cucina_test
fastapi dev main.py      # http://127.0.0.1:8000/docs
pytest -v
ruff check .
```
