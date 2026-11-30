# Fase 18: campione fisso di draft di giocatori forti

**Obiettivo (proposta dell'utente).** Un campione fisso di draft di giocatori forti, salvato nel repository, per
misurare ogni modifica del motore sempre sugli stessi draft, senza riscaricare i dati 17Lands.

## 1. Criteri (decisi con l'utente)

- **Giocatori forti:** fascia di win rate 17Lands ≥ 58%.
- **Draft dalla terza settimana del formato in poi:** le prime 2 settimane si escludono perché il meta si
  assesta.
- **Estrazione casuale riproducibile:** in base all'hash del draft id, 1000 draft completi per set e formato.
- **Sottogruppo "mazzi forti":** per ogni draft si salvano vittorie e sconfitte, e il sottogruppo è
  - Premier: almeno 5 vittorie su 7;
  - Pick Two: 4 vittorie, il massimo (si gioca fino a 4 vittorie o 2 sconfitte).

  In entrambi i formati il sottogruppo è circa un terzo dei draft dei forti.

Le vittorie da sole non bastano come criterio. Tra i mazzi FRA Premier con 5+ vittorie, solo il 46% è di
giocatori forti: il risultato di un singolo evento dipende molto dalla fortuna. Per questo il criterio base
resta la fascia del giocatore, e i mazzi forti sono un secondo numero.

## 2. Il campione

File: `samples/<SET>_<formato>.json.gz`, 3 MB in tutto. Ogni draft contiene, per ogni pick, le carte della
busta e quelle prese; il pool si ricostruisce dai pick precedenti.

| Caso | Draft | Dal | Mazzi forti |
|---|---|---|---|
| FRA Premier | 1000 | 2026-10-13 | 326 (≥5 vittorie) |
| FRA Pick Two | 1000 | 2026-10-13 | 308 (4 vittorie) |
| HOB Premier | 1000 | 2026-08-25 | 392 |
| HOB Pick Two | 1000 | 2026-08-25 | 343 |
| MSH Premier | 1000 | 2026-07-07 | 322 |
| MSH Pick Two | 1000 | 2026-07-07 | 306 |
| EOE Premier | 1000 | 2025-08-12 | 326 |

Il pool ricostruito dai pick coincide con quello di 17Lands in tutti i pick, tranne MSH Pick Two. Lì le
colonne `pool_` di 17Lands contengono solo la prima delle due carte prese a ogni pick, che è un difetto del
dataset. Nel campione il pool è completo, ricostruito dai pick, e il file lo segnala nel campo `note`. Le
stime del motore non usano MSH Pick Two, quindi non sono toccate. La Fase 17 su MSH Pick Two invece sì: il
limite è annotato nel suo report.

**TRK non c'è ancora.** I dati 17Lands vanno dal 10 al 22 novembre, cioè meno delle 2 settimane da escludere.
Si costruisce con `sample-build TRK --format pick_two` quando escono i dati successivi.

## 3. Valori di riferimento del motore attuale

Il motore è quello completo della UI (segnali, wheel, strato di imitazione). Accordo top-1 con la scelta del
giocatore sui primi 300 draft di ogni campione, con intervallo bootstrap sui draft:

| Caso | Pick | Top-1 forti | Top-1 mazzi forti |
|---|---|---|---|
| FRA Premier | 12.600 | 56,2% [55,2; 57,3] | 57,9% [55,8; 59,8] (98 draft) |
| FRA Pick Two | 4.200 | 42,1% [40,8; 43,3] | 42,3% [40,3; 44,3] (104) |
| HOB Premier | 12.600 | 60,6% [59,5; 61,6] | 61,9% [60,0; 63,7] (115) |
| HOB Pick Two | 4.200 | 45,4% [44,0; 46,8] | 47,1% [44,8; 49,4] (113) |
| MSH Premier | 12.600 | 56,4% [55,2; 57,6] | 57,7% [55,6; 59,7] (93) |
| MSH Pick Two | 4.200 | 41,0% [39,7; 42,4] | 41,9% [39,7; 44,4] (92) |
| EOE Premier | 12.600 | 64,3% [63,2; 65,3] | 64,8% [63,1; 66,4] (101) |

Tempo: circa 2,5 minuti per 300 draft in Premier, un po' di più in Pick Two.

**Lettura.**
- In tutti i 7 casi il motore va un po' più d'accordo con i mazzi forti che con i forti in generale (da +0,2 a
  +1,7 punti). La direzione è buona, ma le differenze stanno dentro gli intervalli.
- **I livelli tra set non sono confrontabili.** Le ragioni:
  - la qualità delle carte usa tutti i dati del set (come nella UI);
  - lo strato di imitazione è stimato su FRA ed EOE in Premier e su FRA e OM1 in Pick Two;
  - il prior viene da FRA, HOB e MSH.

  Per esempio EOE è alto anche perché l'imitazione ha già visto quel set. Il campione serve a confrontare
  **versioni del motore sullo stesso set**: lì i confronti sono corretti.
- Per un confronto tra due versioni conviene la differenza appaiata sugli stessi draft, come in `fixcheck`.
  Con 300 draft Premier l'intervallo è circa ±0,15 punti; con tutti i 1000 circa ±0,1.

## 4. Strumenti

- `python -m draftbot sample-build SET --format FMT`: ricostruisce il campione dai dati 17Lands.
- `python -m draftbot sample-check SET --format FMT [--drafts 300|1000]`: accordo del motore attuale.
- `draftbot/engine/sample.py`: `load()` restituisce i draft nel formato delle verifiche (`DraftRec`), quindi
  le verifiche esistenti possono usarlo al posto dei dati completi.
- Test (`tests/test_sample.py`): ricostruzione del pool e criteri dei file salvati (fascia, data, numero di
  pick, carte prese presenti nella busta, quota dei mazzi forti).

## 5. Prossimi passi possibili

1. **Taratura sui forti:** qualità delle carte calcolata solo sulle partite dei giocatori forti, misurata su
   questo campione con il confronto appaiato.
2. **Test di regressione:** un test con 20-30 draft che fallisce se l'accordo crolla. Serve però il database
   delle carte e dei dati 17Lands, che i test offline non hanno; per ora resta un controllo manuale con
   `sample-check`.
3. **TRK:** campione da aggiungere appena 17Lands pubblica i dati dopo il 24 novembre.
