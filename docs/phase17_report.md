# Fase 17: pick speculativi e fixing

**Domanda dell'utente.** Quando nella busta non c'è niente di utile nei propri colori, i giocatori forti
prendono una carta forte fuori colore giocabile in splash, o una terra di fixing, per decidere dopo se
giocarla. Lo fanno davvero? Conviene?

**Risposta breve.**
- **Lo fanno, ma poco più degli altri:** da +1 a +5 punti percentuali, in modo coerente su 5 set.
- **In media non conviene:**
  - la carta speculativa finisce nel mazzo circa metà delle volte rispetto alla carta nei colori;
  - chi la prende chiude l'evento con 0,5-0,9 punti di win rate in meno, anche tra i forti;
  - la terra di fixing va da neutra (MSH, Pick Two) a −0,5/−1 punto (HOB, FRA, EOE Premier).
- **Il motore va bene così:**
  - prende le speculative un po' meno dei forti;
  - prende le terre di fixing quanto i forti (FRA Premier 20,8% contro 18,8%, FRA Pick Two 38% contro 36%);
  - ridurre il valore del fixing peggiora l'accordo con i forti. **Nessuna modifica al punteggio.**

Codice: `draftbot/engine/speccheck.py` (misure), `draftbot/engine/fixcheck.py` (peso del fixing).
Output completi: `docs/backtest/spec_<SET>_<formato>.txt`, `docs/backtest/fixcheck_FRA_<formato>.txt`.

## 1. Definizioni

Una **situazione** è un pick in cui sono vere entrambe le condizioni:
- il giocatore ha già due colori delineati: almeno 5 magie colorate nel pool, di cui almeno il 70%
  giocabile nella coppia guida (i due colori più presenti nel pool);
- nella busta c'è almeno una di queste carte:
  - **speculativa**: fuori dalla coppia per un solo colore, con al massimo 2 simboli di quel colore;
  - **fixing**: terra non base che produce un colore della coppia e uno fuori.

Nella prima versione il fixing comprendeva anche le magie che producono tesori o mana di ogni colore. Le ho
tolte perché includevano bombe come Vraska, the Cutting Glare (+6 punti) e Kwia Vigorbloom (+5,7), e il
confronto diventava "chi prende la bomba". Le tabelle qui sotto usano solo le terre.

Le grandezze usate:
- **Qualità**: win rate in mano bayesiana sopra la media, in punti.
- **gap**: qualità della migliore speculativa (o terra) meno quella della migliore carta nei colori.
- **Forti**: giocatori con win rate ≥ 58% secondo 17Lands (circa il 30% delle situazioni).
- **Finita nel mazzo**: `pick_maindeck_rate` ≥ 0,5.

**Dati:** draft data pubblici 17Lands di FRA, HOB, MSH (Premier e Pick Two) ed EOE (Premier).

## 2. Cosa fanno i forti

Quota di situazioni in cui si prende la speculativa (gap fra 2 e 5 punti, migliore carta nei colori sotto +1)
e la terra di fixing (migliore carta nei colori sotto +1):

| Caso | Speculativa: forti | altri | diff | Fixing: forti | altri | diff |
|---|---|---|---|---|---|---|
| FRA Premier | 34,0% | 30,8% | +3,2 | 22,9% | 19,9% | +3,0 |
| FRA Pick Two | 66,8% | 62,2% | +4,6 | 42,3% | 37,1% | +5,2 |
| HOB Premier | 24,6% | 22,2% | +2,4 | 23,0% | 20,6% | +2,5 |
| HOB Pick Two | 26,4% | 23,4% | +3,0 | 20,4% | 17,7% | +2,8 |
| MSH Premier | 22,7% | 21,0% | +1,7 | 28,8% | 25,7% | +3,1 |
| MSH Pick Two | 28,2% | 27,5% | +0,6 | 26,1% | 23,5% | +2,5 |
| EOE Premier | 22,5% | 20,4% | +2,1 | 23,2% | 22,3% | +0,9 |

In Pick Two le quote sono più alte perché si prendono due carte per pick.

