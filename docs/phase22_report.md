# Fase 22 — Modello di pick leggero per set (preferenze e affinità)

Data: 2026-12-03. Proposta 6 (idea da RyanSaxe/mtg, Apache-2.0). Solo misura: **nel tool non cambia nulla**.

## In sintesi

| | Strato attuale | Strato + modello leggero | Differenza (95%) |
|---|---|---|---|
| FRA Premier | 57,3% | **65,1%** | +7,8 [+7,0, +8,6] |
| FRA Pick Two | 41,0% | **48,8%** | +7,8 [+6,7, +8,9] |
| EOE Premier | 64,7% | **66,4%** | +1,8 [+1,1, +2,4] |
| OM1 Pick Two | 44,1% | **52,0%** | +7,9 [+6,6, +9,2] |
| TRK Premier | 55,6% | **62,7%** | +7,1 [+6,3, +8,0] |
| TRK Pick Two | 40,6% | **46,9%** | +6,3 [+5,3, +7,4] |

Top-1 sui pick dei giocatori forti dopo il taglio (300 draft), stesso campione e stesso metodo della Fase 10.
Migliora in tutti e sei i casi; il top-3 sale di 4-9 punti. Costo: le scelte si allontanano un po' dal valore
del motore (sezione 4).

## 1. Che cos'è RyanSaxe/mtg

Un transformer in TensorFlow, addestrato per set sui draft data 17Lands: ogni carta ha un vettore imparato di 128
numeri, la busta entra come media dei vettori, il pool come attenzione sui pick precedenti; in uscita la
probabilità di ogni carta della busta. Obiettivo: imitare il pick umano (più peso agli esperti, non verificato
come); nessun termine di win rate; penalità scritte a mano contro le rare prese quando l'umano non le prende e
contro le carte più costose. **Nessuna percentuale di accordo pubblicata**, nessun modello già addestrato; un
secondo modello per il mazzo, non collegato.

## 2. Il modello leggero (`draftbot/engine/affinity.py`)

Per una carta `c` in busta e il pool `P`:

    s(c | P) = b_c + g_c · avanzamento + u_c · media_{p in P} v_p

- `b_c`: preferenza propria della carta; `g_c`: come cambia nel corso del draft;
- `u_c`, `v_p`: vettori corti imparati (12 numeri); il prodotto è l'affinità tra la carta e il pool (colori,
  archetipo, sinergie come le vedono i giocatori).

Softmax sulle carte della busta; in Pick Two sulle coppie, con s(coppia) = s(c1) + s(c2). Le copie uguali contano
come la stessa scelta. Stima per massima verosimiglianza (Adam, minibatch, L2), numpy, nessuna dipendenza nuova.
Gradiente verificato con le differenze finite (`tests/test_affinity.py`).

Tempi qui: lettura dei draft data 10-120 s, stima 15 s - 3 min per set e formato (tutti i draft, 6 epoche).

## 3. Verifica (`draftbot/engine/affinitycheck.py`)

- tutto stimato fino al taglio (FRA 2026-10-13, EOE 2025-08-14, OM1 2025-10-09, TRK 2026-11-17);
- verifica sui 300 draft dei forti dopo il taglio, intervalli al 95% appaiati con bootstrap sui draft;
- il modello leggero entra come variabile in più nello strato di imitazione (logit condizionale), stimato sui
  400 draft della Fase 10; questi 400 draft sono **esclusi** dalla stima del modello leggero.
- TRK non ha game data: modello del mazzo salvato (come nel tool) e colori finali dai draft data.

### Risultati completi (dim 12, tutti i giocatori, tutti i draft fino al taglio)

| | Motore | Strato | Modello da solo | Strato + modello | Top-3 strato → con modello | Coefficiente |
|---|---|---|---|---|---|---|
| FRA Premier | 52,7% | 57,3% | 63,5% | 65,1% | 88,2% → 92,7% | 1,11 |
| FRA Pick Two | 37,5% | 41,0% | 47,8% | 48,8% | 66,0% → 75,4% | 1,07 |
| EOE Premier | 56,0% | 64,7% | 63,1% | 66,4% | 92,6% → 93,6% | 0,74 |
| OM1 Pick Two | 37,5% | 44,1% | 51,3% | 52,0% | 68,2% → 78,2% | 1,03 |
| TRK Premier | 51,5% | 55,6% | 61,0% | 62,7% | 86,8% → 91,0% | 1,12 |
| TRK Pick Two | 36,6% | 40,6% | 46,7% | 46,9% | 65,5% → 73,4% | 1,04 |

Il coefficiente del modello leggero nello strato è vicino a 1 dappertutto (tranne EOE, 0,74): il punteggio è già
sulla scala giusta e un solo coefficiente comune basterebbe.

