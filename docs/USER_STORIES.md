# USER STORIES — Organizzatore di giornate in cucina
> v0.1 · 30/11/2026 · Story map: https://claude.ai/artifact/AQhyDvv1Wkgb764dVicWe2
> Formato: **Come** chi cucina **voglio**… **così**… · I criteri di accettazione sono i test da scrivere prima della rotta.
> Utente unico nell'MVP: **chi cucina** (con account). Il rif. backlog è il numero in `BACKLOG.md`.

## Attività 1 · Accedere

**US01 · Registrazione** 
Come nuovo utente voglio registrarmi con username, nome e password, così posso salvare le mie cucinate.
- [ ] Username di almeno 3 caratteri e unico: se esiste già → errore 409 con messaggio chiaro.
- [ ] La password viene salvata solo come hash argon2.
- [ ] Dopo la registrazione sono già loggato.

**US02 · Login** 
Come utente voglio fare login e restare collegato, così non devo rientrare a metà cucinata.
- [ ] Credenziali giuste → ricevo un JWT; sbagliate → 401 con lo stesso messaggio per username o password errati.
- [ ] Il token dura almeno 12 ore (una giornata di cucina).
- [ ] Senza token valido le rotte di cucinate rispondono 401.


## Attività 2 · Preparare la cucinata

**US04 · Elenco ricette** 
Come chi cucina voglio vedere tutte le ricette disponibili con nome e porzioni, così scelgo cosa fare.
- [ ] Vedo le 9 ricette del seed, in ordine alfabetico.

<!-- **US05 · Dettaglio ricetta**
Come chi cucina voglio aprire una ricetta e vederne ingredienti (con quantità) e passi, così capisco cosa comprare e quanto impegno richiede.
- [ ] Gli ingredienti "q.b." non mostrano una quantità.
- [ ] I passi sono in ordine, con durata e luogo (banco, fuoco, forno + temperatura). -->

**US06 · Scelta ricette** 
Come chi cucina voglio scegliere le ricette della giornata, così l'app sa cosa pianificare.
- [ ] Posso scegliere da 1 a N ricette; con 0 ricette il calcolo non parte.
- [ ] La stessa ricetta non si può aggiungere due volte.

**US07 · Prontezza** 
Come chi cucina voglio dire per ogni ricetta se dev'essere pronta *alle*, *entro le*, così i pasti non slittano.
- [ ] Gli orari si scelgono a passi di 15 minuti.
- [ ] "alle" ed "entro le" hanno orario.

<!-- **US08 · Obiettivo**  --> per il momento l'obiettivo è solo minimizzare il forno, in futuro sarà multiobiettivo
Come chi cucina voglio scegliere tra "meno forno" (predefinito) e "inizio più tardi", così il piano segue la mia priorità.
- [ ] Se non scelgo niente vale "meno forno". -->

## Attività 3 · Ottenere il piano

**US10 · Calcolo e ora di inizio** 
Come chi cucina voglio sapere a che ora devo iniziare, così mi organizzo la giornata.
- [ ] Il piano rispetta: dipendenze tra passaggi, orari "alle"/"entro le", una sola attività esclusiva alla volta, 4 fuochi, numero di utensili.
- [ ] Il piano viene salvato: riaprendolo non cambia.

**US11 · Riepilogo** --> questo vediamo nel caso saltiamo il riepilogo perché è più importante avere passo passo che il riepilogo
Come chi cucina voglio vedere tutte le attività in ordine con orario, ricetta e luogo, così ho il quadro della giornata.

<!-- **US12 · Piano impossibile** piano impossibile non lo consideriamo, se l'ora di inizio andrebbe a cadere fuori dalla giornata o prima di .now() viene fuori un errore e l'utente riorganizza la cucinata
Come chi cucina voglio sapere quale ricetta rende impossibile un orario, così so cosa togliere o spostare.
- [ ] Il messaggio nomina almeno una ricetta che non riesce a essere pronta in tempo.
- [ ] Nessun piano parziale viene salvato. -->

