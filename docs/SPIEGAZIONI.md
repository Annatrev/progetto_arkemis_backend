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
    utente = UtenteDB(username=dati.username, nome=dati.nome, password_hash=calcola_hash(dati.password))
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
- La versione installata segnala `Depends(...)` scritto come valore predefinito di un parametro, che è proprio il modo di FastAPI e del corso. `ruff.toml` gli dice che va bene:
  ```toml
  [lint.flake8-bugbear]
  extend-immutable-calls = ["fastapi.Depends"]
  ```

---

## Glossario

- **Hash / impronta**: il risultato a senso unico di una password; si salva al posto della password.
- **Sale**: pezzo casuale scritto dentro l'impronta; rende diverse le impronte della stessa password.
- **Stampo**: classe Pydantic che dice la forma dei dati di una rotta.
- **422 / 409 / 401 / 404 / 400**: dati rifiutati da Pydantic / doppione nel DB / senza token o credenziali sbagliate / non esiste / dati validi ma la regola non li accetta.
- **`commit` / `rollback` / `flush` / `refresh`**: salva per sempre / annulla / manda al DB senza salvare per sempre (per avere l'id) / rilegge dal DB.
- **Fixture**: funzione che pytest esegue prima dei test (la nostra rifà il database).
