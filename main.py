from fastapi import Depends, FastAPI, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import get_db
from modelli import UtenteDB
from sicurezza import calcola_hash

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


@app.get("/")
def home():
    return {"app": "Organizzatore di giornate in cucina"}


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
