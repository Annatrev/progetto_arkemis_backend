# DATABASE — Organizzatore di giornate in cucina
> v0.4 · 01/12/2026 · Lo schema non cambia dalla v0.3: le regole dell'ottimizzatore sono passate in `OTTIMIZZATORE.md`. La fonte di verità dello schema è `schema.sql`; qui ci sono le scelte e il perché.
> Schema provato su PostgreSQL 16 (da Claude AI): si ricrea da zero più volte, i dati validi entrano e 17 casi non validi vengono rifiutati. Schema provato su PostgreSQL 18 il 01/12 (solo struttura: 8 tabelle, 23 CHECK, si ricarica due volte); con seed e cucinata di esempio va riprovato quando c'è `seed.py`.

## Le tabelle (6 entità + 2 ponte)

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

## Allineamento con la checklist del corso (giorno 5)
- Tabelle plurali, `snake_case`, chiave primaria `id`, uno a molti e molti a molti con ponte: sì.
- 8 tabelle invece di 4–7: approvato dal docente (progetto complesso).
- "Niente dati copiati": il piano JSON copia i testi dei passi, ma è una **fotografia** del piano calcolato, l'eccezione prevista dalla checklist (come il prezzo pagato in un ordine).
- Differenze volute dal modello del corso: `username` invece di `email` (come in Agrabah); `cucinate_ricette.ricetta_id` senza `ON DELETE CASCADE`, perché una ricetta usata in una cucinata non si deve poter cancellare.

## Decisioni prese

**Struttura**
- Una sola cucinata per utente (`UNIQUE(utente_id)`); quella nuova sostituisce la vecchia. Tenuto `id` come chiave, così per la cronologia (fase 2) basta togliere il vincolo.
- La cucinata si salva **solo se il piano è riuscito**: niente stato "bozza", `piano` obbligatorio. Se il piano è impossibile → messaggio di errore, non si salva niente, il modulo resta compilato. Se il nuovo calcolo fallisce, la cucinata vecchia resta com'era.
- Ogni modifica a ricette o orari ricalcola il piano e sostituisce la cucinata intera (una transazione).
- Tabelle ponte con chiave doppia: impediscono la stessa ricetta due volte nella cucinata e lo stesso ingrediente due volte nella ricetta.
- Valori fissi con `TEXT ... CHECK (colonna IN (...))` nel DB e `Literal[...]` in Pydantic, come nei file del corso (giorni 4, 5, 6, 7, 9). *Da confermare col docente.*
- Username unico senza distinzione tra maiuscole e minuscole (`UNIQUE INDEX` su `lower(username)`): il login cerca con `lower(...)`.

**Ricette e passaggi**
- I passaggi di una ricetta si fanno **in ordine** (`ordine` 1, 2, 3…), senza parallelismo dentro la ricetta. Semplificazione dell'MVP: acqua e sugo nella realtà andrebbero insieme.
- `attesa_max_min` è della ricetta (seed), uguale in ogni cucinata:
  - sui passaggi intermedi: quanto il risultato può aspettare il passaggio dopo;
  - sull'ultimo: quanto il piatto finito può aspettare l'orario "alle".
- `impegno`: **esclusivo** (non ti stacchi, es. friggere), **interrompibile** (puoi fermarti un attimo, es. tagliare, mescolare il risotto), **passivo** (va da solo, es. forno, brodo che bolle).
- `durata_min` in forno e sul fornello è il tempo di cottura.
- **Infornare e sfornare sono passaggi della ricetta**: luogo `banco`, impegno `esclusivo`, 2 minuti. La cottura in forno ha attesa 0, così si sforna appena finisce. L'app non avvisa: "sforna" compare nella lista dei passi con il suo orario.
- Forno: temperatura minima e massima a **passi di 5**, passivo, niente utensile. Nel seed l'intervallo è la temperatura di GZ −15 / +10 (es. 180 → 165–190); il grill resta 240–250. Nessun limite sull'ampiezza nello schema (vedi Promemoria).
- Ingredienti: tuorli e albumi sono ingredienti a sé, distinti da "uova".
- Utensile obbligatorio sul fornello, facoltativo al banco, vuoto in forno.
- Una riga di `utensili` per tipo, non per oggetto. Dotazione dell'MVP: **pentola grande ×1, tegame ×1, pentolino ×2, padella ×3**. Mixer, fruste e mortaio non si tracciano.
- Brodo: pronto (dado Star), un passaggio di 10 min nel pentolino. Zafferano: bustina sciolta nel brodo.
- Cose da fare durante una cottura passiva (es. "mescola a metà cottura") si scrivono nella descrizione del passaggio: se ne ricorda il cuoco.
- Ingredienti con quantità e unità; niente "q.b." (→ "pizzico", "filo"…). Unità: g, kg, ml, l, pz, cucchiaio, cucchiaino, pizzico, filo, spicchio.
- **Accorpamento**: `azione` solo sulle preparazioni al banco (lava, pela, taglia, trita, grattugia); "mescola", "rosola", "cuoci" restano senza azione e non si accorpano mai. Le regole di accorpamento sono in `OTTIMIZZATORE.md`.

