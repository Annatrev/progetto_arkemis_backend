import os
from datetime import date, datetime, time, timedelta, timezone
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
from main import app, get_ottimizzatore
from ottimizzatore.contratto import Piano, PianoImpossibile, TempoScaduto
from ottimizzatore.finto import piano_finto, piano_impossibile, tempo_scaduto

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
    # nei test l'ottimizzatore e' quello finto: risponde subito con il piano di esempio
    app.dependency_overrides[get_ottimizzatore] = lambda: piano_finto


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


# ------------------------------------------------------------ US06 e US07 · i controlli della nuova cucinata
DOMANI = str(date.today() + timedelta(days=1))
NUOVA = {
    "giorno": DOMANI,
    "ricette": [
        {"ricetta_id": 1, "prontezza": "alle", "ora": "20:00"},
        {"ricetta_id": 2, "prontezza": "entro_le", "ora": "20:00"},
    ],
}


def test_cucinata_senza_login():
    risposta = client.post("/cucinata", json=NUOVA)
    assert risposta.status_code == 401, "Senza token: 401. Nel def manca Depends(utente_corrente)?"


def test_cucinata_dati_sbagliati():
    marco = con_token(utente_nel_database())
    senza_giorno = {"ricette": NUOVA["ricette"]}
    assert client.post("/cucinata", json=senza_giorno, headers=marco).status_code == 422, "Il giorno è obbligatorio"
    assert client.post("/cucinata", json={**NUOVA, "ricette": []}, headers=marco).status_code == 422, \
        "Almeno una ricetta: Field(min_length=1)"
    verso_le = {**NUOVA, "ricette": [{"ricetta_id": 1, "prontezza": "verso le", "ora": "20:00"}]}
    assert client.post("/cucinata", json=verso_le, headers=marco).status_code == 422, \
        'La prontezza è "alle" o "entro_le": Literal'
    senza_ora = {**NUOVA, "ricette": [{"ricetta_id": 1, "prontezza": "alle"}]}
    assert client.post("/cucinata", json=senza_ora, headers=marco).status_code == 422, "L'orario è obbligatorio"


def test_cucinata_giorno_passato():
    ieri = str(date.today() - timedelta(days=1))
    risposta = client.post("/cucinata", json={**NUOVA, "giorno": ieri}, headers=con_token(utente_nel_database()))
    assert risposta.status_code == 400, "Il giorno non può essere nel passato: lo controlla la rotta, quindi 400"
    assert risposta.json()["detail"] == "Il giorno è già passato"


def test_cucinata_ricetta_doppia():
    doppia = {**NUOVA, "ricette": [
        {"ricetta_id": 1, "prontezza": "alle", "ora": "20:00"},
        {"ricetta_id": 1, "prontezza": "entro_le", "ora": "21:00"},
    ]}
    risposta = client.post("/cucinata", json=doppia, headers=con_token(utente_nel_database()))
    assert risposta.status_code == 400, "La stessa ricetta due volte: 400"
    assert risposta.json()["detail"] == "Hai scelto la stessa ricetta due volte"


def test_cucinata_orario_non_a_15_minuti():
    storta = {**NUOVA, "ricette": [{"ricetta_id": 1, "prontezza": "alle", "ora": "20:10"}]}
    risposta = client.post("/cucinata", json=storta, headers=con_token(utente_nel_database()))
    assert risposta.status_code == 400, "Gli orari vanno a passi di 15 minuti: 20:10 no"
    assert risposta.json()["detail"] == "Gli orari vanno a passi di 15 minuti"


def test_cucinata_ricetta_che_non_esiste():
    sparita = {**NUOVA, "ricette": [{"ricetta_id": 999, "prontezza": "alle", "ora": "20:00"}]}
    risposta = client.post("/cucinata", json=sparita, headers=con_token(utente_nel_database()))
    assert risposta.status_code == 404, "La ricetta 999 non c'è: 404"
    assert risposta.json()["detail"] == "Ricetta non trovata"


