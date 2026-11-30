# Fase 17: pick speculativi e fixing

**Domanda dell'utente.** Quando nella busta non c'è niente di utile nei propri colori, i giocatori forti
prendono una carta forte fuori colore giocabile in splash, o una carta di fixing, per decidere dopo se
giocarla. Lo fanno davvero? Conviene?

**Risposta breve.**
- **Lo fanno, ma poco più degli altri:** da +1 a +5 punti percentuali, in modo coerente su 5 set.
- **Non conviene, in media:**
  - la carta speculativa finisce nel mazzo circa metà delle volte rispetto alla carta nei colori;
  - chi la prende chiude l'evento con 0,5-0,9 punti di win rate in meno, anche tra i forti;
  - il fixing è neutro (HOB, MSH) o leggermente negativo (FRA, EOE).
- **Il motore** prende la speculativa un po' meno dei forti, il che va bene. Prende invece il fixing
  **molto più** dei forti: è il punto da correggere.

Codice: `draftbot/engine/speccheck.py`. Output completi: `docs/backtest/spec_<SET>_<formato>.txt`.

## 1. Definizioni

Una **situazione** è un pick in cui sono vere entrambe le condizioni:
- il giocatore ha già due colori delineati: almeno 5 magie colorate nel pool, di cui almeno il 70%
  giocabile nella coppia guida (i due colori più presenti nel pool);
- nella busta c'è almeno una di queste carte:
  - **speculativa**: fuori dalla coppia per un solo colore, con al massimo 2 simboli di quel colore;
  - **fixing**: terra non base che produce un colore della coppia e uno fuori, oppure magia giocabile
    nella coppia che produce mana di qualsiasi colore o tesori.

Le grandezze usate:
- **Qualità** di una carta: win rate in mano (GIH WR bayesiana) sopra la media, in punti.
- **gap**: qualità della migliore speculativa (o del miglior fixing) meno quella della migliore carta nei
  colori.
- **Forti**: giocatori con win rate ≥ 58% secondo 17Lands (circa il 30% delle situazioni).
- **Finita nel mazzo**: `pick_maindeck_rate` ≥ 0,5, cioè giocata in almeno metà delle partite.

**Dati:** draft data pubblici 17Lands di FRA, HOB, MSH (Premier e Pick Two) ed EOE (Premier). Da 0,26 a 2,8
milioni di situazioni per caso.

## 2. Cosa fanno i forti

Quota di situazioni in cui si prende la speculativa (gap fra 2 e 5 punti, migliore carta nei colori sotto +1
punto) e il fixing (migliore carta nei colori sotto +1 punto):

| Caso | Speculativa: forti | altri | diff | Fixing: forti | altri | diff |
|---|---|---|---|---|---|---|
| FRA Premier | 33,5% | 30,4% | +3,0 | 24,1% | 21,0% | +3,0 |
| FRA Pick Two | 66,2% | 61,7% | +4,6 | 43,9% | 38,7% | +5,2 |
| HOB Premier | 23,4% | 21,0% | +2,4 | 23,9% | 22,8% | +1,1 |
| HOB Pick Two | 24,9% | 21,8% | +3,1 | 22,1% | 20,3% | +1,8 |
| MSH Premier | 22,1% | 20,4% | +1,7 | 31,8% | 29,6% | +2,2 |
| MSH Pick Two | 27,6% | 27,0% | +0,6 | 29,3% | 27,2% | +2,1 |
| EOE Premier | 22,2% | 20,2% | +2,0 | 28,7% | 27,0% | +1,7 |

In Pick Two la quota è più alta perché si prendono due carte per pick. Basta che una delle due sia
speculativa.

L'intuizione è giusta nella direzione: i forti prendono un po' più spesso la carta forte fuori colore e il
fixing. La differenza però è piccola. Anche i forti, a parità di situazione, prendono la carta nei colori
nella maggior parte dei casi, finché il gap non supera i 5 punti. Oltre i 5 punti la prendono quasi tutti,
forti e non (in FRA dal 54% al 93%).

