# ottimizzatore/

Calcola il piano di una cucinata: riceve un `Problema` e restituisce un `Piano` (oppure `PianoImpossibile` / `TempoScaduto`).
Regole, obiettivo e motivi: `docs/OTTIMIZZATORE.md`.

**Regola della cartella:** niente import dal resto del backend (`database.py`, `modelli.py`, FastAPI). Si sviluppa e si testa senza server e senza database: `pytest test_ottimizzatore.py`.

## I file

| File | Cosa contiene | Chi lo usa |
|---|---|---|
| `contratto.py` | classi di ciò che entra (`Problema`) e di ciò che esce (`Piano`), errori, firma `Ottimizzatore` | backend e ottimizzatore |
| `vincoli_cucina.py` | la cucina, fissa: 4 fuochi, 1 forno, 3 teglie, temperature a passi di 5, fine giornata | ottimizzatore |
| `parametri.py` | le scelte dell'algoritmo: preriscaldamento, passo breve, distanza tra inserimenti, riduzione dell'accorpamento, pesi, limite di tempo | ottimizzatore |
| `__init__.py` | espone `calcola_piano` | backend |
| `calcolo.py` | `calcola_piano(problema)`: costruisce il modello, chiama CP-SAT, trasforma lo stato in piano o errore | backend (tramite `__init__`) |
| `modello.py` | il modello CP-SAT: variabili, un blocco di vincoli per ogni regola della sezione 2, obiettivo | `calcolo.py` |
| `piano.py` | dalla soluzione al `Piano`: passi accorpati, passi del forno, temperature, ordine, indicatori | `calcolo.py` |
| `verifica.py` | `controlla_piano(problema, piano)`: ricontrolla tutte le regole sul piano finito, **senza** usare `modello.py` | test |
| `finto.py` | ottimizzatori finti con la stessa firma: `piano_finto`, `piano_impossibile`, `tempo_scaduto` | test del backend |
| `piano_esempio.json` | il piano della cucinata di esempio, calcolato e verificato: lo restituisce `piano_finto` | `finto.py` |

```
Problema ──► calcolo.py ──► modello.py ──► CP-SAT ──► piano.py ──► Piano
                                                 └──► PianoImpossibile / TempoScaduto
```

**Come funziona dentro** (le tre fasi, come ogni regola diventa un vincolo, accorpamento, sessioni del forno, perché CP-SAT): `docs/OTTIMIZZATORE.md`, sezione 8.

## Come lo usa il backend

```python
from fastapi import Depends, HTTPException
from ottimizzatore import calcola_piano
from ottimizzatore.contratto import ErroreOttimizzatore, Ottimizzatore, Problema


def get_ottimizzatore() -> Ottimizzatore:          # la "presa" (come get_db)
    return calcola_piano


@app.post("/cucinata")
def crea_cucinata(..., ottimizzatore: Ottimizzatore = Depends(get_ottimizzatore)):   # def, non async def
    problema = Problema(...)                        # costruito dal DB
    try:
        piano = ottimizzatore(problema)
    except ErroreOttimizzatore as errore:
        raise HTTPException(status_code=..., detail=errore.messaggio)   # codici HTTP: da decidere con le API
    ...                                             # salva piano.model_dump() in cucinate.piano
```

Nei test del backend:

```python
from ottimizzatore.finto import piano_finto, piano_impossibile

app.dependency_overrides[get_ottimizzatore] = lambda: piano_finto          # risposta immediata
app.dependency_overrides[get_ottimizzatore] = lambda: piano_impossibile    # per provare l'errore
```

## Come si verifica che un piano sia giusto

`verifica.controlla_piano(problema, piano)` restituisce la lista delle regole violate (vuota = piano corretto). Rilegge il piano **come lo vede l'utente** (orari in testo, descrizioni, dettagli degli accorpati) e rifà ogni conto da capo: ordine, attese, scadenze, "alle", mani e passi brevi, utensili, fuochi, sessioni del forno e temperature, durata degli accorpati, indicatori, ordine della lista.
È scritto apposta senza usare `modello.py`: se il modello sbaglia una regola, il controllo non sbaglia nello stesso modo.

In `test_ottimizzatore.py` **ogni** piano calcolato passa da qui. Gli altri test aggiungono, regola per regola, casi che devono essere possibili e casi che devono essere impossibili.

## ⚠ Nota sui dati dei test

Il contratto **non ripete** le regole di coerenza dello schema (es. "un passaggio in forno ha sempre le temperature"): quelle stanno in un posto solo, `db/schema.sql`. Un passaggio che arriva dal database è quindi valido per forza; uno scritto a mano in un test no.

- **Per i test usa ricette prese da `db/ricette.json`** (una o più, intere o un sottoinsieme): sono le stesse che il database accetta.
- **Se scrivi un caso a mano** (per provare una sola regola con due ricette finte), controllalo contro le regole dello schema, altrimenti il test gira su un dato che nella realtà non può esistere:
  - in forno: temperatura minima e massima (multipli di 5, min ≤ max), impegno passivo, nessun utensile;
  - al fornello: sempre un utensile;
  - azione e ingrediente: o tutti e due o nessuno, e solo al banco;
  - durata > 0; attesa ≥ 0 oppure vuota;
  - ogni cottura in forno ha attesa 0 ed è preceduta da "Inforna";
  - orari delle ricette a passi di 15 minuti.

## Se cambi una regola

1. Cambia `docs/OTTIMIZZATORE.md`.
2. Cambia il blocco con lo stesso nome in `modello.py` **e** il controllo in `verifica.py` (sono scritti separatamente apposta).
3. Aggiungi un test con un caso possibile e uno impossibile.
4. Se cambia il piano della demo, rigenera `piano_esempio.json` con `python test_ottimizzatore.py`.
