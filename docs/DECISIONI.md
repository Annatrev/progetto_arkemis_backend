# DECISIONI E STATO DEL PROGETTO
> Da leggere per primo in ogni chat nuova del progetto. Aggiornato 01/12/2026.
> Dettagli: `DATABASE.md` (schema e regole del solutore), `schema.sql`, `USER_STORIES.md`, `RICETTE_REVISIONE.md`, `ricette.json`.

## Riferimento
Per ogni scelta di progetto il riferimento è il repository del corso: https://github.com/davelista/corso-coding-arkemis (struttura, convenzioni SQL, backend `main.py` / `database.py` / `modelli.py` / `sicurezza.py` / `test_*.py`, frontend Next.js + Tailwind + shadcn, ESLint/Prettier, Ruff, GitHub Actions).

## Come lavoriamo
- Passo passo: prima si ragiona e si decide in chat, i file si scrivono solo quando una decisione è presa. Nessun file prima del via.
- Approccio critico: segnalare punti deboli e alternative prima di confermare. Non inventare: se un dato manca, chiedere.
- I promemoria li tiene Claude (sezione Promemoria di `DATABASE.md`).

## Il progetto
- Web app per il corso full stack (FastAPI, PostgreSQL, SQLAlchemy, Pydantic, pytest, login con argon2 + JWT, frontend React/Next.js). Demo day tra 4 giorni di sviluppo.
- **Da chiarire col docente:** l'utente ha deciso che l'app gira solo in locale, ma il corso prevede il deploy su Vercel ("giovedì si va online", giorno 17; "online con un indirizzo pubblico", giorno 5). Se si va online: database ospitato, `DATABASE_URL`, fuso orario per `TIME`, controllo "inizio non prima di adesso", e verificare che OR-Tools stia nei limiti di dimensione e di tempo delle funzioni Vercel. Per ora tutto in locale, niente `DATABASE_URL`: ci si lavora dopo la lezione sul deploy.
- Utente: chi organizza una giornata di cucina (pasti del giorno + preparazioni per la settimana). Problema: un forno, 4 fuochi, poche pentole → forno acceso più volte, conflitti, pasti in ritardo.
- MVP: scegli ricette + orari → il solutore calcola il piano → lo segui passo passo.

## Decisioni di prodotto (MVP)
- Una sola cucinata per utente; la nuova sostituisce la vecchia, e si salva solo se il piano riesce (altrimenti errore e niente salvato).
- Prontezza per ricetta: **"alle"** (vale l'attesa dell'ultimo passaggio come tolleranza) o **"entro le"** (basta che sia pronta prima). Orario sempre obbligatorio, a passi di 15 min.
- Obiettivo unico con pesi: 1) meno minuti di forno acceso (preriscaldamento compreso), 2) più accorpamenti, 3) inizio più tardi. Multiobiettivo scelto dall'utente: fase 2.
- Accorpamento nell'MVP: stessa azione (lava, pela, taglia, trita, grattugia, solo al banco) + stesso ingrediente.
- Infornare e sfornare sono passaggi (banco, esclusivo, 2 min). Nessun popup: "sforna" compare con il suo orario nella lista dei passi.
- Un passaggio ≤ 3 min può stare dentro un passaggio interrompibile.
- Fuori dall'MVP: lavaggio utensili, porzioni modificabili (si decide a fine MVP), passi in parallelo dentro una ricetta, Bimby, mixer/fruste, logout (US03), dettaglio ricetta (US05).

## Database (schema v0.3, provato su Postgres 16 da Claude AI; in locale PostgreSQL 18, da riprovare)
- 6 entità + 2 ponte: utenti, ricette, ingredienti, ricette_ingredienti, utensili, passaggi, cucinate, cucinate_ricette.
- Valori fissi con `TEXT CHECK (... IN ...)` + `Literal` in Pydantic, come nel corso (da confermare col docente).
- Utensili: pentola grande ×1, tegame ×1, pentolino ×2, padella ×3.
- Forno: temperature a multipli di 5; intervallo nel seed = GZ −15 / +10; teglie insieme alla temperatura a metà dell'intervallo comune.
- Regola del fuoco **senza colonne nuove**: una pentola resta sul fuoco fino al passaggio successivo che la usa; il seed indica quando la si toglie ("togli dal fuoco" o passaggio al banco con quella pentola).

