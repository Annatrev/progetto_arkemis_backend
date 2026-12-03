# USER STORIES — Organizzatore di giornate in cucina
> v0.4 · 02/12/2026 · Story map: https://claude.ai/artifact/AQhyDvv1Wkgb764dVicWe2
> Formato: **Come** chi cucina **voglio**… **così**… · I criteri di accettazione sono i test da scrivere prima della rotta.
> **[API]** = test del backend (pytest) · **[UI]** = comportamento del frontend · **⚠** = valore proposto, da confermare.
> Utente unico nell'MVP: **chi cucina** (con account). Regole dell'ottimizzatore: `OTTIMIZZATORE.md`. Decisioni: `DECISIONI.md`.
> Rotte e codici HTTP seguono il corso (`giorno-11/agrabah`): **422** = dati rifiutati da Pydantic · **400** = dati validi per Pydantic ma rifiutati da un controllo scritto nella rotta (come «desideri» in Agrabah) · **401** = senza token o credenziali sbagliate · **404** = non esiste · **409** = doppione nel DB.

## Roadmap del backend
Un passo = test + codice + capitolo di `SPIEGAZIONI.md` + un commit. Ogni passo dice quali criteri [API] copre.

- [x] 1. Registrazione · `POST /utenti` · US01
- [x] 2. Login e chi sono · `POST /login`, `GET /me` · US02, US26 (`/me`)
- [x] 3. Elenco ricette · `GET /ricette` · US04
- [x] 4. Controlli della nuova cucinata · `POST /cucinata` (solo i controlli) · US06 (giorno, 0 ricette, doppioni, 404), US07 (alle/entro le, passi di 15 minuti)
- [x] 5. Calcolo e salvataggio · `POST /cucinata` · US10 (calcolo con `piano_finto`, orario minimo, una sola transazione, la nuova sostituisce la vecchia)
- [x] 6. Errori del calcolo · `POST /cucinata` · US10 (400 impossibile, 503 tempo scaduto), US06 (la cucinata vecchia resta com'era)
- [x] 7. La mia cucinata · `GET /cucinata` · US26, US10 (il piano salvato non cambia)
- [x] 8. Iniziamo · `POST /cucinata/inizia` · US20
- [x] 9. Avanti, indietro, fine · `PATCH /cucinata/passo`, `POST /cucinata/fine` · US21, US25
- [x] 10. CORS per il frontend · `CORSMiddleware` con `allow_origins=["http://localhost:3000"]`, come `meraviglie-api` (giorno 15)

## Ordine del frontend
Quattro schermate per l'MVP, più una se avanza tempo. Dopo il login si arriva alla Home (decisione del 03/12).

1. **Registrazione e Login** · US01, US02
2. **Home** ("Ciao, <nome>", "Nuova cucinata" sempre, "Vedi l'ultima cucinata" / "Riprendi") · US26
3. **Nuova cucinata** · US04, US06, US07, US10
4. **Passo passo**, che si apre con la **schermata d'inizio** ("Ciao, <nome>", inizio, fine, forno, "Iniziamo") · US20, US21, US23, US25
5. *Se avanza tempo:* **Elenco dei passi** con il riepilogo · US11

## Attività 1 · Registrarsi

**US01 · Registrazione**
Come nuovo utente voglio registrarmi con username, nome e password, così posso salvare la mia cucinata.
- [x] [API] `POST /utenti` con dati validi → 201 con `id`, `username`, `nome` (mai la password né l'hash), come `POST /padroni` nel corso.
- [x] [API] Username da 3 a 30 caratteri → altrimenti 422.
- [x] [API] Username unico senza distinzione tra maiuscole e minuscole: se esiste "anna", anche "Anna" → 409 "Username già in uso". Vale anche per due registrazioni nello stesso momento (`IntegrityError` → 409).
- [x] [API] Nome obbligatorio e non vuoto → altrimenti 422.
- [x] [API] Password di almeno 8 caratteri → altrimenti 422.
- [x] [API] Nel DB c'è solo l'hash argon2 (`password_hash` inizia con `$argon2`), mai la password.
- [ ] [UI] Pagina con i 3 campi e gli stessi controlli del backend prima dell'invio; l'errore 409 compare sotto lo username; il pulsante è disattivato durante l'invio.
- [ ] [UI] Dopo la registrazione il frontend fa subito il login con gli stessi dati, salva il token (in `localStorage`) e va alla Home: sono già loggato.
- [ ] [UI] Link "Hai già un account? Accedi". Se sono già loggato, la pagina mi porta alla Home.

## Attività 2 · Accedere

**US02 · Login**
Come utente voglio fare login e restare collegato, così non devo rientrare a metà cucinata.
- [x] [API] `POST /login` (corpo JSON con `username` e `password`) con credenziali giuste → 200 con `access_token` e `token_type` = `"bearer"`. Lo username non distingue maiuscole e minuscole.
- [x] [API] Credenziali sbagliate → 401 "Username o password sbagliati", lo stesso messaggio sia per username sia per password errati.
- [x] [API] Il token dura 18 ore (una giornata di cucina).
- [x] [API] Senza token valido (mancante, falso o scaduto) tutte le rotte tranne registrazione e login rispondono 401.
- [ ] [UI] Se una richiesta risponde 401, torno alla pagina di login.
- [ ] [UI] Se il login riesce vado alla Home; se sono già loggato, la pagina di login mi porta alla Home.
- [ ] [UI] Link "Non hai un account? Registrati".

## Attività 3 · Preparare la cucinata

**US04 · Elenco ricette**
Come chi cucina voglio vedere tutte le ricette disponibili con nome e porzioni, così scelgo cosa fare.
- [x] [API] `GET /ricette` (richiede login) → tutte le ricette del seed con nome e porzioni, in ordine alfabetico.
- [ ] [UI] Le ricette sono una lista da cui scegliere, ognuna con nome e porzioni.

**US06 · Giorno e ricette**
Come chi cucina voglio scegliere il giorno e le ricette, così l'app sa cosa pianificare.
- [x] [API] Il giorno è obbligatorio → altrimenti 422. Non può essere nel passato (oggi va bene) → altrimenti 400.
- [x] [API] Almeno 1 ricetta, senza un massimo. Con 0 ricette → 422 e il calcolo non parte.
- [x] [API] La stessa ricetta due volte → 400.
- [x] [API] Una ricetta che non esiste → 404.
- [ ] [UI] Se ho già una cucinata, prima di calcolare mi chiede conferma: "Sostituisce la cucinata del <giorno>" (e avvisa se è già iniziata).
- [x] [API] Se il calcolo fallisce, la cucinata vecchia resta com'era.

**US07 · Prontezza**
Come chi cucina voglio dire per ogni ricetta se dev'essere pronta *alle* o *entro le*, così i pasti non slittano.
- [x] [API] Ogni ricetta ha "alle" o "entro le" e un orario, obbligatori → altrimenti 422.
- [x] [API] Orari a passi di 15 minuti → altrimenti 400. [UI] Il selettore dell'orario va a passi di 15 minuti.
- [ ] "Alle": la ricetta finisce tra l'orario meno l'attesa dell'ultimo passaggio e l'orario (se l'ultimo passaggio non ha attesa, basta che finisca entro l'orario). "Entro le": finisce in qualunque momento prima dell'orario. *Già fatto e testato nell'ottimizzatore.*

## Attività 4 · Ottenere il piano

**US10 · Calcolo e ora di inizio**
Come chi cucina voglio sapere a che ora devo iniziare, così mi organizzo la giornata.
- [x] [API] `POST /cucinata` (rotta scritta con `def`) calcola il piano e salva in una sola transazione cucinata, ricette e piano. La nuova cucinata sostituisce la vecchia.
- [x] [API] Il backend passa all'ottimizzatore l'orario minimo di inizio: adesso (fuso `Europe/Rome`) se il giorno è oggi, 00:00 altrimenti.
- [x] [API] Piano impossibile (anche perché dovrebbe iniziare prima dell'orario minimo) → 400 con il messaggio dell'ottimizzatore; non si salva niente.
- [x] [API] Tempo scaduto → 503 ⚠ (il corso non ha un caso simile) con il suo messaggio, diverso da "impossibile"; non si salva niente.
- [x] [API] Il piano salvato non cambia: `GET /cucinata` restituisce lo stesso piano, riletto con `Piano.model_validate`.
- [x] [API] Nei test si usano `piano_finto`, `piano_impossibile` e `tempo_scaduto` con `app.dependency_overrides[get_ottimizzatore]`.
- [ ] [UI] Durante il calcolo (fino a 20 s) vedo un messaggio di attesa e il pulsante è disattivato.
- [ ] [UI] A calcolo finito vado alla schermata d'inizio del passo passo (US20): lì vedo l'ora di inizio, l'ora di fine e i minuti di forno.
- [ ] [UI] Se c'è un errore vedo il messaggio e il modulo resta compilato, così correggo.
- Le regole che il piano rispetta (ordine e attese, mani e passi brevi, utensili, 4 fuochi, forno con 3 teglie, accorpamento) sono **già fatte e testate**: `OTTIMIZZATORE.md` §2, `test_ottimizzatore.py`.

**US11 · Riepilogo** *(l'ultima dell'MVP: se manca tempo si taglia)*
Come chi cucina voglio vedere tutti i passi in ordine prima di iniziare, così ho il quadro della giornata.
- [ ] [UI] In cima: ora di inizio, ora di fine, minuti di forno, minuti risparmiati accorpando.
- [ ] [UI] Tutti i passi in ordine con orario, descrizione, ricette e luogo; per i passi accorpati, le istruzioni di ogni ricetta.
- [ ] [UI] Pulsante "Iniziamo" (lo stesso della schermata d'inizio, US20).

## Attività 5 · Cucinare passo passo

**US20 · Inizio**
Come chi cucina voglio premere "Iniziamo" e vedere solo il passo corrente, così non mi perdo.
- [ ] [UI] Il passo passo si apre con la **schermata d'inizio**, con la stessa struttura dei passi: "Ciao, <nome>", giorno, "Devi iniziare alle <inizio>", fine, minuti di forno, pulsante "Iniziamo". Compare finché la cucinata è `pianificata`.
- [x] [API] `POST /cucinata/inizia` → stato `iniziata`, `passo_corrente` = 0. Se è già iniziata, il passo non si azzera.
- [ ] [UI] Del passo corrente vedo: orario (inizio–fine), descrizione, ricetta o ricette, luogo, utensile, temperatura (se è il forno), durata.
- [ ] [UI] In un passo accorpato vedo il titolo e le istruzioni di ogni ricetta.
- [ ] [UI] Vedo il passo successivo con il suo orario (es. "Prossimo: 19:40 · Sforna l'arrosto"). È così che mi ricordo di sfornare: non ci sono popup.

**US21 · Avanti e indietro**
Come chi cucina voglio spostarmi tra i passi, così rimedio se ho toccato per sbaglio.
- [x] [API] `PATCH /cucinata/passo` salva `passo_corrente`. Minore di 0 → 422 (Pydantic); oltre l'ultimo passo → 400. Cucinata non iniziata → 400.
- [ ] [UI] Al primo passo "Indietro" è disattivato; all'ultimo "Avanti" diventa "Fine".
- [x] [API] "Fine" → `POST /cucinata/fine` → stato `finita`. [UI] Torno alla Nuova cucinata.

**US23 · Schermo acceso**
Come chi cucina voglio che lo schermo non si spenga, così non devo toccarlo con le mani sporche.
- [ ] [UI] Durante il passo passo uso la Wake Lock API; la richiedo di nuovo quando torno sulla scheda (`visibilitychange`).
- [ ] [UI] Se il browser non la supporta, compare un avviso.

**US25 · Ripresa**
Come chi cucina voglio, se chiudo l'app, ritrovarmi al passo in cui ero.
- [x] [API] `passo_corrente` viene salvato a ogni avanti e indietro.
- [ ] [UI] Riaprendo l'app (anche da un altro dispositivo) e premendo "Riprendi" torno al passo salvato.

## Attività 6 · Ritrovare la cucinata

**US26 · La mia cucinata**
Come chi cucina voglio ritrovare la mia cucinata e riaprirla, così riprendo da dove ero.
- [x] [API] `GET /cucinata` → la mia cucinata (una sola per utente, filtrata sull'utente del token). Se non ne ho → 404. Non esiste una rotta per vedere la cucinata di un altro.
- [x] [API] `GET /me` → `id`, `username`, `nome`, come nel corso.
- [ ] [UI] Dopo il login sono nella Home: "Ciao, <nome>" e il pulsante "Nuova cucinata", che c'è sempre. "Ciao, <nome>" compare anche nella schermata d'inizio del passo passo (US20).
- [ ] [UI] Nella Home, se ho una cucinata `pianificata` o `finita` vedo il pulsante "Vedi l'ultima cucinata" (porta alla schermata d'inizio); se è `iniziata`, "Riprendi" (porta al passo salvato). Se non ne ho, solo "Nuova cucinata".
- [ ] [UI] Con una cucinata `finita` la schermata d'inizio non ha "Iniziamo": dice "Questa cucinata è finita" e ha il pulsante "Torna alla home".

## Ottimizzatore · già fatto, nessun lavoro
Regole in `OTTIMIZZATORE.md` §2, test in `test_ottimizzatore.py`. **Non modificare l'ottimizzatore per far passare un test del backend.**
- **US14 · Forno condiviso**: sessioni a temperatura fissa, al massimo 3 teglie, 15 min di riscaldamento da spento e 5 per cambiare temperatura.
- **US16 · Passi brevi**: passi di 3 min o meno dentro un interrompibile di un'altra ricetta; al fornello a 15 min di distanza, al banco l'interrompibile si allunga.
- **US17 · Preparazioni accorpate**: stessa azione e stesso ingrediente, al banco; durata 90/85/80% con 2/3/4 ricette; valgono le attese di ogni ricetta.

## Se avanza tempo
- **US09 · Porzioni per ricetta** *(da decidere)*: imposto le porzioni e vedo le quantità scalate. Le durate restano fisse.
- **US13 · Nuova cucinata precompilata**: il modulo della nuova cucinata si apre con le ricette e gli orari di quella di prima.
- **US18 · Ritmo**: un cursore per lasciare più o meno margine tra le azioni.
- **US19 · Risparmio**: nel riepilogo vedo i minuti di forno risparmiati rispetto a fare le ricette una alla volta (richiede US11).
- **US22 · Riepilogo dal passo**: apro il riepilogo e torno al passo dov'ero.
- **US27 · Riquadro "In corso"**: nel passo passo vedo cosa sta andando da solo ("Patate in forno fino alle 20:28") e cosa devo riprendere ("Torna a mescolare la polenta").

## Fuori dall'MVP
- **US03 · Logout**, **US05 · Dettaglio ricetta**, **US08 · Obiettivo a scelta** (per ora l'obiettivo è fisso), **US12 · Quale ricetta rende impossibile il piano** (per ora basta l'errore di US10), **US15 · Lavaggio pentole**, **US24 · Popup "ricordati di…"** (sostituito dal "Prossimo" di US20).
- Fase 2: ricette mie · utensili personali · disponibilità e pause · aiutante · pesi personalizzati · ricalcolo in corsa · notifiche a telefono bloccato · cronologia.
