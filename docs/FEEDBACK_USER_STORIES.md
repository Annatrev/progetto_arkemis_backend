# Feedback sulle user stories aggiornate
> 30/11/2026 · Da discutere domattina. In ordine di importanza.

## 1. Da non sottovalutare

**US11 · Riepilogo: lo terrei, in versione minima.**
- È l'unico posto dove vedi **l'ora di inizio** e il piano **prima** di iniziare. Senza, US10 ("sapere a che ora devo iniziare") non ha una schermata.
- Alla demo è la **prova dell'ottimizzazione**: si vedono le teglie messe insieme in forno e la zucca tagliata una volta sola. Nel passo passo vedi un passo alla volta, e il lavoro dell'ottimizzatore non si nota.
- Costa poco: è una lista che legge il JSON del piano, senza logica. In più ti serve per controllare l'ottimizzatore mentre lo sviluppi.
- Se lo togli, US19 (risparmio di forno) non ha più un posto dove comparire.

**US20 · Il passo passo deve mostrare l'orario e il prossimo passo.**
Abbiamo deciso che non c'è un popup per sfornare: te ne ricordi guardando l'ora. Ma se nel passo passo vedi solo il passo corrente, non sai che alle 19:40 devi sfornare. Propongo di aggiungere ai criteri:
- [ ] Vedo l'orario previsto del passo corrente.
- [ ] Vedo il passo successivo con il suo orario (es. "Prossimo: 19:40 · Sforna l'arrosto").

**US10 · Il caso "piano impossibile" va scritto qui**, visto che US12 è commentata. Dalla tua nota:
- [ ] Se l'ora di inizio cadrebbe prima delle 00:00 del giorno scelto, o prima di adesso (solo quando il giorno è oggi), compare un errore e la cucinata non viene salvata.
- [ ] Anche se l'ottimizzatore non trova un piano che rispetta gli orari compare un errore, e non si salva niente.

Attenzione al "prima di adesso": vale solo se la cucinata è per oggi. Per una cucinata di domani l'ora di inizio può essere qualunque.

## 2. Criteri da allineare alle decisioni sul DB

- **US04**: "le 9 ricette del seed" → "tutte le ricette del seed". Il numero lo decidi tu con le ricette che scegli.
- **US07**: aggiungerei:
  - [ ] L'orario è obbligatorio per ogni ricetta.
  - [ ] "Alle": la ricetta finisce tra l'orario meno l'attesa dell'ultimo passaggio e l'orario. "Entro le": finisce in qualunque momento prima dell'orario.
- **US10**: "dipendenze tra passaggi" → "ordine dei passaggi e attese massime". "Una sola attività esclusiva alla volta" → la regola delle mani (esclusivi e interrompibili non si sovrappongono, i passaggi ≤ 3 min possono stare dentro un interrompibile). Aggiungere: "una pentola resta occupata dal primo all'ultimo passaggio della ricetta che la usa".
- **US14**:
  - "Mai più ripiani occupati" → "mai più di 3 teglie insieme".
  - Il criterio "meno forno ≤ inizio più tardi" non vale più, perché c'è un solo obiettivo. Lo sostituirei con: "a parità di minuti di forno, inizia il più tardi possibile".
  - Da aggiungere: "la temperatura del forno è scelta nell'intervallo di ogni teglia, a passi di 10".
  - Preriscaldamento: hai scritto "non lo considero solo se è già acceso". Va precisato: se è acceso a una temperatura **più bassa**, il preriscaldamento serve. Se la temperatura deve **scendere**, assumiamo che sia subito pronto.
- **US16**: aggiungere "inforna e sforna sono passaggi da 2 minuti e possono stare dentro un passo interrompibile".
- **US17**: aggiungere "solo le azioni al banco: lava, pela, taglia, trita, grattugia" e "la durata del passo unito è la somma".
- **US26**: "È la cucinata più recente" → "È la mia cucinata (una sola per utente)". Aggiungere: "vedo il giorno della cucinata".
- **US06**: aggiungere "se ho già una cucinata, la nuova la sostituisce: me lo dice prima di salvare".

## 3. US13 · Modifica o nuova cucinata

Con le decisioni sul DB la risposta è già "nuova cucinata": quella nuova sostituisce la vecchia solo se il piano riesce. Il solo dettaglio da decidere è se il modulo si apre già compilato con le ricette di prima. È comodo, ma non indispensabile. Lo metterei nei "se avanza".

## 4. Formattazione

In US08, US13 e US24 il commento HTML si chiude subito dopo il titolo (`<!-- **US08** -->`). Così il testo della storia resta visibile e in fondo compare un `-->` orfano. Se vuoi nasconderle davvero, metti la nota fuori dal commento e chiudi il commento dopo l'ultimo criterio:
```
> Rimandata: per ora l'obiettivo è solo minimizzare il forno.
<!-- **US08 · Obiettivo** … - [ ] Se non scelgo niente vale "meno forno". -->
```
Anche il testo di US15 andrà rivisto quando la riprenderai: "utensile_pulito" non è una colonna (lo stato delle pentole lo tiene l'ottimizzatore) e la condizione è invertita, perché si lava se la pentola è sporca.
