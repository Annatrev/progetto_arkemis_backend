from datetime import date, time
from decimal import Decimal

from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from database import Base

# Le tabelle del database viste da Python (le colonne sono quelle di db/schema.sql).
# Controlli, chiavi esterne e UNIQUE li fa gia' il database.


class UtenteDB(Base):
    __tablename__ = "utenti"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str]
    nome: Mapped[str]
    password_hash: Mapped[str]
    # creato_il non serve: lo riempie il database da solo


class RicettaDB(Base):
    __tablename__ = "ricette"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str]
    porzioni_base: Mapped[int]


class IngredienteDB(Base):
    __tablename__ = "ingredienti"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str]


class RicettaIngredienteDB(Base):
    __tablename__ = "ricette_ingredienti"

    # la chiave e' la coppia ricetta + ingrediente
    ricetta_id: Mapped[int] = mapped_column(primary_key=True)
    ingrediente_id: Mapped[int] = mapped_column(primary_key=True)
    quantita: Mapped[Decimal]
    unita: Mapped[str]


class UtensileDB(Base):
    __tablename__ = "utensili"

    id: Mapped[int] = mapped_column(primary_key=True)
    tipo: Mapped[str]
    quantita: Mapped[int]


class PassaggioDB(Base):
    __tablename__ = "passaggi"

    id: Mapped[int] = mapped_column(primary_key=True)
    ricetta_id: Mapped[int]
    ordine: Mapped[int]
    descrizione: Mapped[str]
    azione: Mapped[str | None]
    durata_min: Mapped[int]
    impegno: Mapped[str]
    luogo: Mapped[str]
    temperatura_min: Mapped[int | None]
    temperatura_max: Mapped[int | None]
    utensile_id: Mapped[int | None]
    ingrediente_id: Mapped[int | None]
    attesa_max_min: Mapped[int | None]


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
