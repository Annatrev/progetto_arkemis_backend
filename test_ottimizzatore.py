"""Test dell'ottimizzatore: niente server, niente database.

    pytest test_ottimizzatore.py -v

Ogni piano calcolato passa da controlla_piano (verifica.py), che ricontrolla TUTTE le regole senza
usare il codice del modello. I test qui sotto aggiungono, regola per regola, i casi che devono essere
possibili o impossibili.

Dati: le ricette vere di db/ricette.json. I casi scritti a mano (funzione `passaggio`) rispettano le
regole dello schema: vedi la nota in ottimizzatore/README.md.
"""

import json
from datetime import time
from pathlib import Path

import pytest
from pydantic import ValidationError

from ottimizzatore import calcola_piano, parametri
from ottimizzatore.contratto import (
    ErroreOttimizzatore,
    PassaggioIn,
    Piano,
    PianoImpossibile,
    Problema,
    RicettaIn,
    TempoScaduto,
)
from ottimizzatore.finto import piano_finto
from ottimizzatore.verifica import controlla_piano

DATI = json.loads((Path(__file__).parent / "db" / "ricette.json").read_text(encoding="utf-8"))
RICETTE = {r["nome"]: r for r in DATI["ricette"]}
UTENSILI = {u["tipo"]: u["quantita"] for u in DATI["utensili"]}

DEMO = [
    ("Torta salata di zucca", "alle", "20:00"),
    ("Vellutata di zucca", "alle", "20:00"),
    ("Arrosto di vitello al forno", "alle", "20:30"),
    ("Patate al forno", "alle", "20:30"),
    ("Polenta", "alle", "20:30"),
    ("Torta rustica di mele", "entro_le", "20:00"),
]


# ---------------------------------------------------------------------------------------
# Come si costruiscono i problemi
# ---------------------------------------------------------------------------------------

def ora(testo: str) -> time:
    h, m = testo.split(":")
    return time(int(h), int(m))


def dal_seed(nome: str, prontezza: str, alle: str) -> RicettaIn:
    """Una ricetta di db/ricette.json, come la costruirebbe il backend dal DB."""
    passaggi = [PassaggioIn(**{k: v for k, v in p.items() if not k.startswith("_")})
                for p in RICETTE[nome]["passaggi"]]
    return RicettaIn(nome=nome, prontezza=prontezza, ora=ora(alle), passaggi=passaggi)


def passaggio(descrizione, durata, impegno, luogo, attesa=0, utensile=None, temperature=None):
    """Un passaggio scritto a mano (rispetta i CHECK dello schema: vedi README.md)."""
    tmin, tmax = temperature or (None, None)
    return PassaggioIn(descrizione=descrizione, durata_min=durata, impegno=impegno, luogo=luogo,
                       attesa_max_min=attesa, utensile=utensile,
                       temperatura_min=tmin, temperatura_max=tmax)


def a_mano(nome: str, alle: str, *passaggi: PassaggioIn, prontezza="alle") -> RicettaIn:
    return RicettaIn(nome=nome, prontezza=prontezza, ora=ora(alle), passaggi=list(passaggi))


def problema(*ricette, inizio="00:00", utensili=None) -> Problema:
    ricette = [dal_seed(*r) if isinstance(r, tuple) else r for r in ricette]
    return Problema(ricette=ricette, utensili=utensili or UTENSILI, inizio_minimo=ora(inizio))


def calcola_e_controlla(pb: Problema) -> Piano:
    """Calcola il piano e controlla che rispetti tutte le regole."""
    piano = calcola_piano(pb)
    assert controlla_piano(pb, piano) == []
    return piano


def passo(piano: Piano, descrizione: str, ricetta: str | None = None):
    return next(p for p in piano.passi if p.descrizione.startswith(descrizione)
                and (ricetta is None or ricetta in p.ricette))


# ---------------------------------------------------------------------------------------
# Contratto
# ---------------------------------------------------------------------------------------

def test_contratto_rifiuta_ricetta_doppia():
    with pytest.raises(ValidationError):
        problema(("Polenta", "alle", "20:30"), ("Polenta", "alle", "20:30"))


def test_contratto_rifiuta_utensile_mancante():
    with pytest.raises(ValidationError):
        problema(("Polenta", "alle", "20:30"), utensili={"padella": 3})


def test_piano_va_e_torna_dal_json():
    piano = calcola_piano(problema(("Polenta", "alle", "20:30")))
    assert Piano.model_validate(piano.model_dump(mode="json")) == piano


def test_errori_hanno_il_messaggio_per_l_utente():
    assert issubclass(PianoImpossibile, ErroreOttimizzatore)
    assert issubclass(TempoScaduto, ErroreOttimizzatore)
    assert PianoImpossibile().messaggio != TempoScaduto().messaggio


