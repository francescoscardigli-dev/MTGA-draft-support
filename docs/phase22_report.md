# Fase 22 — Modello di pick leggero per set (preferenze e affinità)

Data: 2026-12-03. Proposta 6 (idea da RyanSaxe/mtg, Apache-2.0). Fase 22 e 22b: misura. **Fase 22c (in fondo): integrato nel tool** (versione 3).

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

---

# Fase 22b — Ultimi pick di ogni busta, terre base, calibrazione

Data: 2026-12-03, dopo gli esempi sul draft UB dell'utente (FRA Premier del 2026-12-01). Strumento:
`draftbot/engine/latecheck.py` (stessi pick e stessa cache della Fase 22). "Pick che contano": tutti tranne gli
ultimi 3 di ogni busta in Premier e gli ultimi 2 turni in Pick Two.

## 1. Gli ultimi pick di ogni busta (ipotesi dell'utente)

Quota di carte messe in mazzo dai giocatori forti, per posizione nella busta (draft data):

| | 1 | 4 | 6 | 8 | 9 | 10 | 11 | 12 | 13 | 14 |
|---|---|---|---|---|---|---|---|---|---|---|
| FRA Premier | 85% | 81% | 76% | 66% | 54% | 44% | 34% | 24% | 14% | 9% |
| TRK Premier | 84% | 81% | 75% | 67% | 57% | 49% | 38% | 28% | 18% | 13% |

Pick Two (turni 1-7): FRA 83%, 81%, 77%, 70%, 48%, **30%, 15%**; TRK 82%, 81%, 77%, 71%, 50%, **33%, 17%**.
**Confermato**: negli ultimi pick si sceglie tra carte che quasi mai si giocano.

Effetti:
- **sull'accordo**: l'ultimo pick è sempre 100% (una carta sola) e gli ultimi gonfiano le percentuali. Sui soli
  pick che contano i numeri scendono di 4-13 punti, ma il guadagno del modello leggero resta:

| top-1 sui pick che contano | Strato | Strato + modello | Differenza (95%) |
|---|---|---|---|
| FRA Premier | 52,7% | 59,2% | +6,5 [+5,7, +7,4] |
| FRA Pick Two | 29,2% | 36,2% | +7,0 [+5,7, +8,3] |
| EOE Premier | 59,3% | 61,4% | +2,2 [+1,3, +2,9] |
| OM1 Pick Two | 32,3% | 40,3% | +8,0 [+6,4, +9,5] |
| TRK Premier | 50,2% | 56,3% | +6,0 [+5,0, +7,0] |
| TRK Pick Two | 28,0% | 33,7% | +5,7 [+4,4, +7,1] |

- **sulla stima** (togliere gli ultimi pick dai dati con cui si stimano strato e modello): sui pick che contano
  da +0,0 a +0,5 punti, quasi sempre con l'intervallo che tocca lo 0. Effetto piccolo ma mai negativo.
- **sul mazzo**: le carte degli ultimi pick finiscono raramente nel mazzo, quindi anche un errore li' costa poco.

D'ora in poi le verifiche riportano anche l'accordo sui pick che contano.

## 2. Terre base

Lo strato in uso mette prima una terra base in circa il 3% dei pick (FRA Premier 357 su 12.600, Pick Two 190 su
6.300; TRK 363 e 167), sempre a fine busta. Motivo: qualita' 0 per convenzione (le carte deboli sono negative),
popolarita' di ripiego 0,5 (le basi non hanno ATA) e "adatte" a ogni archetipo. I forti prendono una base quando
c'e' un'alternativa in 12 pick su 12.600 (FRA Premier).

Regola: un'opzione con una terra base va in fondo se ce n'e' una senza. Pick che contano: +0,2/+0,3 punti in
tutti i casi (intervalli sopra 0); ultimi pick FRA Premier 74% -> 84%. Il modello leggero da solo non mette mai
prima una base (la regola non cambia nulla). **Attiva nel tool** (`imitation.rerank`), perche' migliora ovunque.

## 3. Calibrazione ("scelta dei forti NN%")

Fasce della probabilita' della prima scelta, sui pick che contano: probabilita' detta e frequenza reale.

