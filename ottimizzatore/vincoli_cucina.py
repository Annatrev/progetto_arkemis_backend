"""La cucina: valori fissi. Regole e motivi: docs/OTTIMIZZATORE.md, sezione 4.

Gli utensili NON stanno qui: arrivano dal DB (tabella utensili) dentro il Problema.
"""

FUOCHI = 4               # periodi sul fuoco nello stesso momento
FORNI = 1                # il modello gestisce un forno solo
TEGLIE = 3               # cotture in forno nello stesso momento
PASSO_TEMPERATURA = 5    # le temperature del forno sono multipli di 5
FINE_GIORNATA = 1440     # minuti da mezzanotte: la cucinata non supera la mezzanotte
