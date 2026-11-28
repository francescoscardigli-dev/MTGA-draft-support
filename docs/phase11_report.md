# Fase 11 — Drop a due, connessioni tra carte, tag di TRK

Data: 2026-11-28. Nasce da tre richieste dell'utente dopo un draft Pick Two TRK (mazzo BR, 2-2):
1. pesare i drop a due e la curva;
2. dare valore agli enabler quando nel pool c'e' un payoff forte, proiettando il mazzo durante il draft;
3. considerare che una carta rende diversamente secondo la coppia di colori.

Analisi preliminari: `docs/curve_report.md` (curva) e `docs/synergy_report.md` (sinergie carta per carta e
coppie di colori).

## In sintesi

| Pezzo | Stato | Perche' |
|---|---|---|
| `short2` nel valutatore di mazzo (giocate da 2 mana mancanti sotto 6) | **attivo** | effetto misurato (Pick Two -0,62 punti per giocata mancante, Premier -0,15); build-check neutro |
| qualita' per coppia di colori (dal Premier, usata anche in Pick Two) | **attiva** nel pick e nel costruttore | backtest Premier +0,3 punti di top-1, Pick Two invariato |
| payoff ed enabler nel punteggio | **solo informazione** (UI e note dei mazzi) | backtest: top-1 -3,1 punti in Premier, -1,9 in Pick Two |
| tag di TRK rivisti a mano | fatto | dilemmi, Federation, contatori, Officer, artefatti, Station |

## Il mazzo dell'utente

Dal log (`Player-prev.log`), il mazzo BR giocato:

- **Curva:** 3 carte da 1, 9 da 2, 7 da 3, 4 da 4, 1 da 5, con 16 terre. La curva non era alta: 9 giocate
  da 2 mana superano la soglia di 6. Sui dati conta il totale delle giocate da 2, non il numero di creature
  da 2, che non mostra nessuna soglia.
- **Elim Garak:** e' un payoff dei dilemmi. In TRK "affrontare un dilemma" vuol dire scegliere una modalita'
  ("Choose one —"), e nel mazzo c'era una sola carta modale (Commander Raffi Musiker).

## 1. Drop a due

`deckmodel.py`: `short2 = max(0, 6 - magie di costo 2)`. Coefficienti ristimati su FRA+HOB+MSH: Pick Two
**-0,62** punti per giocata mancante, Premier **-0,15**.

Build-check (300 pool di giocatori forti, senza dati futuri), con e senza `short2`:

| | FRA P2 senza | FRA P2 con | HOB P2 senza | HOB P2 con |
|---|---|---|---|---|
| stessi colori principali | 63% | 63% | 82% | 82% |
| magie in comune con il mazzo reale | 82% | 82% | 86% | 86% |
| stesse terre | 78% | 78% | 61% | 65% |
| residuo, stessi colori | -2,01 ± 1,95 | -2,50 ± 1,95 | -1,64 ± 1,69 | -1,68 ± 1,68 |
| residuo, colori diversi | -3,85 ± 2,58 | -3,11 ± 2,60 | -3,93 ± 3,63 | -3,67 ± 3,71 |

Le differenze sono nel rumore: la modifica non peggiora nulla e segue l'effetto misurato, quindi si tiene.
Nella UI i mazzi proposti mostrano le giocate da 2 mana, con un avviso sotto 6.

## 2. Database delle connessioni

`draftbot/synergy/connections.py` e comando `python -m draftbot connections <SET>`. Il risultato si salva in
`priors/<SET>_connections.yaml`.

- **Qualita' per coppia di colori:** GIH WR della carta in ogni coppia, al netto della carta e della coppia
  (centratura a due vie). La varianza reale si stima dalla covarianza tra giorni pari e dispari, e ogni
  deviazione si restringe verso 0. Esempi: FRA Medic's Kitesail +2,6 in WG e -2,5 in WU; HOB Woodland
  Weavemaster +1,5 in UG e -2,9 in BG; MSH Baron Strucker +1,6 in BR e -1,9 in WB.
  - tau: FRA 1,2 punti, HOB 1,2, MSH 1,1;
  - restringimento medio: 0,4-0,5.
- **Payoff ed enabler:** pendenza dell'IWD del payoff per enabler nel mazzo, al netto delle altre carte,
  ristretta verso la media del tipo di tema, convertita in punti di win rate del mazzo. Esempi: HOB Dwalin
  +0,70 punti per enabler, Woodland Weavemaster +0,68, Fili +0,53; MSH Baron Strucker +0,40.
