from fastapi import Depends, FastAPI, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import get_db
from modelli import RicettaDB, UtenteDB
from sicurezza import calcola_hash, crea_token, password_giusta, utente_corrente

app = FastAPI(title="Organizzatore di giornate in cucina")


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