# ------------------------------------------------------------ US10 · calcolo e salvataggio
def test_cucinata_nuova():
    marco_id = utente_nel_database()
    risposta = client.post("/cucinata", json=NUOVA, headers=con_token(marco_id))
    assert risposta.status_code == 201, "La cucinata è nuova: 201 nel decoratore"
    cucinata = risposta.json()
    assert cucinata["giorno"] == DOMANI
    assert cucinata["stato"] == "pianificata"
    assert cucinata["passo_corrente"] is None, "Il passo corrente c'è solo da quando si inizia"
    assert cucinata["piano"]["inizio"] == "16:37", "Nei test l'ottimizzatore è piano_finto: il piano è quello di esempio"

    righe = sql("SELECT piano FROM cucinate WHERE utente_id = %s", (marco_id,))
    assert len(righe) == 1, "La cucinata è nel database"
    assert righe[0]["piano"] == cucinata["piano"], "Il piano si salva intero: piano.model_dump()"
    scelte = sql("SELECT ricetta_id, prontezza, ora FROM cucinate_ricette WHERE cucinata_id = %s ORDER BY ricetta_id",
                 (cucinata["id"],))
    assert [(s["ricetta_id"], s["prontezza"], s["ora"]) for s in scelte] == \
        [(1, "alle", time(20, 0)), (2, "entro_le", time(20, 0))], "Le ricette scelte vanno in cucinate_ricette"


def test_cucinata_sostituisce_la_vecchia():
    anna_id = sql("SELECT id FROM utenti WHERE username = 'anna'")[0]["id"]
    risposta = client.post("/cucinata", json=NUOVA, headers=con_token(anna_id))
    assert risposta.status_code == 201
    righe = sql("SELECT giorno FROM cucinate WHERE utente_id = %s", (anna_id,))
    assert len(righe) == 1, "Una sola cucinata per utente: la nuova sostituisce la vecchia"
    assert str(righe[0]["giorno"]) == DOMANI
    assert len(sql("SELECT * FROM cucinate_ricette")) == 2, "Le 6 ricette della vecchia cucinata se ne vanno con lei"


def test_cucinata_il_problema_per_l_ottimizzatore():
    # una spia: si segna il problema che riceve, poi risponde come piano_finto
    problemi = []

    def spia(problema):
        problemi.append(problema)
        return piano_finto(problema)

    app.dependency_overrides[get_ottimizzatore] = lambda: spia
    client.post("/cucinata", json=NUOVA, headers=con_token(utente_nel_database()))
    assert len(problemi) == 1, "La rotta chiama l'ottimizzatore una volta"
    problema = problemi[0]
    assert [r.nome for r in problema.ricette] == ["Polenta", "Arrosto in padella"]
    assert [r.prontezza for r in problema.ricette] == ["alle", "entro_le"]
    arrosto = problema.ricette[1]
    assert len(arrosto.passaggi) == 17, "Tutti i passaggi della ricetta"
    primo = sql("SELECT descrizione FROM passaggi WHERE ricetta_id = 2 AND ordine = 1")[0]["descrizione"]
    assert arrosto.passaggi[0].descrizione == primo, "I passaggi vanno in ordine: order_by(PassaggioDB.ordine)"
    assert arrosto.passaggi[0].utensile == "pentolino", "All'ottimizzatore vanno i nomi degli utensili, non gli id"
    trita = arrosto.passaggi[1]
    assert trita.azione == "trita"
    assert trita.ingrediente == sql("SELECT nome FROM ingredienti WHERE id = 5")[0]["nome"], \
        "All'ottimizzatore vanno i nomi degli ingredienti, non gli id"
    utensili = {u["tipo"]: u["quantita"] for u in sql("SELECT tipo, quantita FROM utensili")}
    assert problema.utensili == utensili, "Gli utensili sono un dizionario {tipo: quantita}"
    assert problema.inizio_minimo == time(0, 0), "La cucinata è domani: si può iniziare da mezzanotte"


def test_cucinata_oggi_si_inizia_da_adesso():
    problemi = []

    def spia(problema):
        problemi.append(problema)
        return piano_finto(problema)

    app.dependency_overrides[get_ottimizzatore] = lambda: spia
    oggi = {**NUOVA, "giorno": str(date.today())}
    client.post("/cucinata", json=oggi, headers=con_token(utente_nel_database()))
    differenza = datetime.now() - datetime.combine(date.today(), problemi[0].inizio_minimo)
    assert timedelta(0) <= differenza < timedelta(minutes=1), "La cucinata è oggi: non si può iniziare prima di adesso"


# ------------------------------------------------------------ US10 · gli errori del calcolo
def la_cucinata_di_anna():
    anna_id = sql("SELECT id FROM utenti WHERE username = 'anna'")[0]["id"]
    cucinata = sql("SELECT id, giorno, piano FROM cucinate WHERE utente_id = %s", (anna_id,))
    ricette = sql("SELECT ricetta_id FROM cucinate_ricette ORDER BY ricetta_id")
    return anna_id, cucinata, ricette


