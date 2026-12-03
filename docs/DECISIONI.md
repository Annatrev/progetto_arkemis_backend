# DECISIONI E STATO DEL PROGETTO
> Da leggere per primo in ogni chat nuova del progetto. Aggiornato 01/12/2026.
> Dettagli: `OTTIMIZZATORE.md` (regole e contratto dell'ottimizzatore), `DATABASE.md` (schema), `PRESENTAZIONE.md` (traccia per la demo, da tenere aggiornata), `SPIEGAZIONI.md` (il codice spiegato passo passo, per capitoli), `schema.sql`, `USER_STORIES.md`, `RICETTE_REVISIONE.md`, `ricette.json`.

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
- MVP: scegli ricette + orari → l'ottimizzatore calcola il piano → lo segui passo passo.

## Decisioni di prodotto (MVP)
- Una sola cucinata per utente; la nuova sostituisce la vecchia, e si salva solo se il piano riesce (altrimenti errore e niente salvato).
- Prontezza per ricetta: **"alle"** (vale l'attesa dell'ultimo passaggio come tolleranza) o **"entro le"** (basta che sia pronta prima). Orario sempre obbligatorio, a passi di 15 min.
- Se la cucinata è oggi, il piano non può iniziare prima di adesso: è un vincolo dell'ottimizzatore, non un controllo dopo il calcolo.
- Obiettivo con pesi fissi (forno 10, accorpamento 5, inizio 1), tutto in minuti: meno forno acceso, più minuti risparmiati accorpando, inizio più tardi. Multiobiettivo scelto dall'utente: fase 2.
- Accorpamento: stessa azione + stesso ingrediente, al banco; dura il 90% della somma con 2 ricette, 85% con 3, 80% con 4.
- Infornare e sfornare sono passaggi (banco, esclusivo, 2 min). Nessun popup: "sforna" compare con il suo orario nella lista dei passi.
- Passi brevi (≤ 3 min) dentro un interrompibile di un'altra ricetta: al fornello almeno 15 min tra uno e l'altro; al banco senza limite, ma l'interrompibile si allunga.
- Forno: preriscaldamento 15 min da spento, 5 min per cambiare temperatura; massimo 3 teglie insieme; può restare acceso vuoto.
- Fuori dall'MVP: lavaggio utensili, porzioni modificabili (si decide a fine MVP), passi in parallelo dentro una ricetta, Bimby, mixer/fruste, logout (US03), dettaglio ricetta (US05).
- Il piano è una lista di **tutti** i passi (anche i passivi, all'ora in cui iniziano), compresi i passi accorpati e quelli del forno (accendi, cambia temperatura, spegni). A pari orario viene prima il passivo. Si salva intero in `cucinate.piano`.
- Passo accorpato: titolo "azione + ingrediente (n ricette)" e, nei dettagli, le istruzioni di ogni ricetta (i tagli possono essere diversi).
- Calcolo: limite di 20 s (forse 10 per la demo, dopo averlo misurato); il frontend mostra un messaggio di attesa.
- Proposta da confermare col frontend: riquadro "In corso" ricavato dagli orari del piano (passivi: "in forno fino alle…"; interrompibili: "torna a mescolare…").
- Contratto backend–ottimizzatore: `ottimizzatore/contratto.py` (v1). Non ripete i controlli dello schema (una regola, un posto solo); controlla solo ricette doppie e utensili mancanti.
- Test dell'ottimizzatore: con ricette prese da `ricette.json`; i casi scritti a mano vanno controllati contro le regole dello schema (nota in `ottimizzatore/README.md`).
- Tutte le regole e il contratto dell'ottimizzatore, con la tabella "chi fa cosa": `OTTIMIZZATORE.md`.
- Frontend (02/12): niente home; ordine Registrazione e Login → Nuova cucinata → Passo passo (che si apre con la schermata d'inizio: "Ciao, <nome>", inizio, fine, forno, "Iniziamo") → Elenco dei passi (US11) se avanza tempo. Dettagli in `USER_STORIES.md`, "Ordine del frontend".
- Frontend (03/12): **c'è una Home** (`/`), dove si arriva dopo il login: "Ciao, <nome>", "Nuova cucinata" sempre, "Vedi l'ultima cucinata" se la cucinata è `pianificata` o `finita`, "Riprendi" se è `iniziata`. I pulsanti escono dalla Nuova cucinata, che resta solo il modulo. Con una cucinata `finita` la schermata d'inizio non ha "Iniziamo" ("Questa cucinata è finita", "Torna alla home"). Token in `localStorage` con la chiave `token` (il corso non lo copre); cambio di pagina con `useRouter`. Logout ancora fuori dall'MVP. Sostituisce "niente home" del 02/12.
- Codici HTTP come nel corso (02/12): **422** solo quando rifiuta Pydantic; **400** quando il controllo è scritto nella rotta (giorno nel passato, ricetta doppia, orario non a passi di 15 min), come «desideri» in Agrabah. Token di 18 ore.

## Database (schema v0.3, provato su Postgres 16 da Claude AI e su PostgreSQL 18 in locale, solo struttura)
- 6 entità + 2 ponte: utenti, ricette, ingredienti, ricette_ingredienti, utensili, passaggi, cucinate, cucinate_ricette.
- Valori fissi con `TEXT CHECK (... IN ...)` + `Literal` in Pydantic, come nel corso (da confermare col docente).
- Utensili: pentola grande ×1, tegame ×1, pentolino ×2, padella ×3.
- Forno: temperature a multipli di 5; intervallo nel seed = GZ −15 / +10; teglie insieme alla temperatura a metà dell'intervallo comune.
- Regola del fuoco **senza colonne nuove**: una pentola resta sul fuoco fino al passaggio successivo che la usa; se nessun passaggio successivo la usa, lascia il fuoco alla fine del suo ultimo passaggio al fornello (il seed non va corretto).

## Ricette (caricate con `carica_ricette.py`)
- 21 ricette (16 da Giallo Zafferano + petto di pollo in padella + arrosto di vitello al forno (da GZ, senza patate) + 3 veloci: sorrentina con gnocchi del supermercato, pasta al pesto pronto, pasta al pomodoro con sugo pronto) → `ricette.json` (209 passaggi, caricato con successo nello schema v0.3). Patate al forno modificate: crude in forno, 180–220 °C, 60 min + `RICETTE_REVISIONE.md` con i valori ricavati in corsivo.
- Regole: nomi generici degli ingredienti (tuorli separati dalle uova, "pasta sfoglia rotonda"); brodo pronto (dado Star, 10 min nel pentolino); zafferano in bustina; primi e secondi per 4, torte intere con le porzioni reali; unità senza "q.b.".
- Si caricano con `psql -f schema.sql` + `python carica_ricette.py`, che legge il JSON, lo controlla con Pydantic e ignora i campi che iniziano con `_`. Nome scelto il 02/12: "seed" non è usato nel corso.
- Tolto il campo `fonte` da `ricette.json` (02/12): non serve all'app; i link restano in `RICETTE_REVISIONE.md`.
- Da correggere: le attese dei passaggi delle nocciole nella vellutata (la zuppa può aspettare più di un'ora dopo essere stata frullata).

## Struttura dei repository
Due repository separati, come indicato dal docente.

Backend (codice nella cartella principale):
```
<repo-backend>/
  CLAUDE.md
  db/        schema.sql · ricette.json · cucinata_esempio.sql
  docs/      DECISIONI.md · DATABASE.md · OTTIMIZZATORE.md · PRESENTAZIONE.md · SPIEGAZIONI.md · USER_STORIES.md · FEEDBACK_USER_STORIES.md · RICETTE_REVISIONE.md
  main.py · database.py · modelli.py · sicurezza.py · carica_ricette.py · ottimizzatore/ · test_*.py
  requirements.txt · .env.example · .gitignore · .github/workflows/controlli.yml (cartella: .)
```
`ottimizzatore/` contiene `contratto.py`, `vincoli_cucina.py`, `parametri.py`, `calcolo.py`, `modello.py`, `piano.py`, `verifica.py`, `finto.py` + `piano_esempio.json`, `README.md` (mappa in `OTTIMIZZATORE.md`, sezione 6). Test: `test_ottimizzatore.py` nella cartella principale.

Frontend: solo il progetto Next.js, con un suo `CLAUDE.md` che rimanda al repo del backend.

Database `cucina`, test su `cucina_test` (rifatto prima di ogni test da schema + `carica_ricette` + cucinata di esempio, come in Agrabah), nome letto dalla variabile `CUCINA_DB` come `AGRABAH_DB` nel corso.

## Cucinata di esempio (dati di test per ogni fase: DB, ottimizzatore, backend, demo)
File `cucinata_esempio.sql` (richiede schema + ricette caricate). Utente `anna`, giorno 06/12/2026:

| Ricetta | Prontezza |
|---|---|
| Torta salata di zucca (antipasto) | alle 20:00 |
| Vellutata di zucca (primo) | alle 20:00 |
| Arrosto di vitello al forno (secondo) | alle 20:30 |
| Patate al forno (contorno) | alle 20:30 |
| Polenta (contorno) | alle 20:30 |
| Torta rustica di mele (dolce) | entro le 20:00 |

Cosa prova: 4 teglie con intervallo comune 185–190 °C ma limite 3, e cotture solo in parte sovrapposte per gli orari a portate (l'ottimizzatore deve scegliere cosa cuocere a parte), accorpamento della zucca (vellutata + torta salata), brodo sul fuoco, pentola grande e passo interrompibile lungo (polenta), "alle" ed "entro le". Circa 250 minuti di mani. Test DB superato il 01/12 (vincoli e cancellazioni a cascata).

**Verifica con un modello di prova (01/12, regole di `OTTIMIZZATORE.md`):** piano possibile, inizio 16:37, forno acceso 155 min in **una sola accensione** a 185° (conviene più di due preriscaldamenti). Senza i passi brevi dentro gli interrompibili il piano non esiste: la demo si regge su quella regola.

## Stato
- [x] Canvas, user stories (versione dell'utente in `USER_STORIES.md`, feedback in `FEEDBACK_USER_STORIES.md`)
- [x] Schema DB v0.3 (provato su PostgreSQL 18 il 01/12, solo struttura)
- [x] Prima versione di `ricette.json`
- [x] Primo giro di commenti sulle ricette applicato (01/12): utensili, temperature, tuorli, togli dal fuoco, arrosto e vellutata passivi, 2 ricette veloci
- [x] Tipi delle colonne rivisti e confermati
- [x] Cucinata di esempio scelta e testata sul DB
- [x] Regole dell'ottimizzatore decise e provate sulla demo (01/12) → `OTTIMIZZATORE.md`
- [ ] L'utente controlla la nuova `RICETTE_REVISIONE.md` (quantità stimate in corsivo, note "Sul fuoco", ricette nuove)
- [ ] Discutere il feedback sulle user stories
- [ ] Aggiornare la story map (whiteboard), partendo dalla versione modificata dall'utente, con le attività di codice (rotte API, schermate, test)
- [x] Contratto tra backend e ottimizzatore (input, piano, errori, limite di tempo) → `OTTIMIZZATORE.md` sezione 5; codici HTTP con le API
- [x] `PRESENTAZIONE.md` avviata (descrizione, DB, flusso dell'ottimizzatore, chi fa cosa, regole, demo)
- [x] Bozza di `ottimizzatore/contratto.py` e `ottimizzatore/README.md`, rivista con l'utente
- [x] Struttura della cartella `ottimizzatore/` e lavoro in parallelo → `OTTIMIZZATORE.md` sezioni 6–7 (proposta applicata nel codice, da confermare)
- [x] Ottimizzatore scritto e testato (01/12): 50 test, demo 155 min di forno, inizio 16:37, ottimo dimostrato; `cucinata_esempio.sql` con il piano vero
- [ ] Da confermare: impegno di "Spegni il forno" (ora `esclusivo`)
- [x] DB `cucina` e `cucina_test` creati; `carica_ricette.py` + test sulle ricette in `test_cucina.py` (02/12, PostgreSQL 18)
- [x] Registrazione, login, `GET /me`, `GET /ricette` (02/12)
- [x] `POST /cucinata` con controlli, calcolo ed errori (02/12); `GET /cucinata` (03/12, 404 "Non hai ancora una cucinata"); `POST /cucinata/inizia`, `PATCH /cucinata/passo`, `POST /cucinata/fine`, CORS per `http://localhost:3000` come al giorno 15 (03/12)
- [x] Backend + API (con `piano_finto` nei test): roadmap di `USER_STORIES.md` completata il 03/12

## Questioni aperte
- Come assicurarsi di togliere le cose dal fuoco/forno quando sono pronte: proposta del riquadro "In corso" (sopra), da confermare col frontend.
- Rotta "Fine" (03/12): una rotta a parte, `POST /cucinata/fine`, come `/inizia`. Gli errori per `/inizia`, `/passo` e `/fine` senza cucinata (ora 500) e su una cucinata `finita` si valutano più avanti: dal frontend non capitano.
- Fuso orario (03/12): per ora `prepara_problema` usa l'ora del computer (`datetime.now()`, `date.today()`); in locale è già Europe/Rome. Da rivedere se si va online.
- Codici HTTP degli errori del calcolo: fatti 400 (piano impossibile) e 503 (tempo scaduto) il 02/12; il 503 è da confermare col docente (il corso non ha un caso simile).
