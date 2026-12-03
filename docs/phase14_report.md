# Fase 14 — Carte pesate secondo l'archetipo

Data: 2026-11-29. Richiesta dell'utente: ogni carta ha una coppia di colori di riferimento, e il suo pick va
pesato secondo l'archetipo verso cui si sta andando. Esempio di TRK: una carta verde che milla e riprende un
permanente (First Contact) e' ottima in BG e scarsa in RG, dove il cimitero non serve. Una bomba prevale su
tutto.

## In sintesi

| Pezzo | Stato | Perche' |
|---|---|---|
| qualita' per coppia dai **draft data** (`synergy/draftfit.py`) | **attiva** dove mancano i game data (TRK) | su FRA vale quanto quella dai game data (backtest sotto) |
| database degli archetipi scritto a mano (`sets/TRK.archetypes.yaml`) | spiegazioni nella UI, ripiego per 4 carte con pochi dati | concorda con i draft data (correlazione 0,69) |
| popolarita' per archetipo nello strato di imitazione (`pop_arch`) | **attiva** | FRA Premier +0,4 punti di top-1 [+0,1, +0,7], Pick Two +0,1 [-0,2, +0,4] |
| peso doppio dell'archetipo | no | nessun guadagno (51,1% contro 51,2%) |

## 1. Il problema

Il motore aveva gia' una qualita' per coppia (Fase 11), ma dai game data, che per TRK 17Lands non pubblica
ancora: per TRK era vuota. I draft data invece ci sono e per ogni pick dicono se la carta e' finita nel mazzo
(`pick_maindeck_rate`).

## 2. Misura dai draft data

- Colori del mazzo: i due colori con piu' carte tra i pick finiti in mazzo (almeno 15 carte, 4 del secondo
  colore).
- Per ogni carta giocabile nella coppia del mazzo: quota messa in mazzo (`md`) e quota presa quando era in busta
  (`pk`, esclusi i primi 5 pick del draft).
- Centratura a due vie (carta e coppia), varianza reale dalla covarianza tra due meta' dei draft,
  restringimento verso 0; Premier e Pick Two insieme.
- Conversione in punti di win rate: regressione sulla qualita' per coppia dei game data di FRA, HOB e MSH
  (`priors/draftfit_prior.yaml`): 0,030 per unita' di `md` e 0,028 per unita' di `pk`.

| set | correlazione tra meta' (md / pk) | correlazione con i game data (md / pk) |
|---|---|---|
| FRA | +0,94 / +0,90 (Premier) | +0,55 / +0,51 |
| HOB | | +0,49 / +0,43 |
| MSH | | +0,42 / +0,41 |
| TRK | +0,92 / +0,89 | (nessun game data) |

La qualita' per coppia dei game data ha a sua volta una correlazione tra meta' di 0,4-0,5, quindi +0,5 e'
vicino al massimo possibile. Le vittorie dell'evento per draft non servono (correlazione tra meta' vicina a 0).

## 3. Backtest FRA (taglio 2026-10-13, 300 draft dei giocatori forti dopo il taglio)