def test_cucinata_piano_impossibile():
    anna_id, prima, ricette_prima = la_cucinata_di_anna()
    app.dependency_overrides[get_ottimizzatore] = lambda: piano_impossibile
    risposta = client.post("/cucinata", json=NUOVA, headers=con_token(anna_id))
    assert risposta.status_code == 400, "Piano impossibile: 400"
    assert risposta.json()["detail"] == PianoImpossibile.messaggio, "Il messaggio è quello dell'ottimizzatore"
    _, dopo, ricette_dopo = la_cucinata_di_anna()
    assert dopo == prima and ricette_dopo == ricette_prima, "Se il calcolo fallisce, la cucinata vecchia resta com'era"


def test_cucinata_tempo_scaduto():
    anna_id, prima, ricette_prima = la_cucinata_di_anna()
    app.dependency_overrides[get_ottimizzatore] = lambda: tempo_scaduto
    risposta = client.post("/cucinata", json=NUOVA, headers=con_token(anna_id))
    assert risposta.status_code == 503, "Tempo scaduto: 503, diverso dal piano impossibile"
    assert risposta.json()["detail"] == TempoScaduto.messaggio, "Il messaggio è quello dell'ottimizzatore"
    _, dopo, ricette_dopo = la_cucinata_di_anna()
    assert dopo == prima and ricette_dopo == ricette_prima, "Se il calcolo fallisce, la cucinata vecchia resta com'era"


# ------------------------------------------------------------ US26 · la mia cucinata
def test_la_mia_cucinata_senza_login():
    risposta = client.get("/cucinata")
    assert risposta.status_code == 401, "Senza token: 401. Nel def manca Depends(utente_corrente)?"


def test_la_mia_cucinata_non_c_e():
    risposta = client.get("/cucinata", headers=con_token(utente_nel_database()))
    assert risposta.status_code == 404, "Marco non ha ancora una cucinata: 404"
    assert risposta.json()["detail"] == "Non hai ancora una cucinata"


def test_la_mia_cucinata():
    anna_id, cucinata_nel_db, _ = la_cucinata_di_anna()
    risposta = client.get("/cucinata", headers=con_token(anna_id))
    assert risposta.status_code == 200
    cucinata = risposta.json()
    assert cucinata["giorno"] == "2026-12-06"
    assert cucinata["stato"] == "pianificata"
    assert cucinata["passo_corrente"] is None
    piano = Piano.model_validate(cucinata_nel_db[0]["piano"])
    assert cucinata["piano"] == piano.model_dump(), "Il piano è quello salvato, riletto con Piano.model_validate"


def test_la_mia_cucinata_e_solo_mia():
    anna_id, _, _ = la_cucinata_di_anna()
    client.post("/cucinata", json=NUOVA, headers=con_token(utente_nel_database()))
    risposta = client.get("/cucinata", headers=con_token(anna_id))
    assert risposta.json()["giorno"] == "2026-12-06", "Anna vede la sua cucinata, non quella di Marco: filtro sull'utente"


def test_la_mia_cucinata_il_piano_non_cambia():
    marco = con_token(utente_nel_database())
    nuova = client.post("/cucinata", json=NUOVA, headers=marco).json()
    riletta = client.get("/cucinata", headers=marco).json()
    assert riletta == nuova, "GET /cucinata restituisce la stessa cucinata e lo stesso piano del POST"


# ------------------------------------------------------------ US20 · iniziamo
def test_inizia_senza_login():
    risposta = client.post("/cucinata/inizia")
    assert risposta.status_code == 401, "Senza token: 401. Nel def manca Depends(utente_corrente)?"


def test_inizia():
    anna_id, _, _ = la_cucinata_di_anna()
    risposta = client.post("/cucinata/inizia", headers=con_token(anna_id))
    assert risposta.status_code == 200
    cucinata = risposta.json()
    assert cucinata["stato"] == "iniziata"
    assert cucinata["passo_corrente"] == 0, "Si parte dal primo passo del piano"
    assert sql("SELECT stato, passo_corrente FROM cucinate WHERE utente_id = %s", (anna_id,)) == \
        [{"stato": "iniziata", "passo_corrente": 0}], "Nel database la cucinata non è cambiata: c'è il db.commit()?"


def test_inizia_gia_iniziata():
    anna_id, _, _ = la_cucinata_di_anna()
    sql("UPDATE cucinate SET stato = 'iniziata', passo_corrente = 5 WHERE utente_id = %s", (anna_id,))
    risposta = client.post("/cucinata/inizia", headers=con_token(anna_id))
    assert risposta.status_code == 200
    assert risposta.json()["passo_corrente"] == 5, "Se è già iniziata, il passo non si azzera"
    assert sql("SELECT passo_corrente FROM cucinate WHERE utente_id = %s", (anna_id,)) == [{"passo_corrente": 5}]


