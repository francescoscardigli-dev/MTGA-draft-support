# Verifica indipendente del seguito della revisione (2026-12-04)

**Oggetto.** Il lavoro sul branch `claude/followup-istruzioni-8t6o16` (17 commit, da `a8061e5` a `9797e00`),
descritto in `docs/review_followup.md`. Ora è anche sul branch `claude/jolly-franklin-rp6zzz`, per avanzamento
veloce e senza conflitti, insieme alle correzioni di questa verifica.

**Come ho verificato.**
- **Codice.** Ho letto il codice di ogni punto (diff da `f74f3f8`). Ho guardato soprattutto:
  - l'aggiornamento automatico, che può spostare file dell'utente;
  - il campione `recenti`, che non deve mai prendere draft dopo il taglio;
  - le chiavi delle cache;
  - il comportamento predefinito, che deve restare invariato.
- **Test.** 212 passati sul branch; 216 con i 4 test aggiunti qui.
- **Numeri.** Ho ricalcolato dai CSV per draft (`docs/candidati/esiti/`) le differenze appaiate dei punti 5 e 6, con un
  bootstrap scritto da me (4.000 ricampionamenti dei draft). Le differenze sono le stesse; gli intervalli coincidono
  entro 0,05 punti.
- **Tre misure nuove**, senza dati futuri e con lo stesso codice (`affinitycheck --samplings`, script
  `scripts/revisione/seed_noise.py`):
  - un taglio più tardo per FRA Premier;
  - un taglio più tardo per FRA Pick Two;
  - il rumore della stima del modello dei pick: stessa configurazione, semi diversi.

**Unità.** "Punti" = punti percentuali. Gli intervalli sono al 95%, appaiati sui draft.

---

## 1. Sintesi

1. **Il lavoro è corretto e i numeri pubblicati sono quelli dei dati** (verificato).
   - Nelle verifiche decisive non entrano dati futuri: in `affinitycheck` modello dei pick e strato sono stimati fino
     al taglio, la verifica è dopo.
   - Il comportamento predefinito non cambia; `priors/` e `update.json` sono identici a prima.
2. **Il modello dei pick stimato sui draft recenti migliora il Premier** (verificato).
   - Sui pick che contano, contro `primi`, con taglio = inizio + 14 giorni: EOE +0,48, FRA +1,20, HOB +0,78,
     MSH +0,69.
   - Con un taglio più tardo, più vicino all'uso reale (FRA al 2026-10-20, tre settimane di dati): +1,44 [+0,89,
     +2,01] sui pick che contano, +1,17 [+0,71, +1,62] su tutti. Qui `primi` ha il giorno mediano al 2 ottobre e
     `recenti` va dall'11 al 20 ottobre. `caso`: +0,60 [+0,12, +1,02].
   - Il guadagno cresce quando i primi giorni sono più lontani, come dal vivo.
3. **Il rumore della stima è piccolo: gli intervalli appaiati bastano** (verificato; l'avevo sospettato, la misura
   dice di no).
   - Stessa configurazione (`caso`, FRA Premier, taglio 2026-10-13) con 4 semi: sui pick che contano tra 59,14% e
     59,30%. Le differenze tra semi vanno da −0,15 a +0,16 e tutte hanno un intervallo che contiene lo 0.
   - Quindi le differenze pubblicate non vengono da quali draft entrano nella stima.
   - Un'attenzione resta: con molti confronti (4 configurazioni, 8 set e formati) qualche risultato "significativo"
     isolato è atteso per caso. Per esempio `recenti` − `caso:7` dà FRA +0,35 e MSH −0,33, di segno opposto. Conta la
     coerenza tra i set, come per `recenti` contro `primi`.
4. **Nel Pick Two "neutro" vale solo su due set** (verificato).
   - In FRA e MSH, fino al taglio, ci sono meno di 20.000 draft: `primi`, `caso` e `recenti` sono lo stesso
     campione, quindi la differenza 0,00 c'è per costruzione.
   - Restano HOB (−0,03 su tutti i pick, +0,16 su quelli che contano) e OM1 (−0,02 / +0,00), con intervalli di
     ±0,5-0,7.
   - FRA Pick Two con un taglio più tardo (2026-10-24): nessuna differenza. Sui pick che contano, `recenti` − `primi` −0,02 [−0,58, +0,53] (tutti i pick −0,03
     [−0,46, +0,40]); `caso` − `primi` −0,02 [−0,53, +0,47]. Fino a quel taglio ci sono meno di 26.000 draft, quindi
     qui `primi` non è sbilanciato (giorno mediano 10 ottobre); `recenti` va dal 6 al 24 ottobre (mediano 14).