**Prontezza**
- `prontezza` = `alle` o `entro_le`, `ora` sempre obbligatoria. Niente "indifferente": si usa "entro le" con un orario tardo.

## L'ottimizzatore
Regole, obiettivo, vincoli fissi, parametri e ipotesi accettate sono in **`OTTIMIZZATORE.md`** (unica fonte, per non avere due versioni delle stesse regole).

## Cosa il database NON garantisce (test o codice)

- `ordine` senza buchi (1, 2, 4) → **test sul seed**
- test sul seed (sul DB `cucina_test`, dopo il seed): `ordine` senza buchi; attesa vuota solo sull'ultimo passaggio di una ricetta; cotture in forno con attesa 0; ogni cottura in forno preceduta da "Inforna"; ingredienti delle azioni presenti nella ricetta. "Inforna" serve all'ottimizzatore per infornare a riscaldamento finito → **test sul seed**
- una cucinata ha almeno una ricetta → backend
- ognuno vede solo la sua cucinata → filtro sull'utente del token in ogni query
- `passo_corrente` dentro la lunghezza del piano e forma del JSON → Pydantic (quando decidiamo la forma del piano)

## Promemoria

1. Il piano **non deve dipendere dal seed**: salvare i testi completi (descrizione, ricetta, orari), non solo gli id dei passaggi. Da fare quando decidiamo la forma del piano.
2. Quando si potranno creare ricette (fase 2), decidere se limitare l'ampiezza dell'intervallo di temperatura: la durata resta fissa.
3. Test sul seed (sul DB `cucina_test`, dopo il seed): `ordine` senza buchi; attesa vuota solo sull'ultimo passaggio di una ricetta; cotture in forno con attesa 0; ogni cottura in forno preceduta da "Inforna"; ingredienti delle azioni presenti nella ricetta.
4. Valori fissi: confermare col docente CHECK + `Literal`.
5. Backend: nei modelli Pydantic `ricette_ingredienti.quantita` (NUMERIC) va dichiarata `Decimal`, non `float`.
6. Backend: controllare che `passo_corrente` (indice nell'array del piano, da 0) non superi il numero di passi.
7. `TIME` senza fuso orario va bene solo perché l'app gira in locale: da ripensare se va online (insieme al controllo "inizio non prima di adesso").
8. Seed e fuoco: la pentola lascia il fuoco da sola alla fine del suo ultimo passaggio al fornello (regola in `OTTIMIZZATORE.md`). Un passaggio esplicito ("togli dal fuoco" o un passaggio al banco con quella pentola) serve **solo** se la pentola deve lasciare il fuoco e viene usata di nuovo più avanti nella stessa ricetta.
9. Seed: la vellutata può essere frullata più di un'ora prima di servirla, perché le attese dei passaggi delle nocciole sono lunghe. Da correggere.

## Tipi delle colonne (rivisti e confermati il 01/12)
`SERIAL` per gli id (come nel corso) · `INTEGER` per chiavi esterne, minuti, temperature, conteggi, `ordine`, `passo_corrente` · `TEXT` per testi e valori fissi (con `CHECK`) · `NUMERIC(8,2)` per le quantità degli ingredienti · `DATE` per il giorno · `TIME` per l'ora di prontezza · `TIMESTAMPTZ` per `creato_il` · `JSONB` per il piano.

## Da decidere più avanti

- Forma del JSON del piano: è il contratto tra backend e ottimizzatore, si decide in `OTTIMIZZATORE.md` (sezione 5) prima di dividere il lavoro.
- Come assicurarsi di togliere le cose dal fuoco o dal forno quando sono pronte (stesso problema del popup rimandato).
- Porzioni modificabili: a fine MVP (scalare solo le quantità; pizzico, filo, cucchiaino non si scalano).

## Fase 2 (lo schema non la blocca)

Cronologia (togliere `UNIQUE`) · porzioni per cucinata (colonna sulla tabella ponte) · passi in parallelo (tabella di dipendenze) · lavaggio (`minuti_lavaggio` su utensili) · utensili personali · ricette proprie (`ricette.autore_id`) · aiutante · disponibilità e pause · multiobiettivo scelto dall'utente · tolleranza "alle" diversa per cucinata.