def test_piano_finto_ha_la_forma_giusta_ed_e_corretto():
    pb = problema(*DEMO)
    assert controlla_piano(pb, piano_finto(pb)) == []


# ---------------------------------------------------------------------------------------
# Cucinata di esempio e seed
# ---------------------------------------------------------------------------------------

def test_cucinata_di_esempio():
    piano = calcola_e_controlla(problema(*DEMO))
    ind = piano.indicatori
    assert ind.accorpamenti >= 1                       # la zucca
    assert len([p for p in piano.passi if p.descrizione.startswith("Accendi")]) >= 1
    if ind.ottimo:
        # Riferimento (01/12): 155 min di forno, 2 min risparmiati, inizio 16:37.
        inizio = int(piano.inizio[:2]) * 60 + int(piano.inizio[3:])
        assert 10 * ind.minuti_forno - 5 * ind.minuti_risparmiati - inizio == 10 * 155 - 5 * 2 - (16 * 60 + 37)


@pytest.mark.parametrize("nome", sorted(RICETTE))
def test_ogni_ricetta_del_seed_da_sola(nome):
    calcola_e_controlla(problema((nome, "alle", "20:00")))


@pytest.mark.parametrize("scelte", [
    [("Risotto allo zafferano", "alle", "13:00"), ("Petto di pollo in padella", "alle", "13:30"),
     ("Torta della nonna", "entro_le", "16:00")],
    [("Spaghetti alla carbonara", "alle", "13:00"), ("Gnocchi alla sorrentina", "alle", "20:00"),
     ("Riso alla cantonese", "entro_le", "19:00"), ("Torta salata di zucchine e ricotta", "alle", "20:00")],
    [("Arrosto in padella", "alle", "20:00"), ("Gnocchi di patate", "alle", "20:00"),
     ("Bavette al pesto", "alle", "13:00"), ("Pasta al pomodoro veloce", "alle", "13:30")],
])
def test_altre_cucinate(scelte):
    calcola_e_controlla(problema(*scelte))


# ---------------------------------------------------------------------------------------
# Ricette e orari
# ---------------------------------------------------------------------------------------

def test_inizia_il_piu_tardi_possibile():
    # Polenta: 15 + 3 + 50 + 2 = 70 minuti, pronta alle 20:30.
    piano = calcola_e_controlla(problema(("Polenta", "alle", "20:30")))
    assert (piano.inizio, piano.fine) == ("19:20", "20:30")


def test_inizio_minimo():
    calcola_e_controlla(problema(("Polenta", "alle", "20:30"), inizio="19:20"))
    with pytest.raises(PianoImpossibile):
        calcola_piano(problema(("Polenta", "alle", "20:30"), inizio="19:21"))


def test_inizio_minimo_con_i_secondi_si_arrotonda_al_minuto_dopo():
    pb = Problema(ricette=[dal_seed("Polenta", "alle", "20:30")], utensili=UTENSILI,
                  inizio_minimo=time(19, 20, 30))
    with pytest.raises(PianoImpossibile):
        calcola_piano(pb)


def test_alle_contro_entro_le():
    # Pentola grande ×1. La pasta al pesto deve essere pronta alle 20:30 in punto (attesa 0),
    # quindi usa la pentola fino alle 20:27. La polenta "alle" 20:30 deve finire dopo le 20:15
    # e userebbe la pentola nello stesso momento: impossibile. "Entro le" la può finire prima.
    pesto = ("Pasta al pesto veloce", "alle", "20:30")
    with pytest.raises(PianoImpossibile):
        calcola_piano(problema(("Polenta", "alle", "20:30"), pesto))
    calcola_e_controlla(problema(("Polenta", "entro_le", "20:30"), pesto))


# ---------------------------------------------------------------------------------------
# Mani
# ---------------------------------------------------------------------------------------

def test_due_esclusivi_non_si_sovrappongono():
    a = a_mano("A", "12:00", passaggio("Impasta A", 30, "esclusivo", "banco"))
    b = a_mano("B", "12:00", passaggio("Impasta B", 30, "esclusivo", "banco"))
    with pytest.raises(PianoImpossibile):
        calcola_piano(problema(a, b, inizio="11:00"))
    b_prima = a_mano("B", "11:30", passaggio("Impasta B", 30, "esclusivo", "banco"))
    calcola_e_controlla(problema(a, b_prima, inizio="11:00"))


def test_passo_breve_dentro_interrompibile_al_fornello():
    a = a_mano("A", "12:00", passaggio("Mescola", 30, "interrompibile", "fornello", utensile="pentolino"))
    b = a_mano("B", "11:50", passaggio("Gira", 2, "esclusivo", "banco"))
    piano = calcola_e_controlla(problema(a, b, inizio="11:30"))
    assert passo(piano, "Mescola").durata_min == 30              # al fornello non si allunga
    assert passo(piano, "Gira").inizio == "11:48"


