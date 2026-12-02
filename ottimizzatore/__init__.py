"""L'ottimizzatore: riceve un Problema e restituisce un Piano. Vedi README.md in questa cartella.

Il backend importa da qui solo:
    from ottimizzatore import calcola_piano            # quello vero (CP-SAT)
    from ottimizzatore.finto import piano_finto         # quello finto, per i test del backend
    from ottimizzatore.contratto import Problema, Piano, ErroreOttimizzatore, Ottimizzatore, ...
"""

from .calcolo import calcola_piano

__all__ = ["calcola_piano"]
