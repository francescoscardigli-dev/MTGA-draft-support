# Fase 19: lo splash nel costruttore di mazzi

**Domanda.** Il costruttore propone lo splash molto meno dei giocatori forti (in FRA 12-13% contro 49-52%). Scarta
splash che pagherebbero, o sono i giocatori a farne troppi?

**Risposta breve.** In media il valutatore di mazzo stima bene lo splash, quindi il costruttore va lasciato
com'è:
- i mazzi con splash rendono quanto il valutatore prevede, rispetto a quelli senza: −0,3 ± 0,7 punti sui 6 casi
  insieme;
- anche quando il giocatore fa splash e il costruttore no, il mazzo del giocatore non rende più del previsto
  (−0,0 ± 0,9);
- in Pick Two c'è un accenno nella direzione opposta (+1,7 ± 1,6), che però non è distinguibile dal caso.

Codice: `draftbot/engine/splashcheck.py`. Output: `docs/backtest/splash_<SET>_<formato>.txt`.

## 1. Metodo

Senza dati futuri: qualità delle carte e valutatore di mazzo sono stimati fino alla fine delle prime 2 settimane
del formato. La verifica usa i draft successivi dei giocatori forti (fino a 1000 per caso), unendo il pool
finale alla prima build giocata. Si tengono solo i mazzi reali con 2 colori principali.

Il prior della qualità è stimato sugli altri set tra FRA, HOB e MSH (per EOE su tutti e tre): per esempio
`python -m draftbot.engine.splashcheck FRA premier --prior-sets HOB MSH --drafts 1000`.

Per ogni draft:
- **margine**: punteggio della nostra migliore build con splash meno quella senza splash, con gli stessi due
  colori principali del giocatore. Positivo vuol dire che il costruttore farebbe splash;
- **residuo**: win rate reale del mazzo del giocatore (al netto del suo livello) meno quella prevista dal
  valutatore per quel mazzo.

Come si leggono i residui:
- se i mazzi reali con splash hanno residui più alti di quelli senza, il valutatore fa pagare troppo lo splash
  e il costruttore è troppo prudente;
- se li hanno più bassi, lo fa pagare troppo poco.

Errori standard binomiali sulle partite, come in `build-check`. MSH Pick Two è escluso perché nei dati 17Lands
il pool contiene solo metà delle carte prese (Fase 18).

## 2. Risultati

| Caso | Draft | Splash: giocatori | costruttore | Residuo con splash − senza | Splash del giocatore contro il costruttore − senza | Margine mediano quando non concordiamo | Scelte quasi alla pari |
|---|---|---|---|---|---|---|---|
| FRA Premier | 652 | 52% | 13% | −1,24 ± 1,68 | −1,74 ± 1,80 | −1,90 | 8% |
| HOB Premier | 895 | 19% | 11% | −1,45 ± 1,79 | −0,89 ± 2,18 | −0,89 | 30% |
| MSH Premier | 812 | 54% | 37% | −2,49 ± 1,49 | −3,82 ± 2,01 | −0,88 | 30% |
| EOE Premier | 906 | 26% | 12% | +2,03 ± 1,67 | +2,88 ± 1,88 | −1,28 | 17% |
| FRA Pick Two | 494 | 49% | 12% | +1,47 ± 2,41 | +1,13 ± 2,55 | −1,93 | 9% |
| HOB Pick Two | 802 | 28% | 25% | +1,83 ± 2,10 | +4,67 ± 2,69 | −0,90 | 26% |

- "Scelte quasi alla pari" sono i casi in cui il giocatore fa splash, il costruttore no e il margine è sopra
  −0,5 punti.
- Il ± è un errore standard.

**Combinando i casi** (media pesata per la precisione):

| | Residuo con splash − senza | Splash del giocatore contro il costruttore − senza |
|---|---|---|
| Tutti (6 casi) | −0,32 ± 0,73 | −0,02 ± 0,86 |
| Premier (4) | −0,86 ± 0,82 | −0,81 ± 0,98 |
| Pick Two (2) | +1,67 ± 1,58 | +2,80 ± 1,85 |

Le differenze tra i set sono compatibili con il caso (chi² 6,4 su 5 gradi di libertà).

## 3. Lettura

- **Il valutatore stima bene lo splash.** Sui 6 casi insieme i mazzi con splash rendono quanto previsto
  rispetto a quelli senza, con un'incertezza di meno di un punto. Il costo dello splash misurato in Fase 10
  (2-3 punti a parità di qualità) regge fuori campione.
- **Quando i giocatori splashano contro il parere del costruttore, non rendono più del previsto.** La
  differenza tra la loro frequenza di splash (19-54%) e la nostra (11-37%) non è un errore del tool: buona
  parte di quegli splash, secondo i dati, non ripaga.
- **Le scelte non sono quasi mai alla pari.** Quando non concordiamo, la versione con splash vale in mediana
  da 0,9 a 1,9 punti meno di quella senza. Solo l'8-30% dei casi ha un margine sotto mezzo punto.
- **Pick Two:** i due casi danno residui positivi (+1,7 ± 1,6 e +2,8 ± 1,9). È l'unico accenno che lo splash
  possa valere più del previsto. Non è significativo e i casi sono solo due, ma va tenuto d'occhio quando
  arrivano i dati delle partite TRK (Pick Two).
- **Gli splash sono diversi.** In tutti i 6 casi la migliore carta splashata dal costruttore è più forte di
  quella dei giocatori: in mediana da +4,4 a +6,1 punti, contro +2,8/+4,8. Il costruttore splasha solo quando la
  carta lo ripaga. Sul numero di carte non c'è una regola: in 5 casi su 6 i giocatori ne splashano di più
  (1,7-3,6 contro 1,8-2,7), in EOE di meno (1,7 contro 2,6).

## 4. Conclusioni

1. **Nessuna modifica al costruttore né al valutatore.** I dati non mostrano splash scartati che
   pagherebbero.
2. **Pick Two da ricontrollare** con i dati delle partite TRK, quando arrivano.

## Limiti

- **Osservazionale:** il residuo dipende da tutto il mazzo, non solo dallo splash.
- **Errori standard binomiali:** non includono l'incertezza del valutatore.
- **Etichetta di splash:** è quella di 17Lands (colonna `splash_colors`). In alcuni mazzi le carte del terzo
  colore sono molte (3+), quindi una parte sono quasi mazzi a 3 colori.
- **Mazzi esclusi:** solo mazzi reali a 2 colori principali; quelli a 3 colori non sono nell'analisi.