<!-- **US13 · Togli e ricalcola** --> non serve, se non funziona dall'errore me la fa ridefinire. se poi voglio modificarla togliendo ricette vediamo se fare modifica oppure se deve creare una nuova cucinata (forse più facile la 2)
Come chi cucina voglio togliere una ricetta e ricalcolare, così rientro nei tempi.
- [ ] Si può fare solo prima di iniziare la cucinata. -->

### MVP B · ottimizzatore completo (backlog 8–11)

**US14 · Forno condiviso**
Come chi cucina voglio che le teglie alla stessa temperatura cuociano insieme o una dopo l'altra, così accendo il forno meno volte.
- [ ] Una temperatura alla volta; preriscaldamento di 15 min inserito a ogni accensione o cambio di temperatura verso l'alto, non lo considero solo se è già acceso.
- [ ] Mai più ripiani occupati di quelli disponibili.
- [ ] Con "meno forno", i minuti di forno acceso non superano mai quelli di "inizio più tardi" sulle stesse ricette.

**US15 · Lavaggio pentole** --> dopo MVP
Come chi cucina voglio che il piano mi dica di lavare una pentola prima di riusarla per un'altra ricetta, così non me ne accorgo all'ultimo.
- [ ] Il passo "lava la pentola" dura `minuti_lavaggio` e c'è solo se utensile_pulito è a true.

**US16 · Attività interrompibili**
Come chi cucina voglio che durante un passo interrompibile il piano possa inserire un passo breve (≤ 3 min), così non perdo tempo.
- [ ] Mai inserito durante un passo esclusivo.

**US17 · Preparazioni accorpate**
Come chi cucina voglio fare una volta sola la stessa preparazione (es. taglia la zucca) che serve a più ricette.
- [ ] Si accorpano solo passaggi con stesso ingrediente e stessa azione.
- [ ] Non si accorpano se il risultato dovrebbe aspettare più di `attesa_max_min`.

## Attività 4 · Cucinare passo passo

**US20 · Inizio** — Come chi cucina voglio premere "Iniziamo" e vedere solo il passo corrente, così non mi perdo.
- [ ] Vedo descrizione, ricetta, luogo e durata del passo.

**US21 · Avanti e indietro** — voglio spostarmi tra i passi, così rimedio se ho toccato per sbaglio.
- [ ] Al primo passo "indietro" è disattivato; all'ultimo "avanti" diventa "Fine".

<!-- **US22 · Riepilogo dal passo** (questa possiamo metterla per più avanti)
— voglio aprire il riepilogo e tornare al passo dov'ero. -->

**US23 · Schermo acceso** — voglio che lo schermo non si spenga, così non devo toccarlo con le mani sporche.
- [ ] Usa la Wake Lock API; se il browser non la supporta, compare un avviso.

<!-- **US24 · Promemoria** --> valutiamo se escluderlo da questa fase, lo mettiamo alla fine dell'MVP
— voglio un pop-up "ricordati di…" quando un passo passivo finisce (sforna, spegni), così non brucio niente.
- [ ] Appare all'orario previsto anche se sono su un altro passo. -->

**US25 · Ripresa** — voglio, se chiudo l'app, ritrovarmi al passo in cui ero.
- [ ] `passo_corrente` viene salvato a ogni avanti/indietro.

## Attività 5 · Ritrovare la cucinata

**US26 · Ultima cucinata**
Come chi cucina voglio trovare in home la mia ultima cucinata e riaprirla, così riprendo da dove ero.
- [ ] È la cucinata più recente dell'utente; un altro utente non la vede mai (403/404).
- [ ] Senza cucinate vedo solo "+ Nuova cucinata".

## Se avanza tempo
- **US09 · Porzioni per ricetta** *(da decidere)*: imposto le porzioni di ogni ricetta e vedo le quantità scalate. Le durate restano fisse.
- **US18 · Ritmo**: un cursore per lasciare più o meno margine tra le azioni.
- **US19 · Risparmio**: nel riepilogo vedo i minuti di forno risparmiati rispetto a fare le ricette una alla volta.

## Fase 2 (fuori scope)
Ricette mie · utensili personali · disponibilità e pause · aiutante · pesi personalizzati · ricalcolo in corsa · notifiche a telefono bloccato · cronologia.
