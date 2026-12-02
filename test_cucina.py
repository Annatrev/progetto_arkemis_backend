import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

# i test usano cucina_test e una chiave finta, cosi' non toccano i miei dati
os.environ["CUCINA_DB"] = "cucina_test"
os.environ["SECRET_KEY"] = "chiave-solo-per-i-test-dell-organizzatore"

import jwt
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
        assert r["primo"] == 1 and r["ultimo"] == r["n"], f"Buco nell'ordine della ricetta {r['ricetta_id']}"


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


# --- US01 · registrazione ---

MARCO = {"username": "marco", "nome": "Marco", "password": "polenta-e-funghi"}


def test_registrazione():
    risposta = client.post("/utenti", json=MARCO)
    assert risposta.status_code == 201, "Manca la rotta POST /utenti, o il 201 nel decoratore"
    assert risposta.json() == {"id": 2, "username": "marco", "nome": "Marco"}, \
        "La risposta è un Utente: id, username, nome. Mai la password, mai l'impronta"


def test_registrazione_nel_db_c_e_solo_l_impronta():
    client.post("/utenti", json=MARCO)
    righe = sql("SELECT * FROM utenti WHERE username = 'marco'")
    assert len(righe) == 1, "Marco non è nel database: c'è il db.commit()?"
    assert righe[0]["password_hash"] != "polenta-e-funghi", "Nel database c'è la password in chiaro: usate calcola_hash"
    assert righe[0]["password_hash"].startswith("$argon2"), "password_hash deve essere calcola_hash(dati.password)"


def test_registrazione_username_gia_in_uso():
    # anna c'è già: lo username non distingue maiuscole e minuscole
    for username in ["anna", "Anna", "ANNA"]:
        risposta = client.post("/utenti", json={**MARCO, "username": username})
        assert risposta.status_code == 409, "Username doppio: il database dice di no (IntegrityError). Rollback, poi 409"
        assert risposta.json()["detail"] == "Username già in uso"


def test_registrazione_dati_sbagliati():
    assert client.post("/utenti", json={**MARCO, "username": "al"}).status_code == 422, \
        "Lo username ha da 3 a 30 caratteri: Field(min_length=3, max_length=30)"
    assert client.post("/utenti", json={**MARCO, "username": "a" * 31}).status_code == 422, \
        "Lo username ha da 3 a 30 caratteri: Field(min_length=3, max_length=30)"
    assert client.post("/utenti", json={**MARCO, "password": "1234567"}).status_code == 422, \
        "La password ha almeno 8 caratteri: Field(min_length=8)"
    assert client.post("/utenti", json={**MARCO, "nome": ""}).status_code == 422, "Il nome non può essere vuoto"


# --- US02 · login ---

def utente_nel_database(username="marco", nome="Marco", password="polenta-e-funghi") -> int:
    # mette un utente nel database (con l'impronta, come la registrazione) e restituisce il suo id
    from sicurezza import calcola_hash
    righe = sql("INSERT INTO utenti (username, nome, password_hash) VALUES (%s, %s, %s) RETURNING id",
                (username, nome, calcola_hash(password)))
    return righe[0]["id"]


def con_token(utente_id: int) -> dict:
    from sicurezza import crea_token
    return {"Authorization": f"Bearer {crea_token(utente_id)}"}


def test_login_giusto():
    marco_id = utente_nel_database()
    risposta = client.post("/login", json={"username": "marco", "password": "polenta-e-funghi"})
    assert risposta.status_code == 200, "Manca la rotta POST /login?"
    token = risposta.json()
    assert token["token_type"] == "bearer"
    dentro = jwt.decode(token["access_token"], "chiave-solo-per-i-test-dell-organizzatore", algorithms=["HS256"])
    assert dentro["sub"] == str(marco_id), 'Nel token, "sub" è l\'id dell\'utente, scritto come testo'
    assert "exp" in dentro, 'Nel token manca "exp", la scadenza'


def test_login_token_dura_18_ore():
    utente_nel_database()
    token = client.post("/login", json={"username": "marco", "password": "polenta-e-funghi"}).json()
    dentro = jwt.decode(token["access_token"], "chiave-solo-per-i-test-dell-organizzatore", algorithms=["HS256"])
    durata = datetime.fromtimestamp(dentro["exp"], timezone.utc) - datetime.now(timezone.utc)
    assert timedelta(hours=17, minutes=59) < durata <= timedelta(hours=18), "Il token dura 18 ore"


def test_login_con_le_maiuscole():
    utente_nel_database()
    risposta = client.post("/login", json={"username": "Marco", "password": "polenta-e-funghi"})
    assert risposta.status_code == 200, "Lo username non distingue maiuscole e minuscole"


def test_login_password_sbagliata():
    utente_nel_database()
    risposta = client.post("/login", json={"username": "marco", "password": "pasta-e-fagioli"})
    assert risposta.status_code == 401
    assert risposta.json()["detail"] == "Username o password sbagliati"


def test_login_username_che_non_esiste():
    risposta = client.post("/login", json={"username": "luigi", "password": "polenta-e-funghi"})
    assert risposta.status_code == 401, "Nessun utente con quello username: stesso 401 della password sbagliata"
    assert risposta.json()["detail"] == "Username o password sbagliati"


def test_chi_sono():
    marco_id = utente_nel_database()
    risposta = client.get("/me", headers=con_token(marco_id))
    assert risposta.status_code == 200, "Manca la rotta GET /me"
    assert risposta.json() == {"id": marco_id, "username": "marco", "nome": "Marco"}


def test_senza_token():
    risposta = client.get("/me")
    assert risposta.status_code == 401, "Senza token: 401. Nel def manca Depends(utente_corrente)?"
    assert risposta.json()["detail"] == "Manca il token"


def test_token_falso():
    risposta = client.get("/me", headers={"Authorization": "Bearer token-disegnato-a-mano"})
    assert risposta.status_code == 401
    assert risposta.json()["detail"] == "Token non valido"


def test_token_scaduto():
    marco_id = utente_nel_database()
    ieri = datetime.now(timezone.utc) - timedelta(days=1)
    scaduto = jwt.encode({"sub": str(marco_id), "exp": ieri}, "chiave-solo-per-i-test-dell-organizzatore", algorithm="HS256")
    risposta = client.get("/me", headers={"Authorization": f"Bearer {scaduto}"})
    assert risposta.status_code == 401, "Il token scaduto non vale: jwt.decode guarda exp"
    assert risposta.json()["detail"] == "Token non valido"


# ------------------------------------------------------------ US04 · elenco ricette
def test_ricette_tutte():
    marco_id = utente_nel_database()
    risposta = client.get("/ricette", headers=con_token(marco_id))
    assert risposta.status_code == 200, "Manca la rotta GET /ricette"
    ricette = risposta.json()
    assert len(ricette) == 21, "Ci sono tutte le 21 ricette di ricette.json"
    assert ricette[0] == {"id": 10, "nome": "Arrosto di vitello al forno", "porzioni_base": 4}, \
        "Ogni ricetta ha id, nome, porzioni_base: è lo stampo Ricetta"
    nomi = [r["nome"] for r in ricette]
    assert nomi == sorted(nomi), "Le ricette vanno in ordine alfabetico: order_by(RicettaDB.nome)"


def test_ricette_senza_login():
    risposta = client.get("/ricette")
    assert risposta.status_code == 401, "Senza token: 401. Nel def manca Depends(utente_corrente)?"
