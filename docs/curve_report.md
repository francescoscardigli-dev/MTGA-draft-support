# Curva di mana e drop a due: cosa dicono i dati (2026-11-28)

Richiesta dell'utente dopo un 2-2 con un mazzo RB proposto dal tool, con la curva sembrata alta: valutare
l'importanza dei drop a due, su cui insistono molti professionisti, e se esiste una curva ottimale.

Dati: game data pubblici 17Lands di FRA, HOB e MSH (Pick Two: 131.381 mazzi, 404.025 partite; Premier:
255.076 mazzi, 1.132.255 partite). Per ogni mazzo: win rate grezza e win rate **al netto** di qualita' delle
carte (`mean_q`, `top3`), archetipo, giocatore, terre, splash e fixing, cioe' il residuo della regressione
del valutatore di mazzo senza i termini di curva. Il "netto" e' quello che conta per il costruttore: dice se
la curva pesa **oltre** la qualita' delle carte. Valori in punti di win rate, ± intervallo al 95%.

## 1. Drop a due (costo esattamente 2), win rate al netto

| drop a due | Pick Two (3 set) | Premier (3 set) | Pick Two HOB | quota dei mazzi (Pick Two) |
|---|---|---|---|---|
| <= 3 | -0,90 ± 1,07 | -1,14 ± 0,70 | -3,92 ± 2,32 | 2% |
| 4 | -0,89 ± 0,75 | -0,37 ± 0,48 | -1,58 ± 1,45 | 4% |
| 5 | -0,21 ± 0,52 | -0,09 ± 0,32 | -0,51 ± 0,92 | 9% |
| 6 | +0,03 ± 0,41 | -0,24 ± 0,25 | -0,86 ± 0,67 | 14% |
| 7 | +0,27 ± 0,36 | +0,16 ± 0,22 | +0,34 ± 0,56 | 18% |
| 8 | +0,15 ± 0,36 | +0,20 ± 0,21 | +0,44 ± 0,54 | 18% |
| 9 | +0,03 ± 0,40 | +0,11 ± 0,24 | +0,19 ± 0,58 | 15% |
| >= 10 | -0,06 ± 0,34 | -0,05 ± 0,20 | +0,19 ± 0,48 | 20% |

**C'e' un effetto soglia, non "piu' sono meglio e'".** Sotto 5-6 drop a due il mazzo perde circa 1 punto
(fino a 2-4 punti in un set aggressivo come HOB). Da 7 in su la curva si appiattisce: altri drop a due non
aggiungono nulla. Il mazzo tipico ne ha gia' 7-8. L'effetto e' piu' forte in Pick Two che in Premier e cambia
da set a set: FRA, il set piu' lento, quasi non lo mostra.

## 2. Parte alta della curva e costo medio

- **Nessuna carta a costo >= 5 fa male**: -1,7 ± 0,7 punti in Pick Two (-0,7 in Premier).
- Da 2 a 6 carte a costo >= 5, al netto della qualita', non c'e' penalita'. In FRA le carte costose rendono
  persino un po' di piu'. Il valutatore attuale da' a ogni carta a costo >= 5 circa +0,3 punti.
- **Costo medio:** al netto della qualita' nessuna penalita' fino a 3,5. Sopra, i pochi mazzi con costo
  medio alto rendono di piu' (in FRA). Probabilmente sono mazzi con bombe costose: la qualita' delle carte
  (GIH WR) non le premia del tutto.

Conclusione: **non esiste una curva ottimale unica**. Esiste invece un **minimo di drop a due** (circa 6) e
serve **qualche carta di chiusura**. Il resto lo decide la qualita' delle carte.

## 3. Il nostro costruttore rispetto ai giocatori forti

300 pool finali di giocatori forti (FRA Pick Two): la prima build proposta dal costruttore contro il mazzo
giocato davvero.

| | nostra build | mazzo reale |
|---|---|---|
| drop a due (media) | 7,75 | 7,93 |
| costo <= 2 | 9,05 | 9,36 |
| costo >= 5 | 4,26 | 3,88 |
| costo medio | 3,19 | 3,14 |
| build con <= 4 drop a due | 24 su 300 (8%) | 10 su 300 (3%) |

In media il costruttore e' vicino ai giocatori forti, ma la sua curva e' un po' piu' alta. Soprattutto
propone **mazzi con pochissimi drop a due piu' spesso** (8% contro 3%). E' proprio la zona dove i dati
mostrano la penalita', e dove il valutatore attuale non vede nulla: il termine `n_le2` e' lineare e vale
circa 0.

## 4. Stima di un termine a soglia nel valutatore

Termine `short2_k = max(0, k - drop a due)`, aggiunto alle caratteristiche attuali (punti per drop a due
mancante):

