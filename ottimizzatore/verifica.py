"""Controlla che un Piano rispetti le regole di docs/OTTIMIZZATORE.md (sezione 2) per un Problema.

Serve ai test. È scritto APPOSTA senza usare modello.py né piano.py: legge solo il Piano finito,
come lo vedrebbe l'utente, e rifà i conti da capo. Così un errore nel modello non si nasconde
dietro lo stesso errore nel controllo.

    errori = controlla_piano(problema, piano)    # lista vuota = piano corretto
"""

import math
from fractions import Fraction
from itertools import combinations, pairwise

from . import parametri as par
from . import vincoli_cucina as cucina
from .contratto import PassaggioIn, PassoPiano, Piano, Problema


def _min(testo: str) -> int:
    h, m = testo.split(":")
    return int(h) * 60 + int(m)


def _si_sovrappongono(a: tuple[int, int], b: tuple[int, int]) -> bool:
    return max(a[0], b[0]) < min(a[1], b[1])


def _massimo_insieme(intervalli: list[tuple[int, int]]) -> int:
    """Quanti intervalli [inizio, fine) sono aperti nello stesso momento, al massimo."""
    eventi = sorted([(a, 1) for a, b in intervalli if b > a] + [(b, -1) for a, b in intervalli if b > a])
    aperti = massimo = 0
    for _, delta in eventi:            # a pari minuto la fine (-1) viene prima dell'inizio (+1)
        aperti += delta
        massimo = max(massimo, aperti)
    return massimo


class _Uso:
    """Un passaggio di una ricetta e il passo del piano che lo contiene."""

    def __init__(self, r: int, j: int, p: PassaggioIn, passo: PassoPiano):
        self.r, self.j, self.p, self.passo = r, j, p, passo
        self.inizio, self.fine = _min(passo.inizio), _min(passo.fine)


