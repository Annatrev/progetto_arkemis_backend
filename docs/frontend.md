# FRONTEND — indicazioni per costruire le schermate
> 02/12/2026 · Organizzatore di giornate in cucina · documento per lavorare sul frontend (con Claude AI)
> Fonti: `USER_STORIES.md` v0.4 (criteri [UI]), le API del backend (repo `progetto_arkemis_backend`), il corso (https://github.com/davelista/corso-coding-arkemis, giorni 14–16).

## 1. Cos'è l'app

Chi cucina sceglie un giorno e alcune ricette e, per ognuna, se dev'essere pronta **alle** o **entro le** un certo orario. Il backend calcola un **piano**: l'ora di inizio e la lista di tutti i passi in ordine, con forno condiviso, fornelli, preparazioni accorpate. Poi l'app guida la cucinata **un passo alla volta**, con lo schermo che resta acceso.

Un utente ha **una sola cucinata** alla volta: la nuova sostituisce la vecchia.

## 2. Regole per il codice

- **Stack del corso**: Next.js con l'App Router, **JavaScript** (`.jsx`, niente TypeScript), Tailwind, shadcn. Creazione come al giorno 16:
  ```bash
  npx create-next-app@latest progetto-arkemis-frontend --js --tailwind --no-eslint --app
  npx shadcn@latest init -d
  npx shadcn@latest add button card input label
  ```
- **Solo strumenti visti nel corso**: `useState`, `useEffect`, `fetch`, `"use client"`, componenti in `app/components/`, pezzi di shadcn in `components/ui/`. Niente librerie in più (niente axios, niente gestori di stato, niente librerie per i moduli).
- **Stile da studente del corso**: nomi in italiano, componenti piccoli, pochi commenti, niente costruzioni sofisticate. Il codice deve sembrare scritto da chi ha seguito il corso, non generato.
- Prima di scrivere una schermata, proponi la struttura (file e componenti) e aspetta l'ok.

## 3. Le schermate (in quest'ordine)

Dopo il login si arriva alla **Home** (`/`), dove si sceglie se fare una nuova cucinata o tornare all'ultima (decisione del 03/12).

### 3.1 Registrazione e Login (US01, US02)

**Registrazione** (`/registrazione`)
- Tre campi: username, nome, password. Pulsante "Registrati".
- Prima di inviare, gli stessi controlli del backend:
  - username da 3 a 30 caratteri;
  - nome non vuoto;
  - password di almeno 8 caratteri.
- Errore 409 "Username già in uso" **sotto il campo username**.
- Pulsante disattivato durante l'invio.
- Se la registrazione riesce, il frontend fa subito il login con gli stessi dati, salva il token e va alla Home.
- Link "Hai già un account? Accedi". Se sono già loggata, la pagina mi porta alla Home.

**Login** (`/login`)
- Username e password. Pulsante "Accedi".
- Con un 401 compare il messaggio "Username o password sbagliati".
- Se il login riesce, salva il token e va alla Home. Se sono già loggata, la pagina mi porta alla Home.
- Link "Non hai un account? Registrati".

**Regole che valgono per tutta l'app**
- Il **token** si salva in `localStorage`, con la chiave `token` (il corso non dice dove salvarlo nel browser: scelta del 03/12). Ogni richiesta, tranne registrazione e login, lo manda nell'header:
  ```
  Authorization: Bearer <token>
  ```
- Se **qualsiasi** richiesta risponde **401**, si torna al login.
- Il token dura 18 ore.

shadcn: Card, Input, Label, Button, Alert.

### 3.2 Home (`/`) (US26)

- Senza token → si va al login.
- "Ciao, <nome>" (da `GET /me`).
- Il pulsante **"Nuova cucinata"** c'è sempre e porta a `/nuova`.
- Secondo la mia cucinata (da `GET /cucinata`):
  - `pianificata` o `finita` → pulsante **"Vedi l'ultima cucinata"**, che porta alla schermata d'inizio del passo passo;
  - `iniziata` → pulsante **"Riprendi"**, che porta al passo salvato;
  - 404 (non ne ho) → solo "Nuova cucinata".
- Niente logout per ora (US03 resta fuori dall'MVP).

shadcn: Card, Button.

### 3.3 Nuova cucinata (`/nuova`) (US04, US06, US07, US10)

**Il modulo**
- **Giorno**: obbligatorio, non nel passato (oggi va bene).
- **Ricette** (da `GET /ricette`, già in ordine alfabetico): una lista con nome e porzioni. Se ne sceglie almeno una, ogni ricetta una volta sola.
- Per ogni ricetta scelta:
  - **"alle"** oppure **"entro le"**;
  - un **orario** a passi di 15 minuti (00:00, 00:15, … 23:45).
  - "Alle" vuol dire: pronta proprio a quell'ora. "Entro le": pronta in qualunque momento prima.

**Il pulsante "Calcola"**
- Se ho già una cucinata, prima chiede conferma: **"Sostituisce la cucinata del <giorno>"**. Se quella è già iniziata, lo dice.
- Durante il calcolo (**fino a 20 secondi**): messaggio di attesa, pulsante disattivato.
- **Errore** (400, 404 o 503): compare il `detail` della risposta e il modulo **resta compilato**, così correggo.
- **Riuscito** (201): si va alla schermata d'inizio del passo passo.

shadcn: Checkbox, Toggle Group (o Radio Group), Select, Alert Dialog, Alert, Spinner. Per il giorno: Calendar + Popover, oppure un `Input` con `type="date"` e `min` uguale a oggi (più semplice).

### 3.4 Passo passo (`/cucinata`) (US20, US21, US23, US25)

Si usa con le **mani sporche**: testo grande, pulsanti grandi, niente popup.

**Schermata d'inizio**, quando la cucinata è `pianificata`. Ha la stessa struttura delle schermate dei passi:
- "Ciao, <nome>" (da `GET /me`);
- il giorno;
- **"Devi iniziare alle <piano.inizio>"**;
- la fine (`piano.fine`) e i minuti di forno (`piano.indicatori.minuti_forno`);
- il pulsante **"Iniziamo"** → `POST /cucinata/inizia`, poi il passo 0.

**Cucinata finita** (ci si arriva da "Vedi l'ultima cucinata"): la stessa schermata d'inizio, ma al posto di "Iniziamo" la scritta **"Questa cucinata è finita"** e il pulsante **"Torna alla home"**. Non si chiama `POST /cucinata/inizia`: su una cucinata finita non cambia niente e si riaprirebbe il passo passo all'ultimo passo.

**Un passo**, quando la cucinata è `iniziata`. È il passo `piano.passi[passo_corrente]`:
- orario `inizio`–`fine`, `descrizione`, `ricette`, `luogo`, `utensile` (se c'è), `temperatura` (se c'è) e `durata_min`;
- **passo accorpato** (`tipo: "accorpato"`): il titolo (`descrizione`) e, sotto, le istruzioni di ogni ricetta (`dettagli`);
- in basso, **il passo dopo** con il suo orario: "Prossimo: 19:40 · Sforna l'arrosto". È così che ci si ricorda di sfornare: non ci sono popup.

**I pulsanti**
- **Indietro** e **Avanti** → `PATCH /cucinata/passo` con il nuovo numero. Il passo si salva a ogni clic, così riaprendo l'app, anche da un altro dispositivo, si riparte da lì.
- Al primo passo "Indietro" è disattivato.
- All'ultimo passo "Avanti" diventa **"Fine"**: la cucinata diventa `finita` e si torna alla Home.

**Schermo acceso**
- Wake Lock API (`navigator.wakeLock.request("screen")`) durante il passo passo.
- La si richiede di nuovo quando si torna sulla scheda (`visibilitychange`).
- Se il browser non la supporta, compare un avviso.

shadcn: Card, Button (`size="lg"`), Badge (per il luogo), Alert; eventualmente Progress ("passo 12 di 61").

### 3.5 Se avanza tempo: Elenco dei passi (US11)

- In cima: inizio, fine, minuti di forno, minuti risparmiati accorpando.
- Sotto: tutti i passi in ordine, con orario, descrizione, ricette e luogo. Per gli accorpati, le istruzioni di ogni ricetta.
- Il pulsante "Iniziamo".

shadcn: Accordion, Separator, Scroll Area.

## 4. Le API

Indirizzo in locale: `http://127.0.0.1:8000`. La documentazione interattiva è su `/docs`.

Tutti i corpi sono **JSON**. Gli errori hanno sempre la forma `{"detail": ...}`:
- per **400, 401, 404, 409, 503** `detail` è un **testo**, da mostrare così com'è;
- per **422** (dati rifiutati da Pydantic) `detail` è una **lista**: per l'utente meglio un messaggio generico, perché i controlli del frontend dovrebbero evitarlo.

### Pronte

| Rotta | Corpo | Risposta giusta | Errori |
|---|---|---|---|
| `POST /utenti` | `{"username", "nome", "password"}` | 201 `{"id", "username", "nome"}` | 409 "Username già in uso" · 422 |
| `POST /login` | `{"username", "password"}` | 200 `{"access_token", "token_type": "bearer"}` | 401 "Username o password sbagliati" |
| `GET /me` | – | 200 `{"id", "username", "nome"}` | 401 |
| `GET /ricette` | – | 200 `[{"id", "nome", "porzioni_base"}, ...]` in ordine alfabetico | 401 |
| `POST /cucinata` | vedi sotto | 201 la **Cucinata** | 400 · 404 · 503 · 422 · 401 |
| `GET /cucinata` | – | 200 la **Cucinata** (la mia, la stessa forma del `POST`) | 404 "Non hai ancora una cucinata" · 401 |
| `POST /cucinata/inizia` | – | 200 la **Cucinata** con `stato: "iniziata"` e `passo_corrente: 0`; se era già iniziata, il passo resta quello salvato | 401 |
| `PATCH /cucinata/passo` | `{"passo_corrente": 3}` (da 0) | 200 la **Cucinata** con il passo salvato | 400 "La cucinata non è ancora iniziata" · 400 "Questo passo non esiste" · 422 se negativo · 401 |
| `POST /cucinata/fine` | – | 200 la **Cucinata** con `stato: "finita"` (il passo resta quello) | 400 "La cucinata non è ancora iniziata" · 401 |

Lo username non distingue maiuscole e minuscole: viene salvato in minuscolo.

**Il corpo di `POST /cucinata`**
```json
{
  "giorno": "2026-12-06",
  "ricette": [
    {"ricetta_id": 1, "prontezza": "alle", "ora": "20:00"},
    {"ricetta_id": 2, "prontezza": "entro_le", "ora": "20:30"}
  ]
}
```
`prontezza` vale `"alle"` oppure `"entro_le"`, con il trattino basso.

**Gli errori di `POST /cucinata`** (il `detail` va mostrato così com'è)

| Codice | Messaggio |
|---|---|
| 400 | "Il giorno è già passato" |
| 400 | "Hai scelto la stessa ricetta due volte" |
| 400 | "Gli orari vanno a passi di 15 minuti" |
| 404 | "Ricetta non trovata" |
| 400 | "Con questi orari le ricette non ci stanno: sposta un orario o togli una ricetta." (piano impossibile) |
| 503 | "Il calcolo ha richiesto troppo tempo: riprova o togli una ricetta." (tempo scaduto) |

Se il calcolo fallisce, la cucinata vecchia resta com'era.

### La Cucinata

```json
{
  "id": 7,
  "giorno": "2026-12-06",
  "stato": "pianificata",
  "passo_corrente": null,
  "piano": {
    "inizio": "16:37",
    "fine": "20:30",
    "indicatori": {"minuti_forno": 155, "minuti_risparmiati": 2, "accorpamenti": 2, "ottimo": true},
    "passi": [ ... ]
  }
}
```

- `stato`: `"pianificata"` → `"iniziata"` → `"finita"`.
- `passo_corrente`: `null` finché è pianificata, poi l'indice in `piano.passi`, che parte da 0.
- Gli orari sono testi `"HH:MM"`.

**I quattro tipi di passo**, presi dal piano della cucinata di esempio (61 passi):

```json
{"inizio": "16:37", "fine": "16:47", "durata_min": 10, "tipo": "passaggio",
 "descrizione": "Prepara il brodo vegetale con il dado e tienilo caldo", "dettagli": [],
 "ricette": ["Vellutata di zucca"], "luogo": "fornello", "impegno": "passivo",
 "utensile": "pentolino", "temperatura": null}

{"inizio": "16:55", "fine": "17:07", "durata_min": 12, "tipo": "accorpato",
 "descrizione": "Pela zucca (2 ricette)",
 "dettagli": ["Torta salata di zucca: Pela la zucca e togli i semi",
              "Vellutata di zucca: Pela la zucca e togli i semi"],
 "ricette": ["Torta salata di zucca", "Vellutata di zucca"], "luogo": "banco",
 "impegno": "interrompibile", "utensile": null, "temperatura": null}

{"inizio": "17:53", "fine": "18:08", "durata_min": 15, "tipo": "forno",
 "descrizione": "Accendi il forno a 185 °C", "dettagli": [],
 "ricette": ["Torta salata di zucca", "Arrosto di vitello al forno", "Patate al forno", "Torta rustica di mele"],
 "luogo": "forno", "impegno": "passivo", "utensile": null, "temperatura": 185}

{"inizio": "18:10", "fine": "19:05", "durata_min": 55, "tipo": "passaggio",
 "descrizione": "Cuoci in forno statico", "dettagli": [],
 "ricette": ["Torta rustica di mele"], "luogo": "forno", "impegno": "passivo",
 "utensile": null, "temperatura": 185}
```

**Come leggere un passo**
- `tipo`:
  - `"passaggio"`: un passaggio di una ricetta;
  - `"accorpato"`: la stessa preparazione per più ricette insieme, con le istruzioni di ognuna in `dettagli`;
  - `"forno"`: un passo del forno (accendi, cambia temperatura, spegni). "Spegni il forno" ha `durata_min` 0.
- `luogo`: `"banco"`, `"fornello"` o `"forno"`.
- `impegno`:
  - `"esclusivo"`: ci sei solo tu, con le mani occupate;
  - `"interrompibile"`: puoi staccarti un momento;
  - `"passivo"`: va da solo (cottura, forno), e intanto il passo dopo inizia.
- I passi sono **in ordine di orario**. Un passo passivo (per esempio "Cuoci in forno statico", 18:10–19:05) continua mentre si fanno i passi dopo: per questo "Prossimo: …" e gli orari sono importanti.
- A pari orario viene prima il passivo.

## 5. Da sapere per provare

- **Il backend deve accettare le richieste del frontend (CORS)**. Come al giorno 15 (`meraviglie-api`): `CORSMiddleware` con `allow_origins=["http://localhost:3000"]`. **Già nel backend** (03/12). Il frontend va aperto su `http://localhost:3000`: con `127.0.0.1:3000` o su un'altra porta (3001 se la 3000 è occupata) il browser dà l'errore CORS.
- **L'utente `anna` della cucinata di esempio non può fare il login**: ha una password finta. Per provare, registra un utente nuovo.
- `POST /cucinata` usa l'ottimizzatore vero, quindi può metterci qualche secondo. Esempio veloce: Polenta (id 1) "alle 20:00" + Arrosto in padella (id 2) "entro le 20:00" → si inizia alle 17:07.
- Esempio di piano impossibile: Arrosto di vitello al forno (id 10) "alle 00:15" → 400.

## 6. Aperto

- Il riquadro **"In corso"** nel passo passo (per esempio "in forno fino alle 19:05"), ricavato dagli orari dei passi passivi: è una proposta, non è nei criteri.
- Progress "passo 12 di 61": facoltativo.
- Il **503** è da confermare col docente.