## Ricette (seed)
- 21 ricette (16 da Giallo Zafferano + petto di pollo in padella + arrosto di vitello al forno (da GZ, senza patate) + 3 veloci: sorrentina con gnocchi del supermercato, pasta al pesto pronto, pasta al pomodoro con sugo pronto) → `ricette.json` (209 passaggi, caricato con successo nello schema v0.3). Patate al forno modificate: crude in forno, 180–220 °C, 60 min + `RICETTE_REVISIONE.md` con i valori ricavati in corsivo.
- Regole: nomi generici degli ingredienti (tuorli separati dalle uova, "pasta sfoglia rotonda"); brodo pronto (dado Star, 10 min nel pentolino); zafferano in bustina; primi e secondi per 4, torte intere con le porzioni reali; unità senza "q.b.".
- Il seed si carica con `psql -f schema.sql` + `python seed.py` (da scrivere), che legge il JSON e ignora i campi che iniziano con `_`.

## Struttura dei repository
Due repository separati, come indicato dal docente.

Backend (codice nella cartella principale):
```
<repo-backend>/
  CLAUDE.md
  db/        schema.sql · ricette.json · cucinata_esempio.sql
  docs/      DECISIONI.md · DATABASE.md · USER_STORIES.md · FEEDBACK_USER_STORIES.md · RICETTE_REVISIONE.md
  main.py · database.py · modelli.py · sicurezza.py · seed.py · solutore/ · test_*.py
  requirements.txt · .env.example · .gitignore · .github/workflows/controlli.yml (cartella: .)
```
Frontend: solo il progetto Next.js, con un suo `CLAUDE.md` che rimanda al repo del backend.

Database `cucina`, test su `cucina_test` (rifatto da schema + seed + cucinata di esempio), nome letto dalla variabile `CUCINA_DB` come `AGRABAH_DB` nel corso.

## Cucinata di esempio (dati di test per ogni fase: DB, solutore, backend; è anche quella della demo)
File `cucinata_esempio.sql` (richiede schema + seed). Utente `anna`, giorno 06/12/2026:

| Ricetta | Prontezza |
|---|---|
| Torta salata di zucca (antipasto) | alle 20:00 |
| Vellutata di zucca (primo) | alle 20:00 |
| Arrosto di vitello al forno (secondo) | alle 20:30 |
| Patate al forno (contorno) | alle 20:30 |
| Polenta (contorno) | alle 20:30 |
| Torta rustica di mele (dolce) | entro le 20:00 |

Cosa prova: 4 teglie con intervallo comune 185–190 °C ma limite 3, e cotture solo in parte sovrapposte per gli orari a portate (una lunga accensione o due preriscaldamenti?) (il solutore deve scegliere cosa cuocere a parte), accorpamento della zucca (vellutata + torta salata), brodo sul fuoco, pentola grande e passo interrompibile lungo (polenta), "alle" ed "entro le". Circa 250 minuti di mani. Test DB superato il 01/12 (vincoli e cancellazioni a cascata).

## Stato
- [x] Canvas, user stories (versione dell'utente in `USER_STORIES.md`, feedback in `FEEDBACK_USER_STORIES.md`)
- [x] Schema DB v0.3
- [x] Prima versione di `ricette.json`
- [x] Primo giro di commenti sulle ricette applicato (01/12): utensili, temperature, tuorli, togli dal fuoco, arrosto e vellutata passivi, 2 ricette veloci
- [x] Tipi delle colonne rivisti e confermati
- [x] Cucinata di esempio scelta e testata sul DB
- [ ] L'utente controlla la nuova `RICETTE_REVISIONE.md` (quantità stimate in corsivo, note "Sul fuoco", ricette nuove)
- [ ] Discutere il feedback sulle user stories
- [ ] Aggiornare la story map (whiteboard), partendo dalla versione modificata dall'utente, con le attività di codice (rotte API, schermate, test)
- [ ] Fissare il contratto tra backend e solutore (input e forma del piano): lo fissa l'utente con Claude AI
- [ ] Creare i DB `cucina` e `cucina_test`: solo dopo aver definito il solutore, per non doverli rifare; riprovare lo schema su PostgreSQL 18
- [ ] Backend + API e solutore (OR-Tools CP-SAT) in parallelo, su branch separati (`configurazione-backend`, `solutore`); `seed.py`

## Questioni aperte
- Come assicurarsi di togliere le cose dal fuoco/forno quando sono pronte.
- Forma del piano (JSON) e cosa salva di ogni passo: testi completi, così il piano non dipende dal seed.
