# TRK nei coefficienti (versione 6, 2026-12-09)

Dopo i game data TRK pubblicati da 17Lands il 2026-12-08 (partite dal 2026-11-10 al 2026-12-05). Tre modifiche,
tutte approvate dall'utente. Dati: 17Lands (https://www.17lands.com), licenza CC BY 4.0.

## 1. TRK senza decadimento dei game data

`calibrate TRK --prior-sets FRA HOB MSH`: errore delle qualita' (RMSE in punti di GIH WR) piu' basso senza
decadimento: Premier 0,52 contro 0,63 con emivita 7 giorni; Pick Two 0,74 contro 0,82 con emivita 14.
Implementazione: campo `half_life` per formato in `sets/<SET>.yaml` (`null` = nessun decadimento), applicato in
`load_book` al posto dell'emivita di `priors/<formato>.yaml`; gli altri set non cambiano.

## 2. Strato di imitazione ristimato con TRK

`fit-imitation ... --affinity`: Premier FRA:2026-10-13 EOE:2025-08-14 **TRK:2026-11-24**, Pick Two
FRA:2026-10-13 OM1:2025-10-09 **TRK:2026-11-24** (prior FRA HOB MSH; resoconti in
`docs/backtest/imitazione_affinita_trk_*.txt`). Peso del modello dei pick: Premier 0,88 -> 0,96, Pick Two circa
1,0; le altre variabili tengono il segno.

Verifica fuori campione della regola su TRK (pick che contano, strato senza -> con il modello dei pick):
Premier 50,2 -> 56,8% (+6,6 [+5,6, +7,6]), Pick Two 30,0 -> 36,4% (+6,4 [+5,0, +7,9]).

## 3. Valutatore del mazzo ristimato su FRA+HOB+MSH+TRK

`fit-deck-model --sets FRA HOB MSH TRK` (Premier 300.408 mazzi). Coefficienti vicini ai precedenti (es. splash
Premier -2,95 -> -2,30 punti).

Il backtest FRA e `build-check` **non** verificano questa modifica: ristimano il loro valutatore su FRA fino al
taglio e ignorano quello salvato (esiti identici riga per riga). Verifica usata: previsione della win rate dei mazzi
di set mai visti da nessuno dei due modelli (al netto del giocatore, pesata per partite, bootstrap 300):

| | mazzi | correlazione vecchio -> nuovo | differenza (95%) | errore quadratico (punti^2) |
|---|---|---|---|---|
| EOE Premier | 130.002 | 0,1173 -> 0,1177 | +0,0004 [+0,0001, +0,0007] | 522,56 -> 522,50 (-0,06 [-0,09, -0,02]) |
| OM1 Pick Two | 66.582 | 0,1419 -> 0,1420 | +0,0001 [-0,0002, +0,0004] | 790,19 -> 790,18 (-0,01 [-0,09, +0,06]) |

Pendenza (attesa 1): EOE 1,12 -> 1,14, OM1 1,01 -> 1,03.

## 4. Campione fisso (`sample-check`, 300 draft dei forti, top-1 con i forti)

| | vecchio | + strato con TRK | + valutatore con TRK |
|---|---|---|---|
| FRA Premier | 62,54% | 62,42% | 62,51% |
| HOB Premier | 67,11% | 67,24% | 67,16% |
| MSH Premier | 63,46% | 63,40% | 63,36% |
| EOE Premier | 66,21% | 66,00% | 65,89% |
| FRA Pick Two | 48,32% | 48,46% | 48,49% |
| HOB Pick Two | 53,67% | 53,60% | 53,60% |
| MSH Pick Two | 47,46% | 47,48% | 47,46% |

Intervalli al 95% di ogni misura circa +-1 punto (Premier) e +-1,2 (Pick Two), non appaiati: tutte le differenze
(entro 0,3 punti) sono rumore. Per TRK e OM1 il campione fisso non esiste; per TRK un confronto equo non e'
possibile (i coefficienti nuovi hanno visto i pick TRK). Conclusione: nessuna verifica peggiora; il guadagno su
TRK e' un'ipotesi, non una misura.