def test_passo_breve_mai_dentro_un_esclusivo():
    a = a_mano("A", "12:00", passaggio("Mescola", 30, "esclusivo", "fornello", utensile="pentolino"))
    b = a_mano("B", "11:50", passaggio("Gira", 2, "esclusivo", "banco"))
    with pytest.raises(PianoImpossibile):
        calcola_piano(problema(a, b, inizio="11:00"))


def test_passo_breve_mai_dentro_un_altro_passo_breve():
    a = a_mano("A", "12:00", passaggio("Mescola", 3, "interrompibile", "banco"))
    b = a_mano("B", "12:00", passaggio("Gira", 2, "esclusivo", "banco"))
    with pytest.raises(PianoImpossibile):
        calcola_piano(problema(a, b, inizio="11:00"))


def test_ospitante_al_banco_si_allunga():
    a = a_mano("A", "12:00", passaggio("Impasta", 30, "interrompibile", "banco"))
    b = a_mano("B", "11:50", passaggio("Gira", 2, "esclusivo", "banco"))
    piano = calcola_e_controlla(problema(a, b, inizio="11:28"))
    assert passo(piano, "Impasta").durata_min == 32
    with pytest.raises(PianoImpossibile):              # 30 + 2 minuti non stanno dalle 11:29
        calcola_piano(problema(a, b, inizio="11:29"))


def test_al_fornello_15_minuti_tra_due_inserimenti():
    a = a_mano("A", "12:00", passaggio("Mescola", 30, "interrompibile", "fornello", utensile="pentolino"))
    b = a_mano("B", "11:40", passaggio("Gira B", 2, "esclusivo", "banco"))
    c_vicino = a_mano("C", "11:50", passaggio("Gira C", 2, "esclusivo", "banco"))     # 10 min dopo B
    c_lontano = a_mano("C", "11:55", passaggio("Gira C", 2, "esclusivo", "banco"))    # 15 min dopo B
    with pytest.raises(PianoImpossibile):
        calcola_piano(problema(a, b, c_vicino, inizio="11:30"))
    calcola_e_controlla(problema(a, b, c_lontano, inizio="11:30"))


def test_al_banco_inserimenti_senza_distanza():
    a = a_mano("A", "12:00", passaggio("Impasta", 30, "interrompibile", "banco"))
    b = a_mano("B", "11:40", passaggio("Gira B", 2, "esclusivo", "banco"))
    c = a_mano("C", "11:50", passaggio("Gira C", 2, "esclusivo", "banco"))
    piano = calcola_e_controlla(problema(a, b, c, inizio="11:26"))
    assert passo(piano, "Impasta").durata_min == 34


# ---------------------------------------------------------------------------------------
# Utensili e fuoco
# ---------------------------------------------------------------------------------------

def test_utensili_contati():
    # Le due paste vogliono la pentola grande negli stessi minuti (pomodoro fino alle 19:58,
    # pesto almeno dalle 19:47). Con due pentole grandi ci stanno.
    scelte = [("Pasta al pomodoro veloce", "alle", "20:00"), ("Pasta al pesto veloce", "alle", "20:15")]
    with pytest.raises(PianoImpossibile):
        calcola_piano(problema(*scelte))
    calcola_e_controlla(problema(*scelte, utensili={**UTENSILI, "pentola grande": 2}))


def test_massimo_quattro_fuochi():
    def sul_fuoco(nome):
        return a_mano(nome, "12:00", passaggio("Cuoci", 30, "passivo", "fornello", utensile="pentolino"))
    utensili = {"pentolino": 5}
    calcola_e_controlla(problema(*[sul_fuoco(n) for n in "ABCD"], inizio="11:00", utensili=utensili))
    with pytest.raises(PianoImpossibile):
        calcola_piano(problema(*[sul_fuoco(n) for n in "ABCDE"], inizio="11:00", utensili=utensili))


# ---------------------------------------------------------------------------------------
# Forno
# ---------------------------------------------------------------------------------------

def al_forno(nome, alle, durata, temperature, attesa_finale=0):
    return a_mano(nome, alle,
                  passaggio("Inforna", 2, "esclusivo", "banco"),
                  passaggio("Cuoci in forno", durata, "passivo", "forno", temperature=temperature),
                  passaggio("Sforna", 2, "esclusivo", "banco", attesa=attesa_finale))


def test_massimo_tre_teglie():
    # Sfornare tra 11:55 e 12:00: le cotture di 30 minuti stanno tutte insieme tra 11:28 e 11:53.
    teglie = [al_forno(n, "12:00", 30, (180, 200), attesa_finale=5) for n in "ABCD"]
    calcola_e_controlla(problema(*teglie[:3], inizio="10:00"))
    with pytest.raises(PianoImpossibile):
        calcola_piano(problema(*teglie, inizio="10:00"))