# ------------------------------------------------------------ US21 e US25 · avanti e indietro
def anna_ha_iniziato():
    # la cucinata di esempio di anna, gia' iniziata al primo passo
    anna_id, cucinata, _ = la_cucinata_di_anna()
    sql("UPDATE cucinate SET stato = 'iniziata', passo_corrente = 0 WHERE utente_id = %s", (anna_id,))
    return anna_id, len(cucinata[0]["piano"]["passi"])


def test_passo_senza_login():
    risposta = client.patch("/cucinata/passo", json={"passo_corrente": 1})
    assert risposta.status_code == 401, "Senza token: 401. Nel def manca Depends(utente_corrente)?"


def test_passo_avanti_e_indietro():
    anna_id, _ = anna_ha_iniziato()
    anna = con_token(anna_id)
    risposta = client.patch("/cucinata/passo", json={"passo_corrente": 3}, headers=anna)
    assert risposta.status_code == 200
    assert risposta.json()["passo_corrente"] == 3
    assert sql("SELECT passo_corrente FROM cucinate WHERE utente_id = %s", (anna_id,)) == [{"passo_corrente": 3}], \
        "Nel database il passo non è cambiato: c'è il db.commit()?"
    risposta = client.patch("/cucinata/passo", json={"passo_corrente": 2}, headers=anna)
    assert risposta.json()["passo_corrente"] == 2, "Si può anche tornare indietro"
    assert client.get("/cucinata", headers=anna).json()["passo_corrente"] == 2, \
        "Riaprendo l'app ritrovo il passo salvato"


def test_passo_ultimo():
    anna_id, quanti = anna_ha_iniziato()
    risposta = client.patch("/cucinata/passo", json={"passo_corrente": quanti - 1}, headers=con_token(anna_id))
    assert risposta.status_code == 200, "L'ultimo passo è il numero di passi meno 1: si conta da 0"


def test_passo_oltre_l_ultimo():
    anna_id, quanti = anna_ha_iniziato()
    risposta = client.patch("/cucinata/passo", json={"passo_corrente": quanti}, headers=con_token(anna_id))
    assert risposta.status_code == 400, "Oltre l'ultimo passo: 400"
    assert risposta.json()["detail"] == "Questo passo non esiste"
    assert sql("SELECT passo_corrente FROM cucinate WHERE utente_id = %s", (anna_id,)) == [{"passo_corrente": 0}]


def test_passo_negativo():
    anna_id, _ = anna_ha_iniziato()
    risposta = client.patch("/cucinata/passo", json={"passo_corrente": -1}, headers=con_token(anna_id))
    assert risposta.status_code == 422, "Il passo non può essere negativo: Field(ge=0)"


def test_passo_cucinata_non_iniziata():
    anna_id, _, _ = la_cucinata_di_anna()
    risposta = client.patch("/cucinata/passo", json={"passo_corrente": 1}, headers=con_token(anna_id))
    assert risposta.status_code == 400, "La cucinata è ancora pianificata: prima si preme Iniziamo"
    assert risposta.json()["detail"] == "La cucinata non è ancora iniziata"


# ------------------------------------------------------------ US21 · fine
def test_fine_senza_login():
    risposta = client.post("/cucinata/fine")
    assert risposta.status_code == 401, "Senza token: 401. Nel def manca Depends(utente_corrente)?"


def test_fine():
    anna_id, quanti = anna_ha_iniziato()
    anna = con_token(anna_id)
    client.patch("/cucinata/passo", json={"passo_corrente": quanti - 1}, headers=anna)
    risposta = client.post("/cucinata/fine", headers=anna)
    assert risposta.status_code == 200
    assert risposta.json()["stato"] == "finita"
    assert risposta.json()["passo_corrente"] == quanti - 1, "Il passo resta quello dove ero"
    assert sql("SELECT stato FROM cucinate WHERE utente_id = %s", (anna_id,)) == [{"stato": "finita"}], \
        "Nel database la cucinata non è cambiata: c'è il db.commit()?"


def test_fine_cucinata_non_iniziata():
    anna_id, _, _ = la_cucinata_di_anna()
    risposta = client.post("/cucinata/fine", headers=con_token(anna_id))
    assert risposta.status_code == 400, "La cucinata è ancora pianificata: non può finire"
    assert risposta.json()["detail"] == "La cucinata non è ancora iniziata"
    assert sql("SELECT stato FROM cucinate WHERE utente_id = %s", (anna_id,)) == [{"stato": "pianificata"}]