## 3. Che fine fa la carta presa

Situazioni con gap > 2 punti:

| Caso | Speculativa nel mazzo | di cui come splash | Carta nei colori nel mazzo | Fixing nel mazzo |
|---|---|---|---|---|
| FRA Premier (forti) | 29,6% | 72% | 56,2% | 46,9% |
| FRA Pick Two (forti) | 33,9% | 67% | 60,7% | 49,3% |
| HOB Premier (forti) | 21,8% | 56% | 53,7% | 49,3% |
| HOB Pick Two (forti) | 25,8% | 8% | 61,1% | 56,3% |
| MSH Premier (forti) | 18,7% | 54% | 54,0% | 56,4% |
| MSH Pick Two (forti) | 26,3% | 10% | 64,2% | 61,1% |
| EOE Premier (forti) | 15,6% | 34% | 51,3% | 60,7% |

- La speculativa finisce nel mazzo **una volta su 4-6**. La carta nei colori lasciata al suo posto ci
  sarebbe finita più di una volta su due.
- Quando la speculativa finisce nel mazzo, nei Premier e in FRA Pick Two è più spesso uno splash. Negli altri
  casi è più spesso un cambio di colori (in HOB e MSH Pick Two quasi sempre un cambio).
- I forti e gli altri hanno percentuali quasi uguali: i forti non sono più bravi a "farla rendere".

## 4. Conviene? Effetto sulla win rate dell'evento

Il metodo è una regressione per situazione:
- variabile da spiegare: win rate dell'evento;
- variabile di interesse: speculativa (o fixing) presa invece della carta nei colori;
- controlli: fascia del giocatore, qualità della migliore carta nei colori, gap, qualità media del pool,
  numero del pick;
- errori standard robusti per draft, pesi pari alle partite.

Effetto in punti di win rate, con intervallo al 95%:

| Caso | Speculativa (gap > 2): tutti | forti | Fixing (migliore nei colori < +1): tutti | forti |
|---|---|---|---|---|
| FRA Premier | −0,85 ± 0,16 | −0,69 ± 0,28 | −0,83 ± 0,23 | −0,78 ± 0,39 |
| FRA Pick Two | −0,60 ± 0,48 | −0,16 ± 0,82 | −0,51 ± 0,63 | −0,09 ± 1,03 |
| HOB Premier | −0,78 ± 0,18 | −0,97 ± 0,29 | −0,22 ± 0,18 | −0,07 ± 0,29 |
| HOB Pick Two | −0,81 ± 0,36 | −0,76 ± 0,54 | −0,18 ± 0,41 | +0,02 ± 0,60 |
| MSH Premier | −0,55 ± 0,18 | −0,32 ± 0,29 | +0,08 ± 0,17 | +0,18 ± 0,28 |
| MSH Pick Two | −0,37 ± 0,46 | −0,68 ± 0,70 | +0,54 ± 0,54 | +0,16 ± 0,81 |
| EOE Premier | −0,92 ± 0,15 | −1,02 ± 0,26 | −0,69 ± 0,22 | −0,80 ± 0,39 |

**Robustezza (Premier).** Ho aggiunto altri controlli: numero di magie colorate nel pool, qualità assoluta
della speculativa e coppia guida. L'effetto della speculativa si riduce ma resta negativo e significativo:

| Set | Controlli base | Controlli estesi |
|---|---|---|
| FRA | −0,85 | −0,59 ± 0,16 |
| HOB | −0,78 | −0,53 ± 0,18 |
| MSH | −0,55 | −0,50 ± 0,18 |
| EOE | −0,92 | −0,84 ± 0,15 |

Ho fatto anche un test placebo: tra chi ha preso la carta nei colori, conta quanto era forte la speculativa
lasciata? L'effetto è vicino a zero (da −0,04 a +0,06 punti per punto di gap), quindi il metodo non trova
effetti dove non dovrebbero esserci.

**Lettura.**
- Prendere la speculativa invece della carta nei colori si accompagna a circa **mezzo punto - un punto di
  win rate in meno**. Vale su tutti i set e anche per i forti. In nessun caso è positivo.
