# OTTIMIZZATORE — cosa fa e con quali regole
> v0.5 · 02/12/2026 · **Fonte di verità per l'ottimizzatore.** Il codice è in `ottimizzatore/` (mappa dei file: sezione 6 e `ottimizzatore/README.md`).
> Le sezioni 6 e 7 sono **proposte già applicate nel codice, da confermare**: se le cambi, cambia anche il codice.

## Stato
- [x] 1. Perimetro: cosa riceve, cosa restituisce, cosa non fa
- [x] 2. Regole (vincoli)
- [x] 3. Obiettivo e pesi
- [x] 4. Vincoli fissi e parametri
- [x] 5. **Contratto** con il backend: input, piano, dove si salva, errori, limite di tempo (i codici HTTP si decidono con le API)
- [x] 6. **Struttura** della cartella `ottimizzatore/` e aggancio al backend · proposta applicata, da confermare
- [x] 7. **Lavoro in parallelo e test** · proposta applicata, da confermare
- [x] 8. **Codice** dell'ottimizzatore scritto e testato · spiegazione del funzionamento nella sezione 8 (50 test, demo: 155 min di forno, inizio 16:37, ottimo dimostrato)

## Indicazioni per chi scrive il codice
- Se cambi una regola: cambia questo documento, il blocco con lo stesso nome in `modello.py` **e** il controllo in `verifica.py`, poi aggiungi un test (passi in `ottimizzatore/README.md`).
- Ogni regola della sezione 2 ha almeno un test, più un test sulla cucinata di esempio.
- **Dati dei test**: usare ricette prese da `db/ricette.json`. Il contratto non ripete i controlli dello schema, quindi un caso scritto a mano va controllato contro le regole dello schema (elenco in `ottimizzatore/README.md`).
- Se una regola non basta per scrivere un vincolo, **chiedi**: non interpretare e non inventare valori.

---

## 1. Perimetro

**È una funzione.** Riceve un problema e restituisce un piano oppure un errore. Non importa niente dal backend (`database.py`, `modelli.py`, FastAPI, sicurezza): si sviluppa e si testa da sola con pytest, senza server e senza database. Il backend fa da adattatore: legge il DB, costruisce il problema, chiama l'ottimizzatore e salva il piano in `cucinate.piano`.

**Riceve**
- le ricette scelte, ognuna con prontezza (`alle` / `entro_le`) e ora;
- per ogni ricetta, i passaggi in ordine con: descrizione, durata, impegno, luogo, temperatura minima e massima, utensile, azione + ingrediente, attesa massima;
- gli utensili disponibili per tipo (dalla tabella `utensili`);
- l'**orario minimo di inizio**: adesso se la cucinata è oggi, mezzanotte altrimenti (lo calcola il backend).

**Restituisce**
- il piano **già pronto da salvare**: tutti i passi della cucinata in ordine di orario, quelli che l'utente vede uno alla volta mentre cucina. Comprende i passi accorpati e i passi del forno che genera l'ottimizzatore (accendi, cambia temperatura, spegni). Il piano contiene i testi, non gli id, così non dipende dal seed;
- oppure un errore. Forma esatta: sezione 5.

**Non fa**: non legge né scrive il DB, non sa chi è l'utente, non valida i dati inseriti dall'utente (Pydantic nel backend), non ricalcola durante la cucinata, non tocca le porzioni.

### Chi fa cosa

| Cosa | Backend | Ottimizzatore |
|---|:-:|:-:|
| Riceve le scelte dell'utente (giorno, ricette, "alle"/"entro le", ora) e le controlla (almeno una ricetta, niente doppie, orari a passi di 15 min, giorno non passato) | ✔ | |
| Legge dal DB ricette, passaggi, utensili, ingredienti | ✔ | |
| Calcola l'orario minimo di inizio (adesso se è oggi, altrimenti 00:00; fuso `Europe/Rome`) | ✔ | |
| Costruisce il `Problema` e chiama l'ottimizzatore | ✔ | |
| Conosce la cucina fissa (fuochi, forno, teglie) e i parametri (pesi, preriscaldamento, limite di tempo…) | | ✔ `vincoli_cucina.py`, `parametri.py` |
| Decide l'orario di ogni passaggio | | ✔ |
| Tiene conto di mani, utensili occupati nel tempo, fuochi e forno | | ✔ |
| Sceglie cosa accorpare e quali passi brevi fare dentro altri passaggi | | ✔ |
| Decide le sessioni del forno e ne calcola la temperatura | | ✔ |
| Crea i passi del forno (accendi, cambia temperatura, spegni) e i testi dei passi accorpati | | ✔ |
| Calcola gli indicatori (KPI) | | ✔ |
| Distingue "piano impossibile" da "tempo scaduto" | | ✔ |
| Trasforma l'errore in una risposta HTTP con il messaggio | ✔ | |
| Salva cucinata e piano in una transazione (la nuova sostituisce la vecchia) | ✔ | |
| Gestisce stato, passo corrente, avanti/indietro, ripresa | ✔ | |
| Login, token, ognuno vede solo la sua cucinata | ✔ | |

Al **frontend** restano: il messaggio di attesa durante il calcolo, il passo passo, il riquadro "In corso" (proposta, 5.7), lo schermo sempre acceso.

### Cosa restituisce l'ottimizzatore al backend
Un `Piano`, che il backend **non modifica** e salva intero in `cucinate.piano`:
- **`inizio`, `fine`** della cucinata;
- **`indicatori`** (i KPI): `minuti_forno`, `minuti_risparmiati`, `accorpamenti`, `ottimo` (se è dimostrato il piano migliore);
- **`passi`**: la lista che l'utente segue; per ogni passo `inizio`, `fine`, `durata_min`, `tipo`, `descrizione`, `dettagli`, `ricette`, `luogo`, `impegno`, `utensile`, `temperatura`.