5. **Il costruttore con tutte le carte di splash (M2) non è neutro** (verificato sui CSV).
   - L'accordo con i colori del mazzo giocato scende di 2,7 punti [−5,4, −0,3] (297 draft; in 57 la build cambia).
   - Il +0,1 di win rate attesa è misurato con lo stesso valutatore che la ricerca ottimizza: non è una prova.
   - Da non accendere.

**Proposta.** Accendere solo il modello dei pick `recenti`, in Premier e Pick Two, se l'utente è d'accordo; il resto
resta spento. Passi nella sezione 5.

---

## 2. Risposte alle cinque domande

1. **Tagli di HOB (2026-08-25) e MSH (2026-07-07).**
   - La scelta è giusta: è la stessa regola di FRA (inizio + 14), fissata prima di vedere i risultati.
   - Il limite: a 14 giorni `recenti` vuol dire "seconda settimana", quasi come "senza la prima settimana". Dal vivo
     invece il tool ha 4-6 settimane di dati (FRA fino al 1° novembre).
   - Per questo ho rifatto FRA con un taglio più tardo (2026-10-20): `recenti` dà +1,44 [+0,89, +2,01] sui pick che
     contano, un guadagno più grande che al 13 ottobre.
2. **Il campione fisso ha dati futuri per il modello dei pick.**
   - È giusto dare più peso ad `affinitycheck`. Con `recenti`, il modello del campione fisso è stimato sulla fine del
     set, cioè dopo quasi tutti i draft del campione. Così si confrontano due regimi diversi (passato lontano contro
     futuro), nessuno dei due uguale a quello del tool.
   - Il campione fisso non è senza dati futuri neanche per la qualità delle carte. Questo però vale uguale per le due
     configurazioni.
3. **Il valore perso è escluso dal punto 7.**
   - È giusto: ogni configurazione lo misura con la propria qualità, quindi i valori non si confrontano tra loro.
   - Per usarlo serve un metro comune, per esempio la qualità stimata su tutti i dati del set, usata solo per valutare
     e non per stimare.
   - Ho controllato che il passaggio a `k=10_000` in `pick_agreement` non cambi top-1 e top-3: si usano `opts[:3]`, che
     restano nello stesso ordine.
4. **Il confronto (a)/(b) di `fit-imitation` non è appaiato.**
   - È vero, ma non cambia le conclusioni: i confronti decisivi (campione fisso e TRK) sono appaiati dai CSV e danno
     0,0-0,3 punti.
   - Il rumore della stima è piccolo (sintesi, punto 3), quindi "nessun effetto" è la lettura giusta.
5. **`recenti` è sicuro in Pick Two e sui set giovani?**
   - Set giovani: sì, per costruzione. Sotto i 20.000 draft il campione è identico a quello di oggi; tra 20.000 e 26.000
     lascia fuori solo i primissimi giorni.
   - Pick Two: nessun peggioramento dove si può misurare (HOB, OM1, e FRA con il taglio del 2026-10-24: −0,02 [−0,58, +0,53]). Il guadagno è nel Premier.
   - Con la regola del progetto ("non peggiora") si può accendere in entrambi i formati. Un'opzione sola è anche più
     semplice.

---

## 3. Problemi trovati, per gravità

**B1. Nel seguito l'evidenza su `recenti` nel Pick Two veniva solo da HOB e OM1** (bassa; verificato)
- Vedi la sintesi, punto 4. Nel report del seguito, la frase "Pick Two: nessuna differenza misurabile in nessuna
  configurazione" va letta così.
- Con la misura su FRA al 2026-10-24 (sintesi, punto 4) i set sono tre, tutti senza differenze.

**B2. M2 (`splash_all`) descritto come neutro** (bassa; verificato)
- Vedi la sintesi, punto 5.
- Con il mio bootstrap `same_main` cambia di −2,69 punti [−5,39, −0,33]; nel report l'intervallo è [−5,4, 0,0]. I
  mazzi a tre colori scendono di 5,4 punti.
- Per l'incoerenza nella UI (alternative "quasi equivalenti" con delta positivo) ci sono due modi che non cambiano le
  build:
  - in `alternatives`, usare le stesse candidate di splash della ricerca;
  - oppure mostrare le alternative positive come "secondo il modello leggermente migliore".

**B3. "removed": nomi protetti con le maiuscole** (bassa; corretto)
- `updater._removed_target` distingueva maiuscole e minuscole nel confronto con `data`.
- Su Windows e macOS una voce "Data/draftbot.sqlite" avrebbe quindi spostato il database dell'utente in
  `data/updates/removed-<data>/`. Il file sarebbe stato recuperabile, ma il tool sarebbe ripartito senza storico.

**B4. `fit_for_set` con opzioni esplicite e senza `path`** (bassa; latente)
- Salva con il suffisso delle opzioni del tool (`live_tag()`), non con quello delle opzioni passate. Un modello `caso`
  finirebbe quindi sotto il nome di quello dal vivo.
