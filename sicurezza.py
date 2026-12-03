import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
from dotenv import load_dotenv
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from sqlalchemy.orm import Session

from database import get_db
from modelli import UtenteDB

# --- le password ---

calcolatore = PasswordHash.recommended()


def calcola_hash(password: str) -> str:
    return calcolatore.hash(password)


def password_giusta(password: str, impronta: str) -> bool:
    return calcolatore.verify(password, impronta)


# --- il token ---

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


# --- il controllore ---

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
