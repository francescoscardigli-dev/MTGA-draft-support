# Fase 20: alternative quasi equivalenti e magie che dipendono dalle creature

Origine: draft TRK Pick Two dell'utente del 2026-11-30, il primo su Windows. Il costruttore ha proposto un mazzo RG
con 12 creature e 3 Common Goal, una carta che ha bisogno di una propria creatura in campo. Ha lasciato fuori
Cleveland Booker, che vale quanto Photosynthetic Physician: 56,8% contro 55,8% di GIH WR stimata.

## Parte 1: alternative quasi equivalenti (solo informazione)

Sotto ogni mazzo proposto (pagina, pannello, `build`, `review`) compaiono le carte del pool rimaste fuori che
valgono entro **1 punto** di win rate attesa di una carta del mazzo. Al massimo 5, ciascuna con lo scambio migliore.

Ogni scambio è valutato dal valutatore di mazzo completo, con le terre base ricalcolate. Sotto 1 punto il modello
non distingue davvero le carte, quindi la scelta resta al giocatore. Il mazzo proposto non cambia.

Codice: `Builder.alternatives` (`engine/build.py`, `ALT_TOL = 0.01`, `ALT_MAX = 5`).

Esempio sul draft dell'utente (termine della parte 2 spento):

> quasi equivalenti: Saurian Explorer al posto di Moopsy (+0,04); Cleveland Booker al posto di Moopsy (-0,00);
> Beckett Mariner al posto di Moopsy (-0,03); Tal Shiar Analyst al posto di Moopsy (-0,13); Neelix al posto di Moopsy (-0,29)

## Parte 2: magie che hanno bisogno di una propria creatura

### Quali carte (`engine/dependency.py`, dal testo Oracle, solo magie non creatura)

- **morso/lotta** (`bite`): "creature(s) you control deal(s) damage equal to its/their power", "fights".
  In TRK: Common Goal, Amok Time.
- **supporto** (`support`): equipaggiamenti, aure sulle proprie creature, "target creature you control gets +".
  In TRK: Tricorder, Bat'leth, Combadge, Type-2 Phaser, I'm a Doctor, Not a . . .
- **confronto**: le altre rimozioni non creatura (Fase 13), che non dipendono dalle creature.

### Misura (`python -m draftbot.engine.creaturecheck SET ...`)

