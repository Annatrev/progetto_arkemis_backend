"""calcola_piano: l'ottimizzatore vero (CP-SAT). Ha la forma `Ottimizzatore` del contratto.

    Problema ──► modello.py (variabili, vincoli, obiettivo) ──► CP-SAT ──► piano.py ──► Piano
                                                                   └──► PianoImpossibile / TempoScaduto
"""

from ortools.sat.python import cp_model

from . import parametri as par
from .contratto import Piano, PianoImpossibile, Problema, TempoScaduto
from .modello import Modello
from .piano import costruisci_piano


def calcola_piano(problema: Problema) -> Piano:
    """Restituisce il piano migliore che CP-SAT trova entro LIMITE_SECONDI.

    Solleva PianoImpossibile se è dimostrato che un piano non esiste,
    TempoScaduto se allo scadere del tempo non ha trovato niente (e non sa se esiste).
    """
    modello = Modello(problema)           # può già sollevare PianoImpossibile (casi evidenti)
    solutore = cp_model.CpSolver()
    solutore.parameters.max_time_in_seconds = par.LIMITE_SECONDI
    solutore.parameters.num_workers = 8
    stato = solutore.solve(modello.m)

    if stato == cp_model.INFEASIBLE:
        raise PianoImpossibile()
    if stato == cp_model.UNKNOWN:
        raise TempoScaduto()
    if stato not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        # MODEL_INVALID: un errore nel codice del modello, non un caso per l'utente.
        raise RuntimeError(f"modello non valido: {modello.m.validate()}")
    return costruisci_piano(modello, solutore, ottimo=stato == cp_model.OPTIMAL)
