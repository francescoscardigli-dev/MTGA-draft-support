# Fase 16 — Piano del draft e segnali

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

## 3. Segnale per coppia nel motore (fatto, attivo)

`signals.pair_availability`, `SignalBaseline` con l'offerta attesa per coppia (serve la qualita' per coppia del set:
`pair_dev` delle connessioni), `future_shift(..., delta_pair)`, `fit_future_shift_joint` (colore e coppia insieme).

Verifica dell'accordo con i forti (FRA, stima fino al 2026-10-13, 300 draft dopo, wheel attivo):

| | Pick Two motore | Pick Two con strato | Premier motore | Premier con strato |
|---|---|---|---|---|
| nessun flusso | 36,6% | 40,4% | 52,3% | 57,0% |
| flusso per colore (prima in uso) | 37,6% | 40,9% | 52,9% | 57,3% |
| colore + coppia | 37,6% | 40,8% | 53,0% | 57,2% |
| colore + coppia contro colore | +0,0 [-0,2, +0,3] | -0,1 [-0,3, +0,2] | +0,1 [-0,1, +0,3] | -0,2 [-0,4, +0,1] |

Neutro sull'accordo; migliora la previsione della qualita' del mazzo finale (sezione 2). Come per il flusso della
Fase 7 (tarato sui dati, non costa nulla) e' **attivo**. Pesi salvati (`fit-extras FRA`, tutti i dati, 1.080-1.256
campioni): Premier colore +0,097 +- 0,053, coppia +0,103 +- 0,066; Pick Two colore +0,058 +- 0,055, coppia
+0,122 +- 0,066 (prima solo colore: Premier 0,167, Pick Two 0,138). `fit-extras` ha ristimato anche il wheel con lo
stesso metodo e piu' campioni.

Il pannello usa l'apertura misurata per coppia. Draft dell'utente del 2026-11-29 rifatto: al **P1p3** avviso "cambio
plausibile: UG aperta (+2,4), 2 carte utilizzabili, +0,27 punti rispetto a RG" (anche BG +0,23 e WG +0,20: il verde
era aperto, il rosso chiuso). Dal P1p4 RG torna la migliore (piu' carte utilizzabili) e le note lo spiegano.

Comandi: `python -m draftbot.engine.signalcheck FRA pick_two 2026-10-13 HOB MSH [--agreement]`.