def test_una_sola_accensione_e_temperatura_della_sessione():
    piano = calcola_e_controlla(problema(("Arrosto di vitello al forno", "alle", "20:30"),
                                         ("Patate al forno", "alle", "20:30")))
    forno = [p for p in piano.passi if p.tipo == "forno"]
    assert [p.descrizione for p in forno] == ["Accendi il forno a 195 °C", "Spegni il forno"]   # 185-210 ∩ 180-220
    assert forno[0].durata_min == parametri.PRERISCALDAMENTO_SPENTO


def test_temperature_incompatibili_cambio_di_temperatura():
    # A (240-250 °C) si sforna alle 11:58; B (165-190 °C) si inforna alle 12:11.
    # Spegnere e riaccendere (15 min) non ci sta: il forno passa da 245 a 175 °C in 5 minuti.
    a = al_forno("A", "12:00", 30, (240, 250))
    b = al_forno("B", "12:45", 30, (165, 190))
    piano = calcola_e_controlla(problema(a, b, inizio="10:00"))
    forno = [p.descrizione for p in piano.passi if p.tipo == "forno"]
    assert forno == ["Accendi il forno a 245 °C", "Porta il forno a 175 °C", "Spegni il forno"]
    assert passo(piano, "Porta il forno").durata_min == parametri.PRERISCALDAMENTO_CAMBIO
    assert passo(piano, "Cuoci in forno", "A").temperatura == 245
    assert passo(piano, "Cuoci in forno", "B").temperatura == 175


def test_si_inforna_a_riscaldamento_finito():
    # Accensione non prima delle 11:00: forno pronto alle 11:15, quindi la cottura di 30 minuti
    # finisce non prima delle 11:47 (inforna 11:15-11:17).
    pb = problema(al_forno("A", "11:46", 30, (180, 200)), inizio="11:00")
    with pytest.raises(PianoImpossibile):
        calcola_piano(pb)
    calcola_e_controlla(problema(al_forno("A", "11:49", 30, (180, 200)), inizio="11:00"))


# ---------------------------------------------------------------------------------------
# Accorpamento
# ---------------------------------------------------------------------------------------

def test_accorpamento_di_quattro_ricette():
    scelte = [("Torta salata di zucca", "alle", "20:00"), ("Vellutata di zucca", "alle", "20:00"),
              ("Risotto alla zucca", "alle", "20:00"), ("Pasta zucca e salsiccia", "alle", "21:00")]
    piano = calcola_e_controlla(problema(*scelte))
    accorpati = {p.descrizione: p for p in piano.passi if p.tipo == "accorpato"}
    # pela: 5 + 8 + 5 + 5 = 23 min × 80% = 18,4 → 19 · taglia: 8 + 8 + 8 + 6 = 30 × 80% = 24
    assert accorpati["Pela zucca (4 ricette)"].durata_min == 19
    assert accorpati["Taglia zucca (4 ricette)"].durata_min == 24
    assert len(accorpati["Pela zucca (4 ricette)"].dettagli) == 4
    assert piano.indicatori.minuti_risparmiati == (23 - 19) + (30 - 24)


def test_accorpamento_si_puo_non_fare():
    # Le stesse due ricette ma a 10 ore di distanza: accorpare la zucca costringerebbe a iniziare
    # ore prima, e 1-2 minuti risparmiati non valgono tanto (pesi 5 e 1).
    piano = calcola_e_controlla(problema(("Torta salata di zucca", "alle", "10:00"),
                                         ("Vellutata di zucca", "alle", "20:00")))
    assert piano.indicatori.accorpamenti == 0


# ---------------------------------------------------------------------------------------
# Errori
# ---------------------------------------------------------------------------------------

def test_tempo_scaduto(monkeypatch):
    monkeypatch.setattr(parametri, "LIMITE_SECONDI", 0.001)
    with pytest.raises(TempoScaduto):
        calcola_piano(problema(*DEMO))


# ---------------------------------------------------------------------------------------
# Rigenera ottimizzatore/piano_esempio.json (il piano di piano_finto):  python test_ottimizzatore.py
# ---------------------------------------------------------------------------------------

if __name__ == "__main__":
    from ottimizzatore.finto import PIANO_ESEMPIO

    pb = problema(*DEMO)
    piano = calcola_piano(pb)
    assert controlla_piano(pb, piano) == []
    PIANO_ESEMPIO.write_text(piano.model_dump_json(indent=2) + "\n", encoding="utf-8")
    print(f"{PIANO_ESEMPIO}: {len(piano.passi)} passi, {piano.indicatori}")