- **Strato in uso**: ben calibrato in Premier (FRA: detta 84% -> reale 86%, 95% -> 92%; TRK 84% -> 84%, 93% ->
  89%); in Pick Two prudente su OM1 (detta 67% -> reale 82%), poche scelte sopra l'80%.
- **Strato + modello**: in Premier ancora buono fino all'80%, un po' troppo sicuro sopra (FRA 85% -> 81%, 95% ->
  91%; TRK 94% -> 88%). In **Pick Two troppo sicuro** sopra il 60%: FRA 94% -> 69%, TRK 94% -> 74%, 85% -> 62%.
  Il 94% su Fatehold Annex nel draft dell'utente e' di questo tipo.

Correzione da provare all'integrazione: una "temperatura" (si dividono i punteggi per un numero stimato sui dati di
stima, separato per formato), che abbassa le probabilita' troppo alte senza cambiare l'ordine delle scelte.


# Fase 22c — Il modello dei pick nel tool

Data: 2026-12-03/04. Fatto in autonomia su indicazione dell'utente ("procedi in modo indipendente"), con la regola
di sempre: entra solo se le verifiche senza dati futuri non peggiorano. **Non peggiorano in nessun caso: attivo.**

## 1. Come funziona nel tool

- **Prepara** (pagina iniziale) stima il modello dei pick del set e formato scelti sui draft data 17Lands
  (`fit_for_set`: tutti i giocatori, al massimo 20.000 draft, senza gli ultimi pick di ogni busta, 12 numeri per
  carta). TRK qui: Premier 20.000 draft in circa 100 s, Pick Two 12.359 draft in circa 25 s (sul PC dell'utente
  forse il doppio). Salvato in `data/affinity/<SET>_<formato>.npz`; si ristima solo se i draft data cambiano
  (`is_current`). Sotto i 1.000 draft non si stima (marcatore `.pochi.json`) e resta lo strato di prima.
- **Strato di imitazione con 13 variabili** (`priors/premier_imitation_affinity.yaml`,
  `priors/pick_two_imitation_affinity.yaml`): le 12 di prima piu' il punteggio del modello dei pick dell'opzione
  (Pick Two: somma delle due carte). Si usa solo se ci sono sia il file del set sia quello dei coefficienti
  (`live.load_engine`); altrimenti lo strato di prima (`priors/<formato>_imitation.yaml`, invariato).
- Restano: rete di sicurezza (Fase 15), terre base in fondo (Fase 22b). Il backtest del motore e il costruttore
  di mazzi non usano lo strato: invariati per costruzione.
- UI: sotto ogni opzione "dai pick dei giocatori: con il tuo pool +x (la alzano A, B) (la abbassano C)".
- Comandi: `draftbot fit-affinity SET [--format] [--force]`; `fit-imitation ... --affinity`;
  `sample-check ... --pick-model campione|off`.

## 2. Stima dei coefficienti (`engine/imitationfit.py`, `docs/backtest/imitazione_affinita_*.txt`)

Come lo strato in uso: Premier su FRA + EOE, Pick Two su FRA + OM1, 400 draft di forti per set fino al taglio
(stima) e 300 dopo (verifica), senza gli ultimi pick di ogni busta. Il modello dei pick di ogni set e' stimato fino
al taglio e senza i draft di stima dello strato.

Verifica fuori campione (coefficienti sui soli pick di stima), top-1 sui pick che contano:

| | Strato in uso | Strato con il modello | Differenza (95%) |
|---|---|---|---|
| FRA Premier | 53,4% | 58,6% | +5,3 [+4,4, +6,1] |
| EOE Premier | 59,6% | 60,7% | +1,1 [+0,3, +1,9] |
| FRA Pick Two | 29,6% | 36,3% | +6,7 [+5,3, +8,0] |
| OM1 Pick Two | 33,5% | 41,1% | +7,5 [+5,8, +9,2] |
| **TRK Premier** (set mai visto dai coefficienti salvati) | 50,9% | 56,8% | +5,9 [+5,1, +6,7] |
| **TRK Pick Two** (idem) | 27,3% | 34,5% | +7,2 [+6,0, +8,6] |

