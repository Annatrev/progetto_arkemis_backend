# OTTIMIZZATORE — cosa fa e con quali regole
> v0.1 · 01/12/2026 · **Fonte di verità per l'ottimizzatore** (prima queste regole stavano in `DATABASE.md`).
> Le sezioni segnate **DA DECIDERE** non sono ancora chiuse: non scrivere codice che ne dipende.

## Stato
- [x] 1. Perimetro: cosa riceve, cosa restituisce, cosa non fa
- [x] 2. Regole (vincoli)
- [x] 3. Obiettivo e pesi
- [x] 4. Vincoli fissi e parametri
- [ ] 5. **Contratto** con il backend: forma esatta dell'input, del piano e degli errori, limite di tempo · DA DECIDERE
- [ ] 6. **Struttura** della cartella `ottimizzatore/` e aggancio al backend · DA DECIDERE
- [ ] 7. **Lavoro in parallelo e test** · DA DECIDERE

## Indicazioni per chi scrive il codice
- Non scrivere l'ottimizzatore prima che le sezioni 5 e 6 siano decise.
- Ogni regola della sezione 2 ha almeno un test (casi piccoli, ricette finte), più un test sulla cucinata di esempio.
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
- il piano **già pronto da salvare**: tutti i passi della cucinata in ordine di orario, quelli che l'utente vede uno alla volta mentre cucina. Comprende i passi accorpati e i passi del forno che genera l'ottimizzatore (accendi, cambia temperatura, spegni). Il piano contiene i testi, non solo gli id, così non dipende dal seed;
- oppure un errore.
- Forma esatta del piano e degli errori: **DA DECIDERE** (sezione 5).

**Non fa**: non legge né scrive il DB, non sa chi è l'utente, non valida i dati inseriti dall'utente (Pydantic nel backend), non ricalcola durante la cucinata, non tocca le porzioni.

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
- Passi del forno generati nel piano: accensione (o cambio di temperatura) con la temperatura, e spegnimento a fine sessione.

### Accorpamento
- Si possono accorpare passaggi di **ricette diverse** con stessa `azione` e stesso ingrediente (sono sempre al banco: lo garantisce lo schema). Ogni passaggio sta in al massimo un gruppo. L'ottimizzatore può scegliere di non accorpare.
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
- Il piano riporta anche gli indicatori: minuti di forno, minuti risparmiati, numero di accorpamenti, ora di inizio.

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
| `LIMITE_SECONDI` | DA DECIDERE (sezione 5) |

Gli utensili **non** stanno qui: arrivano dal DB.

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

## Da decidere
5. **Contratto**: campi esatti dell'input; forma del piano (campi di ogni passo, passi accorpati, passi del forno, indicatori); errori (piano impossibile ≠ tempo scaduto); limite di tempo del calcolo.
6. **Struttura**: file della cartella `ottimizzatore/` oltre a `vincoli_cucina.py` e `parametri.py`; come la chiama il backend.
7. **Lavoro in parallelo e test**: cosa usa il backend finché l'ottimizzatore non è pronto; come si verifica che un piano rispetti le regole.