Oppure un **errore**: `PianoImpossibile` o `TempoScaduto`, ognuno con il suo messaggio per l'utente.

---

## 2. Regole

Il tempo si conta in **minuti interi da mezzanotte** del giorno della cucinata (0–1440). Un passaggio ha un inizio e una fine; `fine = inizio + durata` (la durata cambia solo nei casi detti sotto).

### Ricette e orari
| Regola | |
|---|---|
| Ordine | Un passaggio inizia dopo la fine del precedente della stessa ricetta. |
| Attesa | Se il passaggio ha `attesa_max_min`, il successivo inizia entro `fine + attesa`. Vuota = senza limite. |
| Inizio | Nessun passo del piano (compresa l'accensione del forno) inizia prima dell'orario minimo. |
| Scadenza | L'ultimo passaggio di ogni ricetta finisce entro `ora` (vale per `alle` ed `entro_le`). |
| Solo `alle` | L'ultimo passaggio finisce non prima di `ora − attesa` dell'ultimo passaggio. Se l'ultimo passaggio non ha attesa, non c'è limite inferiore. |

### Mani
- **Esclusivo** e **interrompibile** occupano le mani; **passivo** no.
- Due passaggi che occupano le mani non si sovrappongono, con un'eccezione: i **passi brevi**.
- **Passo breve**: passaggio non passivo di durata ≤ `PASSO_BREVE_MAX` (3 min). Esempi: inforna, sforna, togli dal fuoco.
- Un passo breve può stare **dentro** un passaggio interrompibile **non breve** di un'altra ricetta (l'ospitante): inizia dopo l'inizio dell'ospitante e finisce prima della sua fine. Mai dentro un esclusivo, mai dentro un altro passo breve. Due ospiti dello stesso ospitante non si sovrappongono.
- **Ospitante al fornello**: la sua durata non cambia; tra l'inizio di un ospite e l'inizio del successivo passano almeno `DISTANZA_INSERIMENTI` (15 min).
- **Ospitante al banco**: ospiti senza limite di numero; la sua durata si allunga della somma delle durate degli ospiti.

### Utensili
- Una ricetta occupa un utensile dall'inizio del primo passaggio che lo usa alla fine dell'ultimo (qualunque luogo).
- Mai più ricette che occupano lo stesso tipo di utensile della sua `quantita`.

### Fuoco
- Per ogni ricetta e ogni pentola si guardano, in ordine, i passaggi che usano quella pentola.
- Passaggi al fornello **consecutivi in questa sequenza** formano un **periodo sul fuoco**: dall'inizio del primo alla fine dell'ultimo, anche se in mezzo la ricetta fa altri passaggi che non usano quella pentola.
- Un passaggio **al banco** con quella pentola chiude il periodo: la pentola ha lasciato il fuoco alla fine del passaggio al fornello precedente.
- Se **nessun passaggio successivo** della ricetta usa quella pentola, la pentola lascia il fuoco alla fine del suo ultimo passaggio al fornello. (Vale anche per i passaggi "Togli … dal fuoco".)
- Mai più di `FUOCHI` (4) periodi sul fuoco nello stesso momento.

### Forno
- Il forno lavora a **sessioni**: periodi a temperatura fissa. Ogni cottura sta tutta dentro una sessione.
- In una sessione stanno solo cotture con intervalli di temperatura sovrapposti a due a due (sulla retta questo basta perché esista una temperatura comune a tutte).
- **Temperatura della sessione** = punto medio di `[max delle minime, min delle massime]`, arrotondato per difetto a multiplo di 5. Si calcola **dopo** la soluzione: non è una variabile dell'ottimizzatore.
- Mai più di `TEGLIE` (3) cotture nello stesso momento.
- Ogni sessione comincia con un riscaldamento: `PRERISCALDAMENTO_SPENTO` (15 min) se il forno era spento, `PRERISCALDAMENTO_CAMBIO` (5 min) se la sessione inizia esattamente quando finisce la precedente (forno mai spento: cambio di temperatura, in salita o in discesa).
- Dentro una sessione il forno può restare acceso vuoto: quei minuti contano come forno acceso.
- La temperatura non cambia mentre c'è una teglia dentro (segue dalle sessioni).
- **Si inforna a riscaldamento finito**: il passaggio che precede la cottura (nel seed è sempre "Inforna") inizia dopo la fine del riscaldamento della sessione.
- Minuti di forno acceso = somma delle durate delle sessioni, riscaldamento compreso.