- Oggi nessuna chiamata lo fa: le verifiche passano sempre `path`.
- Rimedio: usare `options_tag(sampling, skip_days)` quando manca `path`.

**B5. Ripiego dei giorni esclusi troppo basso** (bassa; conta solo se si usa `skip_days`)
- Con `MIN_DRAFTS` = 1.000 il ripiego scatta troppo tardi: TRK Pick Two, con 1.012 draft, perde 1,58 punti.
- Se un giorno si usa `skip_days`, la soglia dovrebbe essere `MAX_DRAFTS`. Con `recenti` il problema non c'è.

**B6. Opzioni del tool lette senza controllo** (bassa; test aggiunto)
- Un valore sbagliato in `priors/affinity_options.yaml` fa fallire `live_options()`, e quindi il caricamento del
  motore dal vivo.
- Ora un test legge i due file di opzioni: un file sbagliato nel repository fa fallire i test prima di arrivare
  all'utente.

**B7. `recenti` si fermava con una data mancante nei draft data** (bassa; corretto)
- `affinity.choose_drafts` convertiva ogni giorno con `int(d.replace("-", ""))`: con una data mancante la stima del
  modello dei pick andava in errore. A quel punto Prepara avrebbe usato lo strato senza modello: sono i 2-7 punti di
  top-1 della Fase 22c.
- Nei draft data di oggi non ci sono date mancanti: 0 su 4,7 milioni di righe di TRK Premier, TRK Pick Two e FRA
  Premier.
- Ora una data mancante conta come la più vecchia.

---

## 4. Correzioni fatte, con i test

- **`draftbot/updater.py`, `_removed_target`.** Il confronto con le cartelle protette e con `update.json` ora non
  distingue maiuscole e minuscole.
  - Test: `tests/test_update.py::test_removed_rejects_protected_names_in_any_case`, che fallisce sul codice di prima.
- **Test di guardia:**
  - `tests/test_update.py::test_removed_paths_are_not_in_the_repository`: un file in "removed" che torna nel
    repository verrebbe spostato a ogni avvio;
  - `tests/test_engine.py::test_tool_option_files_are_valid`.
- **`draftbot/engine/affinity.py`, `choose_drafts`.** Con `recenti` una data mancante o strana non ferma più la
  stima.
  - Test: `tests/test_engine.py::test_recent_sampling_survives_missing_dates`, che fallisce sul codice di prima.
- `python -m pytest`: 216 test passati.

---

## 5. Cosa accendere

**Modello dei pick `recenti`: sì**, se l'utente è d'accordo. Passi:
1. creare `priors/affinity_options.yaml` con `sampling: recenti` e `skip_days: 0`;
2. portare `update.json` alla versione 4, con le note (comprese le correzioni della revisione e del seguito);
3. aprire una pull request verso `main`, che unisce l'utente;
4. al primo Prepara dopo l'aggiornamento il modello si ristima: 1-3 minuti per set e formato, e il file prende il
   suffisso `_recenti`. Se un giorno si torna indietro, mettere `priors/affinity_options.yaml` in `"removed"`.

**No:**
- qualità senza la prima settimana (Pick Two −0,65 / −1,11);
- esclusione fissa della prima settimana;
- coefficienti in `docs/candidati/`;
- `splash_all` (−2,7 punti sui colori).

**Indifferente:** `WHEEL_COPIES_FIX`. La correzione è giusta, ma sul campione FRA Premier nessun pick cambia.

---

## 6. Cose controllate e trovate a posto

- **B13, progressione.** La formula è la stessa di prima, compreso il tetto a 1 (che non cambia l'intervallo dei
  valori).
  - Controllo indipendente su FRA Premier con `primi`: `affinitycheck` dà 64,74% / 58,77%. Sono gli stessi numeri
    che avevo misurato nella revisione con il codice di prima del refactor e della ricostruzione dei pool.
- **B3, chiavi delle cache.** Le chiavi delle verifiche contengono: set dei prior, numero di draft, firma dei draft
  esclusi, opzioni di stima e versione del codice. Con le opzioni predefinite il nome del modello dal vivo non cambia.
