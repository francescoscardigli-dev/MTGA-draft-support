# Fase 16 — Piano del draft e segnali (in corso)

Data: 2026-11-29. Richiesta dell'utente: a ogni pick sapere cosa si costruisce, cosa e' aperto e chiuso, la
probabilita' di un buon mazzo nei colori scelti, e cambiare strategia (soprattutto in busta 1) se un archetipo e'
aperto, contando le carte gia' prese utilizzabili. Decisioni dell'utente: fare pannello, segnali per archetipo e
verifica del peso in busta 1; avviso di cambio solo quando il motore lo vede; se la coppia aperta non conviene,
il motivo in una riga.

## 1. Pannello "piano" (fatto, nella UI)

`draftbot/engine/plan.py`, evento `pick` (`plan`), sezione "Piano" della pagina:
- coppia che si costruisce = migliore per mazzo proiettato senza segnali;
- per le 4 coppie migliori: probabilita', mazzo atteso con i segnali (punti rispetto alla coppia attuale),
  apertura (somma dei due colori), carte del pool utilizzabili (giocabili nella coppia, qualita' > -2);
- avviso "cambio plausibile" se la migliore con i segnali non e' quella attuale e la supera di oltre 0,2 punti;
- altrimenti, se la coppia piu' aperta supera l'attuale di almeno 0,5 di apertura, una riga spiega perche' non conviene.

Sul draft dell'utente del 2026-11-29 (Pick Two TRK): RG leggermente chiusa (da -0,4 a -1,0 per pick), UG la piu'
aperta (fino a +2,8). Al P1p3 UG era appena migliore (+0,03, sotto la soglia: nessun avviso); da P1p4 RG ha sempre
piu' carte utilizzabili e mazzo atteso migliore (UG da -0,3 a -3,5): la nota lo spiega a ogni pick.

## 2. Peso dei segnali per momento e segnale per coppia (verifica, FRA, dati fino al 2026-10-13, 950-1100 draft)

Stessa misura del delta della Fase 7 (spostamento della qualita' del mazzo finale realmente ottenuto rispetto alla
proiezione), al variare del taglio; "con coppia": regressione con il segnale per colore e quello per coppia
(offerta delle carte giocabili nella coppia con la qualita' nella coppia, rispetto all'atteso).

| taglio | Pick Two: colore | Pick Two con coppia: colore / coppia | Premier: colore | Premier con coppia: colore / coppia |
|---|---|---|---|---|
| busta 1 pick 3 | +0,10 +- 0,02 | +0,03 / **+0,11 +- 0,04** | +0,02 +- 0,02 | +0,00 / +0,03 +- 0,03 |
| busta 1 pick 5 | +0,20 +- 0,03 | +0,05 / **+0,21 +- 0,06** | +0,06 +- 0,02 | +0,06 / +0,00 +- 0,05 |
| fine busta 1 | +0,25 +- 0,04 | +0,10 / +0,21 +- 0,10 | +0,17 +- 0,07 | +0,27 / -0,16 +- 0,14 |
| inizio busta 2 | +0,22 +- 0,03 | +0,08 / **+0,20 +- 0,06** | +0,17 +- 0,03 | +0,08 / **+0,15 +- 0,05** |

Lettura:
- **un peso piu' alto in busta 1 non e' giustificato**: i segnali letti presto contano meno (pick 3: 0,10 in Pick Two,
  0,02 in Premier), crescono con le buste viste. Il delta in uso (Premier 0,17, Pick Two 0,14) e' quello di fine
  busta 1; in Pick Two i dati fino al taglio danno 0,20-0,25 (differenza di circa 2 errori standard);
- **il segnale per coppia aggiunge informazione**, soprattutto in Pick Two: con entrambi nella regressione il peso
  passa quasi tutto alla coppia (+0,20 +- 0,06 dal pick 5 in poi). In Premier solo dall'inizio della busta 2
  (+0,15 +- 0,05), a fine busta 1 rumore.

## Prossimo passo (da approvare)

Mettere il segnale per coppia nel motore (spostamento delle carte future per coppia con i due pesi stimati) e
verificarlo con il backtest FRA (accordo con i forti) e sulla qualita' del mazzo finale; ristimare il delta del
Pick Two. Entra nei consigli solo se non peggiora.

Comandi: `python -m draftbot.engine.signalcheck FRA pick_two 2026-10-13 HOB MSH`.