### Accorpamento
- Si possono accorpare passaggi di **ricette diverse** con stessa `azione` e stesso ingrediente (sono sempre al banco: lo garantisce lo schema), anche se le descrizioni sono diverse (es. zucca a cubetti per una ricetta e a strisce per l'altra). Ogni passaggio sta in al massimo un gruppo. L'ottimizzatore può scegliere di non accorpare.
- Durata del passaggio accorpato: `somma delle durate × (1 − RIDUZIONE_ACCORPAMENTO × n)`, con n = numero di ricette nel gruppo, **arrotondata per eccesso** al minuto. Con 5%: 2 ricette → 90%, 3 → 85%, 4 → 80% (nel seed il gruppo più grande ha 4 ricette: la zucca).
- I passaggi del gruppo iniziano e finiscono insieme; valgono ordine e attese di **ogni** ricetta del gruppo.
- Occupa le mani una volta sola. È un interrompibile al banco come gli altri: può ospitare passi brevi e si allunga. Se nel gruppo ci fossero impegni diversi, vale il più restrittivo (esclusivo).
- **Minuti risparmiati** = somma delle durate − durata accorpata (senza contare gli eventuali ospiti).

---

## 3. Obiettivo

Minimizzare:

```
PESO_FORNO × minuti di forno acceso
− PESO_ACCORPAMENTO × minuti risparmiati accorpando
− PESO_INIZIO × orario di inizio
```

- Tutti e tre i termini sono **in minuti**, così i pesi si confrontano direttamente.
- Orario di inizio = inizio del primo passo del piano, accensione del forno compresa (più tardi è meglio).
- Pesi per ora **fissi**: forno 10, accorpamento 5, inizio 1. Significa: 1 minuto di forno in meno vale come iniziare 10 minuti più tardi. Si rivedono dopo i test.

---

## 4. Vincoli fissi e parametri (dentro `ottimizzatore/`)

**`vincoli_cucina.py`** · la cucina, fissa:
| Nome | Valore |
|---|---|
| `FUOCHI` | 4 |
| `FORNI` | 1 |
| `TEGLIE` | 3 |
| `PASSO_TEMPERATURA` | 5 |
| `FINE_GIORNATA` | 1440 (la cucinata non supera la mezzanotte) |

**`parametri.py`** · scelte dell'algoritmo, si possono cambiare:
| Nome | Valore |
|---|---|
| `PRERISCALDAMENTO_SPENTO` | 15 min |
| `PRERISCALDAMENTO_CAMBIO` | 5 min |
| `PASSO_BREVE_MAX` | 3 min |
| `DISTANZA_INSERIMENTI` | 15 min |
| `RIDUZIONE_ACCORPAMENTO` | 0,05 per ricetta |
| `PESO_FORNO` / `PESO_ACCORPAMENTO` / `PESO_INIZIO` | 10 / 5 / 1 |
| `LIMITE_SECONDI` | 20 (per la demo forse 10: prima va misurato sul PC della demo) |

Gli utensili **non** stanno qui: arrivano dal DB.

---

## 5. Contratto (`ottimizzatore/contratto.py`)

> Qui ci sono le scelte e i motivi; il **codice** sta solo in `ottimizzatore/contratto.py`, per non avere due versioni da tenere allineate.

Il contratto è l'unico punto in cui backend e ottimizzatore si toccano: le classi di ciò che entra, le classi di ciò che esce, gli errori e la firma della funzione. Lo importano tutti e due. Con il contratto scritto, il backend può lavorare con un piano finto della stessa forma e l'ottimizzatore con i suoi test, senza aspettarsi.

```
calcola_piano(problema: Problema) -> Piano      # oppure solleva PianoImpossibile / TempoScaduto
```

### 5.1 Il percorso dei dati

```
 DB  ──(1) legge──►  BACKEND  ──(2) Problema──►  OTTIMIZZATORE
                        │                              │
                        ◄──────────(3) Piano───────────┘
                        │
                        ├─(4) salva il Piano in cucinate.piano (JSONB)
                        │
 FRONTEND ◄──(5) GET /cucinata: il Piano salvato
```
1. L'utente sceglie ricette e orari; il backend legge dal DB i passaggi di quelle ricette e gli utensili.
2. Con quei dati riempie il `Problema` e chiama `calcola_piano`.
3. L'ottimizzatore restituisce il `Piano` (o un errore).
4. Il backend salva il piano **intero, così com'è**, nella colonna `cucinate.piano`, nella stessa transazione che sostituisce la cucinata.
5. Da lì il frontend legge sempre il piano salvato: non si ricalcola (sarebbe lento e potrebbe uscire diverso).

### 5.2 Cosa entra: dalle tabelle alle classi
**Come sono nate le classi.** Per ogni regola della sezione 2 si guarda quali dati legge; resta fuori tutto quello che nessuna regola usa (quantità, porzioni, utente, giorno). Poi i dati si raggruppano su tre livelli: il passaggio, la ricetta, il problema intero. Al posto degli id ci vanno i **nomi** (dell'utensile, dell'ingrediente, della ricetta): all'ottimizzatore gli id non servono, il piano esce già leggibile e i test si scrivono con ricette finte senza DB.

| Campo | Da dove lo prende il backend |
|---|---|
| `PassaggioIn.descrizione`, `durata_min`, `impegno`, `luogo`, `temperatura_min`, `temperatura_max`, `azione`, `attesa_max_min` | `passaggi` (stesse colonne) |
| `PassaggioIn.utensile` | `utensili.tipo` (da `passaggi.utensile_id`) |
| `PassaggioIn.ingrediente` | `ingredienti.nome` (da `passaggi.ingrediente_id`) |
| ordine della lista `RicettaIn.passaggi` | `passaggi.ordine` (la lista è già ordinata) |
| `RicettaIn.nome` | `ricette.nome` |
| `RicettaIn.prontezza`, `ora` | `cucinate_ricette` (cioè il modulo compilato dall'utente) |
| `Problema.utensili` | tutta la tabella `utensili`: `{tipo: quantita}` |
| `Problema.inizio_minimo` | calcolato dal backend: adesso (fuso `Europe/Rome`) se la cucinata è oggi, altrimenti 00:00 |

Classi in `contratto.py`: `PassaggioIn` (una riga di `passaggi` con i nomi al posto degli id), `RicettaIn` (nome, prontezza, ora, passaggi in ordine), `Problema` (ricette, utensili, orario minimo).

**Controlli.** Il contratto **non ripete** le regole di coerenza dello schema (es. forno → temperature): stanno solo in `db/schema.sql`, così si cambiano in un posto solo. `Problema` controlla soltanto due cose che lo schema non può sapere: la stessa ricetta non compare due volte, e ogni utensile usato esiste tra quelli disponibili. Conseguenza per i test: vedi le indicazioni in cima e `ottimizzatore/README.md`.

Esempio (la polenta della cucinata di esempio):
```json
{"nome": "Polenta", "prontezza": "alle", "ora": "20:30",
 "passaggi": [
   {"descrizione": "Porta a bollore l'acqua con il sale grosso", "durata_min": 15,
    "impegno": "passivo", "luogo": "fornello", "utensile": "pentola grande", "attesa_max_min": 10},
   {"descrizione": "Versa la farina a pioggia mescolando con la frusta", "durata_min": 3,
    "impegno": "esclusivo", "luogo": "fornello", "utensile": "pentola grande", "attesa_max_min": 0},
   {"descrizione": "Cuoci a fuoco minimo mescolando, finché si stacca dai bordi", "durata_min": 50,
    "impegno": "interrompibile", "luogo": "fornello", "utensile": "pentola grande", "attesa_max_min": 0},
   {"descrizione": "Capovolgi la polenta sul tagliere", "durata_min": 2,
    "impegno": "esclusivo", "luogo": "banco", "attesa_max_min": 15}]}
```

### 5.3 Cosa esce: il piano
**Come è pensato.** Il piano serve a tre cose: il passo passo (un passo alla volta), il riepilogo (la lista intera con gli orari) e le simulazioni (gli indicatori). Quindi ha tre parti: il riassunto (inizio, fine), gli indicatori e la lista dei passi. Ogni passo risponde a cinque domande: quando, cosa faccio, per quale ricetta, dove e come, che tipo di passo è.

| Domanda | Campi del passo | Chi li usa |
|---|---|---|
| Quando? | `inizio`, `fine`, `durata_min` | passo passo, riepilogo, riquadro "In corso" |
| Cosa faccio? | `descrizione`, `dettagli` | passo passo |
| Per quale ricetta? | `ricette` (lista: un passo accorpato ne ha più di una) | passo passo, riepilogo |
| Dove e come? | `luogo`, `impegno`, `utensile`, `temperatura` | passo passo, riquadro "In corso" |
| Che tipo di passo? | `tipo` | frontend (icona, dettagli) e test |

**`tipo`**: non tutti i passi vengono da un passaggio del seed.
- `passaggio`: un passaggio di una ricetta, con il suo testo.
- `accorpato`: più passaggi uniti. `descrizione` = azione + ingrediente + numero di ricette (es. "Taglia zucca (2 ricette)"); `dettagli` = le descrizioni originali, una per ricetta (es. "Vellutata di zucca: Taglia 1 kg di polpa a cubetti"), perché le ricette possono volere tagli diversi.
- `forno`: passi creati dall'ottimizzatore, che non esistono in nessuna ricetta. `ricette` = le ricette che cuociono in quella sessione.
  - "Accendi il forno a 185 °C": passivo, durata `PRERISCALDAMENTO_SPENTO`;
  - "Porta il forno a 200 °C": passivo, durata `PRERISCALDAMENTO_CAMBIO`;
  - "Spegni il forno": durata 0, a fine sessione.

**Regole della lista**
- Ci sono **tutti** i passi, anche i passivi ("Cuoci in forno", "Lascia raffreddare"), all'orario in cui iniziano.
- Ordine: per `inizio`; a pari inizio prima i passivi, poi gli altri; a parità ancora, per nome della ricetta (così l'ordine non cambia da un calcolo all'altro).
- Le cotture in forno riportano in `temperatura` la temperatura della sessione.
- Gli orari sono testi "HH:MM".
- `passo_corrente` (in `cucinate`) è la posizione nella lista `passi`, da 0.

Classi in `contratto.py`: `PassoPiano`, `Indicatori`, `Piano`.

Esempio (un passo accorpato):
```json
{"inizio": "16:37", "fine": "20:30",
 "indicatori": {"minuti_forno": 155, "minuti_risparmiati": 2, "accorpamenti": 2, "ottimo": true},
 "passi": [
   {"inizio": "17:04", "fine": "17:19", "durata_min": 15, "tipo": "accorpato",
    "descrizione": "Taglia zucca (2 ricette)",
    "dettagli": ["Vellutata di zucca: Taglia 1 kg di polpa a cubetti",
                 "Torta salata di zucca: Taglia la zucca a cubetti di circa 2 cm"],
    "ricette": ["Vellutata di zucca", "Torta salata di zucca"],
    "luogo": "banco", "impegno": "interrompibile", "utensile": null, "temperatura": null}]}
```

### 5.4 Dove finisce il piano
- Nel DB in **una sola colonna**: `cucinate.piano` (JSONB), salvato con `piano.model_dump()`. Non ci sono tabelle per i passi: il piano si legge sempre intero e non si cerca mai dentro, quindi una tabella aggiungerebbe colonne e join senza vantaggi.
- Quando il backend lo rilegge, lo controlla con `Piano.model_validate(...)`: così la forma è garantita anche se il JSONB non ha vincoli.
- È una **fotografia**: se domani cambia il seed, il piano salvato resta com'era.

### 5.5 Errori
| Cosa succede in CP-SAT | Cosa fa l'ottimizzatore | Messaggio all'utente (proposta) |
|---|---|---|
| Dimostra che un piano non esiste (`INFEASIBLE`) | solleva `PianoImpossibile` | "Con questi orari le ricette non ci stanno: sposta un orario o togli una ricetta." |
| Non trova niente entro il limite (`UNKNOWN`) | solleva `TempoScaduto` | "Il calcolo ha richiesto troppo tempo: riprova o togli una ricetta." |
| Trova un piano ma non fa in tempo a dimostrare che è il migliore (`FEASIBLE`) | restituisce il piano con `ottimo: false` | nessuno |

- `PianoImpossibile` e `TempoScaduto` non vanno confusi: altrimenti si dice "impossibile" a un piano che esiste.
- Hanno una classe base comune, `ErroreOttimizzatore`, con il campo `messaggio` (il testo per l'utente): il backend intercetta la base e risponde con quel messaggio.
- Codici HTTP: **DA DECIDERE** con le API.
- Dati sbagliati nel seed (es. una cottura senza "Inforna" prima) sono errori di programmazione, non casi per l'utente: li intercettano i test sul seed.

### 5.6 Limite di tempo
`LIMITE_SECONDI = 20`. Misure sulla demo con il modello di prova (ambiente con 8 processori):

| Limite | Risultato |
|---|---|
| 5 s | piano peggiore: 163 min di forno, inizio 15:27 |
| 10 s | piano migliore (155 min, 16:37), non dimostrato |
| ~15–17 s | dimostrato il migliore |

Conseguenze: il frontend mostra un messaggio di attesa mentre calcola; nel backend la rotta che calcola va scritta con `def` (non `async def`), così FastAPI la esegue in un thread e il server non si blocca. Per la demo si può scendere a 10 s dopo averlo misurato sul PC della demo.

### 5.7 Come il frontend usa il piano (proposta, da confermare con il frontend)
Ogni passo ha inizio e fine, quindi il frontend ricava da solo cosa è **in corso** mentre sei su un passo: i passi precedenti non ancora finiti. Li mostra in un riquadro "In corso", distinguendoli con l'impegno:
- **passivo**: va da solo, finisce all'ora indicata ("Patate in forno fino alle 20:28"). L'azione che lo chiude (sforna, scola…) è un passo della lista con il suo orario;
- **interrompibile**: va ripreso dopo il passo breve ("Torna a mescolare la polenta, fino alle 20:16").

Non serve un campo in più nel contratto.

### 5.8 La firma: `Ottimizzatore`
Nel codice è una riga: `Ottimizzatore = Callable[[Problema], Piano]`. Non esegue niente: è un'etichetta che vuol dire "qualcosa che riceve un `Problema` e restituisce un `Piano` (o solleva uno dei due errori)".

Funziona come una **presa**: ci si può attaccare l'ottimizzatore **finto** (restituisce sempre lo stesso piano, per sviluppare e testare il backend senza CP-SAT) oppure quello **vero** (CP-SAT). Il backend è scritto per la presa, non per una delle due spine: riceve l'ottimizzatore come **dipendenza** di FastAPI, con lo stesso meccanismo di `get_db` nel corso. Passare dal finto al vero è una riga; nei test si sceglie quale usare con `app.dependency_overrides`.

---

## Ipotesi accettate (limiti noti dell'MVP)
Niente lavaggio degli utensili (una pentola è subito riusabile) · durata fissa anche se la temperatura del forno cambia nell'intervallo · durate fisse rispetto alle porzioni · nessun parallelismo dentro la ricetta · nessun avviso per sfornare · la cucinata non supera la mezzanotte · la temperatura del forno non cambia con teglie dentro.

---

## Verifica sulla cucinata di esempio (01/12, modello di prova)
Cucinata a portate: torta salata e vellutata alle 20:00, arrosto, patate e polenta alle 20:30, torta di mele entro le 20:00. Un modello di prova con queste regole (accorpamento solo a coppie, l'unico caso della demo; pesi 10/5/1) ha dato:
- **piano possibile**: inizio 16:37, forno acceso **155 min** in **una sola accensione** a 185° con tutte e 4 le cotture (mai più di 3 insieme), zucca accorpata (pela e taglia, 2 min risparmiati);
- **senza passi brevi** dentro gli interrompibili: **nessun piano**. Durante la polenta (19:26–20:16) si inforna, si guarnisce e si sforna: la demo si regge su questa regola;
- la distanza di 15 minuti tra due inserimenti costa: con il solo conteggio (versione scartata) il forno restava acceso 140 min.

Uso nei test: l'ottimizzatore vero deve trovare un piano per la demo, con 155 minuti di forno come riferimento (valore del modello di prova, da ricontrollare).

**Da correggere nel seed** (non è un problema dell'ottimizzatore): nel piano di prova la vellutata viene frullata più di un'ora prima di essere servita, perché le attese dei passaggi delle nocciole che vengono dopo sono lunghe (fino a 120 min).

---

## 6. Struttura della cartella (proposta applicata, da confermare)

Un file per compito, con il percorso dei dati da sinistra a destra:

```
Problema ──► calcolo.py ──► modello.py ──► CP-SAT ──► piano.py ──► Piano
                                                 └──► PianoImpossibile / TempoScaduto
```

| File | Compito |
|---|---|
| `contratto.py`, `vincoli_cucina.py`, `parametri.py` | già decisi (sezioni 4 e 5) |
| `__init__.py` | espone `calcola_piano`: il backend scrive `from ottimizzatore import calcola_piano` |
| `calcolo.py` | `calcola_piano(problema) -> Piano`: costruisce il modello, chiama CP-SAT con `LIMITE_SECONDI`, trasforma lo stato in piano o errore (tabella 5.5) |
| `modello.py` | il modello CP-SAT: un blocco per ogni regola della sezione 2, con lo stesso nome, e l'obiettivo della sezione 3 |
| `piano.py` | dalla soluzione al `Piano`: passi accorpati, passi del forno, temperatura delle sessioni, ordine della lista, indicatori |
| `verifica.py` | `controlla_piano(problema, piano)`: rifà tutti i controlli sul piano finito, senza usare `modello.py` (sezione 7) |
| `finto.py` + `piano_esempio.json` | gli ottimizzatori finti per il backend (sezione 7) |
| `README.md` | mappa dei file, come lo usa il backend, nota sui dati dei test |

**Aggancio al backend.** Come in 5.8: una dipendenza `get_ottimizzatore()` che restituisce `calcola_piano`; la rotta la riceve con `Depends`, è scritta con `def` e intercetta `ErroreOttimizzatore`. Esempio in `ottimizzatore/README.md`. Il backend importa `contratto.py`, `calcola_piano` (da `ottimizzatore`) e, nei test, `finto.py`: nient'altro.

**Scelte nel codice da conoscere** (nessuna cambia le regole):
- Gli accorpamenti possibili si elencano tutti (ogni insieme di almeno 2 ricette con stessa azione e ingrediente) e il solutore sceglie. Il primo membro del gruppo (il "capo") occupa le mani e ospita i passi brevi; gli altri lo seguono.
- Un passo accorpato non fa mai da ospite dentro un altro passaggio.
- Al massimo una sessione del forno per cottura; le sessioni sono in ordine di tempo.
- L'orario minimo con i secondi si arrotonda al minuto dopo (16:37:20 → 16:38).
- "Spegni il forno" ha impegno `esclusivo` (è un gesto, dura 0 minuti): **da confermare**, il contratto non lo diceva.
- `num_workers = 8` (processori usati da CP-SAT).

## 7. Lavoro in parallelo e test (proposta applicata, da confermare)

**Il backend non aspetta l'ottimizzatore.** `ottimizzatore/finto.py` ha tre funzioni con la stessa firma di `calcola_piano`:
- `piano_finto`: restituisce subito il piano della cucinata di esempio (`piano_esempio.json`, calcolato dall'ottimizzatore vero e verificato);
- `piano_impossibile` e `tempo_scaduto`: sollevano l'errore, per provare le risposte di errore delle API.

Nei test del backend si attaccano con `app.dependency_overrides[get_ottimizzatore] = lambda: piano_finto`: così i test delle API restano veloci (niente 10–20 s di calcolo).

**Come si verifica che un piano rispetti le regole.** `verifica.controlla_piano(problema, piano)` restituisce l'elenco delle regole violate (vuoto = corretto). Legge il piano come lo vede l'utente (orari in testo, descrizioni, dettagli degli accorpati) e rifà i conti da capo, senza usare il codice del modello: se il modello sbaglia una regola, il controllo non sbaglia nello stesso modo. Provato anche al contrario: su un piano corretto rotto apposta (orario spostato, forno acceso dopo, temperatura sbagliata, indicatore falso) trova l'errore.

**I test** (`test_ottimizzatore.py`, nella cartella principale come gli altri `test_*.py`, senza database):
- ogni piano calcolato passa da `controlla_piano`;
- per ogni regola, un caso possibile e uno impossibile (mani, passi brevi al fornello e al banco, distanza di 15 minuti, utensili, 4 fuochi, 3 teglie, riscaldamento, cambio di temperatura, una sola accensione, accorpamento a 4, "alle" contro "entro le", orario minimo);
- la cucinata di esempio; ogni ricetta del seed da sola; tre cucinate miste;
- contratto (ricetta doppia, utensile mancante, piano che va e torna dal JSON), piano finto, tempo scaduto.

Durata: circa 10 secondi in tutto (la demo da sola 8–11 s su 2 processori). Il piano di esempio si rigenera con `python test_ottimizzatore.py`.

## 8. Come funziona l'algoritmo (spiegazione)

> Per capire il codice senza leggerlo riga per riga. I nomi tra parentesi sono quelli usati nel codice.

### 8.1 L'idea: non si costruisce il piano a mano, si descrive il problema
L'ottimizzatore **non** decide gli orari con una serie di "se… allora…". **Descrive** il problema a un solutore, CP-SAT di OR-Tools:
- le **incognite** (variabili): a che ora inizia e finisce ogni passaggio, quali gruppi accorpare, quali passi brevi fare dentro altri, quante sessioni del forno accendere;
- le **regole** (vincoli): una per ogni regola della sezione 2;
- **cosa vuol dire "meglio"** (obiettivo): la formula della sezione 3.

Poi CP-SAT cerca da solo i valori delle incognite che rispettano tutte le regole e hanno il punteggio migliore.

### 8.2 Le tre fasi e i file

```mermaid
flowchart LR
    BE([Backend]) -- Problema --> C[calcolo.py<br/>calcola_piano]
    C -- "1. traduce le regole" --> M[modello.py<br/>variabili, vincoli, obiettivo]
    M --> S{{"2. CP-SAT cerca<br/>entro 20 s"}}
    S -- soluzione --> P["3. piano.py<br/>passi, forno, KPI"]
    P -- Piano --> BE
    S -- "impossibile / tempo scaduto" --> E([PianoImpossibile / TempoScaduto])
    E --> BE
    K[contratto.py] -.-> C
    V[vincoli_cucina.py<br/>parametri.py] -.-> M
    P -.-> T[verifica.py<br/>solo nei test]
```

| Fase | File | Cosa fa |
|---|---|---|
| 1. Traduzione delle regole | `modello.py` | crea le incognite, scrive un blocco di vincoli per ogni regola e l'obiettivo |
| 2. Ricerca | `calcolo.py` | lancia CP-SAT con il limite di tempo e legge lo stato della risposta |
| 3. Traduzione all'indietro | `piano.py` | trasforma gli orari trovati nella lista di passi che vede l'utente |

| File | Ruolo | Lo usa |
|---|---|---|
| `__init__.py` | permette di scrivere `from ottimizzatore import calcola_piano` | backend |
| `contratto.py` | forma di `Problema` (entra), `Piano` (esce) ed errori | tutti |
| `calcolo.py` | `calcola_piano`: modello → CP-SAT → piano o errore | backend |
| `modello.py` | fase 1 | `calcolo.py` |
| `piano.py` | fase 3 | `calcolo.py` |
| `vincoli_cucina.py` · `parametri.py` | i numeri: fuochi, teglie · pesi, tempi, limite | `modello.py`, `piano.py`, `verifica.py` |
| `verifica.py` | ricontrolla il piano finito, senza usare `modello.py` | test |
| `finto.py` + `piano_esempio.json` | piano finto ed errori finti per i test del backend | test del backend |
| `test_ottimizzatore.py` (cartella principale) | 50 test; ogni piano passa da `verifica.py` | pytest |

### 8.3 Fase 1: dalle regole ai vincoli (`modello.py`)

**Esempio con la polenta da sola, "alle" 20:30.** Ha 4 passaggi: bollore 15 min (attesa 10), versa la farina 3 (attesa 0), cuoci 50 (attesa 0), capovolgi 2 (attesa 15).
- Per ogni passaggio tre incognite: `inizio`, `durata`, `fine`, con `fine = inizio + durata`. All'inizio CP-SAT sa solo che stanno tra l'orario minimo e le 20:30.
- **Ordine**: la farina inizia dopo la fine del bollore.
- **Attesa**: la farina inizia entro 10 minuti dalla fine del bollore.
- **Scadenza**: il capovolgi finisce entro le 20:30.
- **Solo "alle"**: il capovolgi finisce non prima delle 20:15 (20:30 − 15).
- Obiettivo: iniziare il più tardi possibile → bollore alle **19:20**, fine alle **20:30** (c'è un test che lo controlla).

**Il trucco che si usa ovunque: la variabile sì/no.** Quando c'è una scelta (accorpo o no? questo passo breve lo faccio dentro quell'altro? questa cottura va in quella sessione?), si crea una variabile che vale sì o no. Alcuni vincoli valgono **solo se** la variabile vale sì (`only_enforce_if`). CP-SAT decide il valore come per le altre incognite.

**Due vincoli già pronti in CP-SAT** fanno gran parte del lavoro:
- `add_no_overlap`: questi intervalli di tempo non si sovrappongono (le mani);
- `add_cumulative`: in ogni momento non ci sono più di N intervalli aperti (utensili, fuochi, teglie).

| Regola (sezione 2) | Blocco in `modello.py` | Come diventa un vincolo |
|---|---|---|
| Ordine, attesa, scadenza, "alle", inizio | `_ricette_e_orari` | disuguaglianze tra inizio e fine dei passaggi; l'orario minimo è il valore più basso che le incognite possono avere |
| Mani | `_mani` | ogni esclusivo e interrompibile è un intervallo; `add_no_overlap` su tutti |
| Passi brevi dentro un interrompibile | `_passi_brevi` | sì/no `ospite_in` per ogni coppia possibile (ospite, ospitante). Se sì: l'ospite sta dentro l'ospitante e il suo intervallo delle mani si spegne |
| Ospitante al fornello | `_mani` | gli ospiti dello stesso ospitante partono a 15 minuti di distanza (intervalli finti da 15 min che non si sovrappongono) |
| Ospitante al banco | `_durate` | durata = durata base + minuti degli ospiti |
| Utensili | `_utensili` | per ogni ricetta e tipo di utensile, un intervallo dal primo all'ultimo passaggio che lo usa; `add_cumulative` con la quantità disponibile |
| Fuoco | `_fuoco` | ogni periodo sul fuoco è un intervallo; `add_cumulative` con 4 |
| Accorpamento | `_accorpamenti_possibili`, `_accorpamento`, `_durate` | vedi 8.4 |
| Forno | `_forno` | vedi 8.5 |
| Obiettivo | `_obiettivo` | `10 × forno − 5 × risparmiati − inizio`, da minimizzare |

Prima di creare le variabili, `_finestre` calcola per ogni passaggio quando può iniziare al più presto e finire al più tardi (sommando le durate minime prima e dopo). Questi limiti non cambiano le soluzioni ma fanno lavorare CP-SAT più in fretta. Se una ricetta da sola non ci sta, il piano è impossibile subito, senza lanciare la ricerca.

### 8.4 Accorpamento
1. Il codice **elenca tutti i gruppi possibili**: passaggi con la stessa azione e lo stesso ingrediente, ogni combinazione di almeno 2 ricette diverse. Con 2 ricette di zucca c'è 1 gruppo per "pela zucca"; con 4 ricette ce ne sono 11.
2. Per ogni gruppo un sì/no ("lo accorpo"). Ogni passaggio sta da solo oppure in esattamente un gruppo scelto.
3. Se il gruppo è scelto: tutti i membri iniziano e finiscono insieme, e la durata è quella accorpata (es. pela zucca per 2 ricette: 5 + 8 = 13 × 90% = 11,7 → **12**).
4. Il primo membro del gruppo è il **capo**: è l'unico che occupa le mani e l'unico che può ospitare passi brevi. Gli altri lo seguono. Così le mani non si contano due volte.
5. Ordine e attese di ogni ricetta restano validi: se due ricette sono lontane nel tempo, accorpare costringerebbe a iniziare molto prima e il solutore sceglie di non farlo.
6. I minuti risparmiati entrano nell'obiettivo con peso 5.

### 8.5 Forno: le sessioni
- Non si sa in anticipo quante accensioni serviranno, quindi si creano **tante sessioni quante sono le cotture**, ognuna con un sì/no "esiste". Quelle non usate restano spente e stanno in fondo; quelle usate sono in ordine di tempo.
- Ogni sessione ha: `accensione`, `pronto` (fine del riscaldamento), `fine`, e un sì/no `cambio`. Riscaldamento di 15 min se il forno era spento, 5 se la sessione comincia esattamente quando finisce la precedente.
- Ogni cottura va in **esattamente una** sessione (sì/no per ogni coppia cottura–sessione). Se assegnata: entra dopo `pronto`, esce prima di `fine`, e anche "Inforna" inizia dopo `pronto`.
- **Temperature**: due cotture con intervalli che non si toccano (es. grill 240–250 e torta 165–190) non possono stare nella stessa sessione. La temperatura vera **non** è un'incognita: la calcola `piano.py` dopo, come punto medio dell'intervallo comune arrotondato a multiplo di 5. Così il modello resta più semplice e veloce.
- **Teglie**: `add_cumulative` sulle cotture, al massimo 3.
- **Minuti di forno** = somma delle durate delle sessioni; entrano nell'obiettivo con peso 10.

### 8.6 Fase 2: la ricerca (`calcolo.py`)
CP-SAT trova presto un piano valido, poi ne cerca di migliori e intanto prova a dimostrare che non si può fare meglio. Si ferma quando lo dimostra o allo scadere di `LIMITE_SECONDI`. Usa 8 processi in parallelo, per questo due calcoli possono dare piani diversi ma con lo stesso punteggio.

| Risposta di CP-SAT | Cosa fa `calcolo.py` |
|---|---|
| `OPTIMAL`: piano migliore, dimostrato | restituisce il piano con `ottimo: true` |
| `FEASIBLE`: piano trovato, non dimostrato il migliore | restituisce il piano con `ottimo: false` |
| `INFEASIBLE`: dimostrato che non esiste | solleva `PianoImpossibile` |
| `UNKNOWN`: niente trovato in tempo | solleva `TempoScaduto` |

### 8.7 Fase 3: dalla soluzione al piano (`piano.py`)
1. **Forno**: quali sessioni esistono, quali cotture contengono, a che temperatura (demo: intervallo comune 185–190 → 185 °C).
2. **Passaggi**: un passaggio da solo diventa un passo con la sua descrizione. Un gruppo accorpato diventa **un solo** passo ("Pela zucca (2 ricette)") con le descrizioni originali nei `dettagli`.
3. **Passi del forno**: "Accendi il forno a … °C" o "Porta il forno a … °C" all'inizio di ogni sessione; "Spegni il forno" alla fine, tranne quando la sessione dopo è un cambio di temperatura.
4. **Ordine e indicatori**: passi per orario (a pari orario prima i passivi, poi per nome della ricetta); minuti di forno, minuti risparmiati, accorpamenti, ottimo.

### 8.8 Come si sa che è giusto (`verifica.py`)
`controlla_piano(problema, piano)` legge il piano **come lo vede l'utente** (orari in testo, descrizioni) e rifà tutti i conti da capo, senza usare `modello.py`. Se il modello sbagliasse una regola, il controllo non farebbe lo stesso errore. È stato provato anche al contrario: un piano giusto rotto in 5 modi diversi viene sempre scoperto. Nei test ogni piano calcolato passa da qui.

### 8.9 Perché CP-SAT
La scelta di OR-Tools CP-SAT era già nei documenti del progetto; questi sono i motivi per cui è adatto:
- il problema è di **pianificazione**: compiti con orari, risorse limitate e scelte sì/no. CP-SAT ha già pronti i vincoli per intervalli, sovrapposizioni e risorse;
- distingue **"non esiste un piano"** da **"non l'ho trovato in tempo"**: sono i nostri due errori;
- dice se il piano è **dimostrato il migliore** (il campo `ottimo`);
- è gratuito (Google, open source) e veloce: la demo si risolve e si dimostra ottima in circa 10 secondi.

L'alternativa era un algoritmo scritto a mano (es. "metti i passaggi uno dopo l'altro partendo dalla fine"): più facile da leggere, ma senza garanzia di trovare il piano migliore, né di accorgersi che un piano non esiste, e sempre più fragile a ogni regola aggiunta.

## Risultati del codice (01/12)

- **Cucinata di esempio:** inizio 16:37, fine 20:30, **155 min di forno** in una sola accensione a 185 °C, pela e taglia zucca accorpati (2 min risparmiati), **ottimo dimostrato in 8–11 s** su 2 processori. Gli stessi numeri del modello di prova. Il piano è in `ottimizzatore/piano_esempio.json` e ora anche in `db/cucinata_esempio.sql` (prima c'era un segnaposto che `Piano.model_validate` avrebbe rifiutato).
- **Prova a caso:** 70 cucinate casuali da 3–6 ricette. Tutti i piani trovati rispettano le regole; nessun tempo scaduto; con 8 s di limite su 2 processori alcune cucinate da 5–6 ricette escono con `ottimo: false` (piano valido, non dimostrato il migliore).
- Due run possono dare piani diversi ma con lo stesso valore dell'obiettivo (CP-SAT lavora in parallelo). Non è un problema: il piano salvato è una fotografia. I test non confrontano piani interi.

**Cosa ho imparato dai casi impossibili** (sono le regole, non errori del codice; da tenere presenti per la demo e per i messaggi):
- Due ricette che finiscono **nello stesso minuto** con un ultimo passo breve ed esclusivo (es. "Manteca" e "Scola nella padella" alle 20:00 in punto, "alle" con attesa 0) sono impossibili insieme: due passi brevi non stanno uno dentro l'altro. Basta spostarne una di 15 minuti.
- Al fornello i passi brevi dentro un ospitante devono distare 15 minuti: le ultime fasi senza attese di un risotto (3 passi brevi in 4 minuti) non entrano dentro la cottura di un'altra ricetta.
- **Pasta zucca e salsiccia** tiene la padella "sul fuoco" per più di un'ora (dalla salsiccia fino alla fine), perché tutti i suoi passaggi con la padella sono al fornello. Con il risotto alla zucca alle 20:00 e la pasta alle 20:30 i fuochi non bastano. Se non è realistico, si corregge nel seed (non nell'ottimizzatore).
