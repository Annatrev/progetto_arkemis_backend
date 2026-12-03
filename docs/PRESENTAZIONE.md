# Organizzatore di giornate in cucina
> Traccia per la presentazione · aggiornata al 03/12/2026 · si aggiorna man mano che il progetto avanza.

## Il progetto in breve
Una web app per chi organizza una **giornata di cucina**: i pasti del giorno più le preparazioni per la settimana.

**Il problema.** In casa c'è un forno, ci sono 4 fuochi e poche pentole. Senza un piano il forno si accende più volte, due ricette vogliono la stessa pentola nello stesso momento, si deve rosolare l'arrosto proprio mentre si chiudono i ravioli, e i pasti arrivano in ritardo.

**Cosa fa l'app (MVP).**
1. Scegli le ricette della giornata e per ognuna quando dev'essere pronta: **alle** 20:00 (proprio a quell'ora) o **entro le** 20:00 (basta che sia pronta prima).
2. L'**ottimizzatore** calcola il piano: a che ora iniziare e cosa fare minuto per minuto, rispettando forno, fuochi, pentole e le tue mani, con il forno acceso il meno possibile.
3. Segui il piano **passo passo**, un passo alla volta, con lo schermo sempre acceso.

**Stack:** FastAPI · PostgreSQL · SQLAlchemy · Pydantic · pytest · login con argon2 + JWT · OR-Tools (CP-SAT) per l'ottimizzatore · frontend Next.js.

---

## Il database
6 entità + 2 tabelle ponte. Le ricette (21, quasi tutte da Giallo Zafferano) sono scomposte in **passaggi**: ogni passaggio dice quanto dura, se ti tiene impegnata le mani, dove si fa (banco, fornello, forno), a che temperatura e con quale pentola.

```mermaid
erDiagram
    utenti ||--o| cucinate : "ha al massimo una"
    cucinate ||--|{ cucinate_ricette : "contiene"
    ricette ||--o{ cucinate_ricette : "è scelta in"
    ricette ||--|{ passaggi : "è fatta di"
    ricette ||--|{ ricette_ingredienti : "usa"
    ingredienti ||--o{ ricette_ingredienti : "compare in"
    ricette_ingredienti |o--o{ passaggi : "ingrediente dell'azione"
    utensili |o--o{ passaggi : "occupa"

    utenti {
        int id PK
        text username "unico, senza maiuscole/minuscole"
        text nome
        text password_hash
        timestamptz creato_il
    }
    cucinate {
        int id PK
        int utente_id FK "UNIQUE"
        date giorno
        text stato "pianificata | iniziata | finita"
        jsonb piano "obbligatorio"
        int passo_corrente "solo da iniziata"
    }
    cucinate_ricette {
        int cucinata_id PK
        int ricetta_id PK
        text prontezza "alle | entro_le"
        time ora "a passi di 15 min"
    }
    ricette {
        int id PK
        text nome UK
        int porzioni_base
    }
    ricette_ingredienti {
        int ricetta_id PK
        int ingrediente_id PK
        numeric quantita "> 0"
        text unita
    }
    ingredienti {
        int id PK
        text nome UK
    }
    utensili {
        int id PK
        text tipo UK
        int quantita "quanti in uso insieme"
    }
    passaggi {
        int id PK
        int ricetta_id FK
        int ordine "unico nella ricetta"
        text descrizione
        text azione "lava | pela | taglia | trita | grattugia"
        int durata_min
        text impegno "esclusivo | interrompibile | passivo"
        text luogo "banco | fornello | forno"
        int temperatura_min "solo forno, multipli di 5"
        int temperatura_max "solo forno"
        int utensile_id FK
        int ingrediente_id FK "solo con azione"
        int attesa_max_min "vuota = senza limite"
    }
```

---

## Come lavora l'ottimizzatore

```mermaid
flowchart LR
    U([Utente: ricette e orari]) --> BE[Backend FastAPI]
    DB[(PostgreSQL)] -- "1. passaggi e utensili" --> BE
    BE -- "2. Problema" --> OT[Ottimizzatore<br/>OR-Tools CP-SAT]
    OT -- "3. Piano" --> BE
    BE -- "4. salva in cucinate.piano" --> DB
    BE -- "5. GET /cucinata" --> FE[Frontend: passo passo]
```

