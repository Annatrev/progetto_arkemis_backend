"""Il modello CP-SAT: traduce le regole di docs/OTTIMIZZATORE.md (sezioni 2 e 3) in variabili e vincoli.

Non risolve e non costruisce il piano: lo fa calcolo.py (che chiama questo file) con piano.py.
Ogni blocco qui sotto ha il nome della regola che traduce, come nella sezione 2.

Il tempo è in minuti interi da mezzanotte del giorno della cucinata.
"""

import math
from dataclasses import dataclass, field
from datetime import time
from fractions import Fraction
from itertools import combinations, pairwise

from ortools.sat.python import cp_model

from . import parametri as par
from . import vincoli_cucina as cucina
from .contratto import PassaggioIn, PianoImpossibile, Problema


def minuti(t: time, per_eccesso: bool = False) -> int:
    """Un orario in minuti da mezzanotte. Con per_eccesso, 16:37:20 diventa 16:38."""
    m = t.hour * 60 + t.minute
    if per_eccesso and (t.second or t.microsecond):
        m += 1
    return m


def durata_accorpata(durate: list[int]) -> int:
    """Somma delle durate × (1 − RIDUZIONE × n), arrotondata per eccesso al minuto."""
    riduzione = Fraction(str(par.RIDUZIONE_ACCORPAMENTO)) * len(durate)
    return math.ceil(sum(durate) * (1 - riduzione))


def e_breve(p: PassaggioIn) -> bool:
    """Passo breve: non passivo e dura al massimo PASSO_BREVE_MAX."""
    return p.impegno != "passivo" and p.durata_min <= par.PASSO_BREVE_MAX


# =====================================================================
# I pezzi del modello
# =====================================================================

@dataclass
class Passo:
    """Un passaggio di una ricetta, con le sue variabili."""

    i: int                      # posizione nella lista di tutti i passaggi
    r: int                      # indice della ricetta
    j: int                      # posizione nella ricetta
    p: PassaggioIn
    inizio: cp_model.IntVar = None
    durata: cp_model.IntVar = None
    fine: cp_model.IntVar = None
    da_solo: object = 1         # 1, oppure una BoolVar se il passo può essere accorpato
    gruppi: list = field(default_factory=list)   # gruppi possibili che lo contengono
    ospiti: list = field(default_factory=list)   # (ospite, BoolVar): passi brevi che può ospitare
    ospitato_in: list = field(default_factory=list)  # (ospitante, BoolVar)


@dataclass
class Gruppo:
    """Un accorpamento possibile: passaggi di ricette diverse con stessa azione e ingrediente."""

    membri: list[Passo]
    durata: int                 # durata accorpata (senza ospiti)
    scelto: cp_model.IntVar = None

    @property
    def capo(self) -> Passo:
        """Il membro che rappresenta il gruppo (il primo): occupa le mani e ospita."""
        return self.membri[0]

    @property
    def risparmio(self) -> int:
        return sum(m.p.durata_min for m in self.membri) - self.durata

    @property
    def ricette(self) -> set[int]:
        return {m.r for m in self.membri}

    @property
    def esclusivo(self) -> bool:
        return any(m.p.impegno == "esclusivo" for m in self.membri)

    @property
    def occupa_mani(self) -> bool:
        return any(m.p.impegno != "passivo" for m in self.membri)


@dataclass
class Sessione:
    """Una sessione del forno: temperatura fissa, comincia con il riscaldamento."""

    k: int
    presente: cp_model.IntVar
    accensione: cp_model.IntVar      # inizio del riscaldamento
    pronto: cp_model.IntVar          # fine del riscaldamento
    fine: cp_model.IntVar
    cambio: cp_model.IntVar          # True: inizia quando finisce la precedente (5 min invece di 15)


