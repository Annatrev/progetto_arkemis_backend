"""Ottimizzatori FINTI per sviluppare e testare il backend senza CP-SAT (docs/OTTIMIZZATORE.md, 5.8).

Hanno la stessa forma di calcola_piano (`Ottimizzatore` del contratto), quindi entrano nella stessa
"presa". Nei test del backend:

    app.dependency_overrides[get_ottimizzatore] = lambda: piano_finto
    app.dependency_overrides[get_ottimizzatore] = lambda: piano_impossibile   # per provare l'errore

`piano_finto` ignora il problema e restituisce sempre il piano della cucinata di esempio
(piano_esempio.json, calcolato dall'ottimizzatore vero e controllato da verifica.py).
"""

from pathlib import Path

from .contratto import Piano, PianoImpossibile, Problema, TempoScaduto

PIANO_ESEMPIO = Path(__file__).with_name("piano_esempio.json")


def piano_finto(problema: Problema) -> Piano:
    return Piano.model_validate_json(PIANO_ESEMPIO.read_text(encoding="utf-8"))


def piano_impossibile(problema: Problema) -> Piano:
    raise PianoImpossibile()


def tempo_scaduto(problema: Problema) -> Piano:
    raise TempoScaduto()
