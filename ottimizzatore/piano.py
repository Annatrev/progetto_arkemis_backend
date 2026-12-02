"""Dalla soluzione di CP-SAT al Piano del contratto (docs/OTTIMIZZATORE.md, sezione 5.3).

Qui nascono i passi che non esistono in nessuna ricetta: gli accorpati e i passi del forno.
"""

from ortools.sat.python import cp_model

from . import vincoli_cucina as cucina
from .contratto import Indicatori, PassoPiano, Piano
from .modello import Modello


def orario(minuti: int) -> str:
    """Minuti da mezzanotte → "HH:MM"."""
    return f"{minuti // 60:02d}:{minuti % 60:02d}"


def temperatura_sessione(cotture) -> int:
    """Punto medio di [max delle minime, min delle massime], per difetto a multiplo di 5."""
    bassa = max(c.p.temperatura_min for c in cotture)
    alta = min(c.p.temperatura_max for c in cotture)
    passo = cucina.PASSO_TEMPERATURA
    return (bassa + alta) // 2 // passo * passo


def costruisci_piano(mod: Modello, sol: cp_model.CpSolver, ottimo: bool) -> Piano:
    nomi = [r.nome for r in mod.problema.ricette]
    passi: list[PassoPiano] = []

    def passo(inizio, fine, **campi):
        passi.append(PassoPiano(inizio=orario(inizio), fine=orario(fine), durata_min=fine - inizio, **campi))

    # Il forno: quali cotture stanno in quale sessione, e a che temperatura.
    sessioni = []
    for s in mod.sessioni:
        if sol.value(s.presente):
            cotture = [c for c in mod.cotture if sol.value(mod.assegna[c.i, s.k])]
            sessioni.append((s, cotture, temperatura_sessione(cotture)))
    temperatura_di = {c.i: t for _, cotture, t in sessioni for c in cotture}

    # I passaggi delle ricette: da soli o accorpati.
    scelti = [g for g in mod.gruppi if sol.value(g.scelto)]
    gruppo_di = {x.i: g for g in scelti for x in g.membri}
    for x in mod.passi:
        inizio, fine = sol.value(x.inizio), sol.value(x.fine)
        g = gruppo_di.get(x.i)
        if g is None:
            passo(inizio, fine, tipo="passaggio", descrizione=x.p.descrizione, ricette=[nomi[x.r]],
                  luogo=x.p.luogo, impegno=x.p.impegno, utensile=x.p.utensile,
                  temperatura=temperatura_di.get(x.i))
        elif g.capo is x:
            utensili = {m.p.utensile for m in g.membri}
            if g.esclusivo:
                impegno = "esclusivo"
            elif g.occupa_mani:
                impegno = "interrompibile"
            else:
                impegno = "passivo"
            passo(inizio, fine, tipo="accorpato",
                  descrizione=f"{x.p.azione.capitalize()} {x.p.ingrediente} ({len(g.membri)} ricette)",
                  dettagli=[f"{nomi[m.r]}: {m.p.descrizione}" for m in g.membri],
                  ricette=[nomi[m.r] for m in g.membri],
                  luogo="banco", impegno=impegno,
                  utensile=utensili.pop() if len(utensili) == 1 else None)
        # gli altri membri del gruppo sono già nel passo accorpato

    # I passi del forno: accendi o cambia temperatura all'inizio della sessione, spegni alla fine
    # (se la sessione dopo non comincia subito).
    for n, (s, cotture, t) in enumerate(sessioni):
        ricette = [nomi[c.r] for c in cotture]
        accensione, pronto, fine = sol.value(s.accensione), sol.value(s.pronto), sol.value(s.fine)
        testo = f"Porta il forno a {t} °C" if sol.value(s.cambio) else f"Accendi il forno a {t} °C"
        passo(accensione, pronto, tipo="forno", descrizione=testo, ricette=ricette,
              luogo="forno", impegno="passivo", temperatura=t)
        dopo = sessioni[n + 1][0] if n + 1 < len(sessioni) else None
        if dopo is None or not sol.value(dopo.cambio):
            passo(fine, fine, tipo="forno", descrizione="Spegni il forno", ricette=ricette,
                  luogo="forno", impegno="esclusivo")

    # Ordine: per inizio; a pari inizio prima i passivi; poi per nome della ricetta.
    passi.sort(key=lambda p: (p.inizio, p.impegno != "passivo", p.ricette[0], p.descrizione))

    indicatori = Indicatori(
        minuti_forno=sum(sol.value(s.fine) - sol.value(s.accensione) for s, _, _ in sessioni),
        minuti_risparmiati=sum(g.risparmio for g in scelti),
        accorpamenti=len(scelti),
        ottimo=ottimo,
    )
    return Piano(inizio=min(p.inizio for p in passi), fine=max(p.fine for p in passi),
                 indicatori=indicatori, passi=passi)