**Dati:** game data pubblici 17Lands di 15 set: FRA, HOB, MSH, EOE, OM1, SOS, TMT, ECL, TLA, FIN, TDM, DFT, FDN,
DSK, BLB (Premier; Pick Two dove c'è). In tutto 2.064.530 mazzi e 9,05 milioni di partite, tutti i giocatori.
Creature per mazzo: media 13,8, quartili 12 / 14 / 16. Il 21% dei mazzi ha almeno una carta di morso.

**Metodo:**
- residuo = win rate reale − win rate prevista dal valutatore di mazzo (qualità, curva, terre, interazione, splash),
  al netto del livello del giocatore;
- regressione pesata per partite del residuo su: numero di carte di ogni gruppo, numero di creature e prodotto
  gruppo × creature;
- errori standard robusti.

È una misura nel campione: qualità e valutatore sono stimati sugli stessi dati. La sezione "per set" stima
l'effetto anche **fuori set**, cioè sugli altri 14 set.

**Risultato (punti di win rate per carta e per ogni creatura in più nel mazzo):**

| gruppo | per creatura in più | ± |
|---|---|---|
| morso | **+0,131** | 0,010 |
| supporto | +0,027 | 0,004 |
| rimozione di confronto | −0,005 | 0,003 |

Morso meno rimozione di confronto: **+0,137 punti per carta per creatura**. Premier +0,138, Pick Two +0,122 ± 0,04.

**Per fasce di creature** (valore della carta oltre la sua qualità, punti):

| creature | morso | supporto | rimozione di confronto |
|---|---|---|---|
| 0-12 | −0,02 ± 0,05 | +0,02 | +0,04 |
| 13-14 | +0,21 ± 0,04 | +0,14 | +0,11 |
| 15-16 | +0,59 ± 0,04 | +0,24 | +0,14 |
| 17+ | +0,86 ± 0,06 | +0,37 | +0,18 |

**Per set** (morso meno confronto, per creatura): 12 set su 15 positivi. Tre sono vicini a zero: DSK −0,05 ± 0,05,
TMT −0,01 ± 0,06, MSH +0,02 ± 0,04. Il più alto è BLB, +0,30 ± 0,06. La stima fuori set (sugli altri 14) sta tra
+0,11 e +0,15 per tutti. L'effetto è reale ma varia da set a set: il coefficiente unico è una media.

**Quanto conta:** con 3 carte di morso, passare da 12 a 14 creature vale circa 3 × 0,13 × 2 = **0,8 punti**. È un
effetto piccolo, dello stesso ordine delle scelte tra carte quasi equivalenti. Non cambia i colori del mazzo; sposta
una o due carte.

**Osservazione a margine, non usata:** nel campione il valutatore sottostima le carte di morso anche a creature
medie (+0,3 punti per carta). In Premier sottostima anche il numero di creature (+0,15 per creatura), ma in Pick Two
il segno è opposto (−0,16). Non c'è niente di abbastanza stabile per cambiarlo.

### Termine nel costruttore (`priors/dependency.yaml`, **acceso** su decisione dell'utente, 2026-11-30)

Al punteggio del valutatore si aggiunge: somma sulle carte dipendenti di coef(gruppo) × (creature del mazzo − 13,8).
Coefficienti: morso 0,0013 e supporto 0,0003 (le stime Premier, arrotondate). Le creature sono le carte creatura:
token e astronavi non contano (per esempio U.S.S. Cerritos, che crea due token).

**Verifica del costruttore senza dati futuri** (`build-check` FRA, modelli fino al 2026-10-13, 300 draft di giocatori
forti dal 2026-10-14):

| | stessi colori | stessa scelta di splash | magie in comune | stesse terre | 3 colori nostri |
|---|---|---|---|---|---|
| Premier, spento | 81% | 56% | 85% | 74% | 16% |
| Premier, acceso | 80% | 56% | 85% | 74% | 17% |
| Pick Two, spento | 65% | 56% | 82% | 78% | 18% |
| Pick Two, acceso | 65% | 55% | 82% | 77% | 18% |

Il test sui risultati non cambia, entro l'errore (±1,4-3 punti). L'accordo resta lo stesso: FRA ha poche carte di
morso (Compel Brutality, Flourishing Grapple, Vigorbloom Charm), quindi la verifica dice soprattutto che il termine
**non peggiora** il costruttore, non che lo migliora.

**Correzione (2026-12-01):** la prima versione di questa tabella era stata calcolata senza i draft data di HOB e
MSH. Il prior stimato era quindi vuoto (NaN) e tutte le qualità delle carte valevano 0. I numeri sopra sono rifatti
con i dati completi; la conclusione non cambia (neutro). Dal 2026-12-01 `stats.prior.fit` si ferma con un errore
se mancano i dati di pick. La misura dell'effetto (sezione "Misura") usava il prior salvato e resta valida.

**Sul draft dell'utente** (TRK Pick Two), con il termine acceso: entra Cleveland Booker ed esce un U.S.S. Cerritos.
Il mazzo passa da 12 a 13 creature, i 3 Common Goal restano. Win rate attesa: 66,8% contro 67,5%. La differenza
include la penalità per le 3 carte di morso con poche creature.

## Decisione richiesta all'utente

Accendere il termine (`active: true` in `priors/dependency.yaml`)?
- **A favore:** effetto misurato su 15 set, con lo stesso segno fuori set; il costruttore non peggiora su FRA.
- **Contro:** effetto piccolo (meno di 1 punto nei casi tipici) e variabile tra set; su FRA la verifica non può
  mostrare un miglioramento.

Con il termine spento restano comunque le alternative quasi equivalenti, che mostrano lo stesso tipo di scelta.

**Decisione (2026-11-30):** l'utente ha scelto di accendere il termine.