class Modello:
    """Costruisce il modello CP-SAT di un Problema. Dopo __init__ è pronto da risolvere."""

    def __init__(self, problema: Problema):
        self.problema = problema
        self.m = cp_model.CpModel()
        self.t0 = minuti(problema.inizio_minimo, per_eccesso=True)
        self.ore = [minuti(r.ora) for r in problema.ricette]
        self.orizzonte = max(self.ore)      # nessun passo finisce dopo l'ultimo orario
        if self.orizzonte > cucina.FINE_GIORNATA:
            raise ValueError("la cucinata supera la mezzanotte")
        if cucina.FORNI != 1:
            raise NotImplementedError("il modello gestisce un forno solo")

        self.passi: list[Passo] = []
        self.ricette: list[list[Passo]] = []
        for r, ricetta in enumerate(problema.ricette):
            lista = []
            for j, p in enumerate(ricetta.passaggi):
                passo = Passo(i=len(self.passi), r=r, j=j, p=p)
                self.passi.append(passo)
                lista.append(passo)
            self.ricette.append(lista)

        self.gruppi: list[Gruppo] = []
        self.sessioni: list[Sessione] = []
        self.cotture: list[Passo] = [x for x in self.passi if x.p.luogo == "forno"]
        self.assegna: dict[tuple[int, int], cp_model.IntVar] = {}   # (cottura.i, k) → BoolVar

        self._accorpamenti_possibili()
        self._finestre()
        if any(self.min_inizio[x.i] > self.max_fine[x.i] - self.durata_min[x.i]
               for x in self.passi):
            # Nemmeno da sola una ricetta ci sta tra l'orario minimo e il suo orario.
            raise PianoImpossibile()
        self._variabili()
        self._ricette_e_orari()
        self._accorpamento()
        self._passi_brevi()
        self._durate()
        self._mani()
        self._utensili()
        self._fuoco()
        self._forno()
        self._obiettivo()

    # -----------------------------------------------------------------
    # Preparazione (solo calcoli, niente variabili)
    # -----------------------------------------------------------------

    def _accorpamenti_possibili(self):
        """Tutti i gruppi possibili: per ogni (azione, ingrediente), ogni insieme di almeno
        2 passaggi di ricette diverse. Il solutore sceglie quali usare (anche nessuno)."""
        per_chiave: dict[tuple[str, str], list[Passo]] = {}
        for x in self.passi:
            if x.p.azione is not None:
                per_chiave.setdefault((x.p.azione, x.p.ingrediente), []).append(x)
        for candidati in per_chiave.values():
            for n in range(2, len(candidati) + 1):
                for membri in combinations(candidati, n):
                    if len({x.r for x in membri}) == n:      # ricette tutte diverse
                        g = Gruppo(list(membri), durata_accorpata([x.p.durata_min for x in membri]))
                        self.gruppi.append(g)
                        for x in membri:
                            x.gruppi.append(g)

    def _finestre(self):
        """Limiti sicuri per ogni passaggio (aiutano il solutore, non cambiano le soluzioni):
        non può iniziare prima della somma minima dei precedenti e deve lasciare spazio ai successivi."""
        self.durata_min = {}
        for x in self.passi:
            possibili = [x.p.durata_min] + [g.durata for g in x.gruppi]
            self.durata_min[x.i] = min(possibili)
        self.min_inizio, self.max_fine = {}, {}
        for r, lista in enumerate(self.ricette):
            t = self.t0
            for x in lista:
                self.min_inizio[x.i] = t
                t += self.durata_min[x.i]
            t = self.ore[r]
            for x in reversed(lista):
                self.max_fine[x.i] = t
                t -= self.durata_min[x.i]

    # -----------------------------------------------------------------
    # Variabili
    # -----------------------------------------------------------------

    def _variabili(self):
        m = self.m
        for g in self.gruppi:
            g.scelto = m.new_bool_var(f"gruppo_{[x.i for x in g.membri]}")
        for x in self.passi:
            x.inizio = m.new_int_var(self.min_inizio[x.i], self.max_fine[x.i], f"inizio_{x.i}")
            x.fine = m.new_int_var(self.min_inizio[x.i], self.max_fine[x.i], f"fine_{x.i}")
            if x.gruppi:
                x.da_solo = m.new_bool_var(f"da_solo_{x.i}")
                # Ogni passaggio sta in al massimo un gruppo.
                m.add(x.da_solo + sum(g.scelto for g in x.gruppi) == 1)
        self.inizio = m.new_int_var(self.t0, self.orizzonte, "inizio_piano")

    # -----------------------------------------------------------------
    # Regole: ricette e orari
    # -----------------------------------------------------------------

    def _ricette_e_orari(self):
        m = self.m
        for r, lista in enumerate(self.ricette):
            ricetta = self.problema.ricette[r]
            for a, b in pairwise(lista):
                m.add(b.inizio >= a.fine)                                  # Ordine
                if a.p.attesa_max_min is not None:
                    m.add(b.inizio <= a.fine + a.p.attesa_max_min)         # Attesa
            ultimo = lista[-1]
            m.add(ultimo.fine <= self.ore[r])                              # Scadenza
            if ricetta.prontezza == "alle" and ultimo.p.attesa_max_min is not None:
                m.add(ultimo.fine >= self.ore[r] - ultimo.p.attesa_max_min)  # Solo "alle"
        # Inizio: il dominio delle variabili parte già da t0. Qui l'orario di inizio del piano.
        for x in self.passi:
            m.add(self.inizio <= x.inizio)

    # -----------------------------------------------------------------
    # Regole: accorpamento
    # -----------------------------------------------------------------

    def _accorpamento(self):
        """I membri di un gruppo scelto iniziano e finiscono insieme al capo."""
        for g in self.gruppi:
            for x in g.membri[1:]:
                self.m.add(x.inizio == g.capo.inizio).only_enforce_if(g.scelto)
                self.m.add(x.fine == g.capo.fine).only_enforce_if(g.scelto)

    # -----------------------------------------------------------------
    # Regole: mani (passi brevi dentro un interrompibile)
    # -----------------------------------------------------------------

    def _passi_brevi(self):
        m = self.m
        brevi = [x for x in self.passi if e_breve(x.p)]
        for h in self.passi:
            ospita_da_solo = h.p.impegno == "interrompibile" and h.p.durata_min > par.PASSO_BREVE_MAX
            gruppi_capo = [g for g in h.gruppi if g.capo is h and not g.esclusivo
                           and g.durata > par.PASSO_BREVE_MAX]
            if not ospita_da_solo and not gruppi_capo:
                continue
            for o in brevi:
                if o.r == h.r or not self._finestre_si_toccano(o, h):
                    continue
                # Come può ospitare: da solo, oppure come capo di un gruppo che non contiene la
                # ricetta dell'ospite ("un'altra ricetta").
                modi = [g.scelto for g in gruppi_capo if o.r not in g.ricette]
                if ospita_da_solo:
                    modi.append(h.da_solo)
                if not modi:
                    continue
                x = m.new_bool_var(f"ospite_{o.i}_in_{h.i}")
                m.add(x <= sum(modi))
                m.add(x <= o.da_solo)                 # un passo accorpato non fa da ospite
                m.add(o.inizio >= h.inizio).only_enforce_if(x)
                m.add(o.fine <= h.fine).only_enforce_if(x)
                h.ospiti.append((o, x))
                o.ospitato_in.append((h, x))
        for o in brevi:
            if len(o.ospitato_in) > 1:
                m.add(sum(x for _, x in o.ospitato_in) <= 1)

    def _finestre_si_toccano(self, a: Passo, b: Passo) -> bool:
        return (self.min_inizio[a.i] < self.max_fine[b.i]
                and self.min_inizio[b.i] < self.max_fine[a.i])

    # -----------------------------------------------------------------
    # Durate (dipendono da accorpamenti e ospiti al banco)
    # -----------------------------------------------------------------

    def _durate(self):
        m = self.m
        for x in self.passi:
            # Ospitante al banco: si allunga della somma delle durate degli ospiti.
            allunga = 0
            if x.p.luogo == "banco":
                allunga = sum(o.p.durata_min * v for o, v in x.ospiti)
            if x.gruppi:
                # in un gruppo la durata segue il capo, che può allungarsi con i suoi ospiti
                massimo = self.orizzonte - self.t0
            else:
                massimo = x.p.durata_min + (sum(o.p.durata_min for o, _ in x.ospiti)
                                            if x.p.luogo == "banco" else 0)
            x.durata = m.new_int_var(self.durata_min[x.i], max(massimo, self.durata_min[x.i]),
                                     f"durata_{x.i}")
            m.add(x.fine == x.inizio + x.durata)
            if not x.gruppi:
                m.add(x.durata == x.p.durata_min + allunga)
                continue
            m.add(x.durata == x.p.durata_min + allunga).only_enforce_if(x.da_solo)
            for g in x.gruppi:
                if g.capo is x:
                    m.add(x.durata == g.durata + allunga).only_enforce_if(g.scelto)
                # per gli altri membri la durata segue dal capo (stesso inizio e stessa fine)

    # -----------------------------------------------------------------
    # Regole: mani (nessuna sovrapposizione)
    # -----------------------------------------------------------------

    def _mani(self):
        m = self.m
        intervalli = []
        for x in self.passi:
            # Quando occupa le mani: da solo e non ospitato (se non è passivo),
            # oppure come capo di un gruppo scelto che occupa le mani.
            parti = []
            if x.p.impegno != "passivo":
                ospitato = sum(v for _, v in x.ospitato_in)
                parti.append(x.da_solo - ospitato if x.ospitato_in else x.da_solo)
            parti += [g.scelto for g in x.gruppi if g.capo is x and g.occupa_mani]
            if not parti:
                continue
            espressione = sum(parti)
            if isinstance(espressione, int):          # sempre presente (passo mai accorpato né ospitato)
                if espressione:
                    intervalli.append(m.new_interval_var(x.inizio, x.durata, x.fine, f"mani_{x.i}"))
                continue
            presente = m.new_bool_var(f"mani_{x.i}")
            m.add(presente == espressione)
            intervalli.append(m.new_optional_interval_var(
                x.inizio, x.durata, x.fine, presente, f"mani_{x.i}"))
        m.add_no_overlap(intervalli)

        # Ospiti dello stesso ospitante: al banco non si sovrappongono;
        # al fornello tra un inizio e l'altro passano almeno DISTANZA_INSERIMENTI.
        for h in self.passi:
            if len(h.ospiti) < 2:
                continue
            ospiti = []
            for o, v in h.ospiti:
                if h.p.luogo == "fornello":
                    ospiti.append(m.new_optional_fixed_size_interval_var(
                        o.inizio, par.DISTANZA_INSERIMENTI, v, f"distanza_{o.i}_{h.i}"))
                else:
                    ospiti.append(m.new_optional_interval_var(
                        o.inizio, o.durata, o.fine, v, f"ospite_{o.i}_{h.i}"))
            m.add_no_overlap(ospiti)

    # -----------------------------------------------------------------
    # Regole: utensili
    # -----------------------------------------------------------------

    def _utensili(self):
        """Una ricetta occupa un utensile dal primo all'ultimo passaggio che lo usa."""
        m = self.m
        per_tipo: dict[str, list] = {}
        for lista in self.ricette:
            tipi = {x.p.utensile for x in lista if x.p.utensile}
            for tipo in tipi:
                usi = [x for x in lista if x.p.utensile == tipo]
                per_tipo.setdefault(tipo, []).append(self._intervallo(usi[0], usi[-1], f"utensile_{tipo}"))
        for tipo, intervalli in per_tipo.items():
            quanti = self.problema.utensili[tipo]
            if len(intervalli) > quanti:
                m.add_cumulative(intervalli, [1] * len(intervalli), quanti)

    # -----------------------------------------------------------------
    # Regole: fuoco
    # -----------------------------------------------------------------

    def _fuoco(self):
        """Periodi sul fuoco: per ogni ricetta e pentola, i passaggi al fornello consecutivi
        nella sequenza dei passaggi che usano quella pentola. Un passaggio al banco li separa."""
        periodi = []
        for lista in self.ricette:
            for tipo in {x.p.utensile for x in lista if x.p.utensile}:
                corrente: list[Passo] = []
                for x in [x for x in lista if x.p.utensile == tipo] + [None]:
                    if x is not None and x.p.luogo == "fornello":
                        corrente.append(x)
                        continue
                    if corrente:
                        periodi.append(self._intervallo(corrente[0], corrente[-1], f"fuoco_{tipo}"))
                    corrente = []
        if len(periodi) > cucina.FUOCHI:
            self.m.add_cumulative(periodi, [1] * len(periodi), cucina.FUOCHI)

    def _intervallo(self, primo: Passo, ultimo: Passo, nome: str):
        """Intervallo dall'inizio di `primo` alla fine di `ultimo` (stessa ricetta)."""
        lunghezza = self.m.new_int_var(0, self.orizzonte - self.t0, f"{nome}_{primo.i}_{ultimo.i}")
        return self.m.new_interval_var(primo.inizio, lunghezza, ultimo.fine, f"{nome}_{primo.i}")

    # -----------------------------------------------------------------
    # Regole: forno
    # -----------------------------------------------------------------

    def _forno(self):
        m = self.m
        self.minuti_forno = 0
        if not self.cotture:
            return
        precedente = {x.i: self.ricette[x.r][x.j - 1] for x in self.cotture if x.j > 0}

        # Al massimo una sessione per cottura. Le sessioni sono in ordine di tempo e quelle
        # non usate stanno in fondo.
        for k in range(len(self.cotture)):
            s = Sessione(
                k=k,
                presente=m.new_bool_var(f"sessione_{k}"),
                accensione=m.new_int_var(self.t0, self.orizzonte, f"accensione_{k}"),
                pronto=m.new_int_var(self.t0, self.orizzonte, f"pronto_{k}"),
                fine=m.new_int_var(self.t0, self.orizzonte, f"fine_sessione_{k}"),
                cambio=m.new_bool_var(f"cambio_{k}"),
            )
            spento = [s.presente, s.cambio.Not()]
            m.add(s.pronto == s.accensione + par.PRERISCALDAMENTO_SPENTO).only_enforce_if(spento)
            m.add(s.pronto == s.accensione + par.PRERISCALDAMENTO_CAMBIO).only_enforce_if(s.cambio)
            m.add(s.fine >= s.pronto).only_enforce_if(s.presente)
            m.add(s.fine == s.accensione).only_enforce_if(s.presente.Not())
            m.add_implication(s.cambio, s.presente)
            if k == 0:
                m.add(s.cambio == 0)
                m.add(self.inizio <= s.accensione).only_enforce_if(s.presente)   # Inizio
            else:
                prima = self.sessioni[-1]
                m.add_implication(s.presente, prima.presente)
                m.add(s.accensione >= prima.fine)
                m.add(s.accensione == prima.fine).only_enforce_if(s.cambio)
                m.add(s.accensione >= prima.fine + 1).only_enforce_if([s.presente, s.cambio.Not()])
            self.sessioni.append(s)

        for c in self.cotture:
            scelte = []
            for s in self.sessioni:
                y = m.new_bool_var(f"cottura_{c.i}_in_{s.k}")
                self.assegna[c.i, s.k] = y
                scelte.append(y)
                m.add_implication(y, s.presente)
                m.add(c.inizio >= s.pronto).only_enforce_if(y)
                m.add(c.fine <= s.fine).only_enforce_if(y)
                if c.i in precedente:                    # si inforna a riscaldamento finito
                    m.add(precedente[c.i].inizio >= s.pronto).only_enforce_if(y)
            m.add_exactly_one(scelte)
        for s in self.sessioni:
            m.add(sum(self.assegna[c.i, s.k] for c in self.cotture) >= 1).only_enforce_if(s.presente)

        # Temperature: in una sessione solo cotture con intervalli sovrapposti a due a due.
        for a, b in combinations(self.cotture, 2):
            if a.p.temperatura_min > b.p.temperatura_max or b.p.temperatura_min > a.p.temperatura_max:
                for s in self.sessioni:
                    m.add_bool_or([self.assegna[a.i, s.k].Not(), self.assegna[b.i, s.k].Not()])

        # Teglie: mai più di TEGLIE cotture nello stesso momento.
        if len(self.cotture) > cucina.TEGLIE:
            teglie = [m.new_interval_var(c.inizio, c.durata, c.fine, f"teglia_{c.i}") for c in self.cotture]
            m.add_cumulative(teglie, [1] * len(teglie), cucina.TEGLIE)

        self.minuti_forno = sum(s.fine - s.accensione for s in self.sessioni)

    # -----------------------------------------------------------------
    # Obiettivo
    # -----------------------------------------------------------------

    def _obiettivo(self):
        self.minuti_risparmiati = sum(g.risparmio * g.scelto for g in self.gruppi)
        self.m.minimize(par.PESO_FORNO * self.minuti_forno
                        - par.PESO_ACCORPAMENTO * self.minuti_risparmiati
                        - par.PESO_INIZIO * self.inizio)