- **B14.** Il confronto è appaiato per ID del draft e controlla che ogni draft abbia gli stessi pick.
- **B12.** Pagina e pannello ricaricano lo stato alla riconnessione (`loadState` c'è in tutti e due).
- **B7.**
  - Il log si legge in byte con un decoder incrementale;
  - il `\r` dei log di Windows si toglie ancora;
  - il decoder si azzera quando il file ruota.
- **M5b, file tolti dal repository.**
  - I file si spostano, non si cancellano.
  - Si rifiutano: percorsi assoluti, lettere di unità, percorsi UNC, `..`, percorsi fuori dalla radice (controllati
    con `resolve`), collegamenti, cartelle e cartelle protette.
  - Gira all'avvio con il codice nuovo e alla fine di `install`. Si può ripetere senza effetti e un errore non ferma
    l'avvio.
- **A1 in `read_picks`.**
  - Il pool si ricostruisce solo se quello di 17Lands è un sottoinsieme stretto delle carte prese prima.
  - I draft spezzati dal campionamento restano come sono, senza correzioni sbagliate.
  - La ricostruzione avviene prima di togliere gli ultimi pick.
- **M1, campioni.**
  - `caso` e `recenti` scelgono solo dentro la finestra (`until` = taglio).
  - `primi` è invariato (FRA identico).
  - Dal vivo le opzioni si leggono da `priors/affinity_options.yaml`, e il file del modello prende un suffisso, quindi
    Prepara lo ristima.
  - `is_current` ristima quando cambiano i draft data. Con `recenti` conta, perché il campione si sposta con i dati.
- **Qualità senza i primi giorni.**
  - Il filtro vale per i game data (`ratings`) e per le statistiche degli archetipi.
  - C'è il ripiego quando i dati non bastano; il predefinito è 0.
- **M2.**
  - Con l'opzione spenta il percorso è identico a prima.
  - Con l'opzione accesa il limite di `MAX_SPLASH` carte di splash vale sia nella scelta iniziale sia negli scambi.
- **B8.** Le build si distinguono con il multiinsieme delle carte. **B5:** spento per predefinito.
- **Rumore della stima del modello dei pick.** Per `caso`, FRA Premier, taglio 2026-10-13, i semi 17-20 danno
  59,15 / 59,22 / 59,30 / 59,14% sui pick che contano. Il seme 17 coincide con il `caso` del seguito (59,15%).
- **Backtest.** Con `k=10_000` top-1 e top-3 non cambiano: si usano `opts[:3]`.

---

## Misure nuove di questa verifica

| Misura | Comando | Esito |
|---|---|---|
| FRA Premier, taglio 2026-10-20 | `python -m draftbot.engine.affinitycheck FRA premier 2026-10-20 HOB MSH --samplings primi caso recenti` | pick che contano: `recenti` − `primi` +1,44 [+0,89, +2,01], `caso` − `primi` +0,60 [+0,12, +1,02]; 300 draft, 9.900 pick che contano |
| FRA Pick Two, taglio 2026-10-24 | `python -m draftbot.engine.affinitycheck FRA pick_two 2026-10-24 HOB MSH --samplings primi caso recenti` | pick che contano: `recenti` − `primi` −0,02 [−0,58, +0,53], `caso` − `primi` −0,02 [−0,53, +0,47]; 300 draft, 4.500 pick che contano |
| Rumore della stima (FRA Premier, taglio 2026-10-13, `caso`, semi 17-20) | `python scripts/revisione/seed_noise.py FRA premier 2026-10-13 HOB MSH` | pick che contano 59,14-59,30%; differenze tra semi da −0,15 a +0,16, intervalli tutti con lo 0 |

---

## Accensione (2026-12-04 sera, con l'ok dell'utente)

- `priors/affinity_options.yaml` con `sampling: recenti`, `skip_days: 0`; `update.json` alla versione 4; pull request
  verso `main`.
- Prova del passaggio dalla versione 3 alla 4 su TRK, con i draft data di oggi (23.785 draft Premier, 12.359 Pick Two):
  - prima i modelli con le opzioni di prima (`TRK_premier.npz`, `TRK_pick_two.npz`), come li ha l'utente;
  - poi `is_current` dice di ristimare (il file `_recenti` non c'è) e il comando di Prepara
    (`python -m draftbot fit-affinity TRK --format <fmt>`) li ristima: Premier 87 s, Pick Two 29 s, picco di memoria
    571 MB (con le opzioni di prima 82 s e 23 s). Il passaggio in più che legge i giorni dei draft costa pochi secondi;
  - Pick Two: modello identico a quello di prima (meno di 20.000 draft, li usa tutti);
  - Premier: si lasciano fuori i 3.785 draft più vecchi (primo giorno usato 2026-11-11); preferenze per carta con
    correlazione 0,999 e differenza media 0,04 rispetto a prima;
  - `load_engine` carica il modello `_recenti` in tutti e due i formati (motore pronto in 50 s e 22 s, compreso il
    primo calcolo dei segnali dei colori).
- Test nuovo: `tests/test_engine.py::test_recent_sampling_on_and_old_model_reestimated` fissa la decisione e controlla
  che il modello della versione 3 non basti. Fallisce senza il file delle opzioni. `python -m pytest`: 217 test passati.

Dati: 17Lands (https://www.17lands.com), licenza CC BY 4.0.
