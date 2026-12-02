"""Contratto tra backend e ottimizzatore · v1 · 01/12/2026.

È l'unico file che il backend importa dall'ottimizzatore. Contiene:
  A. cosa ENTRA nell'ottimizzatore   → Problema (con RicettaIn e PassaggioIn)
  B. cosa ESCE dall'ottimizzatore    → Piano (con Indicatori e PassoPiano)
  C. gli ERRORI                      → PianoImpossibile, TempoScaduto
  D. la FIRMA della funzione         → Ottimizzatore

Regole e motivi: docs/OTTIMIZZATORE.md, sezione 5.

I passaggi NON ripetono i CHECK dello schema: un dato valido lo garantisce il DB
(una regola sola, in db/schema.sql). Per questo nei test si usano ricette prese
da db/ricette.json: vedi ottimizzatore/README.md.
"""

from collections.abc import Callable
from datetime import time
from typing import Literal

from pydantic import BaseModel, Field, model_validator

# I valori fissi: gli stessi dei CHECK in db/schema.sql.
Impegno = Literal["esclusivo", "interrompibile", "passivo"]
Luogo = Literal["banco", "fornello", "forno"]
Azione = Literal["lava", "pela", "taglia", "trita", "grattugia"]
Prontezza = Literal["alle", "entro_le"]
TipoPasso = Literal["passaggio", "accorpato", "forno"]

# Orario nel piano: testo "HH:MM" (es. "16:37").
Orario = str
ORARIO = r"^([01]\d|2[0-3]):[0-5]\d$"


# =====================================================================
# A. COSA ENTRA · lo costruisce il backend leggendo il DB
# =====================================================================

class PassaggioIn(BaseModel):
    """Una riga di `passaggi`, con i nomi al posto degli id.
    Le regole di coerenza (es. forno → temperature) stanno solo nello schema."""

    descrizione: str
    durata_min: int
    impegno: Impegno
    luogo: Luogo
    temperatura_min: int | None = None        # solo forno
    temperatura_max: int | None = None        # solo forno
    utensile: str | None = None               # utensili.tipo, es. "padella"
    azione: Azione | None = None              # solo al banco, per accorpare
    ingrediente: str | None = None            # ingredienti.nome, va con azione
    attesa_max_min: int | None = None         # None = senza limite


class RicettaIn(BaseModel):
    """Una ricetta scelta, con il suo orario e i suoi passaggi in ordine."""

    nome: str                                  # ricette.nome
    prontezza: Prontezza                       # cucinate_ricette.prontezza
    ora: time                                  # cucinate_ricette.ora
    passaggi: list[PassaggioIn] = Field(min_length=1)   # ordinati per passaggi.ordine


class Problema(BaseModel):
    """Tutto quello che serve all'ottimizzatore per una cucinata."""

    ricette: list[RicettaIn] = Field(min_length=1)
    utensili: dict[str, int]                   # tabella utensili: {tipo: quantita}
    inizio_minimo: time                        # 00:00, o adesso se la cucinata è oggi

    @model_validator(mode="after")
    def coerenza(self):
        # Due controlli che lo schema non può fare: valgono solo per questa cucinata.
        nomi = [r.nome for r in self.ricette]
        if len(nomi) != len(set(nomi)):
            raise ValueError("la stessa ricetta compare due volte")
        usati = {p.utensile for r in self.ricette for p in r.passaggi if p.utensile}
        mancanti = usati - self.utensili.keys()
        if mancanti:
            raise ValueError(f"utensili usati ma non disponibili: {sorted(mancanti)}")
        return self


# =====================================================================
# B. COSA ESCE · lo salva il backend in cucinate.piano, lo legge il frontend
# =====================================================================

class PassoPiano(BaseModel):
    """Un passo della lista che l'utente segue."""

    # quando
    inizio: Orario = Field(pattern=ORARIO)
    fine: Orario = Field(pattern=ORARIO)
    durata_min: int = Field(ge=0)              # 0 solo per "Spegni il forno"
    # che tipo di passo
    tipo: TipoPasso
    # cosa faccio
    descrizione: str
    dettagli: list[str] = Field(default_factory=list)   # accorpati: testo per ricetta
    # per chi
    ricette: list[str]          # accorpati: più ricette; forno: quelle della sessione
    # dove e come
    luogo: Luogo
    impegno: Impegno
    utensile: str | None = None
    temperatura: int | None = None             # cotture in forno e passi del forno


class Indicatori(BaseModel):
    """I numeri del piano: servono al riepilogo, ai test e alle simulazioni."""

    minuti_forno: int = Field(ge=0)
    minuti_risparmiati: int = Field(ge=0)      # accorpando
    accorpamenti: int = Field(ge=0)            # quanti passi accorpati
    ottimo: bool                               # True se è dimostrato il piano migliore


class Piano(BaseModel):
    """Il risultato dell'ottimizzatore, salvato intero in cucinate.piano."""

    inizio: Orario = Field(pattern=ORARIO)     # = inizio del primo passo
    fine: Orario = Field(pattern=ORARIO)       # = fine dell'ultimo passo
    indicatori: Indicatori
    passi: list[PassoPiano] = Field(min_length=1)   # in ordine di orario


# =====================================================================
# C. ERRORI · quando un piano non c'è
# =====================================================================

class ErroreOttimizzatore(Exception):
    """Base: il backend intercetta questa e risponde con `messaggio`."""

    messaggio = "Non sono riuscito a calcolare il piano."

    def __init__(self, messaggio: str | None = None):
        if messaggio:
            self.messaggio = messaggio
        super().__init__(self.messaggio)


class PianoImpossibile(ErroreOttimizzatore):
    """CP-SAT ha dimostrato che con questi orari un piano non esiste."""

    messaggio = (
        "Con questi orari le ricette non ci stanno: "
        "sposta un orario o togli una ricetta."
    )


class TempoScaduto(ErroreOttimizzatore):
    """CP-SAT non ha trovato un piano entro LIMITE_SECONDI.
    Non è dimostrato che un piano non esista: messaggio diverso da PianoImpossibile."""

    messaggio = "Il calcolo ha richiesto troppo tempo: riprova o togli una ricetta."


# =====================================================================
# D. FIRMA · cosa deve essere un ottimizzatore, vero o finto
# =====================================================================

Ottimizzatore = Callable[[Problema], Piano]
"""Una funzione che riceve un Problema e restituisce un Piano,
oppure solleva PianoImpossibile / TempoScaduto.
Quella vera (CP-SAT) e quella finta per i test del backend hanno questa stessa forma."""