| | Pick Two 3 set | FRA | HOB | MSH | Premier 3 set |
|---|---|---|---|---|---|
| soglia 5 | -0,65 ± 0,41 | -0,48 ± 0,95 | -1,72 ± 0,85 | -0,41 ± 0,57 | -0,30 ± 0,26 |
| **soglia 6** | **-0,49 ± 0,26** | -0,19 ± 0,57 | -0,95 ± 0,50 | -0,47 ± 0,39 | -0,13 ± 0,16 |
| soglia 7 | -0,36 ± 0,19 | +0,02 ± 0,40 | -0,78 ± 0,34 | -0,34 ± 0,30 | -0,10 ± 0,11 |

Con la soglia 6 in Pick Two: circa **-0,5 punti per ogni drop a due mancante sotto 6**. Un mazzo con 3 drop
a due perde quindi circa 1,5 punti rispetto a uno con 6. Il termine "nessuna carta a costo >= 5" vale
-1,0 ± 0,8 in Pick Two e 0 in Premier: troppo incerto per ora.

## Proposta (da approvare)

1. Aggiungere `short2` (soglia 6) alle caratteristiche del valutatore di mazzo, stimato per formato come gli
   altri coefficienti (`fit-deck-model`). Effetto atteso: il costruttore evita le build con 3-4 drop a due e,
   al pick, un drop a due vale di piu' quando il pool proiettato ne ha pochi.
2. Rifare le verifiche senza dati futuri (`build-check`, `backtest`) su FRA e, per la generalita', su HOB e
   MSH, e tenere la modifica solo se non le peggiora.
3. Mostrare la curva (numero di drop a due) nella UI accanto ai mazzi proposti, con un avviso sotto 6.

Da chiedere all'utente: la lista del mazzo RB, per vedere quanti drop a due aveva.

Dati: 17Lands (https://www.17lands.com), licenza CC BY 4.0.

---

# Aggiornamento 2026-12-22: TRK (curva troppo alta secondo l'utente)

Richiesta dell'utente: la selezione dei mazzi e' buona ma la curva e' troppo alta. Nei primi turni subisce molti
danni, perche' a volte non ha carte da 1 o 2 mana da giocare.

Dati: game data TRK. Premier: 45.332 mazzi, 194.362 partite. Pick Two: 23.900 mazzi, 72.485 partite. Il metodo
e' quello del paragrafo 1: win rate al netto di qualita', archetipo, giocatore, terre, splash e fixing.
Valori in punti, con intervallo al 95%.

**Creature di costo <= 2 (TRK Premier):** <=2: -1,50 +-0,97; 3: -0,58 +-0,71; 4: -0,20 +-0,55; 5: +0,06 +-0,50;
6: +0,22 +-0,54; 7: +0,60 +-0,68; >=8: +0,55 +-0,70. In regressione: **+0,26 +-0,06 per creatura economica**.
Nella stessa regressione: carte a costo >= 5 **-0,28 +-0,06 l'una**; magie di costo 2 non creature circa -0,12.
In Pick Two TRK la direzione e' la stessa ma piu' debole: costo >= 5 -0,19 +-0,12, creature <= 2 +0,10 +-0,13.

**TRK e' l'opposto di FRA:** in FRA le carte costose rendevano di piu'. Il valutatore attuale e' stimato su
FRA+HOB+MSH+TRK insieme e da' **+0,15** punti per carta a costo >= 5. Stimato solo su TRK da' **-0,27** in Premier
(Pick Two: da +0,17 a -0,17).

Effetto sul pool del draft del 2026-12-19:
- valutatore comune: BR con 7 carte a costo >= 5 (3 Silicate Surveyor);
- valutatore solo TRK: BR con 4 carte a costo >= 5. Escono i 3 Silicate Surveyor ed entrano Relentless Drednok,
  Captain Michael Burnham, Class-F Shuttlecraft e La'An. Le creature a 1-2 mana passano da 7 a 8.

Proposta (da approvare): un valutatore del mazzo **per set** quando il set ha abbastanza game data (TRK sì), e
quello comune altrimenti. Va verificato senza dati futuri su TRK: stima fino al 2026-11-24, poi previsione e
build-check sui draft successivi. Nessun cambiamento per FRA, che continua a usare il valutatore comune.
Facoltativo: aggiungere la variabile "creature di costo <= 2".

## Valutatore del mazzo per set: verifiche (2026-12-22)

Su richiesta dell'utente ("procedi col valutatore per set"). Tutti i modelli sono stimati con i dati TRK fino al
2026-11-24 e verificati sui mazzi e draft successivi. Il "comune" e' stimato su FRA+HOB+MSH+TRK fino al taglio.
Varianti: solo TRK; "curva" (comune, con i soli coefficienti n_le2, n_ge5, short2 presi da TRK); "media"
(meta' TRK e meta' comune, per tutti i coefficienti).

**Previsione della win rate dei mazzi** (Brier per partita, differenza dal comune x 1e-5, IC 95%; negativo =
meglio):

| | Premier (13.010 mazzi) | Pick Two (8.498 mazzi) |
|---|---|---|
| solo TRK | -7,4 [-14,4; -0,1] | 0,0 [-13,6; +12,9] |
| media | **-6,1 [-9,6; -2,3]** | -3,8 [-10,4; +3,3] |
| curva | -3,4 [-9,6; +1,7] | +2,4 [-6,5; +12,5] |

Residuo per carta a costo >= 5 nei mazzi di verifica (punti): Premier comune -0,35, solo TRK -0,01, media -0,18.

**Costruttore** sui pool finali di 300 giocatori forti (build-check): nostra build e mazzo reale (forti).

| Premier | carte >= 5 | creature <= 2 | terre | stesse terre | stessi colori | magie in comune |
|---|---|---|---|---|---|---|
| giocatori forti | 4,18 | 5,31 | 16,77 | | | |
| comune | 4,75 | 5,28 | 16,84 | 73% | 77% | 84,3% |
| solo TRK | 2,65 | 5,63 | 16,50 | 56% | 80% | 83,8% |
| curva | 2,80 | 5,59 | 16,54 | 59% | 82% | 84% |
| **media** | **3,79** | 5,45 | 16,71 | 70% | 79% | **85%** |

| Pick Two | carte >= 5 | creature <= 2 | terre | stesse terre | stessi colori | splash |
|---|---|---|---|---|---|---|
| giocatori forti | 4,26 | 5,22 | 16,84 | | | 37% |
| comune | 4,66 | 4,58 | 16,93 | 77% | 68% | 20% |
| solo TRK | 3,50 | 5,20 | 16,71 | 70% | 72% | 5% |
| curva | 3,42 | 5,25 | 16,66 | 65% | 69% | 20% |
| media | 4,14 | 4,93 | 16,86 | 75% | 70% | 12% |

Il test sui risultati del build-check (win rate reale meno prevista) non distingue le varianti: gli intervalli
sono di +-1,4/2,9 punti e le previsioni cambiano con il modello.

**Scelta:** in Premier la **media** prevede meglio del comune, con differenza significativa. Avvicina la curva a
quella dei forti (3,8 carte a costo >= 5 contro 4,75 prima e 4,2 dei forti) e ha la quota piu' alta di magie in
comune con loro. Il solo TRK corregge troppo e porta spesso a 16 terre. Il codice ha il peso del set
(`set_weight`, default 0,5) in `priors/<fmt>_deck_<SET>.yaml`; c'e' solo `premier_deck_TRK.yaml`.

**Pick Two:** non ancora applicato. La previsione non e' significativamente migliore e gli splash calano (dal 20%
al 12%, contro il 37% dei forti): da decidere con l'utente.

