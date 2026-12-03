# Sinergie carta per carta e carte per coppia di colori (2026-11-28)

Richiesta dell'utente: se c'e' un payoff forte, i suoi enabler devono valere di piu', non in assoluto ma
perche' fanno girare il mazzo; il motore deve tenerne conto al pick, proiettando il mazzo probabile. Inoltre
ogni coppia di colori ha le sue sinergie: una carta rossa puo' andare bene in RB e male in RW. Esempi di TRK:
guadagno di vita, Federation, dilemmi (Elim Garak).

TRK non ha ancora game data su 17Lands: i meccanismi si misurano su **FRA, HOB e MSH**, Premier e Pick Two
(6 dataset, circa 1,5 milioni di partite). Misura usata: **IWD** (win rate quando la carta e' in mano meno
win rate quando e' nel mazzo ma non pescata). Confronta partite dello stesso mazzo, quindi isola l'effetto
della carta da quello del mazzo. Tag dei temi: quelli generati a regole in Fase 5 (`sets/*.tags.yaml`, non
rivisti).

Questo approccio e' diverso da quello della Fase 5, che misurava sinergie per tema a livello di mazzo e le
applicava a tutte le carte del tema. Qui si misura **ogni payoff da solo**.

## 1. I payoff dipendono dagli enabler: si'

Per ogni payoff: di quanto cresce il suo IWD per ogni enabler in piu' nel mazzo. Il valore e' al netto della
stessa misura sulle altre carte del mazzo, perche' anche le carte qualsiasi rendono un po' meno nei mazzi con
molte carte di un tema.

- Media su tutti i payoff: **+0,16 ± 0,03** punti di IWD per enabler. Per gli enabler stessi: +0,04 ± 0,01.
- Payoff con dipendenza significativa (z > 2): **12,9%**, contro il 2,3% atteso per caso.
- Temi piu' forti: **tribali e di tipo** (Dwarf, Elf, Hero, Villain, Equipment: da +0,4 a +1,4 per enabler),
  **guadagno di vita** (+0,5/+0,9), **artefatti** (+0,3/+0,7), contatori (+0,2/+0,3). Sono gli analoghi di
  Federation, Officer e del guadagno di vita in TRK.
- Temi con segno negativo: **cimitero** e **token** (es. FRA Premier cimitero -0,22 ± 0,04). Molto
  probabilmente sono tag imprecisi: le regex mettono tra i payoff carte che non lo sono. E' lo stesso
  problema di Garak (vedi sotto).

Payoff singoli piu' dipendenti (punti di IWD per enabler, al netto):

| set e formato | payoff | tema | per enabler | z | enabler medi nel mazzo |
|---|---|---|---|---|---|
| HOB Premier | Fili the Pathfinder | Dwarf | +1,22 | 7,5 | 7,0 |
| HOB Premier | Woodland Weavemaster | Elf | +1,49 | 5,6 | 7,8 |
| MSH Premier | Baron Strucker, HYDRA Overlord | Villain | +1,15 | 5,4 | 10,8 |
| HOB Premier | Dwalin, Weaponmaster | Equipment | +2,17 | 4,9 | 3,3 |
| FRA Premier | Unflinching Hortimancer | guadagno di vita | +0,77 | 4,9 | 7,3 |
| FRA Pick Two | Unflinching Hortimancer | guadagno di vita | +1,15 | 3,7 | 6,0 |
| MSH Pick Two | Iron Man, Master of Machines | artefatti | +1,96 | 3,9 | 8,6 |

Ordine di grandezza: con 7 enabler invece di 3, un payoff come Fili rende circa 5 punti di IWD in piu' quando
e' in mano. Un enabler in piu' vale quindi circa +0,5 punti di win rate del mazzo per ogni payoff forte nel
mazzo, perche' il payoff e' in mano in circa meta' delle partite. E' quanto vale un buon drop a due mancante.
L'idea dell'utente e' confermata: **il valore di un enabler dipende da quali payoff ci sono nel mazzo**.

## 2. I giocatori costruiscono attorno ai payoff: si'

Enabler nei mazzi con il payoff, rispetto ai mazzi degli **stessi colori** senza:

| tema | enabler in piu' |
|---|---|
| Elf | +2,4 |
| artefatti | +1,7 |
| Dwarf, Hero, Villain, guadagno di vita | +1,1 |
| contatori | +0,6 |
| cimitero, token, sacrificio, magie | 0 / +0,25 |

Nei temi tribali, negli artefatti e nel guadagno di vita i mazzi con il payoff sono costruiti con piu'
enabler. Non si puo' separare quanto e' scelta al draft e quanto e' fortuna del pool, ma la direzione e'
chiara. Dove i tag sono imprecisi (cimitero, token) la differenza sparisce.

## 3. Una carta rende diversamente secondo la coppia di colori: si', e piu' di quanto pensavamo

IWD di ogni carta in ogni coppia di colori (mazzi a 2 colori), al netto della media della carta e della media
della coppia. Prova di affidabilita': i draft sono divisi a caso in due meta', e si controlla se le
deviazioni si ripetono.

| dataset | coppie carta-colori | correlazione tra le meta' | deviazione reale (tau) |
|---|---|---|---|
| FRA Premier | 1161 | +0,40 | 1,5 punti |
| HOB Premier | 604 | +0,50 | 2,2 punti |
| MSH Premier | 1185 | +0,41 | 1,7 punti |
| HOB Pick Two | 531 | +0,45 | 1,8 punti |
| FRA Pick Two | 751 | +0,09 | non misurabile |
| MSH Pick Two | 719 | +0,22 | non misurabile |

Con dati sufficienti (Premier e HOB Pick Two) la differenza di una carta tra coppie di colori e' **reale e
stabile**: circa 1,5-2 punti di deviazione standard. Questo corregge la conclusione della Fase 3 e della
Fase 5 (tau circa 0,3, "non si misura"). In Pick Two i dati per coppia sono pochi: serve prendere in
prestito la stima dal Premier dello stesso set e restringerla verso la media della carta.

## 4. Cosa manca al motore oggi

- La qualita' di una carta e' **unica** per tutte le coppie di colori.
- Le sinergie sono **fuori dal punteggio**, e la versione della Fase 5 applicava effetti per tema a tutte le
  carte del tema, anche quando il mazzo finale non le avrebbe usate. Peggiorava il backtest.
- I tag hanno errori sistematici: payoff messi tra gli enabler (Garak in TRK, `kw:Face a dilemma` senza
  payoff) e falsi payoff (cimitero, token).

## Proposta (da approvare): Fase 11, sinergie misurate carta per carta

1. **Qualita' per coppia di colori.** Per ogni carta: q nella coppia = q + r x (deviazione misurata), con r
   dall'affidabilita' a meta' campione. In Pick Two si usa la deviazione del Premier dello stesso set. La
   valutazione per archetipo esiste gia' (Fase 4): si sostituisce solo la qualita' usata in ogni archetipo.
2. **Payoff ed enabler nella proiezione del mazzo.** Per i payoff con dipendenza misurata, ristretta verso la
   media del tema: valore = base + pendenza x (enabler proiettati - enabler medi). Gli enabler proiettati sono
   quelli nel pool piu' quelli attesi nelle buste restanti. Ogni enabler riceve la pendenza x probabilita' che
   il payoff finisca nel mazzo. A differenza della Fase 5, si usa **solo per i payoff presenti nel pool** (o
   nella busta), non per tutto il tema.
3. **Tag:** distinguere chi genera la meccanica da chi la premia ("whenever you ...", "for each ...");
   correggere i falsi payoff di cimitero e token; rivedere TRK a mano (Garak payoff dei dilemmi; Federation).
4. **TRK senza game data:** pendenza del tema presa dai set precedenti per tipo di tema (tribale, guadagno di
   vita, artefatti...), ristretta; da sostituire con la misura quando arrivano i game data.
5. **Verifiche:** backtest e build-check senza dati futuri su FRA, HOB e MSH. Ogni pezzo si tiene solo se
   non le peggiora, come per lo splash nella Fase 10.
6. **UI:** per ogni payoff nel pool, "N enabler (servono circa M)"; per ogni enabler, quali payoff aiuta.

Da combinare con la proposta sui drop a due (`docs/curve_report.md`).

Dati: 17Lands (https://www.17lands.com), licenza CC BY 4.0.
