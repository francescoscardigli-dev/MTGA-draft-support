# Interazione nel mazzo: quante, quando, fuori colore (2026-11-29)

Domande dell'utente:
1. Quante interazioni (rimozioni, contromagie) servono nel mazzo?
2. La loro qualita' e' gia' catturata dalla GIH WR?
3. Quando le prendono i giocatori forti?
4. Le rimozioni premium si possono prendere anche fuori colore, perche' non si giocano in curva e c'e' tempo
   di trovare il fixing?

Dati: game data e draft data pubblici 17Lands di FRA, HOB e MSH (Pick Two: 131.381 mazzi; Premier: 255.076).
"Al netto" vuol dire residuo della win rate dopo il valutatore di mazzo senza termini di interazione: qualita'
delle carte (media e top 3), archetipo, giocatore, terre, splash, fixing.

**Riconoscimento delle carte**, con regole sul testo Oracle (nessun dato di set):
- rimozione: destroy/exile target creature o permanent, danni a creatura o a "any target", -X/-X, fight,
  sacrificio forzato, rimessa in cima o in fondo al grimorio, "can't attack or block", esilio "finche' ... lascia
  il campo di battaglia";
- contromagia;
- rimbalzo e stordimento, contati a parte.

Carte riconosciute: TRK 38 rimozioni e 4 contromagie su 300 magie; FRA 54 e 6; HOB 22 e 3; MSH 50 e 3.

## 1. Numero di rimozioni: conta, ed e' oltre la qualita' delle carte

Win rate al netto, per numero di rimozioni nel mazzo (punti, ± intervallo al 95%):

| rimozioni | Pick Two | Premier | quota dei mazzi |
|---|---|---|---|
| 0 | -3,45 ± 1,31 | -3,22 ± 0,80 | 1% |
| 1 | -1,84 ± 0,69 | -2,78 ± 0,43 | 5% |
| 2 | -1,69 ± 0,51 | -1,73 ± 0,31 | 9% |
| 3 | -1,04 ± 0,42 | -1,12 ± 0,26 | 13% |
| 4 | -0,39 ± 0,39 | -0,45 ± 0,23 | 15% |
| 5 | -0,04 ± 0,39 | +0,20 ± 0,23 | 16% |
| 6 | +0,78 ± 0,41 | +0,77 ± 0,24 | 14% |
| >= 7 | +1,52 ± 0,30 | +1,51 ± 0,18 | 26% |

- Rimozioni e contromagie insieme danno lo stesso quadro.
- **Circa +0,6/0,7 punti per ogni rimozione in piu', senza un tetto visibile fino a 7 o piu'.** Tra 2 e 7
  rimozioni ci sono circa 3 punti di win rate.
- Stesso effetto in Pick Two e in Premier, e in tutti e tre i set.
- Il dato e' al netto della qualita' delle carte: la GIH WR **non** cattura tutto il valore delle rimozioni.
  Una spiegazione plausibile: una rimozione vale soprattutto contro le minacce dell'avversario, e il suo effetto
  sul mazzo e' piu' grande di quello che si vede misurando la carta da sola in mano.
- E' diverso dalla curva (`docs/curve_report.md`), dove sopra la soglia l'effetto spariva.

Oggi il valutatore di mazzo non ha nessun termine per l'interazione: il motore conta una rimozione solo per la
sua GIH WR.

## 2. Quando le prendono i giocatori

ATA (pick medio in cui la carta viene presa), a parita' di qualita', rarita' e carte d'oro:

- Pick Two: le rimozioni vengono prese **0,20 ± 0,14 pick prima**;
- Premier: **0,43 ± 0,32 pick prima**.

I giocatori le valutano gia' un po' piu' della loro GIH WR, ma meno di quanto dica l'effetto sul mazzo. Il
dato e' su tutti i giocatori: per i soli forti serve una misura sui draft data (prevista nella proposta).

## 3. Rimozioni fuori colore (splash)

Nei mazzi con splash (Pick Two 38.047, Premier 76.082), al netto del valutatore, che conta gia' il costo dello
splash:

| | Pick Two | Premier |
|---|---|---|
| per rimozione splashata | +0,10 ± 0,41 | +0,09 ± 0,24 |
| per altra carta splashata | -0,40 ± 0,39 | -0,34 ± 0,22 |

- **Splashare una rimozione rende circa mezzo punto in piu' che splashare un'altra carta.**
- I giocatori lo sanno: il 33-34% delle carte splashate sono rimozioni, contro il 22% tra tutte le magie.
- L'intuizione dell'utente e' confermata: la rimozione e' la carta giusta da giocare fuori colore.

## Proposta (Fase 13, da approvare)

1. **Valutatore di mazzo:**
   - termine `n_removal` (rimozioni + contromagie nel mazzo, probabilmente lineare: da verificare se con un tetto);
   - termine dello splash separato per rimozioni e altre carte.

   Si ristimano i modelli. Effetto atteso: il costruttore preferisce mazzi con piu' interazione e splasha
   soprattutto rimozioni.
2. **Pick:** nella proiezione del mazzo contare le rimozioni nel pool e quelle attese dalle buste restanti
   (frequenza nel set per coppia di colori). Cosi' una rimozione vale di piu' quando il pool ne ha poche, e
   meno quando ne ha gia' 7 o piu'.
3. **Rimozioni fuori colore al pick:** una rimozione forte nel colore di splash vale per la probabilita' che il
   mazzo finale abbia uno splash in quel colore (quote dai dati) per il suo valore in splash.
4. **Riconoscimento:** modulo generico `interaction.py`, con eccezioni a mano nei tag del set se servono (per
   TRK: controllare le 38 rimozioni trovate).
5. **Verifiche:** backtest e build-check senza dati futuri su FRA, HOB e MSH; tenere ogni pezzo solo se non
   peggiora, come nelle fasi precedenti. Misurare anche se i giocatori forti prendono le rimozioni prima.
6. **UI:** nel riquadro del pool e nei mazzi proposti, "interazione: N" con l'indicazione di quante ne servono.

Dati: 17Lands (https://www.17lands.com), licenza CC BY 4.0.