1. L'utente sceglie ricette e orari; il backend legge dal database i passaggi di quelle ricette e gli utensili.
2. Il backend costruisce il **problema** (ricette, passaggi, utensili, ora minima di inizio) e chiama l'ottimizzatore.
3. L'ottimizzatore restituisce il **piano**: la lista di tutti i passi con orario, compresi quelli accorpati e quelli del forno (accendi, spegni). Se il piano non esiste, restituisce un errore e non si salva niente.
4. Il backend salva il piano intero nel database, come una **fotografia**: non si ricalcola più.
5. Il frontend legge il piano salvato e lo mostra un passo alla volta.

L'ottimizzatore è **isolato**: non sa niente di database né di web. Riceve un problema e restituisce un piano, quindi si sviluppa e si testa da solo.

### Dentro l'ottimizzatore: tre fasi

```mermaid
flowchart LR
    PR([Problema]) --> M["1. Traduce le regole<br/>in vincoli<br/>(modello.py)"]
    M --> S{{"2. CP-SAT cerca<br/>il piano migliore<br/>entro 20 s"}}
    S --> P["3. Costruisce la lista<br/>dei passi e i KPI<br/>(piano.py)"]
    P --> PI([Piano])
    S --> ER([Piano impossibile /<br/>tempo scaduto])
```

1. **Traduce le regole.** Per ogni passaggio crea delle incognite (quando inizia, quando finisce) e trasforma ogni regola in un vincolo: "la farina dopo il bollore", "mai più di 3 teglie insieme". Le scelte (accorpare? fare un passo breve dentro un altro? quale accensione del forno?) diventano variabili sì/no.
2. **Cerca.** CP-SAT (OR-Tools di Google) prova i valori e cerca il piano con il punteggio migliore: meno forno, più minuti risparmiati, inizio più tardi.
3. **Costruisce il piano.** Gli orari trovati diventano la lista di passi, con i passi accorpati ("Pela zucca (2 ricette)") e quelli del forno ("Accendi il forno a 185 °C").

**Perché CP-SAT:** è fatto per i problemi di pianificazione con risorse limitate; distingue "impossibile" da "tempo scaduto"; dice se il piano è dimostrato il migliore.

**Come sappiamo che il piano è giusto:** un controllo separato rilegge il piano finito e ricontrolla tutte le regole da capo. 50 test automatici, più 70 cucinate a caso: nessun piano sbagliato.

### Chi fa cosa
| Backend | Ottimizzatore |
|---|---|
| Riceve e controlla le scelte dell'utente (ricette, "alle"/"entro le", orari, giorno) | Conosce la cucina (4 fuochi, 1 forno, 3 teglie) e i parametri (pesi, preriscaldamento, limite di tempo) |
| Legge dal database ricette, passaggi e utensili | Decide l'orario di ogni passaggio |
| Calcola da quando si può iniziare (adesso, se la cucinata è oggi) | Rispetta mani, pentole, fuochi e forno minuto per minuto |
| Costruisce il problema e chiama l'ottimizzatore | Sceglie cosa accorpare e cosa fare "nel frattempo" |
| Trasforma un errore in un messaggio per l'utente | Organizza le accensioni del forno e ne calcola la temperatura |
| Salva il piano e la cucinata | Crea i passi del forno (accendi, spegni) e i passi accorpati |
| Segue l'avanzamento passo passo e il login | Calcola i KPI e capisce se il piano è impossibile o se il tempo è scaduto |

### Cosa restituisce l'ottimizzatore
- **Ora di inizio e di fine** della cucinata.
- **KPI**: minuti di forno acceso, minuti risparmiati accorpando, numero di accorpamenti, e se il piano è dimostrato il migliore.
- **La lista dei passi** che l'utente segue: orario, cosa fare, per quale ricetta, dove e con cosa.
- Oppure un **errore**: "piano impossibile" (gli orari non ci stanno) o "tempo scaduto" (calcolo troppo lungo).

Il backend salva tutto, così com'è, nella colonna `piano` della cucinata.

---

## La cucinata salvata e il passo passo (scelta tecnica)

**La scelta.** La cucinata dell'utente resta **salvata nel database**, e insieme a lei il **passo a cui è arrivato** (`passo_corrente`). Il frontend non tiene niente in memoria: ogni volta chiede al backend.

