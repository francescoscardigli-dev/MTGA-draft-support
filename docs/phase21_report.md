# Fase 21: copie multiple

Proposta dell'utente (2026-12-01): alcune carte si vogliono in più copie, di altre ne basta una. Il motore conta
ogni copia come la prima: ha senso evitare le doppie che poi non si giocano?

Strumento: `python -m draftbot.engine.copycheck SET ...` (`engine/copycheck.py`). Tabelle complete in
`docs/phase21_data.md`.

**Dati:** game data pubblici 17Lands di 15 set: FRA, HOB, MSH, EOE, OM1, SOS, TMT, ECL, TLA, FIN, TDM, DFT, FDN,
DSK, BLB (Premier; Pick Two dove c'è). In tutto 2.064.530 mazzi e 9,05 milioni di partite. Per ogni mazzo i game
data hanno le copie giocate (`deck_`) e quelle rimaste fuori (`sideboard_`).

**Famiglie** (dal testo, nessun dato di set nel codice): leggendaria, contromagia, morso/lotta, rimozione,
supporto (equipaggiamenti e aure), creatura fino a 2 mana, creatura da 3-4, creatura da 5+, altra magia.

## 1. Cosa fanno i giocatori

Tra chi possiede almeno 2 copie di una carta e ne gioca almeno una, quota che gioca anche la seconda
(giocatori forti):

| famiglia | gioca anche la seconda |
|---|---|
| morso | 93% |
| rimozione | 90% |
| creatura fino a 2 | 88% |
| leggendaria | 83% |
| creatura 3-4 | 82% |
| contromagia | 78% |
| creatura 5+ | 77% |
| altra magia | 76% |
| supporto | 73% |

Per rarità: comuni 81%, non comuni 89%, rare e mitiche 95%.

**Cosa decide se la seconda copia resta fuori è soprattutto la qualità della carta, non il fatto che sia una
copia.** Carte buone in 2 copie si giocano entrambe quasi sempre: Extended Absence 99%, Mindseeker Oculus 100%,
Vampire Nighthawk 100%. Le carte deboli no: Macabre Waltz 17%, Negate 6%. Il motore lo gestisce già: proietta il
mazzo finale con le 23 carte migliori, quindi una seconda copia debole vale poco.

## 2. Quanto vale una copia in più

Residuo del mazzo (win rate reale meno quella prevista dal valutatore, che conta ogni copia con la sua qualità),
per famiglia: copia in più meno prima copia, in punti di win rate.

| famiglia | tutti | ± | Premier | Pick Two |
|---|---|---|---|---|
| **leggendaria** | **−0,21** | 0,03 | −0,17 ± 0,04 | **−0,35 ± 0,08** |
| contromagia | +0,14 | 0,07 | +0,14 | +0,17 ± 0,31 |
| morso | −0,04 | 0,08 | −0,02 | −0,20 ± 0,26 |
| rimozione | +0,02 | 0,02 | +0,02 | +0,10 |
| supporto | −0,01 | 0,05 | +0,01 | −0,37 ± 0,22 |
| creatura fino a 2 | +0,21 | 0,02 | +0,21 | +0,20 |
| creatura 3-4 | +0,20 | 0,02 | +0,20 | +0,22 |
| creatura 5+ | +0,12 | 0,04 | +0,12 | +0,12 |
| altra magia | +0,20 | 0,02 | +0,19 | +0,25 |

- **Leggendarie:** la copia in più vale meno, in modo coerente. È negativa in 12 set su 15; gli altri 3 sono vicini
  a 0 con errori grandi. È l'unico caso in cui la tua intuizione trova riscontro.
- **Tutte le altre famiglie:** la copia in più non vale meno della prima. Per creature e magie comuni vale anzi
  circa 0,2 punti in più. È probabilmente coerenza del mazzo, che il valutatore non vede; non lo uso.
- **Contromagie:** nessuna perdita, ma i dati sono rumorosi e il segno cambia da set a set.

## 3. Verifiche senza dati futuri (FRA, modelli fino al 2026-10-13, 300 draft di forti dal 2026-10-14)

Penalità per copia in più di un leggendario: −0,17 punti in Premier, −0,35 in Pick Two.

**Pick (backtest, accordo con i giocatori forti):**

| | top-1 senza | top-1 con | top-3 senza | top-3 con |
|---|---|---|---|---|
| Premier | 50,8% | 50,7% | 81,1% | 81,0% |
| Pick Two | 35,7% | 35,4% | 56,4% | 56,3% |

Peggiora di poco (−0,1 e −0,3 punti), quindi **nei pick non entra**. I forti stessi giocano la seconda
leggendaria l'83% delle volte.

**Costruttore di mazzi (build-check):**

| | stessi colori | magie in comune | stesse terre |
|---|---|---|---|
| Premier, senza | 80% | 85% | 74% |
| Premier, con | 80% | 85% | 73% |
| Pick Two, senza | 65% | 82% | 77% |
| Pick Two, con | 65% | 82% | 77% |

Il risultato è **neutro**, e il test sui risultati non cambia entro l'errore. Le tabelle "senza" hanno già acceso il
termine della Fase 20.

## Conclusione e proposta

- **L'idea "evitare le doppie che non si giocano" è già coperta:** le doppie che restano fuori sono carte deboli,
  e il motore le valuta già poco.
- **L'unico effetto reale riguarda le leggendarie:** circa −0,2 punti per copia in più (−0,35 in Pick Two). È
  piccolo, e nei pick peggiora un poco l'accordo.
- **Proposta:** penalità sulle leggendarie **solo nel costruttore di mazzi** (neutra nella verifica): con due
  leggendarie uguali di valore simile a un'altra carta, il costruttore preferisce l'altra. Nei pick resta spenta.
  File: `priors/copies.yaml` (`active`, `in_builder`, `in_pick`).

**Decisione (2026-12-01):** l'utente ha scelto di accendere la penalità solo nel costruttore di mazzi.

Correzione di metodo trovata in questa fase: senza i draft data di HOB e MSH il prior delle verifiche era vuoto. Vedi
`docs/phase20_report.md`, sezione "Correzione".