def controlla_piano(problema: Problema, piano: Piano) -> list[str]:
    errori: list[str] = []
    nomi = [r.nome for r in problema.ricette]
    t0 = problema.inizio_minimo
    t0 = t0.hour * 60 + t0.minute + (1 if t0.second or t0.microsecond else 0)

    # --- forma generale del piano -----------------------------------------------------
    for x in piano.passi:
        if _min(x.fine) - _min(x.inizio) != x.durata_min:
            errori.append(f"durata sbagliata: {x.descrizione} {x.inizio}-{x.fine} ({x.durata_min})")
        if _min(x.inizio) < t0:
            errori.append(f"Inizio: {x.descrizione} alle {x.inizio}, prima dell'orario minimo")
    chiave = [(x.inizio, x.impegno != "passivo", x.ricette[0]) for x in piano.passi]
    if chiave != sorted(chiave):
        errori.append("i passi non sono in ordine (inizio, prima i passivi, nome della ricetta)")
    if piano.inizio != min(x.inizio for x in piano.passi) or piano.fine != max(x.fine for x in piano.passi):
        errori.append("inizio o fine del piano non corrispondono ai passi")

    # --- ogni passaggio di ogni ricetta deve comparire una volta sola ------------------
    usi: list[list[_Uso]] = []
    presi: set[tuple[int, int]] = set()        # (posizione del passo nel piano, n-esimo dettaglio)
    for r, ricetta in enumerate(problema.ricette):
        lista = []
        for j, p in enumerate(ricetta.passaggi):
            trovato = None
            for n, x in enumerate(piano.passi):
                if x.tipo == "passaggio" and x.ricette == [ricetta.nome] and x.descrizione == p.descrizione:
                    if (n, 0) not in presi:
                        trovato = (n, 0)
                elif x.tipo == "accorpato":
                    for d, testo in enumerate(x.dettagli):
                        if testo == f"{ricetta.nome}: {p.descrizione}" and (n, d) not in presi:
                            trovato = (n, d)
                            break
                if trovato:
                    break
            if trovato is None:
                errori.append(f"manca nel piano: {ricetta.nome} · {p.descrizione}")
                return errori
            presi.add(trovato)
            lista.append(_Uso(r, j, p, piano.passi[trovato[0]]))
        usi.append(lista)
    contati = sum(1 for x in piano.passi if x.tipo == "passaggio") + \
        sum(len(x.dettagli) for x in piano.passi if x.tipo == "accorpato")
    if contati != len(presi):
        errori.append("nel piano ci sono passi che non vengono da nessuna ricetta")

    # --- Ricette e orari ---------------------------------------------------------------
    for r, lista in enumerate(usi):
        ricetta = problema.ricette[r]
        ora = ricetta.ora.hour * 60 + ricetta.ora.minute
        for a, b in pairwise(lista):
            if b.inizio < a.fine:
                errori.append(f"Ordine: {nomi[r]} · '{b.p.descrizione}' inizia prima della fine del precedente")
            if a.p.attesa_max_min is not None and b.inizio > a.fine + a.p.attesa_max_min:
                errori.append(f"Attesa: {nomi[r]} · '{b.p.descrizione}' inizia troppo tardi")
        ultimo = lista[-1]
        if ultimo.fine > ora:
            errori.append(f"Scadenza: {nomi[r]} finisce alle {ultimo.passo.fine}, dopo le {ricetta.ora:%H:%M}")
        if (ricetta.prontezza == "alle" and ultimo.p.attesa_max_min is not None
                and ultimo.fine < ora - ultimo.p.attesa_max_min):
            errori.append(f"Solo alle: {nomi[r]} è pronta troppo presto ({ultimo.passo.fine})")

    # --- Accorpamento ------------------------------------------------------------------
    riduzione = Fraction(str(par.RIDUZIONE_ACCORPAMENTO))
    risparmio = 0
    base_di: dict[int, int] = {}              # id del passo → durata senza ospiti
    breve_di: dict[int, bool] = {}            # id del passo → può fare da ospite
    ospitante_di: dict[int, bool] = {}        # id del passo → può ospitare
    ricette_di: dict[int, set[int]] = {}
    for lista in usi:
        for u in lista:
            base_di[id(u.passo)] = u.p.durata_min
            breve_di[id(u.passo)] = u.p.impegno != "passivo" and u.p.durata_min <= par.PASSO_BREVE_MAX
            ospitante_di[id(u.passo)] = u.p.impegno == "interrompibile" and u.p.durata_min > par.PASSO_BREVE_MAX
            ricette_di.setdefault(id(u.passo), set()).add(u.r)
    for x in piano.passi:
        if x.tipo != "accorpato":
            continue
        membri = [u for lista in usi for u in lista if u.passo is x]
        if len({u.r for u in membri}) != len(membri) or len(membri) < 2:
            errori.append(f"accorpamento non valido: {x.descrizione}")
        if len({(u.p.azione, u.p.ingrediente) for u in membri}) != 1 or membri[0].p.azione is None:
            errori.append(f"accorpamento con azioni o ingredienti diversi: {x.descrizione}")
        somma = sum(u.p.durata_min for u in membri)
        durata = math.ceil(somma * (1 - riduzione * len(membri)))
        risparmio += somma - durata
        base_di[id(x)] = durata
        breve_di[id(x)] = False
        impegni = {u.p.impegno for u in membri}
        ospitante_di[id(x)] = "esclusivo" not in impegni and impegni != {"passivo"} and durata > par.PASSO_BREVE_MAX
        attesa = "esclusivo" if "esclusivo" in impegni else ("interrompibile" if "interrompibile" in impegni else "passivo")
        if x.impegno != attesa or x.luogo != "banco":
            errori.append(f"accorpato con impegno o luogo sbagliato: {x.descrizione}")
    if piano.indicatori.minuti_risparmiati != risparmio:
        errori.append(f"minuti_risparmiati = {piano.indicatori.minuti_risparmiati}, dovrebbe essere {risparmio}")
    if piano.indicatori.accorpamenti != sum(1 for x in piano.passi if x.tipo == "accorpato"):
        errori.append("accorpamenti non corrisponde ai passi accorpati")

    # --- Mani ----------------------------------------------------------------------------
    mani = [x for x in piano.passi if x.tipo != "forno" and x.impegno != "passivo"]
    ospiti_di: dict[int, list[PassoPiano]] = {}
    for a, b in combinations(mani, 2):
        ia, ib = (_min(a.inizio), _min(a.fine)), (_min(b.inizio), _min(b.fine))
        if not _si_sovrappongono(ia, ib):
            continue
        for ospite, osp, io, ih in ((a, b, ia, ib), (b, a, ib, ia)):
            if (breve_di[id(ospite)] and ospitante_di[id(osp)]
                    and not ricette_di[id(ospite)] & ricette_di[id(osp)]
                    and ih[0] <= io[0] and io[1] <= ih[1]):
                ospiti_di.setdefault(id(osp), []).append(ospite)
                break
        else:
            errori.append(f"Mani: '{a.descrizione}' ({a.inizio}) e '{b.descrizione}' ({b.inizio}) si sovrappongono")
    for x in piano.passi:
        if x.tipo == "forno":
            continue
        ospiti = ospiti_di.get(id(x), [])
        allungo = 0
        if x.luogo == "fornello":
            inizi = sorted(_min(o.inizio) for o in ospiti)
            if any(b - a < par.DISTANZA_INSERIMENTI for a, b in pairwise(inizi)):
                errori.append(f"Mani: passi brevi troppo vicini dentro '{x.descrizione}'")
        else:
            allungo = sum(o.durata_min for o in ospiti)
        if x.durata_min != base_di[id(x)] + allungo:
            errori.append(f"Mani: '{x.descrizione}' dura {x.durata_min}, dovrebbe durare {base_di[id(x)] + allungo}")

    # --- Utensili e fuoco ----------------------------------------------------------------
    per_tipo: dict[str, list] = {}
    periodi = []
    for lista in usi:
        for tipo in {u.p.utensile for u in lista if u.p.utensile}:
            sequenza = [u for u in lista if u.p.utensile == tipo]
            per_tipo.setdefault(tipo, []).append((sequenza[0].inizio, sequenza[-1].fine))
            corrente = []
            for u in sequenza + [None]:
                if u is not None and u.p.luogo == "fornello":
                    corrente.append(u)
                    continue
                if corrente:
                    periodi.append((corrente[0].inizio, corrente[-1].fine))
                corrente = []
    for tipo, intervalli in per_tipo.items():
        if _massimo_insieme(intervalli) > problema.utensili[tipo]:
            errori.append(f"Utensili: troppe ricette usano '{tipo}' nello stesso momento")
    if _massimo_insieme(periodi) > cucina.FUOCHI:
        errori.append(f"Fuoco: più di {cucina.FUOCHI} pentole sul fuoco nello stesso momento")

    # --- Forno ---------------------------------------------------------------------------
    cotture = [u for lista in usi for u in lista if u.p.luogo == "forno"]
    if _massimo_insieme([(c.inizio, c.fine) for c in cotture]) > cucina.TEGLIE:
        errori.append(f"Forno: più di {cucina.TEGLIE} teglie nello stesso momento")
    eventi = [x for x in piano.passi if x.tipo == "forno"]
    sessioni = []                     # (accensione, pronto, fine, temperatura, è un cambio)
    aperta = None
    for x in eventi:
        if x.descrizione == "Spegni il forno":
            if aperta is None:
                errori.append("Forno: 'Spegni' senza accensione")
                continue
            sessioni.append((*aperta, _min(x.inizio)))
            aperta = None
        else:
            cambio = x.descrizione.startswith("Porta")
            if cambio:
                if aperta is None:
                    errori.append("Forno: cambio di temperatura a forno spento")
                    continue
                sessioni.append((*aperta, _min(x.inizio)))
            elif aperta is not None:
                errori.append("Forno: acceso due volte senza spegnerlo")
            elif sessioni and sessioni[-1][3] == _min(x.inizio):
                errori.append("Forno: riacceso nel minuto in cui si spegne (è un cambio di temperatura)")
            atteso = par.PRERISCALDAMENTO_CAMBIO if cambio else par.PRERISCALDAMENTO_SPENTO
            if x.durata_min != atteso:
                errori.append(f"Forno: '{x.descrizione}' dura {x.durata_min} invece di {atteso}")
            aperta = (_min(x.inizio), _min(x.fine), x.temperatura)
    if aperta is not None:
        errori.append("Forno: resta acceso alla fine")
    minuti_forno = 0
    for accensione, pronto, temperatura, fine in sessioni:
        minuti_forno += fine - accensione
        dentro = [c for c in cotture if accensione <= c.inizio and c.fine <= fine]
        if not dentro:
            errori.append(f"Forno: sessione vuota alle {accensione // 60:02d}:{accensione % 60:02d}")
            continue
        bassa = max(c.p.temperatura_min for c in dentro)
        alta = min(c.p.temperatura_max for c in dentro)
        attesa = (bassa + alta) // 2 // cucina.PASSO_TEMPERATURA * cucina.PASSO_TEMPERATURA
        if bassa > alta or temperatura != attesa:
            errori.append(f"Forno: temperatura {temperatura}, dovrebbe essere {attesa} (intervallo {bassa}-{alta})")
        for c in dentro:
            if c.passo.temperatura != temperatura:
                errori.append(f"Forno: {nomi[c.r]} riporta {c.passo.temperatura} °C invece di {temperatura}")
            if c.inizio < pronto:
                errori.append(f"Forno: {nomi[c.r]} entra prima della fine del riscaldamento")
            if c.j > 0 and usi[c.r][c.j - 1].inizio < pronto:
                errori.append(f"Forno: {nomi[c.r]} si inforna prima della fine del riscaldamento")
    for c in cotture:
        if not any(a <= c.inizio and c.fine <= f for a, _, _, f in sessioni):
            errori.append(f"Forno: la cottura di {nomi[c.r]} non sta tutta dentro una sessione")
    if piano.indicatori.minuti_forno != minuti_forno:
        errori.append(f"minuti_forno = {piano.indicatori.minuti_forno}, dovrebbe essere {minuti_forno}")

    return errori