Stimato solo con i dati fino al taglio (la scala in punti e' stimata anche su FRA: 2 numeri).

| qualita' per coppia | Premier top-1 | Premier top-3 | Pick Two top-1 | Pick Two top-3 |
|---|---|---|---|---|
| nessuna (Fase 11) | 50,9% | 81,1% | 35,6% | 56,4% |
| dai game data (in uso) | 51,1% | 81,2% | 35,7% | 56,6% |
| **dai draft data** | 51,2% | 81,3% | 36,1% | 56,4% |
| draft data x2 | 51,1% | 81,5% | 36,0% | 56,7% |
| media game + draft | 51,3% | 81,5% | 35,9% | 56,5% |

Le differenze sono nel rumore: **i draft data sostituiscono i game data senza perdere nulla**. Per i set con
game data resta la misura dei game data; per TRK si usano i draft data. Un peso doppio non aiuta.

## 4. Strato di imitazione: popolarita' per archetipo

Nell'esempio reale il motore dava gia' piu' valore a First Contact in BG, ma l'ordine finale lo decide lo strato
di imitazione (Fase 10), che usava solo la popolarita' **globale** delle carte: l'archetipo spariva. Nuova
variabile `pop_arch` = somma su a di P(a) x (frequenza di presa nella coppia a meno la media della carta), in
punti percentuali (dai draft data, salvata in `priors/<SET>_connections.yaml` come `pick_dev`).

Verifica FRA (400 draft di stima fino al taglio, 300 di verifica dopo):

| | Premier top-1 | Pick Two top-1 |
|---|---|---|
| motore | 52,7% | 37,5% |
| strato della Fase 10 | 56,9% | 40,8% |
| **con popolarita' per archetipo** | **57,3%** (+0,4 [+0,1, +0,7]) | 41,0% (+0,1 [-0,2, +0,4]) |

Coefficiente `pop_arch`: +0,09 (Premier) e +0,05 (Pick Two) per punto percentuale. Modelli ristimati su
FRA (prima FRA+EOE e FRA+OM1: EOE e OM1 non erano scaricati in questa sessione).

## 5. Database scritto a mano

`sets/TRK.archetypes.yaml`: i 10 archetipi dalle uncommon d'oro e 180 carte con le coppie in cui funzionano
(+1/+2) o no (-1/-2), con il motivo. Confronto con i draft data di TRK: correlazione 0,69; la coppia migliore
diverge in 6 carte su 176 (Tricorder, Automated Warfare System, Deep Space 9, In the Pale Moonlight, Starfleet
Security, Resistance Is Futile). Scala stimata: 0,43 punti per unita'. Usato per 4 carte senza draft data
sufficienti e nelle spiegazioni ("rende di piu' in BG: milla e riprende un permanente"; "in RG (archetipo
probabile) rende meno"). `reviewed: false`: da rivedere con l'utente.

## 6. Esempi TRK

`python -m draftbot draftfit TRK`:

| carta | meglio | peggio |
|---|---|---|
| First Contact | BG +0,5 | WG -0,7, RG -0,2 |
| General Chang, Cold Warrior | BR +1,3 | UB -1,2 |
| Collective Drone (Borg) | WB +1,4 | BG -1,2 |
| Tell Me What You See (dilemmi) | UB +1,4 | BR -0,7 |
| Academy Instructor | UR +1,3 | RG -0,6 |
| Zefram Cochrane (Spacecraft) | WU +1,2 | UG -0,8 |

Stessa busta (First Contact, Xindi Surveyors, Moopsy, ...), Premier:
- pool RG (90%): 1. Xindi Surveyors (landfall) 48%, 2. Moopsy 35%, 3. First Contact 10%;
- pool BG (91%): 1. Moopsy 54%, 2. First Contact 22%, 3. Xindi Surveyors 21%.

**La bomba prevale:** l'effetto dell'archetipo arriva al massimo a circa 1,5 punti di win rate, una bomba vale
5-10 punti sopra una carta media. Test: `test_bomb_still_beats_archetype_fit`. Dire all'utente che l'effetto
misurato e' piu' piccolo di quanto l'intuizione suggerisce: First Contact passa da +0,5 in BG a -0,2 in RG.

## File

- `draftbot/synergy/draftfit.py` (nuovo), comando `python -m draftbot draftfit <SET>` (`--fit-prior`, `--card`);
- `connections.py`: qualita' per coppia dai draft data senza game data, `pick_dev`, note con il motivo;
- `imitation.py` (`pop_arch`; modelli salvati senza la variabile si leggono con coefficiente 0), `imitationcheck.py`,
  `pick.py`, `live.py`, `enginecli.py`; `backtest.py --draftfit` (corretto anche un errore di argomenti in
  `BacktestResult` con `--connections`);
- `priors/draftfit_prior.yaml`, `priors/TRK_connections.yaml`, `priors/{premier,pick_two}_imitation.yaml`;
- `sets/TRK.archetypes.yaml`; `tests/test_draftfit.py` (6 test).

## Da fare

- Ristimare lo strato di imitazione anche su EOE (Premier) e OM1 (Pick Two), come in Fase 10.
- Rivedere con l'utente `sets/TRK.archetypes.yaml`.
- Quando escono i game data di TRK: `connections TRK` usera' i game data; controllare il confronto.

Dati: 17Lands (https://www.17lands.com), licenza CC BY 4.0.
