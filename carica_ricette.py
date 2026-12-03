import json
from decimal import Decimal
from pathlib import Path
from typing import Literal

from pydantic import BaseModel
from sqlalchemy.orm import Session

from database import engine
from modelli import (
    IngredienteDB,
    PassaggioDB,
    RicettaDB,
    RicettaIngredienteDB,
    UtensileDB,
)
from ottimizzatore.contratto import Azione, Impegno, Luogo

# Carica le ricette di db/ricette.json nel database (le tabelle devono essere vuote):
#     psql -d cucina -f db/schema.sql && python carica_ricette.py

FILE_RICETTE = Path(__file__).parent / "db" / "ricette.json"


# Come sono scritte le ricette nel file. I campi che iniziano con _ vengono ignorati.
# I valori ammessi sono gli stessi dei CHECK di db/schema.sql (Impegno, Luogo e Azione
# li prendiamo da contratto.py, cosi' non li riscriviamo).

class UtensileJson(BaseModel):
    tipo: str
    quantita: int


class IngredienteJson(BaseModel):
    nome: str
    quantita: Decimal
    unita: Literal["g", "kg", "ml", "l", "pz", "cucchiaio", "cucchiaino", "pizzico", "filo", "spicchio"]


class PassaggioJson(BaseModel):
    descrizione: str
    durata_min: int
    impegno: Impegno
    luogo: Luogo
    attesa_max_min: int | None
    azione: Azione | None = None
    ingrediente: str | None = None
    utensile: str | None = None
    temperatura_min: int | None = None
    temperatura_max: int | None = None


class RicettaJson(BaseModel):
    nome: str
    porzioni_base: int
    ingredienti: list[IngredienteJson]
    passaggi: list[PassaggioJson]


class FileRicette(BaseModel):
    utensili: list[UtensileJson]
    ricette: list[RicettaJson]


def carica_ricette(db: Session):
    dati = FileRicette.model_validate(json.loads(FILE_RICETTE.read_text()))

    # nel file utensili e ingredienti sono scritti per nome: qui ci teniamo il loro id
    id_utensili = {}
    id_ingredienti = {}

    for u in dati.utensili:
        utensile = UtensileDB(tipo=u.tipo, quantita=u.quantita)
        db.add(utensile)
        db.flush()  # manda l'INSERT al database, cosi' utensile.id c'e' gia'
        id_utensili[u.tipo] = utensile.id

    for r in dati.ricette:
        ricetta = RicettaDB(nome=r.nome, porzioni_base=r.porzioni_base)
        db.add(ricetta)
        db.flush()

        for i in r.ingredienti:
            if i.nome not in id_ingredienti:  # un ingrediente si inserisce una volta sola
                ingrediente = IngredienteDB(nome=i.nome)
                db.add(ingrediente)
                db.flush()
                id_ingredienti[i.nome] = ingrediente.id
            db.add(RicettaIngredienteDB(ricetta_id=ricetta.id, ingrediente_id=id_ingredienti[i.nome],
                                        quantita=i.quantita, unita=i.unita))
        db.flush()  # gli ingredienti della ricetta prima dei passaggi che li usano

        # l'ordine dei passaggi e' la loro posizione nel file: 1, 2, 3...
        for ordine, p in enumerate(r.passaggi, start=1):
            db.add(PassaggioDB(
                ricetta_id=ricetta.id,
                ordine=ordine,
                descrizione=p.descrizione,
                azione=p.azione,
                durata_min=p.durata_min,
                impegno=p.impegno,
                luogo=p.luogo,
                temperatura_min=p.temperatura_min,
                temperatura_max=p.temperatura_max,
                utensile_id=id_utensili[p.utensile] if p.utensile else None,
                ingrediente_id=id_ingredienti[p.ingrediente] if p.ingrediente else None,
                attesa_max_min=p.attesa_max_min,
            ))

    # tutto insieme: se qualcosa va storto non resta nel database niente a meta'
    db.commit()


if __name__ == "__main__":
    with Session(engine) as db:
        carica_ricette(db)
    print("Ricette caricate")