L'intuizione è giusta nella direzione, ma la differenza è piccola. Anche i forti prendono la carta nei colori
nella maggior parte dei casi, finché il gap non supera i 5 punti. Oltre i 5 punti la speculativa la prendono
quasi tutti (in FRA dal 54% al 94%).

## 3. Che fine fa la carta presa (giocatori forti)

| Caso | Speculativa (gap > 2) nel mazzo | di cui come splash | Carta nei colori nel mazzo | Terra di fixing nel mazzo |
|---|---|---|---|---|
| FRA Premier | 29,2% | 72% | 56,1% | 44,6% |
| FRA Pick Two | 33,6% | 67% | 60,5% | 45,7% |
| HOB Premier | 21,7% | 56% | 52,3% | 54,7% |
| HOB Pick Two | 25,7% | 8% | 60,0% | 57,2% |
| MSH Premier | 18,5% | 54% | 53,7% | 56,2% |
| MSH Pick Two | 26,2% | 10% | 63,9% | 59,7% |
| EOE Premier | 15,5% | 34% | 51,2% | 52,4% |

- La speculativa finisce nel mazzo una volta su 4-6. La carta nei colori lasciata al suo posto ci sarebbe
  finita più di una volta su due.
- Quando la speculativa finisce nel mazzo:
  - nei Premier e in FRA Pick Two è più spesso uno splash;
  - in HOB e MSH Pick Two è quasi sempre un cambio di colori.
- Forti e altri hanno percentuali quasi uguali (dettaglio negli output).

## 4. Conviene? Effetto sulla win rate dell'evento

Il metodo è una regressione per situazione:
- variabile da spiegare: win rate dell'evento;
- variabile di interesse: speculativa (o terra di fixing) presa invece della carta nei colori;
- controlli: fascia del giocatore, qualità della migliore carta nei colori, gap, qualità media del pool,
  numero del pick;
- errori standard robusti per draft, pesi pari alle partite.

Effetto in punti, con intervallo al 95%:

| Caso | Speculativa (gap > 2): tutti | forti | Fixing (nei colori < +1): tutti | forti |
|---|---|---|---|---|
| FRA Premier | −0,85 ± 0,16 | −0,69 ± 0,28 | −0,87 ± 0,25 | −0,84 ± 0,42 |
| FRA Pick Two | −0,54 ± 0,48 | −0,08 ± 0,83 | −0,29 ± 0,67 | +0,00 ± 1,09 |
| HOB Premier | −0,74 ± 0,18 | −0,95 ± 0,28 | −0,45 ± 0,25 | −0,26 ± 0,39 |
| HOB Pick Two | −0,79 ± 0,35 | −0,81 ± 0,52 | −0,34 ± 0,56 | −0,43 ± 0,81 |
| MSH Premier | −0,54 ± 0,18 | −0,30 ± 0,29 | −0,07 ± 0,20 | +0,07 ± 0,31 |
| MSH Pick Two | −0,42 ± 0,46 | −0,70 ± 0,70 | +0,36 ± 0,65 | −0,24 ± 0,95 |
| EOE Premier | −0,92 ± 0,15 | −1,03 ± 0,26 | −1,08 ± 0,28 | −1,04 ± 0,48 |

**Robustezza (Premier).** Questa verifica è stata fatta sulla prima versione delle misure (fixing con le
magie): la definizione delle speculative non è cambiata, quindi vale per loro. Ho aggiunto altri controlli:
numero di magie colorate nel pool, qualità assoluta della speculativa e coppia guida. L'effetto della
speculativa si riduce ma resta negativo e significativo: FRA −0,59 ± 0,16, HOB −0,53 ± 0,18, MSH −0,50 ± 0,18,
EOE −0,84 ± 0,15.

Ho fatto anche un test placebo: tra chi ha preso la carta nei colori, conta quanto era forte la speculativa
lasciata? L'effetto è vicino a zero (da −0,04 a +0,06 punti per punto di gap).

**Lettura.**
- Prendere la speculativa invece della carta nei colori si accompagna a circa mezzo punto - un punto di win
  rate in meno. Vale su tutti i set e anche per i forti, e in nessun caso è positivo.