Su tutti i pick (ultimi compresi): FRA Premier 57,6 -> 64,4%, FRA Pick Two 41,3 -> 48,8%, TRK Premier 56,0 ->
63,0%, TRK Pick Two 39,9 -> 47,3%. Guadagni un po' sotto la Fase 22 (+7-8) perche' qui i coefficienti sono comuni
a due set, come nel tool, e non stimati set per set.

Coefficiente del modello dei pick: Premier +0,88, Pick Two +1,01 (le altre variabili restano con lo stesso segno;
il peso del valore del motore scende ma resta il piu' alto: Premier +1,56, Pick Two +0,88).

## 3. Temperatura e calibrazione

Temperatura stimata sui pick di verifica (non sugli ultimi pick): **0,96 in entrambi i formati**, cioe' nessuna
correzione utile. La troppa sicurezza della Fase 22b veniva in buona parte dagli ultimi pick nella stima:
toltili, le fasce grandi sono calibrate. Resta un po' troppo sicuro in alto, su pochi pick:

- Premier (FRA, EOE, TRK): detta 85% -> reale 78-81%; detta 95% -> reale 90-91%.
- Pick Two: detta 69% -> reale 59-63%; sopra l'80% (circa 3% dei pick) detta 85-94% -> reale 63-83%.

Una temperatura sola non lo corregge (abbasserebbe anche le fasce giuste). Da tenere a mente leggendo "scelta dei
forti 94%" in Pick Two.

## 4. Campione fisso (`sample-check`, 300 draft dei forti per set e formato)

Modello dei pick stimato **senza i draft del campione** (`data/affinity/<SET>_<formato>_campione.npz`).
HOB e MSH non sono mai entrati nella stima dei coefficienti (FRA ed EOE si').

| | Strato in uso | Strato con il modello | Differenza |
|---|---|---|---|
| FRA Premier | 58,7% | 62,5% | +3,8 |
| FRA Pick Two | 44,1% | 48,3% | +4,2 |
| HOB Premier | 63,0% | 67,1% | +4,1 |
| HOB Pick Two | 47,5% | 53,7% | +6,2 |
| MSH Premier | 59,7% | 63,5% | +3,8 |
| MSH Pick Two | 43,6% | 47,4% | +3,9 |
| EOE Premier | 64,3% | 66,2% | +2,0 |

Intervalli al 95% delle due colonne larghi circa ±1,1 punti ciascuno, non appaiati; le differenze sono 2-6 volte
quella larghezza. Sui draft con almeno 5 vittorie (Premier) o 4 (Pick Two) differenze simili (+1,5/+6,1).
Riferimenti cambiati rispetto alla Fase 18 (FRA 56,2% / 42,1%) per le terre base in fondo e il resto delle
Fasi 19-22b.

## 5. Costo e limiti

- Come in Fase 22 (sezione 4): secondo il motore si perde in media +0,3/0,6 punti di win rate attesa per draft
  in piu' e ci sono un po' piu' di scelte fuori dai colori probabili (sempre meno dei forti). La rete di sicurezza
  resta.
- Prova dal vivo sul log reale Pick Two TRK (fixture): 21 eventi di pick, modello attivo, spiegazioni presenti.
- Non provato sul PC dell'utente: tempo di Prepara su Windows (lettura dei draft data + stima, stimato 1-3 minuti
  la prima volta per set e formato).
- Un set nuovo con meno di 1.000 draft nei draft data usa lo strato di prima finche' non ce ne sono abbastanza.

## File

- `draftbot/engine/imitationfit.py` (stima con il modello dei pick e temperatura), `affinity.py` (`fit_for_set`,
  `is_current`, `explain`, `option_affinity`), `imitation.py` (variabile `affinity`, temperatura, terre base),
  `live.py`, `pick.py`, `sample.py`, `enginecli.py` (`fit-affinity`), `ui/server.py` (Prepara),
  `ui/static/common.js`.
- `priors/premier_imitation_affinity.yaml`, `priors/pick_two_imitation_affinity.yaml`.
- `docs/backtest/imitazione_affinita_premier.txt`, `docs/backtest/imitazione_affinita_pick_two.txt`.
