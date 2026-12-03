import os

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session

# nome del database: i test usano cucina_test
NOME_DB = os.environ.get("CUCINA_DB", "cucina")

engine = create_engine(f"postgresql+psycopg:///{NOME_DB}", echo=True)


class Base(DeclarativeBase):
    pass


def get_db():
    with Session(engine) as db:
        yield db