- Per il fixing l'effetto è vicino a zero, tranne FRA ed EOE (−0,7/−0,8).
- È un'analisi osservazionale. Un punto per una sola carta è tanto, quindi una parte dell'effetto
  probabilmente viene da draft "incerti", in cui chi prende la speculativa è già in difficoltà in un modo
  che i controlli non catturano. Però niente nei dati indica un beneficio: il pick speculativo **non
  ripaga in media**, coerente con il costo dello splash misurato in Fase 10 (2-3 punti).

## 5. Il motore attuale nelle stesse situazioni

Motore completo come nella UI (segnali, wheel, strato di imitazione), su 300 draft di giocatori forti.
Quota di situazioni in cui la prima scelta è la speculativa o il fixing:

| gap | FRA Premier: forti | motore | FRA Pick Two: forti | motore |
|---|---|---|---|---|
| **Speculativa** <0 | 8,9% | 3,5% | 33,2% | 17,9% |
| 0-1 | 19,7% | 13,5% | 50,0% | 38,4% |
| 1-2 | 23,1% | 16,1% | 56,6% | 54,0% |
| 2-3 | 31,9% | 27,0% | 58,7% | 54,8% |
| 3-5 | 33,5% | 37,8% | 67,9% | 71,5% |
| >5 | 70,5% | 54,3% | 91,1% | 89,7% |
| **Fixing** <0 | 8,3% | 4,1% | 15,9% | 21,1% |
| 0-1 | 18,1% | 23,7% | 23,3% | 43,8% |
| 1-2 | 20,6% | 41,1% | 36,2% | 44,8% |
| 2-3 | 31,0% | 67,5% | – | – |
| 3-5 | 31,1% | 67,0% | 36,0% | 56,0% |
| >5 | 57,2% | 85,5% | 28,8% | 38,4% |

(– = meno di 30 situazioni)

- **Speculativa:** il motore la prende un po' meno dei forti, tranne con gap fra 3 e 5. Visto il punto 4
  va bene così: non c'è motivo di aggiungere un bonus di "opzione di splash".
- **Fixing:** quando la terra ha una win rate in mano più alta della carta nei colori, il motore la prende
  **circa il doppio** dei forti (FRA Premier, gap 2-5: 67% contro 31%). I dati del punto 4 dicono che il
  fixing non rende più della carta nei colori. Quindi il motore probabilmente lo sopravvaluta.
  - Causa probabile: la win rate in mano delle terre di fixing è gonfiata (sono pescate e tenute nei mazzi
    che le usano meglio), a cui il motore somma il valore del fixing della Fase 10.
  - Da verificare.

## 6. Proposta (da approvare)

1. **Nessun bonus per il pick speculativo.** I dati non lo giustificano. Il motore resta com'è.
2. **Ridurre il valore delle terre di fixing al pick.** Due varianti da provare nel backtest su FRA
   (Premier e Pick Two, taglio 2026-10-13) e nella verifica dello strato di imitazione:
   - (a) qualità delle terre ridotta verso zero (o verso la media delle terre);
   - (b) peso del `fixing_value` ridotto.

   Entra nel punteggio solo se l'accordo con i forti non peggiora e il valore perso non aumenta, come per le
   altre modifiche.
3. **Rianalisi per terre e tesori.** Il "fixing" qui mette insieme terre doppie e magie che danno mana di
   ogni colore o tesori. Se serve, si può separare l'analisi per vedere se i due tipi si comportano
   diversamente.

## Limiti

- **Analisi osservazionale:** la win rate dell'evento dipende da tutto il draft e il confronto non è un
  esperimento.
- **Colori "delineati" a soglie fisse:** 5 magie colorate, 70% nella coppia. Le soglie sono le stesse per
  tutti i set e non sono state ottimizzate.
- **Win rate dell'evento invece che per partita:** pesata per il numero di partite.
- **TRK non incluso:** mancano i game data. I draft data ci sono, ma nell'ambiente cloud non li ho
  riscaricati: si può fare.