### Varianti (FRA)

- grandezza dei vettori: 4 numeri 64,8% / 48,4%, 12 numeri 65,1% / 48,8%, 24 numeri 65,0% / 48,7% (Premier /
  Pick Two): conta poco;
- stima su tutti i giocatori o solo sui forti: uguale (65,1% / 65,0% Premier; 48,8% / 49,0% Pick Two).

### Quanti draft servono (strato + modello, top-1)

| draft usati | FRA Premier | FRA Pick Two | EOE Premier | OM1 Pick Two | TRK Premier | TRK Pick Two |
|---|---|---|---|---|---|---|
| strato attuale | 57,3% | 41,0% | 64,7% | 44,1% | 55,6% | 40,6% |
| 1.000 | 63,1% | 47,3% | 65,7% | 51,1% | 61,4% | 46,3% |
| 3.000 | 63,8% | 48,0% | 65,9% | 51,4% | | |
| 10.000 | 64,1% | 48,8% | 66,1% | 52,1% | | |
| tutti | 65,1% | 48,8% | 66,4% | 52,0% | 62,7% | 46,9% |

Con 1.000 draft si ha circa tre quarti del guadagno. I draft sono un campione casuale fino al taglio, non i primi
giorni del set: all'uscita di un set i pick cambiano in fretta, quindi il guadagno dei primi giorni può essere
minore.

EOE: guadagno piccolo e modello da solo più debole dello strato. Non ho trovato il motivo; il motore su EOE
era già il più alto dei quattro set.

## 4. Il costo: valore secondo il motore e scelte fuori colore

Valore perso per pick (punti di win rate attesa: valore massimo del motore meno valore della scelta) e quota di
scelte con carte fuori dagli archetipi probabili (fit per carta < 0,5) dopo il primo terzo del draft.

| | Giocatori forti | Strato | Strato + modello |
|---|---|---|---|
| FRA Premier | 0,056 / 34,7% | 0,030 / 21,8% | 0,041 / 27,8% |
| FRA Pick Two | 0,111 / 42,3% | 0,048 / 30,2% | 0,072 / 34,9% |
| EOE Premier | 0,086 / 20,7% | 0,050 / 13,8% | 0,057 / 15,0% |
| OM1 Pick Two | 0,135 / 33,5% | 0,078 / 27,5% | 0,109 / 31,7% |
| TRK Premier | 0,067 / 28,4% | 0,040 / 17,4% | 0,052 / 23,5% |
| TRK Pick Two | 0,105 / 31,8% | 0,053 / 23,3% | 0,072 / 27,7% |

Sull'intero draft sono circa 0,3-0,6 punti in più di valore perso secondo il motore (es. FRA Premier 0,011 x 42
pick; FRA Pick Two 0,024 x 21). È una misura del motore stesso, che per costruzione dà ragione a sé: i giocatori
forti perdono più di tutti con questa misura e vincono. Non prova che il modello scelga peggio, ma è un costo da
pesare; è lo stesso tipo di scambio della rete di sicurezza (Fase 15).

## 5. Come entrerebbe nel tool (da decidere)

- `update-data` (o Prepara nella UI) stima il modello leggero dai draft data del set: 1-3 minuti, parametri in
  `data/affinity/<SET>_<formato>.npz` (non versionati; nessun dato di set nel codice);
- lo strato di imitazione riceve la variabile `affinity`: coefficienti ristimati con `fit-imitation` su FRA+EOE
  e FRA+OM1 (o un coefficiente comune vicino a 1);
- la rete di sicurezza resta sopra; si misura quanto top-1 costa con il modello nuovo;
- set senza draft data o con meno di 1.000 draft: lo strato attuale, come oggi;
- nella UI: "scelta dei forti NN%" più alta e più affidabile; il valore del motore resta visibile.

## 6. Passi successivi possibili

1. integrazione come sopra, con le verifiche della regola (backtest FRA, strato su FRA/EOE/OM1, `sample-check`);
2. transformer tipo Saxe solo nel cloud, come tetto (il modello leggero con 4 o 24 numeri dà lo stesso
   risultato: il margine di un modello più grande potrebbe essere piccolo);
3. capire EOE.

## File

- `draftbot/engine/affinity.py`: lettura compatta dei draft data, modello, stima, accordo;
- `draftbot/engine/affinitycheck.py`: verifica (`python -m draftbot.engine.affinitycheck FRA premier 2026-10-13
  HOB MSH --dims 12 --max-drafts 1000 0`);
- `draftbot/engine/imitationcheck.py`, `backtest.py`: set senza game data (modello del mazzo salvato, colori finali
  dai draft data); pool e avanzamento salvati con le variabili (cache `*_v22.pkl`);
- `tests/test_affinity.py`: dati sintetici e gradiente.
