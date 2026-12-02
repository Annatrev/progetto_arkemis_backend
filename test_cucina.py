import os
from pathlib import Path

# i test usano cucina_test e una chiave finta, cosi' non toccano i miei dati
os.environ["CUCINA_DB"] = "cucina_test"
os.environ["SECRET_KEY"] = "chiave-solo-per-i-test"

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.rows import dict_row
from sqlalchemy import text
from sqlalchemy.orm import Session

from carica_ricette import carica_ricette
from database import engine
from main import app
from ottimizzatore.contratto import Piano

client = TestClient(app)
SCHEMA = (Path(__file__).parent / "db" / "schema.sql").read_text()
CUCINATA = (Path(__file__).parent / "db" / "cucinata_esempio.sql").read_text()


def sql(query, valori=None):
    # chiede direttamente a cucina_test, senza passare dall'API
    with psycopg.connect(dbname="cucina_test", row_factory=dict_row) as conn:
        cur = conn.execute(query, valori)
        return cur.fetchall() if cur.description else []


@pytest.fixture(autouse=True)
def cucina_come_nuova():
    # prima di ogni test: tabelle vuote, poi le ricette, poi la cucinata di esempio
    with psycopg.connect(dbname="cucina_test") as conn:
        conn.execute(SCHEMA)
    with Session(engine) as db:
        carica_ricette(db)
    with psycopg.connect(dbname="cucina_test") as conn:
        conn.execute(CUCINATA)


def test_home():
    risposta = client.get("/")
    assert risposta.status_code == 200
    assert risposta.json() == {"app": "Organizzatore di giornate in cucina"}


def test_collegamento_al_db_di_test():
    with engine.connect() as conn:
        nome_db = conn.execute(text("SELECT current_database()")).scalar()
    assert nome_db == "cucina_test"


# --- le ricette caricate da db/ricette.json ---

def test_ricette_caricate():
    assert sql("SELECT count(*) AS n FROM ricette")[0]["n"] == 21
    assert sql("SELECT count(*) AS n FROM passaggi")[0]["n"] == 209
    assert sql("SELECT count(*) AS n FROM utensili")[0]["n"] == 4


def test_ordine_senza_buchi():
    righe = sql("""SELECT ricetta_id, count(*) AS n, min(ordine) AS primo, max(ordine) AS ultimo
                   FROM passaggi GROUP BY ricetta_id""")
    for r in righe:
        assert r["primo"] == 1 and r["ultimo"] == r["n"], f"buco nell'ordine della ricetta {r['ricetta_id']}"


def test_attesa_vuota_solo_sull_ultimo_passaggio():
    righe = sql("""SELECT p.id FROM passaggi p
                   WHERE p.attesa_max_min IS NULL
                   AND p.ordine < (SELECT max(ordine) FROM passaggi WHERE ricetta_id = p.ricetta_id)""")
    assert righe == []


def test_cotture_in_forno_con_attesa_zero():
    righe = sql("SELECT id FROM passaggi WHERE luogo = 'forno' AND attesa_max_min IS DISTINCT FROM 0")
    assert righe == []


def test_cotture_in_forno_precedute_da_inforna():
    righe = sql("""SELECT f.id FROM passaggi f
                   LEFT JOIN passaggi prima ON prima.ricetta_id = f.ricetta_id AND prima.ordine = f.ordine - 1
                   WHERE f.luogo = 'forno' AND prima.descrizione IS DISTINCT FROM 'Inforna'""")
    assert righe == []


def test_ingredienti_delle_azioni_nella_ricetta():
    righe = sql("""SELECT p.id FROM passaggi p
                   LEFT JOIN ricette_ingredienti ri
                     ON ri.ricetta_id = p.ricetta_id AND ri.ingrediente_id = p.ingrediente_id
                   WHERE p.ingrediente_id IS NOT NULL AND ri.ricetta_id IS NULL""")
    assert righe == []


def test_cucinata_di_esempio():
    cucinate = sql("SELECT piano FROM cucinate")
    assert len(cucinate) == 1
    assert sql("SELECT count(*) AS n FROM cucinate_ricette")[0]["n"] == 6
    # il piano salvato ha la forma che si aspetta l'ottimizzatore
    piano = Piano.model_validate(cucinate[0]["piano"])
    assert piano.inizio == "16:37"