**Perché.** In cucina si chiude l'app di continuo: le mani sono sporche, il telefono si blocca, si passa al tablet. Se il passo corrente fosse solo nel browser, riaprendo l'app si ripartirebbe dal primo passo, a metà cena. Salvandolo nel backend, alla riapertura (anche da un altro dispositivo) il pulsante **"Riprendi"** riporta esattamente al passo dov'eri.

```mermaid
stateDiagram-v2
    [*] --> pianificata: POST /cucinata (calcola e salva il piano)
    pianificata --> iniziata: "Iniziamo" · POST /cucinata/inizia (passo 0)
    iniziata --> iniziata: "Avanti" / "Indietro" · PATCH /cucinata/passo (salva il passo)
    iniziata --> finita: "Fine" · POST /cucinata/fine
```

- **Una sola cucinata per utente**: la nuova sostituisce la vecchia. Basta `GET /cucinata` per ritrovarla, senza elenchi né cronologia.
- **Il piano non si ricalcola**: è la fotografia salvata al momento del calcolo, quindi il passo 12 resta lo stesso passo 12 anche il giorno dopo.
- **Il passo si salva a ogni "Avanti" e "Indietro"**. Il backend controlla che il numero sia valido (non negativo, non oltre l'ultimo passo, solo a cucinata iniziata).
- **Lo stato** (`pianificata`, `iniziata`, `finita`) decide cosa vede l'utente: "Vedi l'ultima cucinata", "Riprendi" o niente.
- **Il database fa da garante**: un `CHECK` dello schema impedisce che una cucinata non iniziata abbia un passo corrente, o che una iniziata non ce l'abbia.
- **Privacy**: ognuno vede e muove solo la sua cucinata. Ogni rotta filtra sull'utente del token e nessuna riceve l'id di una cucinata.

---

## Le regole dell'ottimizzatore (in breve)
**Ricette e orari**
- I passaggi di una ricetta si fanno in ordine; alcuni risultati possono aspettare il passaggio dopo solo per un tempo massimo.
- Ogni ricetta è pronta entro la sua ora; quelle "alle" non troppo prima.
- Se la cucinata è oggi, il piano non inizia prima di adesso.

**Le mani**
- Le cose che ti impegnano non si sovrappongono; quelle che vanno da sole (forno, acqua che bolle) sì.
- Un passo breve (fino a 3 minuti: infornare, sfornare…) si può fare mentre stai mescolando o tagliando qualcos'altro: sul fornello al massimo uno ogni 15 minuti; al banco il taglio si allunga dei minuti presi dall'interruzione.

**Fuochi e pentole**
- Mai più di 4 pentole sul fuoco; ogni pentola in uso da una ricetta sola alla volta.

**Forno**
- Una temperatura alla volta, massimo 3 teglie insieme; teglie insieme solo se le loro temperature sono compatibili.
- Preriscaldamento di 15 minuti da spento, 5 per cambiare temperatura; il forno può restare acceso vuoto, ma quei minuti contano.

**Accorpamento**
- La stessa preparazione dello stesso ingrediente in più ricette (es. tagliare la zucca) si fa una volta sola e costa meno: 90% del tempo con 2 ricette, 85% con 3, 80% con 4.

**Obiettivo**
- Meno minuti di forno acceso, più minuti risparmiati accorpando, inizio il più tardi possibile, con pesi 10 / 5 / 1.

---

## La cucinata di esempio
Una cena a portate, usata come dato di prova in ogni fase:

| Ricetta | Pronta |
|---|---|
| Torta salata di zucca | alle 20:00 |
| Vellutata di zucca | alle 20:00 |
| Arrosto di vitello al forno | alle 20:30 |
| Patate al forno | alle 20:30 |
| Polenta | alle 20:30 |
| Torta rustica di mele | entro le 20:00 |

**Risultato dell'ottimizzatore (dimostrato il migliore in circa 10 secondi):** si inizia alle 16:37; il forno resta acceso **155 minuti in una sola accensione** a 185 °C e cuoce tutte e 4 le teglie (mai più di 3 insieme); la zucca si pela e si taglia una volta sola per due ricette. Senza la regola dei passi brevi il piano non esiste: mentre si mescola la polenta bisogna infornare, guarnire e sfornare.
