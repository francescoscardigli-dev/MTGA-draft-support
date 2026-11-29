# Fase 13 — Interazione (rimozioni e contromagie)

Data: 2026-11-29. Analisi preliminare: `docs/interaction_report.md`. Le richieste dell'utente:
- contare le interazioni nel mazzo;
- verificare se la GIH WR ne cattura gia' il valore;
- capire quando le prendono i giocatori forti;
- dare valore alle rimozioni fuori colore, che non si giocano in curva;
- legare il valore di una rimozione a quante se ne hanno gia', con un obiettivo di 4-5.

## In sintesi

| Pezzo | Stato | Perche' |
|---|---|---|
| riconoscimento delle interazioni dal testo (`engine/interaction.py`) | attivo | TRK 38, FRA 52, HOB 27, MSH 52 carte; controllato a mano su TRK |
| valutatore di mazzo: `n_inter` e `splash_inter` | **attivo** (costruttore di mazzi) | build-check migliore in FRA e HOB |
| interazione al pick, lineare | spento | backtest: Premier top-1 da 50,6% a 45,4%, Pick Two da 35,8% a 32,9% |
| interazione al pick con obiettivo (idea dell'utente) | **spento, da decidere con l'utente** | obiettivo 4: -0,7 punti di top-1 in Pick Two, -0,8 in Premier; obiettivo 5: -1,0 e -1,9 |
| rimozioni fuori colore al pick | spento | e' la parte che peggiora di piu' (Premier fino a 44,5%) |
| UI | attiva | "interazione" sotto le carte della busta, conteggio nel pool, avviso nei mazzi sotto 5 |

## Riconoscimento

Regole frase per frase sul testo Oracle. E' **rimozione** un'azione che toglie una minaccia (destroy, exile,
danni, -N/-N, fight, sacrificio forzato, rimessa nel grimorio, "can't attack or block") su una creatura o un
permanente dell'avversario.

Esclusi:
- danni solo ai giocatori (Tea, Earl Grey, Hot);
- effetti sul cimitero o sulle proprie creature (Test of Priorities, Blastoneuron);
- soli artefatti o incantesimi (Hull Breach, Perils of the Past);
- "can't block" (La'An);
- 1 danno alla morte (Munitions Enthusiast);
- costi delle abilita' attivate.

Contromagia: "counter target ... spell". Eccezioni a mano per set: chiave `interaction` (`add`, `remove`) in
`sets/<SET>.tags.yaml`.

## Valutatore di mazzo

Coefficienti ristimati su FRA, HOB e MSH (punti di win rate):

| | Pick Two | Premier |
|---|---|---|
| `n_inter` (per carta di interazione) | +0,43 | +0,51 |
| `splash_inter` (per rimozione splashata, rispetto a un'altra carta splashata) | +0,45 | +0,29 |
| `short2` | -0,52 | -0,04 |

In Premier `short2` cala da -0,15 a -0,04 perche' parte dell'effetto della curva passa all'interazione.

Build-check (300 pool di giocatori forti, senza dati futuri):

| | FRA P2 senza | FRA P2 con | HOB P2 senza | HOB P2 con |
|---|---|---|---|---|
| stessi colori principali | 63% | 65% | 82% | 82% |
| residuo, stessi colori della nostra build | -2,50 ± 1,95 | -1,74 ± 1,91 | -1,68 ± 1,68 | -1,38 ± 1,68 |
| residuo, colori diversi | -3,11 ± 2,60 | -4,62 ± 2,69 | -3,67 ± 3,71 | -5,07 ± 3,70 |

La distanza tra "colori diversi" e "stessi colori" (piu' grande = il costruttore sceglie meglio) passa da 0,6
a 2,9 punti in FRA e da 2,0 a 3,7 in HOB. Il rumore e' grande, ma la direzione e' la stessa nei due set.

## Al pick (backtest FRA, taglio 2026-10-13, 300 draft dei giocatori forti)

| variante | Pick Two top-1 / top-3 | Premier top-1 / top-3 |
|---|---|---|
| motore (senza interazione al pick) | **35,7% / 56,4%** | **50,8% / 81,1%** |
| interazione con obiettivo 4 | 35,0% / 55,2% | 50,0% / 80,0% |
| interazione con obiettivo 5 | 34,7% / 54,2% | 48,9% / 79,3% |
| interazione lineare | 32,9% / 51,8% | 45,4% / 77,1% |
| lineare + fuori colore | 33,4% / 53,0% | 44,5% / 76,4% |

Come funziona l'obiettivo: il motore proietta le interazioni del mazzo finale (quelle prese nei colori
dell'archetipo, piu' quelle attese dalle buste restanti, secondo la frequenza nel set). Una rimozione vale il
coefficiente del valutatore solo finche' la proiezione e' sotto l'obiettivo. A inizio draft la spinta e' piccola
perche' le rimozioni si aspettano; a draft avanzato con 0-1 rimozioni cresce; sopra l'obiettivo e' zero.

Lettura dei risultati:
- piu' si spinge sulle rimozioni, piu' ci si allontana dai giocatori forti;
- l'obiettivo 4 e' quasi neutro (-0,7/-0,8 punti), ma non migliora;
- i dati dei mazzi dicono che le rimozioni fanno vincere (lineare, senza calo fino a 7 o piu'). L'accordo con i
  forti misura invece l'imitazione: i due criteri qui non coincidono;
- la soglia a 4-5 e' l'idea dell'utente e non viene dai dati.

Decisione per ora: al pick **spento** (`PICK_INTERACTION = False` in `engine/projection.py`, obiettivo in
`INTER_TARGET`). **Da decidere con l'utente** se accenderlo con obiettivo 4, accettando circa 0,7 punti di
accordo in meno, magari come opzione della UI.

## File

- nuovi: `draftbot/engine/interaction.py`, `tests/test_interaction.py`;
- modificati: `book.py` (`Card.interaction`), `deckmodel.py` (`n_inter`, `splash_inter`), `projection.py`
  (`interaction_value`, `inter_rate`, obiettivo; spento al pick), `backtest.py` (`--interaction`), `live.py` e
  `index.html` (UI);
- ristimati: `priors/pick_two_deck.yaml`, `priors/premier_deck.yaml`;
- test: 130.

Dati: 17Lands (https://www.17lands.com), licenza CC BY 4.0.
