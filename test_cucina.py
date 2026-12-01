import os

# i test usano cucina_test e una chiave finta, cosi' non toccano i miei dati
os.environ["CUCINA_DB"] = "cucina_test"
os.environ["SECRET_KEY"] = "chiave-solo-per-i-test"

from fastapi.testclient import TestClient
from sqlalchemy import text

from database import engine
from main import app

client = TestClient(app)


def test_home():
    risposta = client.get("/")
    assert risposta.status_code == 200
    assert risposta.json() == {"app": "Organizzatore di giornate in cucina"}


def test_collegamento_al_db_di_test():
    with engine.connect() as conn:
        nome_db = conn.execute(text("SELECT current_database()")).scalar()
    assert nome_db == "cucina_test"