- È un'analisi osservazionale: un punto per una sola carta è tanto, quindi una parte dell'effetto
  probabilmente viene da draft già in difficoltà. Però niente indica un beneficio. Il risultato è coerente
  con il costo dello splash della Fase 10 (2-3 punti).

## 5. Il motore attuale

Motore completo come nella UI (segnali, wheel, strato di imitazione), su draft di giocatori forti.

**Speculative.** Quota di prima scelta in FRA Premier (300 draft):

| gap | forti | motore | motore senza imitazione* |
|---|---|---|---|
| <0 | 9,1% | 3,6% | 3,8% |
| 0-1 | 20,2% | 13,6% | 15,5% |
| 1-2 | 23,2% | 15,8% | 23,0% |
| 2-3 | 32,1% | 28,0% | 35,6% |
| 3-5 | 33,9% | 39,1% | 55,2% |
| >5 | 72,2% | 55,7% | 80,1% |

(*) Colonna stimata su un campione di 150 draft.

Il motore prende le speculative un po' meno dei forti, e visti i punti 3 e 4 va bene così. Senza lo strato
di imitazione ne prenderebbe molte di più: l'imitazione lo avvicina ai forti.

**Terre di fixing.** Divise per gap, il motore sembra prenderne il doppio dei forti quando la carta nei
colori è molto scarsa (FRA Premier, gap 2-5: circa 61% contro 32%). Quei casi però sono pochi: circa 175 su
5738 situazioni. Su tutte le situazioni con una terra di fixing in busta il motore la prende quanto i forti.

Verifica del peso del valore di fixing (`fixcheck`): stesso campione di draft, fattore sul valore di fixing
1 (attuale), 0,5 e 0. Differenza di top-1 rispetto al fattore 1, con intervallo bootstrap sui draft:

| | Top-1 (fattore 1) | Terra presa: motore / forti | fattore 0,5 | fattore 0 |
|---|---|---|---|---|
| FRA Premier (200 draft, 8400 pick, 908 situazioni) | 55,93% | 20,8% / 18,8% | −0,17 [−0,32; −0,01] | −0,26 [−0,45; −0,08] |
| FRA Pick Two (150 draft, 200 situazioni) | 40,25% | 38,0% / 36,0% | −0,03 [−0,35; +0,25] | −0,16 [−0,60; +0,25] |

Ridurre il valore del fixing peggiora l'accordo in Premier e non cambia nulla in Pick Two. Il valore
attuale resta (`Projector.fix_scale = 1`).

La qualità delle carte in questa verifica viene da tutti i dati del set, come nella UI. È uguale per tutti i
fattori, quindi il confronto tra i fattori è corretto; il livello assoluto dell'accordo è un po' ottimista.

## 6. Conclusioni

1. **Nessun bonus per il pick speculativo.** I dati non lo giustificano.
2. **Nessuna modifica al valore delle terre di fixing.** La prima versione di questo report proponeva di
   ridurlo, ma la differenza veniva dalle bombe incluse per errore tra le "magie di fixing". La verifica
   con le sole terre dice di lasciarlo com'è.
3. **Cosa resta nel codice:** due strumenti di analisi (`speccheck`, `fixcheck`) e un parametro
   `fix_scale` nel proiettore, con valore 1 (nessun effetto).

## Limiti

- **MSH Pick Two:** nei dati 17Lands le colonne del pool contengono solo la prima delle due carte prese a ogni
  pick (scoperto in Fase 18). Lì i colori "delineati" sono stimati su metà pool: il caso è meno affidabile degli
  altri, ma va nella stessa direzione.

- **Analisi osservazionale:** win rate dell'evento, non per partita.
- **Soglie fisse per i colori "delineati":** 5 magie colorate, 70% nella coppia.
- **Verifica del fixing solo su FRA:** per ogni fattore servono circa 10 minuti di motore completo.
- **TRK non incluso:** mancano i game data. I draft data ci sono, ma nell'ambiente cloud non li ho
  riscaricati.
