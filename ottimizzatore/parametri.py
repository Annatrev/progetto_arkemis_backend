"""Le scelte dell'algoritmo: si possono cambiare. Regole e motivi: docs/OTTIMIZZATORE.md, sezione 4.

Tutti i tempi sono in minuti.
"""

PRERISCALDAMENTO_SPENTO = 15   # forno da spento alla temperatura della sessione
PRERISCALDAMENTO_CAMBIO = 5    # forno già acceso: cambio di temperatura (in salita o in discesa)
PASSO_BREVE_MAX = 3            # un passaggio non passivo che dura al massimo così è un "passo breve"
DISTANZA_INSERIMENTI = 15      # al fornello: minuti minimi tra l'inizio di due passi brevi nello stesso ospitante
RIDUZIONE_ACCORPAMENTO = 0.05  # per ricetta del gruppo: 2 ricette → 90%, 3 → 85%, 4 → 80%

# Obiettivo (tutto in minuti): PESO_FORNO × forno − PESO_ACCORPAMENTO × risparmiati − PESO_INIZIO × inizio
PESO_FORNO = 10
PESO_ACCORPAMENTO = 5
PESO_INIZIO = 1

LIMITE_SECONDI = 20            # tempo massimo di calcolo (per la demo forse 10: va misurato sul PC della demo)