- **Prior per i set senza game data** (`priors/connections_prior.yaml`), in punti di IWD per enabler:

  | tipo di tema | pendenza |
  |---|---|
  | guadagno di vita | +0,50 |
  | terre | +0,51 |
  | artefatti | +0,37 |
  | sacrificio | +0,36 |
  | tipo/keyword | +0,33 |
  | contatori, magie | +0,16 |
  | cimitero, token | 0 (probabilmente tag sbagliati) |

  Le keyword con payoff erano un solo caso misurato (Teamwork): si stimano insieme ai temi di tipo.
- **TRK** (nessun game data al 2026-11-28): nessuna qualita' per coppia. Le pendenze vengono dal prior, i tag
  sono rivisti a mano (sezione 4).

Le singole coppie di carte fuori dai temi sono troppo rare nei dati per essere stimate: il database lega
ogni payoff agli enabler del suo tema, non carta per carta.

## 3. Verifiche (FRA, taglio 2026-10-13, 300 draft dei giocatori forti dopo il taglio)

Connessioni stimate solo con i dati fino al taglio.

| | Premier top-1 | Premier top-3 | Pick Two top-1 | Pick Two top-3 |
|---|---|---|---|---|
| motore | 50,9% | 81,1% | 35,6% | 56,4% |
| + qualita' per coppia | **51,2%** | **81,2%** | 35,6% | 56,5% |
| + payoff/enabler | 47,8% | 78,9% | 33,7% | 54,0% |
| + entrambe | 47,8% | 78,5% | 33,7% | 53,5% |
| (Fase 5: + sinergie per tema) | 48,7% | 79,6% | 35,1% | 54,9% |

Costruttore con entrambe le connessioni (FRA Pick Two): stessi colori 62% (63% senza), magie in comune 81%
(82%); residui -2,69 ± 1,97 e -2,78 ± 2,54. Nessun miglioramento misurabile.

**I payoff nel punteggio peggiorano l'accordo con i giocatori forti, come le sinergie della Fase 5**, anche
usati solo per i payoff presenti nel pool. Tre spiegazioni possibili, che la verifica non separa:
- i giocatori forti non draftano per sinergia piu' di quanto la qualita' delle carte gia' rifletta;
- la proiezione degli enabler futuri sposta troppo il valore a meta' draft;
- l'accordo con i forti non misura la win rate: un pick "per sinergia" puo' essere giusto e contare come
  disaccordo.

Decisione: i payoff restano **fuori dal punteggio** e si mostrano come informazione. Nella UI, sotto le carte
della busta, compaiono "payoff ...: N enabler nel pool", "fa girare X" e "rende di piu' in BR". Le note dei
mazzi elencano i payoff con i loro enabler.

## 4. Tag di TRK rivisti a mano

`sets/TRK.tags.yaml`, `reviewed: true`; l'originale e' nella storia git.

| Tema | Prima | Dopo |
|---|---|---|
| Dilemmi | i payoff ("whenever you face a dilemma") erano tra gli enabler; nessun payoff | 40 enabler (carte modali, comprese le terre con "choose one"), 8 payoff (Garak, Melkotian Adjudicator, Seven of Nine, Obsidian Order Operative, Jett Reno, Tell Me What You See, Gabriel Lorca, The Caretaker) |
| Federation | nessun payoff | 6 payoff; enabler = creature non Borg (conta i tipi di creatura, quindi tema di tipo) |
| Contatori | payoff con segnalini stordimento e missione | solo payoff dei segnalini +1/+1 (M'Benga, Phlox, Rishkar, Dominion Supervisor...) |

Corretti anche i payoff di Officer, artefatti e Station. Cimitero e token non sono rivisti: la loro pendenza
e' 0 nei set con dati.

## File

- `draftbot/synergy/connections.py` (nuovo);
- `priors/{FRA,HOB,MSH,TRK}_connections.yaml`, `priors/connections_prior.yaml`;
- `deckmodel.py` (`short2`), `projection.py` e `build.py` (connessioni), `backtest.py` (`--connections`),
  `buildcheck.py` (`--connections`);
- `live.py` e `ui/static/index.html` (connessioni e giocate da 2 mana);
- `enginecli.py`: `CONNECTIONS_DEFAULT`; i payoff entrano nel punteggio solo con `use_payoffs=True`;
- `tests/test_connections.py` (8 test).

## Da fare

- Quando 17Lands pubblica i game data di TRK: `connections TRK` per misurare qualita' per coppia e payoff;
  ricontrollare i tag dei dilemmi e di Federation con i dati.
- Payoff nel punteggio: provare un peso ridotto (`weight`), o solo nella costruzione finale con una verifica
  sui risultati piu' grande (i 300 draft del build-check hanno rumore di ±2 punti).
- Rivedere i tag di cimitero e token, che probabilmente spiegano le pendenze negative.

Dati: 17Lands (https://www.17lands.com), licenza CC BY 4.0.