Esempio, pool del 2026-12-19 (TRK Premier): prima BR con 7 carte a costo >= 5 (3 Silicate Surveyor). Ora BR con
4 (2 Cha'DIch Investigator, Genesis Effect, Death Is Irrelevant), 17 terre, 5 carte da 1. Entrano Relentless
Drednok, Captain Michael Burnham e La'An; escono i 3 Silicate Surveyor.

Non cambiano, per costruzione: FRA, HOB, MSH, EOE e OM1 non hanno un valutatore del set, quindi backtest FRA,
strato di imitazione e campione fisso restano identici. **Non ancora verificato:** l'effetto sui pick TRK (al pick
la proiezione del mazzo usa lo stesso valutatore). -> Verificato sotto.

## Effetto sui pick e scelta finale (2026-12-23)

Backtest TRK Premier (taglio 2026-11-24, 300 draft di giocatori forti, 12.600 pick), motore con il valutatore
comune e con la media: top-1 **49,4% -> 47,1%**, differenza appaiata **-2,25 punti [-2,67; -1,84]**,
soprattutto a inizio busta (42% -> 38%). Top-3 invariato (78,3% / 78,5%). Al pick il valutatore TRK sottovaluta
le carte costose che i forti prendono presto (e poi ne giocano circa 4).

**Scelta:** il valutatore del set si usa **solo nel costruttore del mazzo finale** (`enginecli.builder_model`:
pagina, pannello, revisione, storico, `build`). I pick usano il valutatore comune. Revisione del draft del
2026-12-19 con e senza il file: pick identici (86% top-1, 93% top-3, 0,03 punti), cambia solo la build. Il
backtest FRA, lo strato di imitazione e il campione fisso restano identici per costruzione. Il build-check sopra
misura proprio il costruttore. Versione 7.

Non fatto: il `sample-check` TRK (manca il campione `samples/TRK_premier.json.gz`); non serve, perche' i pick
non cambiano.
