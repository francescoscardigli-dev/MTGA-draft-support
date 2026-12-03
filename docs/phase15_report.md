# Fase 15 — Coerenza dei colori, Pick Two dal Premier, analisi dei cambi di coppia

Data: 2026-11-29. Nasce da un draft Pick Two TRK dell'utente (log del 2026-11-29): "mi sembra confusionario,
tanti colori, non sono sicuro si sia definita una strada".

## In sintesi

| Pezzo | Stato | Perche' |
|---|---|---|
| rete di sicurezza dello strato di imitazione (`pick.guard_committed`) | **attiva** | dimezza il valore perso secondo il motore su 4 set; costa 0,4-1,1 punti di top-1 |
| qualita' delle carte del Pick Two anche dal Premier (`quality_also_from` in `formats/pick_two.yaml`) | **attiva** | stessa grandezza (FRA corr 0,95, massimo 0,96); backtest neutro (35,7% -> 35,8%) |
| strato di imitazione ristimato su FRA+EOE e FRA+OM1 con `pop_arch` | fatto | `pop_arch` positiva su tutti e 4 i set |
| cambi di coppia verso coppie aperte (analisi) | **da discutere con l'utente** | sezione 4 |

## 1. Il draft dell'utente

Pick Two TRK, 21 pick, tutti uguali alla prima scelta del motore (l'utente ha seguito il tool).
- Il motore punta su RG dal P1p3 (62%) e ci resta (65-91%). Il mazzo finale e' RG, non a molti colori.
- Pool: 42 carte, **23 magie giocabili in RG** e 16 fuori colore. Esattamente 23: in fondo al mazzo carte deboli
  (qualita' da -2,2 a -4,0: Warp Core, Genesis Device, The Holodeck, Crystalline Entity da 8 mana, 2 Test of
  Identity). Curva RG: 1/5/9/4/1/1/1/1 (da 1 a 8 mana). Temi: landfall (Xindi Surveyors, Saurian Explorer,
  Exploratory Mission, 4 Temporal Conqueror). Build proposta RG 56,2%.
- Delle 16 carte fuori colore, la maggior parte viene da buste senza due carte RG (P1p6-7, P2p5-7, P3p6-7):
  inevitabili.
- In 5 pick lo strato di imitazione ha preferito una coppia con una carta popolare fuori colore a una coppia
  tutta RG che il motore valutava di piu': P1p3 (Spock), P2p1 (Scotty invece di Astute Terraformer, -0,21 punti),
  P2p2 (Spock invece di Horta), P3p1 (Antagonist Incorporator invece di Silicate Surveyor, RG all'80%, -0,20).

Valutazione: la strada era definita (RG), ma il mazzo e' corto di giocabili per colpa dei pick "da forte" fuori
colore. L'impressione di "tanti colori" viene dal pool (16 carte fuori colore), non dal mazzo.

## 2. Rete di sicurezza

Regola: se un archetipo ha probabilita' >= 0,5, dopo il primo terzo del draft, e la scelta dello strato vale piu'
di 0,10 punti meno della migliore del motore, va prima quella del motore (spiegazione nella UI: "prima perche' i
colori sono decisi e vale di piu' nel mazzo"). Verifica sulle cache delle verifiche dello strato:

| set | top-1 senza -> con | valore perso per pick (punti, motore) |
|---|---|---|
| FRA Premier | 57,6% -> 57,2% | 0,027 -> 0,016 |
| EOE Premier | 64,9% -> 64,2% | 0,042 -> 0,020 |
| FRA Pick Two | 41,3% -> 40,9% | 0,047 -> 0,028 |
| OM1 Pick Two | 44,8% -> 43,7% | 0,070 -> 0,041 |

Accordo con i forti un po' piu' basso, valore del mazzo (secondo il motore) piu' alto: la scelta e' coerente con
la richiesta dell'utente di non disperdersi. Rifatto il draft dell'utente: cambiano P2p1, P2p2, P3p1 (+0,68 punti
in totale secondo il motore).

## 3. Qualita' del Pick Two anche dal Premier

FRA, 261 carte con almeno 500 partite in mano in entrambi i formati: correlazione della GIH WR 0,949, massimo
atteso dato il rumore 0,958, pendenza 0,96. Il Premier ha 3,4 volte le partite (errore medio 0,49 contro 0,87
punti). Media pesata con l'inverso della varianza (`book._pooled`). Backtest FRA Pick Two (taglio 2026-10-13):

| | top-1 | top-3 | valutatore (pendenza, corr) | mazzo proposto - reale |
|---|---|---|---|---|
| solo Pick Two | 35,7% | 56,4% | 1,00, 0,133 | +1,93 |
| Premier + Pick Two | 35,8% | 55,9% | 1,01, 0,133 | +2,02 |

Neutro su FRA (il Pick Two ha gia' abbastanza partite); serve all'inizio di un set. Per TRK, senza game data,
combina i prior dalle scelte dei due formati (l'incertezza combinata e' un po' ottimista: conta il prior due volte).

## 4. Segnali e cambi di coppia (richiesta dell'utente, da discutere)

Richiesta: a ogni pick sapere cosa si costruisce, cosa e' aperto e chiuso, la probabilita' di un buon mazzo nei
colori scelti; cambiare strategia, soprattutto in busta 1, se un archetipo e' aperto, contando le carte gia' prese
utilizzabili nel nuovo archetipo.

Gia' nel motore (Fase 7): offerta per colore rispetto all'atteso per direzione di passaggio; le carte future di
ogni coppia si spostano di delta x segnale (stimato sui draft: Premier +0,17, Pick Two +0,14). Il valore di ogni
coppia usa solo le carte del pool giocabili in quella coppia, quindi conta gia' le carte "riutilizzabili".

Analisi nuova (`python -m draftbot.engine.pivotcheck SET FORMATO`, osservazionale): coppia guida = colori dei primi 4 pick; apertura =
offerta media per colore nei pick 2-7 della busta 1 meno l'atteso; vittorie dell'evento al netto del livello del
giocatore (le cifre assolute hanno uno scarto costante: contano le differenze).

| | FRA Pick Two | FRA Premier | TRK Pick Two | TRK Premier |
|---|---|---|---|---|
| coppia finale aperta - chiusa (terzili) | +3,2 | +3,0 | +2,6 | +2,7 |
| guida chiusa: resta | -6,49 | -5,13 | -5,71 | -4,29 |
| guida chiusa: cambia verso piu' aperta | -5,46 (+1,0 +- 0,6) | -5,58 (-0,5) | -5,97 (-0,3) | -4,60 (-0,3) |
| guida chiusa: cambia verso piu' chiusa | -7,58 | -5,96 | -6,36 | -6,42 |

Lettura:
- essere nella coppia aperta vale circa 3 punti di win rate: i segnali contano;
- **cambiare** verso una coppia aperta dopo i primi 4 pick, in media, recupera poco o nulla (solo FRA Pick Two
  +1 punto); cambiare verso una coppia piu' chiusa costa 1-2 punti;
- quindi il guadagno sta nel leggere presto i segnali, piu' che nel cambiare tardi. In Pick Two (4 giocatori)
  l'effetto dei vicini e' piu' forte.

Proposte per la discussione:
1. **Pannello "piano"** nella UI a ogni pick: coppia che si sta costruendo; per le 3-4 coppie migliori il mazzo
   atteso (win rate), l'apertura, le carte del pool giocabili; un avviso quando una coppia alternativa supera
   quella attuale ("cambio plausibile: UB aperto, 9 carte gia' utilizzabili, mazzo atteso +0,8").
2. **Segnali per archetipo** oltre che per colore: carte specifiche di una coppia (database della Fase 14) che
   arrivano tardi. Da verificare sui dati come in Fase 7.
3. **Peso dei segnali**: delta e' stimato sui dati; si puo' verificare se un delta piu' alto in busta 1 migliora
   la qualita' del mazzo finale nei draft (non l'accordo con i forti).

## File

- `draftbot/engine/pick.py` (`guard_committed`, `Option.guarded`), `review.py` (popolarita' per archetipo);
- `draftbot/engine/book.py` (`pool_with`, `_pooled`), `config.py` (`quality_also_from`), `formats/pick_two.yaml`,
  `enginecli.py`, `backtest.py --quality-pool`;
- `priors/premier_imitation.yaml` (FRA+EOE, 56.700 pick), `priors/pick_two_imitation.yaml` (FRA+OM1, 29.172 pick);
- test: `test_guard_puts_engine_best_first_when_committed`.

Dati: 17Lands (https://www.17lands.com), licenza CC BY 4.0.
