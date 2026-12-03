# SPIEGAZIONI — il codice del backend, passo passo

> Le spiegazioni che vediamo insieme mentre scriviamo il codice, divise per capitolo. Da rileggere quando ho dubbi.
> Riferimenti del corso: libro [Login e sicurezza](https://code-to-code.davidelista.com/libri/login-e-sicurezza) e `giorno-11/agrabah`.

## Indice
1. [Caricare le ricette (`carica_ricette.py`)](#1-caricare-le-ricette-carica_ricettepy)
2. [Pydantic: tre usi diversi dello stesso strumento](#2-pydantic-tre-usi-diversi-dello-stesso-strumento)
3. [I test e il database di test](#3-i-test-e-il-database-di-test)
4. [Le password (`sicurezza.py`)](#4-le-password-sicurezzapy)
5. [Registrazione: gli stampi](#5-registrazione-gli-stampi)
6. [Registrazione: la rotta `POST /utenti`](#6-registrazione-la-rotta-post-utenti)
7. [Ruff e `ruff.toml`](#7-ruff-e-rufftoml)
8. [Il token (`crea_token`)](#8-il-token-crea_token)
9. [Il controllore (`utente_corrente`)](#9-il-controllore-utente_corrente)
10. [Il login: `POST /login`](#10-il-login-post-login)
11. [Chi sono: `GET /me`](#11-chi-sono-get-me)
12. [L'elenco delle ricette: `GET /ricette`](#12-lelenco-delle-ricette-get-ricette)
13. [La nuova cucinata: i controlli](#13-la-nuova-cucinata-i-controlli)
14. [La nuova cucinata: calcolo e salvataggio](#14-la-nuova-cucinata-calcolo-e-salvataggio)
15. [La nuova cucinata: gli errori del calcolo](#15-la-nuova-cucinata-gli-errori-del-calcolo)
16. [La mia cucinata: `GET /cucinata`](#16-la-mia-cucinata-get-cucinata)
17. [Iniziamo: `POST /cucinata/inizia`](#17-iniziamo-post-cucinatainizia)
18. [Avanti e indietro: `PATCH /cucinata/passo`](#18-avanti-e-indietro-patch-cucinatapasso)
19. [Fine: `POST /cucinata/fine`](#19-fine-post-cucinatafine)
20. [Il CORS per il frontend](#20-il-cors-per-il-frontend)

Glossario veloce in fondo.

---

## 1. Caricare le ricette (`carica_ricette.py`)

**A cosa serve:** riempie il database con le ricette di `db/ricette.json`. Il database lo creano `createdb` (database vuoto) e `schema.sql` (tabelle); questo file **carica le ricette** nelle tabelle. Per questo si chiama così e non `crea_db` (né "seed", che nel corso non si usa).

```bash
psql -d cucina -f db/schema.sql      # tabelle vuote
python carica_ricette.py             # le 21 ricette
psql -d cucina -f db/cucinata_esempio.sql
```

**Cosa fa, in ordine:**
1. **Legge** il JSON e lo **controlla con Pydantic** (`FileRicette.model_validate(...)`). Se un valore è sbagliato (es. `"impegno": "passiva"`), si ferma qui, prima di scrivere nel database. I campi che iniziano con `_` non sono nelle classi, quindi Pydantic li ignora.
2. **Utensili**: li inserisce e si segna il loro `id` in un dizionario `id_utensili`, es. `{"padella": 3}`. Nel JSON l'utensile è scritto per nome, nel database serve l'id.
3. **Ricette**, una per una: la ricetta, poi gli ingredienti, poi i passaggi.
   - Un ingrediente usato in più ricette (il sale) si inserisce **una volta sola**: `if i.nome not in id_ingredienti`.
   - Le quantità vanno in `ricette_ingredienti`, una riga per ricetta.
   - `enumerate(r.passaggi, start=1)` numera i passaggi 1, 2, 3… nell'ordine del file: così `ordine` non ha buchi.
4. **`db.commit()` una volta sola alla fine**: o entra tutto o non entra niente.

**`db.flush()`** (l'unica cosa nuova rispetto ad Agrabah): manda l'INSERT al database **senza salvarlo per sempre**. Serve perché il database assegni subito l'`id` (`utensile.id`, `ricetta.id`) e lo possiamo usare nelle righe dopo. Il flush dopo gli ingredienti serve perché "Pela la zucca" deve trovare la zucca già registrata tra gli ingredienti della sua ricetta (lo controlla lo schema).

**I valori ammessi** (`Impegno`, `Luogo`, `Azione`) li importiamo da `ottimizzatore/contratto.py`, così sono scritti in due posti (schema e contratto) e non in tre. `unita` resta scritta qui, perché il contratto non la usa.

---

## 2. Pydantic: tre usi diversi dello stesso strumento

Pydantic è sempre la stessa cosa: classi `BaseModel` che **controllano la forma dei dati**. Cambia *quali* dati e *quando*.

| Dove | Cosa descrive | Quando si usa |
|---|---|---|
| `carica_ricette.py` (`RicettaJson`, …) | come è scritto il **file** `ricette.json` | una volta, quando carichi le ricette; poi i dati sono nelle tabelle |
| `ottimizzatore/contratto.py` (`Problema`, `Piano`) | la **conversazione** tra backend e ottimizzatore | ogni volta che si calcola una cucinata; `Piano` si salva in `cucinate.piano` e si rilegge |
| `main.py` (`UtenteNuovo`, `Utente`, …) | cosa **entra** e cosa **esce** dalle rotte (gli "stampi" del corso) | a ogni richiesta all'API |

Immagine: `carica_ricette.py` è il **controllo all'ingresso del magazzino**; `contratto.py` è il **modulo d'ordine** tra due reparti; gli stampi di `main.py` sono lo **sportello** verso il frontend.

`PassaggioJson` e `PassaggioIn` sono quasi uguali ma restano separati: fanno lavori diversi, e se cambia il contratto il caricamento non si deve rompere.

---

## 3. I test e il database di test

- I test lavorano su **`cucina_test`**, mai su `cucina`: lo dice `os.environ["CUCINA_DB"] = "cucina_test"` in cima a `test_cucina.py`, prima di importare il resto.
- **`cucina_come_nuova`** (copiata da `agrabah_come_nuova`): una *fixture* con `autouse=True`, cioè una funzione che pytest esegue **prima di ogni test**. Rifà il database da capo: `schema.sql` → `carica_ricette` → `cucinata_esempio.sql`. Così ogni test parte dagli stessi dati e un test non sporca l'altro.
- **`sql(...)`**: l'aiutante di Agrabah per chiedere direttamente al database, senza passare dall'API (es. "nel DB c'è davvero solo l'impronta?").
- **Prima i test, poi il codice**: si scrive il test, si vede fallire (rosso), si scrive il codice, si vede passare (verde). I criteri di accettazione delle user stories diventano i test.
- `anna` (della cucinata di esempio) è l'utente 1: per questo il primo utente registrato nei test ha `id` 2.

---

## 4. Le password (`sicurezza.py`)

```python
from pwdlib import PasswordHash

calcolatore = PasswordHash.recommended()


def calcola_hash(password: str) -> str:
    return calcolatore.hash(password)


def password_giusta(password: str, impronta: str) -> bool:
    return calcolatore.verify(password, impronta)
```

- **`pwdlib`** è la libreria del corso per le password.
- **`PasswordHash.recommended()`** prepara il calcolatore con l'algoritmo **argon2** e le impostazioni consigliate. Si crea una volta sola, fuori dalle funzioni.
- **`calcola_hash`**: dalla password, l'**impronta** (hash), tipo `$argon2id$v=19$m=65536,t=3,p=4$...`.
  - È **a senso unico**: dall'impronta non si torna alla password. Per questo nel database c'è l'impronta: se rubano il database, le password non le hanno.
  - Dentro l'impronta c'è il **sale**: un pezzo casuale, diverso ogni volta. Stessa password → impronte diverse; due utenti con la stessa password → impronte diverse.
  - Argon2 è **lento apposta** (~0,02 s): per noi non si nota, per chi prova miliardi di password sì.
- **`password_giusta`** (serve al login): legge il sale scritto nell'impronta, rifà il calcolo con la password appena scritta e confronta. Risponde `True` o `False`.
  - **Non** si può fare `calcola_hash(password) == impronta`: il sale cambia, darebbe sempre `False`.
- `: str` e `-> bool` sono indicazioni: "riceve un testo", "restituisce vero o falso".

---

## 5. Registrazione: gli stampi

Uno **stampo** (classe Pydantic) dice la forma dei dati di una rotta. Se i dati non la rispettano, FastAPI risponde **422** da solo, senza entrare nella funzione. Sono gli stessi stampi di Wonka (`BambinoNuovo`, `Bambino`) con i nostri nomi.

```python
class UtenteNuovo(BaseModel):
    username: str = Field(min_length=3, max_length=30)
    nome: str = Field(min_length=1)
    password: str = Field(min_length=8)
```
- È quello che **arriva** dal frontend: la password arriva in chiaro, una volta sola.
- `Field(min_length=3, max_length=30)`: username da 3 a 30 caratteri (US01). `nome` non vuoto, `password` almeno 8.

```python
class Utente(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    nome: str
```
- È quello che **esce** verso il frontend. **Niente password, niente impronta. Mai.**
- `from_attributes=True` (BIGINO del giorno 9): «puoi riempirmi leggendo un oggetto (`utente.nome`), non solo un dizionario». Serve perché la rotta restituisce una riga del database (`UtenteDB`): Pydantic prende `id`, `username`, `nome` e ignora il resto.

---

## 6. Registrazione: la rotta `POST /utenti`

```python
@app.post("/utenti", status_code=status.HTTP_201_CREATED)
def registrazione(dati: UtenteNuovo, db: Session = Depends(get_db)) -> Utente:
    utente = UtenteDB(username=dati.username.lower(), nome=dati.nome, password_hash=calcola_hash(dati.password))
    db.add(utente)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Username già in uso")
    db.refresh(utente)
    return utente
```

Riga per riga:
- **`@app.post("/utenti", status_code=...201...)`**: risponde a `POST /utenti`; se va bene **201** ("creato"), il codice per quando nasce qualcosa di nuovo.
- **`dati: UtenteNuovo`**: FastAPI legge il corpo JSON e lo controlla con lo stampo. Se siamo qui, le lunghezze sono già giuste.
- **`db: Session = Depends(get_db)`**: FastAPI chiama `get_db` (in `database.py`) e ci passa una sessione aperta sul database: la "presa" del corso.
- **`-> Utente`**: il **filtro della risposta**. Restituiamo la riga intera del database (impronta compresa), ma esce solo quello che c'è nello stampo `Utente`. ("Lo stampo della risposta è un filtro", dal libro.)
- **`UtenteDB(...)`**: prepara la nuova riga di `utenti`. Al posto della password, la sua impronta: la password in chiaro vive solo in questa riga.
- **`dati.username.lower()`**: lo username si salva **in minuscolo** ("Marco" → "marco"). Così al login basta fare `.lower()` anche su quello che scrive l'utente, e i due si trovano sempre. Il nome da mostrare ("Ciao, Marco") è `nome`, che resta com'è.
- **`db.add(utente)`**: mette la riga "in coda", non la scrive ancora.
- **`db.commit()`**: la scrive davvero.
- **`except IntegrityError`** — *differenza col libro*: il libro controlla prima (`if dati.username in abbonati`). Noi lasciamo decidere il **database**: in `schema.sql` c'è `CREATE UNIQUE INDEX ... ON utenti (lower(username))`, cioè "non possono esistere due username uguali **in minuscolo**". Se c'è "anna" e arriva "Anna", il database rifiuta e Python riceve `IntegrityError`. Vantaggi:
  - copre maiuscole e minuscole senza altro codice;
  - funziona anche con due registrazioni nello stesso istante (un controllo fatto prima le lascerebbe passare tutte e due).
- **`db.rollback()`**: «svuota il carrello, dopo un errore (per esempio IntegrityError)» (BIGINO del giorno 9). Annulla il tentativo fallito, la sessione torna pulita. È nel README di Agrabah, livello 3.
- **`raise HTTPException(status_code=409, ...)`**: **409** = "conflitto, esiste già", con il messaggio della user story.
- **`db.refresh(utente)`**: rilegge la riga, così `utente.id` ha il numero appena assegnato dal database.
- **`return utente`**: passa dal filtro `-> Utente` e diventa `{"id": 2, "username": "marco", "nome": "Marco"}`.

**I codici HTTP della registrazione:** 201 creato · 422 dati rifiutati dallo stampo · 409 username già in uso.

---

## 7. Ruff e `ruff.toml`

- **Ruff** controlla il codice (import inutili, ordine degli import, errori comuni). Prima di ogni push: `ruff check .` deve dire "All checks passed!". `ruff check --fix .` sistema da solo quello che può (es. l'ordine degli import).
- La versione installata (0.17) segnala due cose che invece sono scritte come nel corso: `Depends(...)` come valore predefinito di un parametro, e `timezone.utc` (vorrebbe `datetime.UTC`, che è la stessa cosa). `ruff.toml` gli dice che vanno bene:
  ```toml
  [lint]
  ignore = ["UP017"]

  [lint.flake8-bugbear]
  extend-immutable-calls = ["fastapi.Depends"]
  ```

---

## 8. Il token (`crea_token`)

Dopo il login non si manda più la password a ogni richiesta: si manda un **token**, un "biglietto" firmato che dice *chi sei* e *fino a quando vale*. È un **JWT** (JSON Web Token). Il codice è quello di Wonka (`crea_biglietto`) con i nomi di Agrabah.

```python
load_dotenv(Path(__file__).parent / ".env")
SECRET_KEY = os.environ.get("SECRET_KEY")
if not SECRET_KEY:
    raise RuntimeError("Manca SECRET_KEY: crea il file .env")

ALGORITMO = "HS256"
DURATA = timedelta(hours=18)


def crea_token(utente_id: int) -> str:
    scadenza = datetime.now(timezone.utc) + DURATA
    dati = {"sub": str(utente_id), "exp": scadenza}
    return jwt.encode(dati, SECRET_KEY, algorithm=ALGORITMO)
```

- **`load_dotenv(...)`** legge il file `.env` (accanto a `sicurezza.py`) e mette le sue righe nelle variabili d'ambiente. **`os.environ.get("SECRET_KEY")`** prende la chiave segreta.
  - La chiave sta nel `.env`, **mai nel codice e mai su GitHub**: chi ha la chiave può creare token falsi validi.
  - Se manca, il programma si ferma subito con un messaggio chiaro (`RuntimeError`), invece di partire e fallire dopo.
  - Nei test la chiave è finta: `os.environ["SECRET_KEY"] = ...` in cima a `test_cucina.py`. `load_dotenv` non sovrascrive una variabile già impostata, quindi i test usano quella finta. Deve essere lunga almeno 32 caratteri, altrimenti `jwt` avvisa che è poco sicura.
- **`ALGORITMO = "HS256"`**: il modo in cui si firma il token (quello del corso).
- **`DURATA = timedelta(hours=18)`**: il token dura **18 ore** (US02: una giornata di cucina). Nel corso erano 30 minuti; a noi serve di più per non dover rientrare a metà cucinata.
- **`crea_token(utente_id)`**:
  - `scadenza`: adesso **in UTC** più 18 ore. UTC, perché l'ora "di Roma" cambia con l'ora legale; UTC no.
  - `dati`: il contenuto del token. **`"sub"`** (*subject*, "di chi è") è l'id dell'utente **scritto come testo** (`str`), come vuole lo standard; **`"exp"`** è la scadenza.
  - `jwt.encode(...)` mette insieme i dati e li **firma** con la chiave segreta. Esce una stringa tipo `eyJhbGciOi...`.
- ⚠ Il contenuto del token **si legge senza chiave** (non è segreto, è solo firmato): mai metterci password o dati privati. La firma serve a un'altra cosa: se qualcuno cambia `"sub"` per fingersi un altro, la firma non torna più e il token viene rifiutato.

---

## 9. Il controllore (`utente_corrente`)

È la funzione che sta "all'ingresso" delle rotte protette: legge il token, lo controlla e restituisce l'utente. Si usa con `Depends`. È `bambino_corrente` di Wonka con i nostri nomi.

```python
controllore = HTTPBearer(auto_error=False)


def utente_corrente(header: HTTPAuthorizationCredentials | None = Depends(controllore),
                    db: Session = Depends(get_db)) -> UtenteDB:
    if header is None:
        raise HTTPException(status_code=401, detail="Manca il token")
    try:
        dati = jwt.decode(header.credentials, SECRET_KEY, algorithms=[ALGORITMO])
        utente = db.get(UtenteDB, int(dati["sub"]))
    except jwt.InvalidTokenError:
        utente = None
    if utente is None:
        raise HTTPException(status_code=401, detail="Token non valido")
    return utente
```

- **`HTTPBearer`** legge l'header della richiesta `Authorization: Bearer <token>`. Su `/docs` fa comparire il lucchetto **Authorize**, dove si incolla il token.
  - **`auto_error=False`**: se l'header manca, invece di rispondere da solo con il 401 in inglese ("Not authenticated"), ci passa `None` e il messaggio lo scegliamo noi.
- **Due `Depends`** nei parametri: il token (dal controllore) e la sessione del database (da `get_db`). Una dipendenza può usare altre dipendenze.
- I tre casi:
  1. **`header is None`** → nessun token → 401 "Manca il token".
  2. **`jwt.decode(...)`** controlla **la firma** (il token l'abbiamo fatto noi?) e **la scadenza** (`exp` è passato?). Se qualcosa non va solleva `jwt.InvalidTokenError` → `utente = None`. Se va bene, `db.get(UtenteDB, int(dati["sub"]))` cerca l'utente per id (`int` perché nel token l'id è testo).
  3. **`utente is None`** → token falso, scaduto, o di un utente che non c'è più → 401 "Token non valido".
- Se tutto va bene **restituisce l'utente** (`UtenteDB`, la riga del database): la rotta lo riceve già pronto.
- **Il token non lo legge la rotta**: lo legge il controllore. La rotta dice solo `Depends(utente_corrente)`, e il 401 non lo scrive lei.

---

## 10. Il login: `POST /login`

```python
class Credenziali(BaseModel):
    username: str
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str


@app.post("/login")
def login(dati: Credenziali, db: Session = Depends(get_db)) -> Token:
    utente = db.scalar(select(UtenteDB).where(UtenteDB.username == dati.username.lower()))
    if utente is None or not password_giusta(dati.password, utente.password_hash):
        raise HTTPException(status_code=401, detail="Username o password sbagliati")
    return Token(access_token=crea_token(utente.id), token_type="bearer")
```

- **`Credenziali`**: quello che arriva (username e password, in JSON). Qui niente `Field`: al login non controlliamo le lunghezze, controlliamo solo se sono giusti.
- **`Token`**: quello che esce. `access_token` è il token, `token_type` vale sempre `"bearer"` ("al portatore": chi lo mostra, passa). Sono i nomi che si aspettano gli strumenti (Postman, `/docs`).
- **`@app.post("/login")`** senza `status_code`: va bene il 200 normale (non nasce niente di nuovo).
- **`db.scalar(select(UtenteDB).where(...))`** (BIGINO del giorno 9: "uno, per un altro campo (o None)"): cerca **una** riga per username. Non si può usare `db.get`, che cerca solo per id. Se non c'è, restituisce `None`.
  - **`dati.username.lower()`**: lo username è salvato in minuscolo (capitolo 6), quindi cerchiamo in minuscolo: "Marco" trova "marco".
- **`if utente is None or not password_giusta(...)`**: due modi di sbagliare (utente che non c'è, password sbagliata), **una sola risposta**: 401 "Username o password sbagliati". Se dicessimo "questo username non esiste", chiunque potrebbe scoprire chi è iscritto provando una lista di nomi.
  - Se `utente is None` è vero, Python non guarda nemmeno la seconda parte (`or`): così non si prova a leggere `utente.password_hash` di un utente che non c'è.
- **`return Token(...)`**: crea il token con l'id dell'utente e lo restituisce. Il frontend lo salva e lo manda a ogni richiesta.

---

## 11. Chi sono: `GET /me`

```python
@app.get("/me")
def chi_sono(utente: UtenteDB = Depends(utente_corrente)) -> Utente:
    return utente
```

- È la prima **rotta protetta**: `Depends(utente_corrente)` fa passare la richiesta dal controllore. Senza token valido non si arriva nemmeno alla riga `return`: il controllore ha già risposto 401.
- **Chi sei lo dice il token**, non l'URL né il corpo: non esiste un modo per chiedere `/me` di un altro.
- **`-> Utente`**: il filtro, come nella registrazione. Il controllore restituisce la riga intera (impronta compresa), ma esce solo `id`, `username`, `nome`.
- Tutte le prossime rotte (ricette, cucinata) avranno lo stesso `Depends(utente_corrente)`: US02 dice che senza token tutte le rotte tranne registrazione e login rispondono 401.

**I codici HTTP:** login 200 / 401 · `/me` 200 / 401 ("Manca il token", "Token non valido").

**Provare a mano su `/docs`:** `POST /login` → copia `access_token` → lucchetto **Authorize** in alto → incolla → `GET /me`.

---

## 12. L'elenco delle ricette: `GET /ricette`

È la US04: chi ha fatto il login vede tutte le ricette, con nome e porzioni, in ordine alfabetico.

**Lo stampo** (in `main.py`, vicino agli altri):

```python
class Ricetta(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    nome: str
    porzioni_base: int
```

- È lo stampo **in uscita**, il filtro, come `Utente`: dice quali campi della riga `RicettaDB` arrivano al frontend.
- **`from_attributes=True`**: la rotta restituisce righe del database (oggetti `RicettaDB`), non dizionari. Con questa riga Pydantic legge i campi dall'oggetto (`ricetta.nome`), non da un dizionario (`ricetta["nome"]`). È lo stesso motivo per cui c'è in `Utente`.
- I nomi dei campi sono **uguali alle colonne** (`porzioni_base`, non `porzioni`): è così che Pydantic sa dove trovarli.
- **`id`** serve al frontend: quando sceglierà le ricette per la cucinata, manderà gli id.

**La rotta:**

```python
@app.get("/ricette")
def lista_ricette(utente: UtenteDB = Depends(utente_corrente), db: Session = Depends(get_db)) -> list[Ricetta]:
    return db.scalars(select(RicettaDB).order_by(RicettaDB.nome)).all()
```

È la rotta `GET /sale` di Wonka, con in più il login.

- **`Depends(utente_corrente)`**: la rotta è protetta, come `/me` (capitolo 9). Senza token → 401 e la riga `return` non parte. Il parametro `utente` non lo usiamo, perché le ricette sono uguali per tutti; serve solo a far passare la richiesta dal controllore.
- **`Depends(get_db)`**: la sessione del database, come nelle altre rotte.
- **`select(RicettaDB)`**: "prendi le ricette" (vuol dire `SELECT * FROM ricette`).
- **`.order_by(RicettaDB.nome)`**: in ordine di nome, dalla A alla Z (`ORDER BY nome`). Senza `order_by` il database le restituisce nell'ordine che vuole lui, quindi non c'è garanzia.
- **`db.scalars(...)`**: esegue la query e dà **tante** righe (BIGINO del giorno 9). `db.scalar` senza la s, quello del login, ne dà **una**.
- **`.all()`**: mette le righe in una lista.
- **`-> list[Ricetta]`**: una lista di stampi `Ricetta`. FastAPI passa ogni riga nel filtro, quindi escono solo `id`, `nome` e `porzioni_base`.

**I test** (`test_ricette_tutte`, `test_ricette_senza_login`):
- 21 ricette, cioè tutte quelle di `ricette.json`;
- la prima è `{"id": 10, "nome": "Arrosto di vitello al forno", "porzioni_base": 4}`: questo controlla la forma dello stampo. L'id è 10 perché è la decima ricetta di `ricette.json`;
- `nomi == sorted(nomi)`: la lista dei nomi è uguale alla stessa lista ordinata da Python, quindi l'ordine è alfabetico;
- senza token → 401.

**Provare a mano su `/docs`:** login → **Authorize** → `GET /ricette` → **Try it out** → **Execute**. Senza Authorize: 401 "Manca il token".

## 13. La nuova cucinata: i controlli

È il passo 4 della roadmap (US06 e US07). `POST /cucinata` per ora **controlla e basta**: il calcolo e il salvataggio arrivano al passo 5.

**Due stampi in entrata:**

```python
class RicettaScelta(BaseModel):
    ricetta_id: int
    prontezza: Literal["alle", "entro_le"]
    ora: time


class CucinataNuova(BaseModel):
    giorno: date
    ricette: list[RicettaScelta] = Field(min_length=1)
```

- **`RicettaScelta`** è una riga del modulo: quale ricetta, "alle" o "entro le", e l'orario. Corrisponde a una riga di `cucinate_ricette`.
- **`Literal["alle", "entro_le"]`**: solo questi due valori, come `turno: Literal["sera", "notte"]` nella villa (giorno 7). Sono gli stessi del `CHECK` nello schema.
- **`time`** e **`date`** (da `datetime`, come `datetime` e `timedelta` nel token): Pydantic trasforma `"20:00"` in un orario e `"2026-12-03"` in una data. Se il testo non è un orario o una data → 422.
- **`list[RicettaScelta]`**: una lista di stampi dentro uno stampo. Pydantic controlla ogni elemento.
- **`Field(min_length=1)`**: almeno una ricetta. È lo stesso `min_length` della password, ma su una lista conta gli elementi.
- Nessun campo ha un valore predefinito: se ne manca uno → 422.

**La rotta:**

```python
@app.post("/cucinata")
def nuova_cucinata(dati: CucinataNuova, utente: UtenteDB = Depends(utente_corrente), db: Session = Depends(get_db)):
    if dati.giorno < date.today():
        raise HTTPException(status_code=400, detail="Il giorno è già passato")
    ricette_id = [scelta.ricetta_id for scelta in dati.ricette]
    if len(ricette_id) != len(set(ricette_id)):
        raise HTTPException(status_code=400, detail="Hai scelto la stessa ricetta due volte")
    for scelta in dati.ricette:
        if scelta.ora.minute % 15 != 0 or scelta.ora.second != 0:
            raise HTTPException(status_code=400, detail="Gli orari vanno a passi di 15 minuti")
        if db.get(RicettaDB, scelta.ricetta_id) is None:
            raise HTTPException(status_code=404, detail="Ricetta non trovata")
```

Quando la rotta parte, Pydantic ha già fatto i suoi controlli (422). Qui ci sono quelli che Pydantic non sa fare da solo:

- **`dati.giorno < date.today()`**: `date.today()` è la data di oggi sul computer. Le date si confrontano come numeri: ieri è "minore" di oggi. Oggi va bene, perché `<` e non `<=`.
- **La ricetta doppia**:
  - `ricette_id` è la lista degli id scelti, per esempio `[1, 1]`;
  - `set(...)` toglie i doppioni: `{1}`;
  - se le due lunghezze sono diverse, c'era un doppione.
- **I 15 minuti**: `scelta.ora.minute` sono i minuti dell'orario (20:10 → 10). `% 15` è il resto della divisione per 15: è 0 solo per 0, 15, 30 e 45. Controlliamo anche i secondi, perché nello schema c'è lo stesso `CHECK`.
- **`db.get(RicettaDB, id)`**: cerca la ricetta per id, come nel controllore. Se non c'è → 404, come "non esiste" nel corso.
- Ogni `raise` ferma la rotta subito: il primo errore trovato è quello che arriva.

**Perché 400 e non 422?** Come nel corso: **422** quando i dati li rifiuta **Pydantic** (manca il giorno, 0 ricette, prontezza sbagliata); **400** quando il controllo è **scritto da noi nella rotta**. In Agrabah, per `/desideri`, il testo corto dà 422 (`Field`) e la parola «desideri» trovata con un `if` dà 400. La regola sta anche in `DECISIONI.md`.

**I test** usano `NUOVA`, una cucinata giusta per domani, e ogni test ne cambia un pezzo con `{**NUOVA, "giorno": ieri}`. Il `**` copia il dizionario e poi sostituisce solo quella chiave. È il trucco di Agrabah (`{**ALADDIN, "password": "corta"}`).

**Provare su `/docs`** (con Authorize): `POST /cucinata` con un giorno di ieri → 400; con `"ora": "20:10"` → 400; con `ricetta_id` 999 → 404. (Dal passo 5, con dati giusti, risponde 201 con la cucinata: capitolo 14.)

## 14. La nuova cucinata: calcolo e salvataggio

È il passo 5 della roadmap (US10). Dopo i controlli del capitolo 13, `POST /cucinata` prepara il problema, chiama l'ottimizzatore e salva la cucinata.

### I modelli (`modelli.py`)

```python
class CucinataDB(Base):
    __tablename__ = "cucinate"

    id: Mapped[int] = mapped_column(primary_key=True)
    utente_id: Mapped[int]
    giorno: Mapped[date]
    stato: Mapped[str]
    # il piano dell'ottimizzatore, salvato intero come JSON
    piano: Mapped[dict] = mapped_column(JSONB)
    passo_corrente: Mapped[int | None]


class CucinataRicettaDB(Base):
    __tablename__ = "cucinate_ricette"

    cucinata_id: Mapped[int] = mapped_column(primary_key=True)
    ricetta_id: Mapped[int] = mapped_column(primary_key=True)
    prontezza: Mapped[str]
    ora: Mapped[time]
```

- Le colonne sono quelle di `db/schema.sql`, scritte come le altre classi.
- **`Mapped[date]`, `Mapped[time]`**: le colonne `DATE` e `TIME`. SQLAlchemy le trasforma in `date` e `time` di Python.
- **`piano: Mapped[dict] = mapped_column(JSONB)`**: è l'unica novità. Per `int` o `str` SQLAlchemy capisce da solo il tipo della colonna; per un dizionario no, perché potrebbe essere `JSON` o `JSONB`. Glielo diciamo noi: `JSONB`, come nello schema.
- **`CucinataRicettaDB`** ha la chiave fatta da due colonne, come `RicettaIngredienteDB`: una ricetta compare una volta sola in una cucinata.

### La "presa" dell'ottimizzatore

```python
def get_ottimizzatore() -> Ottimizzatore:
    return calcola_piano
```

- È una dipendenza come `get_db`: la rotta la chiede con `Depends(get_ottimizzatore)` e riceve **la funzione** `calcola_piano` (senza parentesi: non la chiamiamo, la passiamo).
- **Perché non chiamare direttamente `calcola_piano`?** Nei test vogliamo un ottimizzatore finto, che risponde subito. Con la dipendenza si può cambiare dall'esterno:

```python
app.dependency_overrides[get_ottimizzatore] = lambda: piano_finto
```

  `dependency_overrides` è un dizionario di FastAPI: "quando una rotta chiede `get_ottimizzatore`, usa questa al suo posto". `lambda: piano_finto` è una funzione corta che restituisce `piano_finto`. Lo mettiamo nella fixture, quindi vale in ogni test. Nel corso non c'è: è la regola 7 di CLAUDE.md.
- **`Ottimizzatore`** (da `contratto.py`) è il tipo "funzione che riceve un `Problema` e restituisce un `Piano`". Il vero e il finto hanno questa forma, per questo si possono scambiare.

### Preparare il problema (`prepara_problema`)

L'ottimizzatore non sa niente del database: vuole un `Problema` (capitolo 2, terzo uso di Pydantic). Questa funzione legge il DB e lo costruisce.

```python
def prepara_problema(dati: CucinataNuova, db: Session) -> Problema:
    ricette = []
    for scelta in dati.ricette:
        ricetta = db.get(RicettaDB, scelta.ricetta_id)
        passaggi = []
        for p in db.scalars(select(PassaggioDB).where(PassaggioDB.ricetta_id == ricetta.id).order_by(PassaggioDB.ordine)):
```

- Per ogni ricetta scelta: la riga della ricetta, poi i suoi passaggi **in ordine** (`order_by(PassaggioDB.ordine)`). L'ordine conta: è l'ordine in cui vanno fatti.
- Il `for` scorre direttamente il risultato di `db.scalars(...)`: senza `.all()`, perché la lista non ci serve, ci basta scorrerle una alla volta.

```python
            utensile = None
            if p.utensile_id is not None:
                utensile = db.get(UtensileDB, p.utensile_id).tipo
            ingrediente = None
            if p.ingrediente_id is not None:
                ingrediente = db.get(IngredienteDB, p.ingrediente_id).nome
```

- Nel DB il passaggio ha gli **id** (`utensile_id` 4); l'ottimizzatore vuole i **nomi** ("pentolino"). Se l'id c'è, cerchiamo la riga e prendiamo il nome; se no resta `None`.

```python
            passaggi.append(PassaggioIn(descrizione=p.descrizione, durata_min=p.durata_min, ...))
        ricette.append(RicettaIn(nome=ricetta.nome, prontezza=scelta.prontezza, ora=scelta.ora, passaggi=passaggi))
```

- Riempiamo gli stampi del contratto: un `PassaggioIn` per ogni passaggio, un `RicettaIn` per ogni ricetta. Prontezza e orario vengono dal modulo (`scelta`), il resto dal DB.

```python
    utensili = {}
    for u in db.scalars(select(UtensileDB)):
        utensili[u.tipo] = u.quantita
```

- Il dizionario `{tipo: quantità}` che vuole il contratto, per esempio `{"padella": 2, ...}`.

```python
    if dati.giorno == date.today():
        inizio_minimo = datetime.now().time()
    else:
        inizio_minimo = time(0, 0)
    return Problema(ricette=ricette, utensili=utensili, inizio_minimo=inizio_minimo)
```

- **L'orario minimo** (US10): se la cucinata è oggi, non si può iniziare prima di adesso. Se è un altro giorno, da mezzanotte. `datetime.now().time()` prende solo l'ora di adesso.
- L'ora è quella del computer. In locale è già `Europe/Rome`; se un giorno andiamo online va rivisto (è tra le cose da chiarire in `DECISIONI.md`).

### La rotta

```python
@app.post("/cucinata", status_code=status.HTTP_201_CREATED)
def nuova_cucinata(dati: CucinataNuova, utente: UtenteDB = Depends(utente_corrente), db: Session = Depends(get_db),
                   ottimizzatore: Ottimizzatore = Depends(get_ottimizzatore)) -> Cucinata:
    ...i controlli del capitolo 13...
    piano = ottimizzatore(prepara_problema(dati, db))
```

- **201**: nasce una cucinata, come la registrazione.
- È scritta con **`def`**, non `async def`: il calcolo vero dura fino a 20 secondi e così il server non si blocca (regola 11 di CLAUDE.md).
- Il piano si calcola **prima** di toccare il database: se il calcolo fallisce (passo 6), non abbiamo ancora cambiato niente.

```python
    vecchia = db.scalar(select(CucinataDB).where(CucinataDB.utente_id == utente.id))
    if vecchia is not None:
        db.delete(vecchia)
        db.flush()
```

- **Una sola cucinata per utente**: cerchiamo quella vecchia e la togliamo (`db.delete`, come la cancellazione di un tesoro in Agrabah). Le sue righe di `cucinate_ricette` se ne vanno da sole: nello schema c'è `ON DELETE CASCADE`.
- **`db.flush()`**: manda subito la cancellazione al database, **senza salvarla per sempre**. Serve perché `utente_id` è `UNIQUE`: se la nuova arrivasse prima che la vecchia sia tolta, ci sarebbero due cucinate dello stesso utente e il database direbbe di no.

```python
    cucinata = CucinataDB(utente_id=utente.id, giorno=dati.giorno, stato="pianificata", piano=piano.model_dump())
    db.add(cucinata)
    db.flush()
```

- **`piano.model_dump()`** trasforma il `Piano` (stampo Pydantic) in un dizionario, che va nella colonna `JSONB`. È "la fotografia" del piano.
- **`stato="pianificata"`**: lo scriviamo noi (nello schema è anche il valore predefinito).
- **`db.flush()`** di nuovo: come in `carica_ricette`, serve per avere `cucinata.id` prima del `commit`, perché le righe di `cucinate_ricette` lo usano.

```python
    for scelta in dati.ricette:
        db.add(CucinataRicettaDB(cucinata_id=cucinata.id, ricetta_id=scelta.ricetta_id,
                                 prontezza=scelta.prontezza, ora=scelta.ora))
    db.commit()
    db.refresh(cucinata)
    return cucinata
```

- Una riga per ogni ricetta scelta.
- **Un solo `commit` alla fine**: cancellazione della vecchia, cucinata nuova e ricette diventano vere **tutte insieme**. Se qualcosa va storto prima, non si salva niente e la vecchia resta (è "una sola transazione" di US10).
- `refresh` e `return` come nella registrazione.

### Lo stampo in uscita

```python
class Cucinata(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    giorno: date
    stato: str
    passo_corrente: int | None
    piano: Piano
```

- La rotta restituisce una riga `CucinataDB`. Il campo `piano` nella riga è un dizionario; con **`piano: Piano`** Pydantic lo ricontrolla con lo stampo dell'ottimizzatore. È il `Piano.model_validate` del promemoria 3 di CLAUDE.md, fatto da FastAPI.
- Lo stesso stampo servirà a `GET /cucinata` (passo 7).

### I test

- **`test_cucinata_nuova`**: 201; giorno, stato `pianificata`, `passo_corrente` vuoto; il piano è quello di `piano_finto` (inizio 16:37); nel DB c'è la cucinata con lo stesso piano e le due ricette scelte in `cucinate_ricette`.
- **`test_cucinata_sostituisce_la_vecchia`**: Anna ha già la cucinata di esempio (6 ricette). Dopo la nuova, ha **una** cucinata, di domani, e in `cucinate_ricette` restano solo le 2 nuove.
- **`test_cucinata_il_problema_per_l_ottimizzatore`**: al posto di `piano_finto` mettiamo una **spia**, una funzione che si segna il `Problema` che riceve e poi risponde come `piano_finto`. Così controlliamo cosa arriva all'ottimizzatore: le ricette in ordine, i 17 passaggi dell'arrosto in ordine, i **nomi** di utensili e ingredienti (non gli id), il dizionario degli utensili, mezzanotte per domani.
- **`test_cucinata_oggi_si_inizia_da_adesso`**: con il giorno di oggi, l'orario minimo è "adesso" (meno di un minuto di differenza).

**Provare su `/docs` o Postman** (con il token): `POST /cucinata` con un giorno futuro → 201 con il piano. Qui gira l'ottimizzatore **vero**: può metterci qualche secondo. Con Polenta alle 20 e Arrosto in padella entro le 20 si inizia alle 17:07.

## 15. La nuova cucinata: gli errori del calcolo

È il passo 6 della roadmap (US10 e l'ultimo criterio di US06). L'ottimizzatore non sempre trova un piano. Quando non ci riesce, **solleva un errore** (`raise`) invece di restituire un `Piano`. Gli errori sono definiti in `contratto.py`:

- **`PianoImpossibile`**: CP-SAT ha **dimostrato** che con questi orari un piano non esiste. Messaggio: "Con questi orari le ricette non ci stanno: sposta un orario o togli una ricetta."
- **`TempoScaduto`**: CP-SAT non ha trovato un piano entro il limite di tempo, ma **non è detto** che non esista. Messaggio: "Il calcolo ha richiesto troppo tempo: riprova o togli una ricetta."

Ognuno ha il suo `messaggio`, già scritto per chi usa l'app.

### Il codice

```python
    try:
        piano = ottimizzatore(prepara_problema(dati, db))
    except PianoImpossibile as errore:
        raise HTTPException(status_code=400, detail=errore.messaggio)
    except TempoScaduto as errore:
        raise HTTPException(status_code=503, detail=errore.messaggio)
```

- **`try` / `except`**: lo stesso schema della registrazione (`IntegrityError` → 409). "Prova a calcolare; se arriva questo errore, fai quest'altro".
- **`as errore`**: dà un nome all'errore arrivato, così possiamo leggere il suo `messaggio` (giorno 4, `ERRORI.md`: `except ValueError as errore`).
- **Due `except`**, uno per tipo: Python guarda il primo, se non è quello prova il secondo.
- **`raise HTTPException(...)`**: trasforma l'errore Python in una risposta HTTP. Senza, l'errore arriverebbe fino a FastAPI e la risposta sarebbe un 500 "Internal Server Error", senza messaggio utile.
- **`detail=errore.messaggio`**: il frontend mostra il messaggio dell'ottimizzatore così com'è.

### Perché 400 e 503

- **400**: i dati erano giusti per Pydantic, ma la regola (le ricette devono starci negli orari) non li accetta. È la stessa idea del 400 per «desideri» in Agrabah.
- **503** ("Service Unavailable"): non è colpa dei dati, il servizio in questo momento non ce l'ha fatta; riprovando o togliendo una ricetta può andare. Nel corso non c'è un caso simile: è da confermare col docente (`DECISIONI.md`).
- I due codici sono diversi apposta: il frontend può dire "cambia gli orari" in un caso e "riprova" nell'altro.

### La cucinata vecchia resta com'era

Non serve codice in più: lo abbiamo già preparato al passo 5.

- Il calcolo sta **prima** di ogni modifica al database: se fallisce, il `raise` ferma la rotta e le righe di `db.delete` e `db.add` non partono nemmeno.
- E anche se qualcosa fallisse dopo, senza il `commit` finale non si salva niente: alla fine della richiesta `get_db` chiude la sessione e le modifiche non salvate spariscono.

### I test

```python
def la_cucinata_di_anna():
    anna_id = sql("SELECT id FROM utenti WHERE username = 'anna'")[0]["id"]
    cucinata = sql("SELECT id, giorno, piano FROM cucinate WHERE utente_id = %s", (anna_id,))
    ricette = sql("SELECT ricetta_id FROM cucinate_ricette ORDER BY ricetta_id")
    return anna_id, cucinata, ricette
```

Un aiutante che fotografa la cucinata di Anna (quella di esempio): la riga in `cucinate` e le sue ricette. Ogni test la fotografa **prima** e **dopo** la richiesta e controlla che le due foto siano uguali.

- **`test_cucinata_piano_impossibile`**: l'ottimizzatore è `piano_impossibile` (da `finto.py`, solleva subito l'errore) → 400 con il messaggio di `PianoImpossibile`; la cucinata di Anna non è cambiata.
- **`test_cucinata_tempo_scaduto`**: l'ottimizzatore è `tempo_scaduto` → 503 con il suo messaggio; la cucinata di Anna non è cambiata.
- `PianoImpossibile.messaggio` nel test: leggiamo il messaggio dalla classe, così se un giorno cambia il testo nel contratto il test resta giusto.

**Provare a mano** (ottimizzatore vero): una ricetta lunga con un orario troppo presto, per esempio l'Arrosto di vitello al forno (id 10) "alle" `00:15` di domani → 400 con il messaggio. Il 503 a mano è difficile da ottenere: per quello c'è il test.

---

## 16. La mia cucinata: `GET /cucinata`

È il passo 7 della roadmap (US26 e l'ultimo criterio di US10). Serve al frontend per **ritrovare** la cucinata: dopo il calcolo, quando riapro l'app, per decidere se mostrare "Vedi l'ultima cucinata" o "Riprendi".

### La rotta

```python
@app.get("/cucinata")
def la_mia_cucinata(utente: UtenteDB = Depends(utente_corrente), db: Session = Depends(get_db)) -> Cucinata:
    cucinata = db.scalar(select(CucinataDB).where(CucinataDB.utente_id == utente.id))
    if cucinata is None:
        raise HTTPException(status_code=404, detail="Non hai ancora una cucinata")
    return cucinata
```

- **`@app.get("/cucinata")`**: lo stesso indirizzo del `POST`, ma con il metodo GET. Per FastAPI sono due rotte diverse: `POST` crea, `GET` legge. Prima di questa rotta un `GET /cucinata` rispondeva **405** "Method Not Allowed": l'indirizzo esiste, ma non con quel metodo.
- **`utente: UtenteDB = Depends(utente_corrente)`**: il controllore del capitolo 9. Senza token valido la rotta non parte nemmeno (401). Con il token, `utente` è chi sta facendo la richiesta.
- **`db.scalar(select(CucinataDB).where(CucinataDB.utente_id == utente.id))`**: "dammi la cucinata **di questo utente**". `scalar` perché ce n'è al massimo una (nello schema `utente_id` è `UNIQUE`); se non c'è, dà `None`.
- **Il filtro sull'utente è la sicurezza** (promemoria 5): la rotta non riceve un id di cucinata, quindi non c'è modo di chiedere quella di un altro. Ognuno vede solo la sua.
- **`if cucinata is None: raise HTTPException(404, ...)`**: come "Ricetta non trovata" nel capitolo 13. 404 vuol dire "non esiste": qui, "non hai ancora una cucinata".
- **`-> Cucinata`**: lo stampo in uscita del capitolo 14, lo stesso del `POST`. Così il frontend riceve **la stessa forma** in tutte e due le rotte.
- **`return cucinata`**: restituiamo l'oggetto del database. Lo stampo ha `from_attributes=True`, quindi Pydantic legge `id`, `giorno`, `stato`, `passo_corrente` e `piano` dall'oggetto.

### Il piano riletto

Nel database il piano è un JSON (colonna JSONB): per Python è un **dizionario**. Nello stampo c'è `piano: Piano`, quindi Pydantic **controlla** quel dizionario e lo trasforma in un `Piano` (è quello che fa `Piano.model_validate`, promemoria 3). Se il JSON salvato non avesse la forma giusta, avremmo un errore invece di mandare al frontend dati rotti.

Il piano è una **fotografia**: lo calcoliamo una volta nel `POST` e poi lo rileggiamo e basta. Il `GET` non richiama mai l'ottimizzatore.

### I test

- **`test_la_mia_cucinata_senza_login`**: senza token → 401.
- **`test_la_mia_cucinata_non_c_e`**: Marco è nuovo e non ha cucinate → 404 "Non hai ancora una cucinata".
- **`test_la_mia_cucinata`**: Anna ha la cucinata di esempio → 200, giorno `2026-12-06`, `pianificata`, `passo_corrente` vuoto. Il piano è uguale a quello del database riletto con `Piano.model_validate(...)` e ritrasformato in dizionario con `model_dump()`.
- **`test_la_mia_cucinata_e_solo_mia`**: Marco crea la sua cucinata; Anna, con il suo token, vede ancora la sua (giorno `2026-12-06`, non quello di Marco).
- **`test_la_mia_cucinata_il_piano_non_cambia`**: Marco crea una cucinata e poi la richiede: la risposta del `GET` è **identica** a quella del `POST`, piano compreso (US10).

**Provare a mano** (`/docs`): login come un utente, `POST /cucinata`, poi `GET /cucinata` → la stessa cucinata. Con un utente appena registrato → 404.

---

## 17. Iniziamo: `POST /cucinata/inizia`

È il passo 8 della roadmap (US20). Quando premo "Iniziamo", la cucinata passa da `pianificata` a `iniziata` e il passo corrente diventa 0, cioè il primo passo della lista `passi` del piano (si conta da 0, promemoria 2).

### La rotta

```python
@app.post("/cucinata/inizia")
def inizia_cucinata(utente: UtenteDB = Depends(utente_corrente), db: Session = Depends(get_db)) -> Cucinata:
    cucinata = db.scalar(select(CucinataDB).where(CucinataDB.utente_id == utente.id))
    # se e' gia' iniziata il passo resta quello salvato
    if cucinata.stato == "pianificata":
        cucinata.stato = "iniziata"
        cucinata.passo_corrente = 0
        db.commit()
        db.refresh(cucinata)
    return cucinata
```

- **`@app.post("/cucinata/inizia")`**: è un'**azione** sulla cucinata, non una cucinata nuova, quindi risponde 200 (il valore normale) e non 201. Non c'è un corpo: basta il token per sapere di chi è la cucinata.
- **La prima riga** è la stessa di `GET /cucinata`: la cucinata di chi ha il token.
- **`if cucinata.stato == "pianificata":`**: si cambia solo se non è ancora iniziata. Se è già `iniziata` (per esempio ho chiuso l'app al passo 5 e premo di nuovo "Iniziamo"), non si tocca niente e il passo resta 5 (US20, US25).
- **`cucinata.stato = "iniziata"` e `cucinata.passo_corrente = 0`**: per cambiare una riga del database si cambiano i campi dell'oggetto con il punto, come per un oggetto qualsiasi. SQLAlchemy si accorge da solo di cosa è cambiato.
- **Le due modifiche vanno insieme**: nello schema c'è il `CHECK ((stato = 'pianificata') = (passo_corrente IS NULL))`. Il passo corrente c'è se e solo se la cucinata non è più `pianificata`. Con una sola delle due modifiche, il database rifiuterebbe il `commit`.
- **`db.commit()`**: salva per sempre. È lo stesso schema di `PUT /desideri/{id}/esaudito` in Agrabah: cambio il campo e poi faccio il commit.
- **`db.refresh(cucinata)`**: rilegge la riga dal database, come dopo ogni commit nel corso.
- **`return cucinata`**: lo stampo `Cucinata`, lo stesso di `GET` e `POST`.

### Cosa manca (deciso il 03/12)

- **Senza cucinata**: `cucinata` è `None` e `cucinata.stato` dà un errore Python, quindi la risposta è un **500**. Dal frontend non succede, perché "Iniziamo" compare solo se c'è una cucinata. Il 404 lo aggiungiamo più avanti, con le stesse due righe di `GET /cucinata`.
- **Cucinata `finita`**: non è né `pianificata` né `iniziata`, quindi la rotta la restituisce senza cambiarla. Anche questo caso dal frontend non capita: si valuta più avanti.

### I test

- **`test_inizia_senza_login`**: senza token → 401.
- **`test_inizia`**: Anna preme "Iniziamo" → 200, `iniziata`, passo 0. Il test controlla anche il **database** con `sql(...)`: se mancasse il `db.commit()`, la risposta sarebbe giusta ma nel DB non cambierebbe niente.
- **`test_inizia_gia_iniziata`**: con un `UPDATE` in SQL metto la cucinata di Anna già `iniziata` al passo 5 (come se avesse già cucinato un po'). Dopo "Iniziamo" il passo è ancora 5, sia nella risposta sia nel database.

**Provare a mano** (`/docs`): login, `POST /cucinata`, poi `POST /cucinata/inizia` due volte. La prima volta lo stato cambia, la seconda non cambia niente.

---

## 18. Avanti e indietro: `PATCH /cucinata/passo`

È la prima metà del passo 9 della roadmap (US21, US25). A ogni "Avanti" o "Indietro" il frontend manda il numero del nuovo passo e il backend lo salva. Così, riaprendo l'app, "Riprendi" porta al passo giusto, anche da un altro dispositivo. È una delle scelte tecniche del progetto (`PRESENTAZIONE.md`, "La cucinata salvata e il passo passo").

### Lo stampo

```python
class Passo(BaseModel):
    passo_corrente: int = Field(ge=0)
```

- Il corpo della richiesta è `{"passo_corrente": 3}`.
- **`Field(ge=0)`**: "maggiore o uguale a 0" (*greater or equal*), come `Field(ge=0)` per il valore dei tesori in Agrabah. Un numero negativo lo rifiuta Pydantic con un **422**, prima che la rotta parta.

### La rotta

```python
@app.patch("/cucinata/passo")
def cambia_passo(dati: Passo, utente: UtenteDB = Depends(utente_corrente), db: Session = Depends(get_db)) -> Cucinata:
    cucinata = db.scalar(select(CucinataDB).where(CucinataDB.utente_id == utente.id))
    if cucinata.stato == "pianificata":
        raise HTTPException(status_code=400, detail="La cucinata non è ancora iniziata")
    if dati.passo_corrente >= len(cucinata.piano["passi"]):
        raise HTTPException(status_code=400, detail="Questo passo non esiste")
    cucinata.passo_corrente = dati.passo_corrente
    db.commit()
    db.refresh(cucinata)
    return cucinata
```

- **`@app.patch`**: PATCH vuol dire "cambio **un pezzo**" di una cosa che esiste. Qui cambiamo solo il passo, non tutta la cucinata. Il `PUT` del corso invece sostituisce l'oggetto intero (`PUT /tesori/{id}` manda nome, valore e maledetto).
- **`dati: Passo`**: il corpo, controllato dallo stampo.
- **Prima riga**: la cucinata di chi ha il token, come in tutte le rotte della cucinata.
- **`if cucinata.stato == "pianificata"`** → 400: prima si preme "Iniziamo". Serve anche al database: il `CHECK` dello schema non vuole un passo corrente su una cucinata pianificata.
- **`len(cucinata.piano["passi"])`**: nel database il piano è un dizionario (JSONB), quindi i passi si leggono con le parentesi quadre, come un dizionario qualsiasi. `len` li conta.
- **`>=` e non `>`**: si conta da 0 (promemoria 2). Con 61 passi l'ultimo è il numero 60, e 61 non esiste già più.
- **`cucinata.passo_corrente = dati.passo_corrente`**, poi `commit` e `refresh`: lo stesso schema di `/inizia`.
- Avanti e indietro sono **la stessa rotta**: il backend non sa se il passo è cresciuto o diminuito, salva il numero e basta. Il frontend decide quale numero mandare.

### Chi fa cosa

I pulsanti "Avanti" e "Indietro" sono **frontend**: calcolano il numero nuovo (passo corrente +1 o −1) e lo mandano con la PATCH. Il backend controlla il numero e lo salva. In `dati.passo_corrente` c'è il numero nuovo; `cucinata.passo_corrente = dati.passo_corrente` lo cambia e il `commit` lo salva. Il "Prossimo: …" di US20 non si salva: il frontend lo legge da `piano.passi[passo_corrente + 1]`.

### I test

Un aiutante, `anna_ha_iniziato()`, mette con un `UPDATE` la cucinata di esempio di Anna `iniziata` al passo 0 e restituisce quanti passi ha il piano.

- **`test_passo_senza_login`**: 401.
- **`test_passo_avanti_e_indietro`**: va al passo 3 (controllato anche nel database), torna al 2, e `GET /cucinata` restituisce 2. È il "Riprendi" di US25.
- **`test_passo_ultimo`**: il numero dei passi meno 1 è accettato.
- **`test_passo_oltre_l_ultimo`**: il numero dei passi → 400 "Questo passo non esiste", e nel database il passo resta 0.
- **`test_passo_negativo`**: -1 → 422.
- **`test_passo_cucinata_non_iniziata`**: cucinata ancora pianificata → 400 "La cucinata non è ancora iniziata".

**Provare a mano** (`/docs`): `POST /cucinata`, `POST /cucinata/inizia`, poi `PATCH /cucinata/passo` con `{"passo_corrente": 2}`, poi `GET /cucinata`.

---

## 19. Fine: `POST /cucinata/fine`

È la seconda metà del passo 9 (US21). Il pulsante "Fine" compare al posto di "Avanti" sull'ultimo passo: la cucinata diventa `finita` e il frontend torna alla Nuova cucinata.

```python
@app.post("/cucinata/fine")
def finisci_cucinata(utente: UtenteDB = Depends(utente_corrente), db: Session = Depends(get_db)) -> Cucinata:
    cucinata = db.scalar(select(CucinataDB).where(CucinataDB.utente_id == utente.id))
    if cucinata.stato == "pianificata":
        raise HTTPException(status_code=400, detail="La cucinata non è ancora iniziata")
    cucinata.stato = "finita"
    db.commit()
    db.refresh(cucinata)
    return cucinata
```

- **POST senza corpo**, come `/inizia`: è un'azione e basta il token per sapere di chi è la cucinata.
- **Il controllo su `pianificata` qui è obbligatorio**: il `CHECK` dello schema vuole il passo corrente su ogni cucinata non pianificata. Una cucinata pianificata ha il passo vuoto: se diventasse `finita`, il database rifiuterebbe il `commit` e la risposta sarebbe un 500. Con il controllo diventa un 400 chiaro.
- **Il passo non si tocca**: resta quello dov'ero (di solito l'ultimo).
- Non controlliamo di essere all'ultimo passo: il pulsante "Fine" compare solo lì.
- Dopo "Fine", `GET /cucinata` restituisce la cucinata con `stato: "finita"`, e nella Home il frontend mostra "Vedi l'ultima cucinata", che porta alla schermata d'inizio senza "Iniziamo" (US26, decisione del 03/12).

**I test**: senza login → 401; Anna arriva all'ultimo passo e preme "Fine" → `finita`, il passo resta l'ultimo, anche nel database; cucinata ancora pianificata → 400 e lo stato non cambia.

**Provare a mano**: dopo le prove del capitolo 18, `POST /cucinata/fine` senza corpo, poi `GET /cucinata`.

---

## 20. Il CORS per il frontend

È il passo 10, l'ultimo della roadmap del backend. Copiato pari pari dal corso (giorno 15, `meraviglie-api/main.py`).

### Il problema

Il frontend gira su `http://localhost:3000`, il backend su `http://127.0.0.1:8000`. Per il browser sono due **origini** diverse (cambia la porta). Per sicurezza, il browser non lascia che una pagina legga le risposte di un'altra origine, a meno che il backend non dica "quella origine mi va bene". Senza, nella console compare `blocked by CORS policy`.

Postman, `/docs` e i test **non** hanno questo problema: il controllo lo fa solo il browser, quando una pagina chiama un'altra origine.

### Il codice

```python
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)
```

- **`app.add_middleware(...)`**: un *middleware* è un pezzo di codice che sta tra la richiesta e le rotte e lavora su **tutte** le richieste. Questo aggiunge alle risposte gli header che dicono al browser "ok".
- **`allow_origins=["http://localhost:3000"]`**: solo il nostro frontend. Altre pagine web non possono usare il backend dal browser.
- **`allow_methods=["*"]`**: tutti i metodi, compresi `PATCH` (avanti e indietro) e `POST`.
- **`allow_headers=["*"]`**: tutti gli header, compresi `Authorization` (il token) e `Content-Type` (il JSON).
- Va subito dopo `app = FastAPI(...)`, prima delle rotte.

**Attenzione**: il frontend va aperto proprio su `http://localhost:3000`. Su `127.0.0.1:3000`, o su `3001` se la porta 3000 è occupata, l'origine è diversa e il browser blocca.

### Come si prova

Come al corso, senza test automatici: con il backend acceso (`fastapi dev main.py`), apri una pagina su `http://localhost:3000` (per esempio il frontend con `npm run dev`). Nella console del browser (F12) scrivi:

```js
risposta = await fetch("http://127.0.0.1:8000/")
await risposta.json()
```

Con il blocco CORS esce `{app: "Organizzatore di giornate in cucina"}`; senza, l'errore `blocked by CORS policy`.

---

## Glossario

- **Hash / impronta**: il risultato a senso unico di una password; si salva al posto della password.
- **Sale**: pezzo casuale scritto dentro l'impronta; rende diverse le impronte della stessa password.
- **Stampo**: classe Pydantic che dice la forma dei dati di una rotta.
- **422 / 409 / 401 / 404 / 400** (vedi anche 500 / 503): dati rifiutati da Pydantic / doppione nel DB / senza token o credenziali sbagliate / non esiste / dati validi ma la regola non li accetta.
- **`commit` / `rollback` / `flush` / `refresh`**: salva per sempre / annulla / manda al DB senza salvare per sempre (per avere l'id) / rilegge dal DB.
- **Fixture**: funzione che pytest esegue prima dei test (la nostra rifà il database).
- **Token / JWT**: biglietto firmato con `sub` (chi sei) ed `exp` (scadenza); si manda nell'header `Authorization: Bearer <token>`.
- **`SECRET_KEY`**: la chiave che firma i token; sta solo nel `.env`.
- **Controllore / dipendenza**: funzione usata con `Depends` che sta all'ingresso di una rotta (es. `get_db`, `utente_corrente`).
- **`scalar` / `scalars`**: esegue una query e dà una riga (o `None`) / tante righe (con `.all()` diventano una lista).
- **`order_by`**: l'ordine delle righe (`ORDER BY` in SQL); senza, l'ordine non è garantito.
- **`date` / `time`**: una data (`2026-12-03`) / un orario (`20:00`), da `datetime`; Pydantic li legge dal testo.
- **`set`**: una raccolta senza doppioni; `len(lista) != len(set(lista))` vuol dire "c'è un doppione".
- **`%`**: il resto della divisione (`25 % 15` è 10).
- **`{**dizionario, "chiave": valore}`**: copia del dizionario con una chiave cambiata (usato nei test).
- **`Literal[...]`**: il campo accetta solo quei valori.
- **JSONB**: colonna di PostgreSQL che contiene un JSON (per noi il piano intero).
- **`model_dump()`**: da stampo Pydantic a dizionario.
- **`dependency_overrides`**: dizionario di FastAPI per sostituire una dipendenza (nei test: l'ottimizzatore finto al posto del vero).
- **`lambda`**: una funzione di una riga, senza nome.
- **Spia**: nei test, una funzione finta che si segna con cosa è stata chiamata.
- **Transazione**: più modifiche che diventano vere tutte insieme con un solo `commit`, o nessuna.
- **`raise` / `except ... as errore`**: sollevare un errore / prenderlo e dargli un nome per leggerlo.
- **500 / 503**: errore non gestito nel server (da evitare) / servizio che al momento non ce la fa, riprovare.
- **PATCH / PUT**: cambiare un pezzo di una cosa che esiste / sostituirla intera.
- **`Field(ge=0)`**: il numero dev'essere maggiore o uguale a 0.
- **405**: l'indirizzo esiste ma non con quel metodo (es. `GET` dove c'è solo `POST`).
- **Origine**: protocollo + indirizzo + porta di una pagina (`http://localhost:3000`).
- **CORS / middleware**: il permesso che il backend dà al browser per le richieste da un'altra origine / codice che lavora su tutte le richieste, prima delle rotte.
- **UTC**: l'ora "universale", senza ora legale; si usa per le scadenze.
