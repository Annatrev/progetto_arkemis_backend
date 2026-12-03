from datetime import date, datetime, time
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import get_db
from modelli import (
    CucinataDB,
    CucinataRicettaDB,
    IngredienteDB,
    PassaggioDB,
    RicettaDB,
    UtensileDB,
    UtenteDB,
)
from ottimizzatore import calcola_piano
from ottimizzatore.contratto import (
    Ottimizzatore,
    PassaggioIn,
    Piano,
    PianoImpossibile,
    Problema,
    RicettaIn,
    TempoScaduto,
)
from sicurezza import calcola_hash, crea_token, password_giusta, utente_corrente

app = FastAPI(title="Organizzatore di giornate in cucina")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class UtenteNuovo(BaseModel):
    username: str = Field(min_length=3, max_length=30)
    nome: str = Field(min_length=1)
    password: str = Field(min_length=8)


class Utente(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    nome: str


class Credenziali(BaseModel):
    username: str
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str


class Ricetta(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    nome: str
    porzioni_base: int


class RicettaScelta(BaseModel):
    ricetta_id: int
    prontezza: Literal["alle", "entro_le"]
    ora: time


class CucinataNuova(BaseModel):
    giorno: date
    ricette: list[RicettaScelta] = Field(min_length=1)


class Cucinata(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    giorno: date
    stato: str
    passo_corrente: int | None
    piano: Piano


class Passo(BaseModel):
    passo_corrente: int = Field(ge=0)


def get_ottimizzatore() -> Ottimizzatore:
    return calcola_piano


def prepara_problema(dati: CucinataNuova, db: Session) -> Problema:
    ricette = []
    for scelta in dati.ricette:
        ricetta = db.get(RicettaDB, scelta.ricetta_id)
        passaggi = []
        for p in db.scalars(select(PassaggioDB).where(PassaggioDB.ricetta_id == ricetta.id).order_by(PassaggioDB.ordine)):
            utensile = None
            if p.utensile_id is not None:
                utensile = db.get(UtensileDB, p.utensile_id).tipo
            ingrediente = None
            if p.ingrediente_id is not None:
                ingrediente = db.get(IngredienteDB, p.ingrediente_id).nome
            passaggi.append(PassaggioIn(descrizione=p.descrizione, durata_min=p.durata_min, impegno=p.impegno,
                                        luogo=p.luogo, temperatura_min=p.temperatura_min,
                                        temperatura_max=p.temperatura_max, utensile=utensile, azione=p.azione,
                                        ingrediente=ingrediente, attesa_max_min=p.attesa_max_min))
        ricette.append(RicettaIn(nome=ricetta.nome, prontezza=scelta.prontezza, ora=scelta.ora, passaggi=passaggi))

    utensili = {}
    for u in db.scalars(select(UtensileDB)):
        utensili[u.tipo] = u.quantita

    # se la cucinata e' oggi non si puo' iniziare prima di adesso
    if dati.giorno == date.today():
        inizio_minimo = datetime.now().time()
    else:
        inizio_minimo = time(0, 0)
    return Problema(ricette=ricette, utensili=utensili, inizio_minimo=inizio_minimo)


@app.get("/")
def home():
    return {"app": "Organizzatore di giornate in cucina"}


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


@app.post("/login")
def login(dati: Credenziali, db: Session = Depends(get_db)) -> Token:
    utente = db.scalar(select(UtenteDB).where(UtenteDB.username == dati.username.lower()))
    if utente is None or not password_giusta(dati.password, utente.password_hash):
        raise HTTPException(status_code=401, detail="Username o password sbagliati")
    return Token(access_token=crea_token(utente.id), token_type="bearer")


@app.get("/me")
def chi_sono(utente: UtenteDB = Depends(utente_corrente)) -> Utente:
    return utente


@app.get("/ricette")
def lista_ricette(utente: UtenteDB = Depends(utente_corrente), db: Session = Depends(get_db)) -> list[Ricetta]:
    return db.scalars(select(RicettaDB).order_by(RicettaDB.nome)).all()


@app.post("/cucinata", status_code=status.HTTP_201_CREATED)
def nuova_cucinata(dati: CucinataNuova, utente: UtenteDB = Depends(utente_corrente), db: Session = Depends(get_db),
                   ottimizzatore: Ottimizzatore = Depends(get_ottimizzatore)) -> Cucinata:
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

    try:
        piano = ottimizzatore(prepara_problema(dati, db))
    except PianoImpossibile as errore:
        raise HTTPException(status_code=400, detail=errore.messaggio)
    except TempoScaduto as errore:
        raise HTTPException(status_code=503, detail=errore.messaggio)

    # una sola cucinata per utente
    vecchia = db.scalar(select(CucinataDB).where(CucinataDB.utente_id == utente.id))
    if vecchia is not None:
        db.delete(vecchia)
        db.flush()

    cucinata = CucinataDB(utente_id=utente.id, giorno=dati.giorno, stato="pianificata", piano=piano.model_dump())
    db.add(cucinata)
    db.flush()
    for scelta in dati.ricette:
        db.add(CucinataRicettaDB(cucinata_id=cucinata.id, ricetta_id=scelta.ricetta_id,
                                 prontezza=scelta.prontezza, ora=scelta.ora))
    db.commit()
    db.refresh(cucinata)
    return cucinata


@app.get("/cucinata")
def la_mia_cucinata(utente: UtenteDB = Depends(utente_corrente), db: Session = Depends(get_db)) -> Cucinata:
    cucinata = db.scalar(select(CucinataDB).where(CucinataDB.utente_id == utente.id))
    if cucinata is None:
        raise HTTPException(status_code=404, detail="Non hai ancora una cucinata")
    return cucinata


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


@app.post("/cucinata/fine")
def finisci_cucinata(utente: UtenteDB = Depends(utente_corrente), db: Session = Depends(get_db)) -> Cucinata:
    cucinata = db.scalar(select(CucinataDB).where(CucinataDB.utente_id == utente.id))
    if cucinata.stato == "pianificata":
        raise HTTPException(status_code=400, detail="La cucinata non è ancora iniziata")
    cucinata.stato = "finita"
    db.commit()
    db.refresh(cucinata)
    return cucinata
