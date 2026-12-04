# Revisione indipendente del progetto (2026-12-04)

Revisione fatta da chi non ha scritto il codice: lo scopo è trovare errori e margini di miglioramento, non
difendere le scelte fatte. Branch `claude/jolly-franklin-rp6zzz`, partito da `main` dopo l'unione della PR #3
(versione 3 del tool).

**Come ho lavorato.**
- Ho letto CLAUDE.md, `docs/plan.md`, `docs/guida.md` e i report di fase (soprattutto 4, 7, 10, 14, 15, 18, 20, 22).
  `docs/storia.md` non c'è.
- Ho rigenerato i dati da zero (`add-set` e `update-data` per FRA, HOB, MSH, TRK, EOE, OM1; dati 17Lands
  scaricati il 2026-12-04; TRK ha solo i draft data, dal 2026-11-10 al 2026-11-22).
- Ho fatto girare i test: 184 passati prima delle correzioni, 193 dopo (9 nuovi).
- Le misure le ho fatte con script di prova (in `scripts/revisione/`). Ogni numero dice su quali dati è stato misurato.
- Separo ciò che ho **verificato** (con un comando, un test o un numero) da ciò che **sospetto** (letto nel
  codice, non misurato). Dove un dato manca lo dico.

Unità: "punti" = punti percentuali (di top-1 o di win rate attesa); nel codice 0,01 = 1 punto.

---

## 1. Sintesi: i 5 punti più importanti

1. **Lo strato di imitazione Pick Two in uso è stimato per metà su pool sbagliati** (verificato; gravità alta).
   - Lo strato Pick Two si stima su FRA + OM1.
   - Nei draft data 17Lands di OM1 Pick Two, come in MSH, le colonne `pool_` contengono solo la prima delle due
     carte prese a ogni turno: pool sbagliato in tutti i pick tranne il primo, a fine draft 20 carte invece di 40.
   - `read_drafts` e `imitationcheck.collect` usano quelle colonne. Quindi:
     - per i pick di OM1 le variabili dello strato (valore del motore, probabilità degli archetipi, fit, modello
       dei pick) sono calcolate come se il draft fosse a metà;
     - i risultati OM1 Pick Two pubblicati sono stati misurati su queste variabili (+7,5 nella Fase 22c, 52,0% nella
       Fase 22).
   - Dal vivo il pool è sempre completo.
   - Quanto pesa. Lo stesso strato in uso, sugli stessi 4.136 pick di 200 draft di forti OM1 dopo il taglio,
     concorda con i forti 44,4% con il pool di 17Lands e 45,6% con il pool ricostruito: +1,18 punti [+0,36,
     +1,98]. I numeri OM1 pubblicati sono quindi bassi di circa un punto.
   - Quanto cambierebbero i coefficienti, e quindi i consigli Pick Two su TRK, non l'ho misurato: serve
     ristimare lo strato (sezione 4, punto 1).
   - Ho corretto il caricamento dei dati (`rebuild_pools`). I coefficienti in `priors/` non li ho toccati.
2. **Il modello dei pick è stimato su draft quasi tutti dei primi giorni del set** (verificato; gravità media).
   - `affinity.read_picks` con `max_drafts`, oltre 26.000 draft, smette di accettarne di nuovi ma tiene tutti
     quelli già letti, e i file 17Lands sono in ordine di data.
   - FRA Premier (81.677 draft): il 94% dei 20.000 usati è della prima settimana, che pesa il 34%; nessun draft
     dopo l'11 ottobre.
   - Sull'accordo con i forti (FRA Premier, taglio 2026-10-13, 300 draft dopo), sui pick che contano:
     - 20.000 draft a caso: +0,44 punti [+0,11, +0,80];
     - i 20.000 più recenti: +1,00 [+0,53, +1,52].
   - TRK oggi ha 23.785 draft e non ne è toccato; lo sarà quando 17Lands ne pubblicherà altri. FRA Premier, che
     l'utente gioca, sì.
3. **Il costruttore di mazzi non trova l'ottimo e lo mostra all'utente come "quasi equivalente"** (verificato;
   gravità media).
   - FRA Premier, 120 draft di forti, codice di prima: 107 build su 329 hanno alternative con delta positivo
     (mediana +0,28 punti, massimo +1,27). Per la prima build proposta succede in 8 draft su 120.
   - Una causa (il 10% dei casi) era un bug: le altre copie di una carta già scelta non entravano mai nella
     ricerca. Corretto.
   - Il resto, con il codice corretto (stessi 120 draft): 97 build su 330 con alternative positive, prima build
     5 draft su 120, 211 alternative positive (mediana +0,30, massimo +1,27). Con 20 passate invece di 3, o con le
     terre base ricalcolate a ogni prova, i numeri restano identici. 93 delle 97 build sono con splash: la ricerca
     prova solo le prime 3 carte di splash con qualità ≥ 0, `alternatives` tutte (letto nel codice; quanto
     spieghi non è misurato).
4. **Uso reale: sei bug corretti** (verificati e coperti da test).
   - I log salvati in `data/drafts` mescolavano i draft della stessa sessione.
   - Un errore di salvataggio nello storico non veniva più ritentato.
   - Un aggiornamento interrotto a metà lasciava il tool mezzo nuovo, mentre la pagina diceva "il codice resta
     com'era".
   - La baseline dei segnali in cache non si ricalcolava mai: con qualità cambiate il segnale di un colore si
     sposta di 4 punti in media, fino a 9.
   - La colonna "Torna" della UI era gonfiata: 41,7% mostrato contro 33,3% reale.
   - Nella pagina completa restavano visibili i mazzi del draft precedente.
5. **Le verifiche su cui si è deciso reggono, con tre riserve** (verificato).
   - Nel backtest, in `imitationcheck` e in `affinitycheck` non entrano dati futuri, e stima e verifica non hanno
     draft in comune. Il campione fisso si sovrappone ai draft di stima dello strato per lo 0,5-1,4% (FRA ed EOE).
   - Prima riserva: il confronto della Fase 22c (`imitationfit`) mette lo strato nuovo, fuori campione, contro
     quello in uso, che sui pick di verifica di FRA, EOE e OM1 è nel campione. I guadagni pubblicati per quei set
     sono quindi prudenti; quelli su TRK no, e sono quelli decisivi.
   - Seconda riserva: le cache delle verifiche in `data/imitation` e `data/affinity` hanno chiavi incomplete.
   - Terza riserva: gli intervalli del campione fisso nella Fase 22c non sono appaiati, anche se i dati per
     appaiarli ci sono. Questo non cambia le conclusioni.

---

## 2. Problemi trovati, per gravità

Per ogni problema: dove, gravità, come l'ho verificato, quanto pesa. Dove c'è "corretto", la correzione è nella
sezione 3.

### Gravità alta

**A1. Pool a metà per OM1 e MSH Pick Two nei dati di stima e verifica**

- **Dove.** I pool si leggono così:
  - `draftbot/engine/backtest.py:108` (`read_drafts`: `pool` dalle colonne `pool_`);
  - `draftbot/engine/imitationcheck.py:82` (`collect`: `pool = _cards(proj.book, p.pool)`);
  - `draftbot/engine/affinity.py:78` e `:128` (`read_picks`, idem).
- **Verificato.** Su 40.000 righe per set: pool all'ultimo turno 20/40 in OM1 e MSH; pool uguale a quello atteso
  nel 4,8% delle righe, contro il 100% in FRA, HOB e TRK Pick Two.
- **Chi lo usa:**
  - lo strato Pick Two in uso (`priors/pick_two_imitation.yaml`, `priors/pick_two_imitation_affinity.yaml`),
    stimato su FRA + OM1 (Fasi 14, 15, 22c);
  - le verifiche OM1 dello strato;
  - `setup` di `imitationcheck` per OM1: modello degli archetipi e λ stimati sui pool a metà.

  Il campione fisso invece ricostruisce già i pool dai pick (`sample.py`, `bad_first`), quindi MSH Pick Two in
  `sample-check` è a posto per lo strato. Non lo è per il modello dei pick di MSH Pick Two (`_campione`), stimato
  con `read_picks` sui pool a metà.
- **Quanto pesa** (`probe/om1_pool.py`). OM1 Pick Two, taglio 2025-10-09, motore stimato fino al taglio come in
  `imitationcheck`, strato in uso senza modello dei pick. 200 draft di forti dopo il taglio, 4.136 pick, gli stessi
  nei due bracci:

  | Pool | Strato in uso | Motore da solo |
  |---|---|---|
  | di 17Lands (a metà) | 44,4% (top-3 67,9%) | 37,3% |
  | ricostruito dai pick | 45,6% (top-3 69,4%) | 38,1% |
  | differenza appaiata | +1,18 [+0,36, +1,98] | +0,77 [+0,10, +1,45] |

  Cambia anche il flusso dei colori stimato in `setup`: delta +0,181 contro +0,289.
- **Effetto sui coefficienti in uso e su TRK.** Non misurato.
- **Gravità.** Alta per la validità: metà dei pick di stima dello strato Pick Two ha variabili sbagliate. L'effetto
  dal vivo non è misurato.
- **Correzione.** Il caricamento è corretto (`rebuild_pools` in `read_drafts`). Ristimare lo strato Pick Two è un
  cambio dei prior e lo lascio alla decisione dell'utente (sezione 4, punto 1). `read_picks` non è corretto: il
  pool si ricostruisce per draft e le righe di un draft possono stare in due pezzi del file.

### Gravità media

**M1. Campione del modello dei pick distorto verso i primi giorni**

- **Dove.** `draftbot/engine/affinity.py:93-95, 114-116, 147-150, 160-163`.
  - Superati 1,3 × `max_drafts` draft, la quota accettata cala del 30% a ogni pezzo del file, ma i draft già
    letti restano.
  - I file 17Lands sono in ordine di data: in FRA Pick Two il 100% dei draft consecutivi lo è.
  - `read_drafts` (backtest) invece sfoltisce anche quelli già letti, ed è corretto.
- **Verificato** (`probe/affinity_sample_bias.py`):
  - FRA Premier, tutti i dati: 81.677 draft; dei 20.000 scelti il 93,7% è della prima settimana (che pesa il
    34,1%) e nessuno è dopo l'11 ottobre;
  - FRA Pick Two: ultima settimana 4,9% invece di 16,2%;
  - TRK Premier: 23.785 draft, nessuna distorsione, perché la soglia di 26.000 non è superata.
- **Quanto pesa** (`probe/affinity_bias_effect.py`). FRA Premier, modello stimato fino al taglio 2026-10-13 su
  20.000 draft (49.918 disponibili), strato + modello. Top-1 sui 300 draft di forti dopo il taglio:

  | Campione da 20.000 draft | Tutti i pick | Pick che contano |
  |---|---|---|
  | come il tool (giorno mediano 2 ottobre) | 64,74% | 58,77% |
  | a caso (mediano 4 ottobre) | 65,09% | 59,21% |
  | i più recenti (mediano 10 ottobre) | 65,51% | 59,77% |

  Differenze appaiate (bootstrap sui draft):
  - a caso − tool: +0,35 [+0,06, +0,63] su tutti i pick, +0,44 [+0,11, +0,80] su quelli che contano;
  - recenti − tool: +0,77 [+0,36, +1,17] e +1,00 [+0,53, +1,52].

  Qui la distorsione è moderata (giorno mediano 2 contro 4 ottobre). Nel modello del tool per FRA Premier, stimato
  su tutti i dati, è molto più forte; quanto costi dal vivo non si può misurare senza draft successivi.
- **Risultati pubblicati che possono cambiare:**
  - Fase 22c, verifica fuori campione: tutti i modelli sono stimati con `max_drafts`, quindi il guadagno è
    probabilmente sottostimato di qualche decimo dove i draft fino al taglio superano 26.000 (FRA Premier sì;
    gli altri non li ho contati);
  - Fase 22, tabella "quanti draft servono" (1.000 / 3.000 / 10.000): i campioni piccoli vengono quasi solo dai
    primi giorni, quindi il confronto mescola numero di draft e recenza. La conclusione "con 1.000 draft circa
    tre quarti del guadagno", e con lei `MIN_DRAFTS = 1000`, va rifatta con un campione uniforme.

**M2. Ricerca locale del costruttore: alternative con delta positivo**

- **Dove.**
  - `draftbot/engine/build.py:187` (panchina; corretto);
  - `:188-199` (scambi con terre base fisse, 3 passate);
  - `:200-207` (se cambia il numero di terre, il mazzo si riordina per qualità e si taglia, senza rifare la
    ricerca);
  - `:227-258` (`alternatives` ricalcola le terre base e considera anche le carte di splash oltre le prime 3).
- **Verificato** (`probe/alt_positive.py`, FRA Premier, 120 draft di forti, motore dal vivo, codice di prima):
  - 329 build, di cui 107 con almeno un'alternativa positiva;
  - per la prima build proposta: 8 draft su 120;
  - 230 alternative positive, mediana +0,28 punti, massimo +1,27;
  - cause: copie già nel mazzo 24 (10%, corretto); terre base ricalcolate da sole 0; altro 206.
  - Varianti per attribuire il resto (`probe/alt_variants.py`, codice corretto, stessi 120 draft, circa 11 minuti
    l'una):
    - codice attuale: 330 build, 97 con alternative positive (93 con splash, 2 a tre colori, 2 coppie); prima
      build 5 draft su 120; 211 alternative positive, mediana +0,30, massimo +1,27;
    - 20 passate invece di 3: identico;
    - terre base ricalcolate a ogni prova della ricerca: identico.
  - Quindi né le passate né le terre base spiegano il resto. **Sospetto forte, non misurato:** le candidate di
    splash. La ricerca (`build.py:166-171`) usa solo le prime `MAX_SPLASH` = 3 carte di splash con
    `q >= SPLASH_MIN_Q` = 0. `alternatives` (`build.py:237`) prova ogni carta del colore di splash e può
    scambiare una carta di splash con un'altra che la ricerca non ha mai provato.
- **Quanto pesa.** La differenza riguarda la win rate attesa della build proposta (mediana +0,28 punti sulle
  build toccate). Il guaio maggiore è la coerenza: la UI dice "quasi equivalenti, scegli tu" per scambi che il
  modello stesso giudica migliori.

**M3. Baseline dei segnali in cache mai ricalcolata** (corretto)

- **Dove.** `draftbot/engine/extras.py:54-71` prima della correzione: `data/signal_baseline_<SET>_<fmt>_v16.json`
  si scriveva al primo avvio e non si invalidava mai, nemmeno con qualità cambiate (game data arrivati, dati
  aggiornati, nuova versione del tool con `data/` spostata).
- **Verificato** (`probe/baseline_stale.py`). FRA Premier, baseline con le qualità al 2026-10-01 contro quelle di
  oggi (qualità: −0,42 punti in media, deviazione 1,13). Segnale a fine busta 1, su 300 draft:

  | | Spostamento medio per colore | Verde | Variazione tipica tra draft |
  |---|---|---|---|
  | baseline vecchia | 4,1 punti | −8,5 invece di +0,8 | 7,4 punti |

  Con la baseline vecchia un colore può sembrare chiuso in ogni draft.
- **Quanto pesa sul top-1.** Non misurato.
- **Riguarda** solo il tool dal vivo e `sample-check`: le verifiche stimano la baseline ogni volta, fino al taglio.
  Per TRK conterà quando arriveranno i game data.

**M4. Archivio dei log in `data/drafts`: draft mescolati e ID inventati** (corretto)

- **Dove.** `draftbot/live.py`, `archive_draft`.
  - Ogni file riceveva le righe di tutti i draft letti nella sessione.
  - Gli ID dei draft diventavano pseudonimi uguali in file diversi (`...0001`).
- **Verificato** (`probe/archive_probe.py`, poi test): con due draft nella stessa sessione il file del secondo
  conteneva entrambi.
- **Conseguenze:**
  - `review --log` sul file (che prende l'ultimo draft) poteva aprire il draft sbagliato;
  - `history` sui file archiviati, come suggerisce la docstring, avrebbe scritto nello storico draft con ID
    finti, uguali tra file, accanto a quelli veri, contando due volte i risultati.

**M5. Aggiornamento automatico**

- **(a) Corretto.** `draftbot/updater.py`, `install`: un errore dopo l'inizio della copia (file bloccato da un
  antivirus, disco pieno, `pip` senza rete dopo un cambio di `pyproject.toml`) lasciava `draftbot/` sostituita a
  metà o il codice nuovo senza dipendenze. La pagina diceva "Il codice attuale resta com'era". Lo script `.bat`
  non reinstalla le dipendenze, quindi il tool poteva non ripartire. Verificato con un test che simula l'errore.
- **(b) Non corretto.** I file tolti dal repository fuori da `draftbot/` restano nell'installazione:
  - `copytree(..., dirs_exist_ok=True)`, `updater.py:252`;
  - in particolare `priors/`: CLAUDE.md dice che il modello dei pick si spegne togliendo
    `priors/*_imitation_affinity.yaml`, ma con l'aggiornamento automatico quel file resta dall'utente e il
    modello resta acceso;
  - verificato leggendo il codice (`REPLACED = {"draftbot"}`). Proposta nella sezione 4.

**M6. Probabilità di ritorno mostrate nella UI gonfiate** (corretto)

- **Dove.** `draftbot/live.py`, `pick_event`: `wheel.survival(pack)` sulla busta intera, mentre il modello è
  stimato sulla busta dopo il pick (`wheel_samples`). Ogni carta aveva una carta popolare in più davanti.
- **Verificato** (`probe/wheel_display.py`, FRA Premier, 300 draft dal 2026-10-14, 56.700 carte):

  | | Media | Brier |
  |---|---|---|
  | ritorni reali | 33,3% | |
  | probabilità mostrata (busta intera) | 41,7% | 0,181 |
  | sulla busta dopo il pick | 33,4% | 0,173 |

  Per fascia: "30-50%" mostrato → 27,6% reale; "50-70%" → 49,9%.
- **Non toccato.** Il bonus di wheel nel punteggio (`pick.wheel_bonus`) usava già la busta dopo il pick.

### Gravità bassa

- **B1. `imitationfit`: confronto non equo, ma a sfavore del nuovo**
  - Dove: `draftbot/engine/imitationfit.py:97`.
  - Lo strato di riferimento è quello in uso, stimato su stima + verifica di FRA, EOE e OM1 (`:105`): sui pick di
    verifica di quei set è nel campione; lo strato nuovo no. I guadagni per FRA, EOE e OM1 sono prudenti.
  - Su TRK il confronto è equo.
  - Verificato leggendo il codice.
- **B2. Temperatura e calibrazione sugli stessi pick**
  - Dove: `imitationfit.py:90` e `:102`.
  - La temperatura si stima sui pick di verifica e la calibrazione si mostra sugli stessi: un parametro, effetto
    piccolo, e l'ordine delle scelte non cambia.
  - Riguarda le probabilità "scelta dei forti" mostrate nella UI.
- **B3. Cache delle verifiche con chiavi incomplete**
  - `imitationcheck.py:107`: `{set}_{fmt}_{cutoff}_v14.pkl`;
  - `affinitycheck.py:34`: `_v22.pkl`;
  - `imitationfit.py:29`: `_verifica_{cutoff}.npz`.
  - Le chiavi non contengono `prior_sets`, `n_train`/`n_test`, i draft esclusi né una versione del codice. Una
    verifica rifatta con altri set di prior o dopo una modifica a `collect` riusa in silenzio le variabili
    vecchie.
  - Lo stesso per il modello `_verifica_`: se cambiano i draft di stima dello strato, quel modello può contenere
    draft usati per i coefficienti.
  - Verificato leggendo il codice; non trovato un caso in cui sia successo.
- **B4. Un giorno in comune tra stima e verifica dei segnali**
  - Dove: `fit_extras`, `extras.py:123-124`: `until=mid` e `since=mid` includono entrambi il giorno di mezzo.
  - Effetto piccolo: i due campioni sono scelti con semi diversi; vedi anche la nota su crc32 nella sezione 5.
- **B5. Copie nella stessa busta e bonus di wheel**
  - Dove: `pick.py:158-159`: le carte si riconoscono per identità, e due copie sono lo stesso oggetto, quindi
    prendere una copia toglie dal ritorno anche l'altra.
  - Verificato sui draft data:
    - FRA: tra i pick con ritorno possibile, busta con una carta doppia (non terra base) nello 0,8%, carta presa
      con una copia in busta nello 0,1%;
    - TRK: 0,0%.
  - Effetto sul top-1 trascurabile. Non corretto, perché cambia il punteggio.
- **B6. Draft ripresi e ID sconosciuti dal vivo**
  - Dove: `live.py:338`: il pool viene solo dai pick letti nel log, mai dal `CardPool` del corso.
  - Se Arena si riavvia due volte durante un draft, i primi pick finiscono oltre `Player-prev.log`: pool e
    progressione sono più bassi del vero, in silenzio.
  - Le carte con ID sconosciuto spariscono da pool e busta (la UI lo segnala).
  - Non misurato: serve un log reale con questo caso.
- **B7. `LogTailer` in modo testo**
  - Dove: `live.py:44-47`.
  - Un carattere UTF-8 diviso tra due letture diventa "�". Nei messaggi di draft ci sono solo ID e nomi di
    eventi ASCII, quindi è innocuo per il parser.
- **B8. Costruttore, due dettagli**
  - Dove: `best_builds` (`build.py:281`).
  - Le build si deduplicano con l'insieme dei nomi: due build che differiscono solo per il numero di copie
    contano come una.
  - Il riordino per qualità dopo un cambio del numero di terre: vedi M2.
- **B9. Intervallo della win rate reale nello storico** (corretto)
  - Dove: `history.summary`.
  - Usava l'approssimazione normale: con 0-2 o 2-0 la pagina diceva "0% (±0%)". L'utente ha avuto più di un 0-2
    su TRK Pick Two.
- **B10. Storico: stato segnato come salvato prima del salvataggio** (corretto)
  - Dove: `live.py`, `update_history`.
  - Dopo un errore (per esempio "database is locked") non si riprovava finché il draft non cambiava. L'ultimo
    risultato di un evento poteva restare fuori fino al riavvio.
- **B11. Pagina completa: mazzi del draft precedente visibili durante il draft successivo** (corretto)
  - Dove: `common.js`. Il pannello compatto li nascondeva già.
- **B12. Pannello e pagina non ricaricano lo stato alla riconnessione**
  - Dove: `ws.onopen` chiama solo `loadUpdate` (pagina) o niente (pannello).
  - Dopo un riavvio del server si vede il pick vecchio finché non arriva un evento nuovo.
- **B13. La stessa formula della progressione in cinque punti**
  - Dove: `pick.py:73`, `live.py:375`, `imitationcheck.py:88`, `affinity.py:136`, `affinityexamples.py:109`, più
    l'inversa in `imitationfit.py:37` e `latecheck.py`.
  - Oggi coincidono (verificato), ma nessun test le lega.
- **B14. Intervalli del campione fisso non appaiati**
  - Dove: Fase 22c, sezione 4.
  - `sample.check` restituisce `per_draft` ma il confronto con e senza modello usa due intervalli separati (±1,1).
    Le differenze (+1,9/+6,2) restano sopra il rumore.

---

## 3. Correzioni già fatte, con i test

Tutte nel commit di questa revisione. Nessuna tocca il punteggio dei pick, i prior o `priors/`. Ogni test fallisce
sul codice di prima (verificato tornando indietro solo il file corretto) e passa su quello nuovo.

| # | Problema | File | Test |
|---|---|---|---|
| 1 | Seconde copie mai nella panchina della ricerca locale (M2) | `engine/build.py` | `test_build.py::test_local_search_can_add_a_second_copy` |
| 2 | Log in `data/drafts` con i draft di tutta la sessione e ID inventati (M4); il file tiene ora l'ID vero del suo draft, già presente nel nome del file | `live.py`, `arenalog/sanitize.py` (`keep_ids`) | `test_live.py::test_archive_keeps_each_draft_in_its_own_file` |
| 3 | Storico non ritentato dopo un errore (B10) | `live.py` | `test_live.py::test_history_retried_after_a_failed_save` |
| 4 | Aggiornamento interrotto a metà (M5a): ripristino dalla copia di sicurezza, anche se fallisce `pip` | `updater.py` (`_restore`) | `test_update.py::test_install_failing_midway_restores_previous_code` |
| 5 | Colonna "Torna" gonfiata (M6) | `live.py` (`wheel_display`) | `test_live.py::test_wheel_display_uses_pack_after_the_pick` |
| 6 | Baseline dei segnali mai ricalcolata (M3): firma di qualità, `pair_dev`, numero di draft e file dei draft data | `engine/extras.py` (`baseline_signature`) | `test_live.py::test_signal_baseline_cache_follows_card_qualities` |
| 7 | "±0%" nello storico (B9): intervallo di Wilson, mostrato come "95%: 0%-66%" | `history.py`, `ui/static/index.html` | `test_history.py::test_summary_interval_not_zero_at_extremes` |
| 8 | Mazzi del draft precedente visibili (B11) | `ui/static/common.js` | `test_ui.py::test_builds_of_previous_draft_hidden_on_new_pick` (esegue `common.js` con node, saltato se node manca) |
| 9 | Pool a metà di OM1/MSH Pick Two nel caricamento dei draft (A1) | `engine/backtest.py` (`rebuild_pools`) | `test_engine.py::test_rebuild_pools_fixes_half_pools_of_17lands` |

**Effetti per l'utente.**
- Correzione 6: dopo l'aggiornamento il primo avvio di ogni set e formato ricalcola la baseline (400 draft letti dai
  draft data: da qualche decina di secondi a qualche minuto, secondo la dimensione del file). Poi la ricalcola
  solo quando cambiano qualità o dati.
- Correzione 2: i log salvati contengono l'ID del draft in chiaro, come già il nome del file. Nessun altro dato
  personale in più.
- Correzione 9: per FRA, HOB e TRK non cambia niente (pool già completi). Cambiano le verifiche future su OM1 e
  MSH Pick Two.

`python -m pytest`: 193 test passati.

---

## 4. Miglioramenti proposti, in ordine di guadagno atteso

Ogni proposta va verificata senza dati futuri, come chiede CLAUDE.md. Le stime di guadagno dicono su cosa si
basano.

1. **Ristimare lo strato Pick Two con i pool giusti di OM1.**
   - Prima: `rebuild_pools` è già fatto; ricostruire allo stesso modo i pool in `read_picks` per il modello dei
     pick di OM1.
   - Poi `fit-imitation FRA:2026-10-13 OM1:2025-10-09 --format pick_two ...` e `imitationfit`, cancellando prima
     le cache `data/imitation/OM1_pick_two_*` e `data/affinity/OM1_pick_two_*`.
   - Guadagno atteso: non misurato. Con gli stessi coefficienti il pool giusto vale +1,2 punti di accordo su OM1;
     i coefficienti ristimati potrebbero cambiare di più o di meno.
   - Verifica: accordo fuori campione su TRK Pick Two (taglio 2026-11-17), che è il formato e il set dell'utente,
     e su FRA Pick Two; `sample-check` Pick Two su FRA, HOB e MSH.
2. **Campione del modello dei pick uniforme o recente.**
   - Una prima lettura conta i draft per giorno, la seconda tiene una quota per hash fissata dal totale. In
     alternativa: i più recenti, o un peso per recenza.
   - Guadagno misurato su FRA Premier al taglio: +0,4 punti di top-1 (uniforme) e +1,0 (recenti) sui pick che
     contano. Dal vivo su FRA Premier probabilmente di più (la distorsione è più forte).
   - Verifica: `affinitycheck` / `imitationfit` con le tre varianti sugli stessi draft di verifica (lo script
     di prova `affinity_bias_effect.py` fa esattamente questo); poi rifare la tabella "quanti draft servono" e
     ridecidere `MIN_DRAFTS`.
3. **Ricerca locale del costruttore coerente con le alternative.**
   - Stesse candidate di splash nelle due funzioni (oggi la ricerca ne prova al massimo 3, con qualità ≥ 0;
     `alternatives` tutte) e ricerca rifatta quando cambia il numero di terre. Più passate e terre base
     ricalcolate a ogni prova sono già misurate e non cambiano nulla (97 build su 330 con alternative positive
     in tutte e tre le varianti): non servono.
   - Guadagno: piccolo in win rate attesa (mediana +0,28 punti sulle build toccate), ma toglie la contraddizione
     mostrata all'utente.
   - Verifica: `build-check FRA --cutoff 2026-10-13` (deve restare neutro o migliorare) e conteggio delle
     alternative positive (deve andare a zero).
4. **Aggiornamento: elenco dei file tolti.**
   - Per esempio `"remove": [...]` in `update.json`, applicato da `install`, oppure `priors/` sostituita per intera
     escludendo i file generati dall'utente.
   - Senza questo, spegnere una funzione togliendo un file da `priors/` non arriva all'utente.
   - Verifica: test come `test_install_preserves_data_and_user_files`.
5. **Pool dal corso per i draft ripresi** (B6).
   - Se il `CardPool` del corso contiene i pick letti e ha più carte, usarlo come pool del pick corrente.
   - Verifica: log sintetico con un draft iniziato in un `Player.log` non più disponibile.
6. **Intervalli appaiati nel campione fisso** (B14).
   - `sample-check` con due configurazioni sugli stessi draft e bootstrap sui `per_draft`.
   - Non cambia le decisioni prese, rende i report più chiari.
7. **Una funzione sola per la progressione** (B13), con un test che confronta stima e uso dal vivo su un log
   sintetico Premier e Pick Two.
8. **Chiavi complete per le cache delle verifiche** (B3): set dei prior, numero di draft, draft esclusi, numero di
   versione del codice di `collect`.

---

## 5. Cose controllate e trovate a posto

**Verifiche**
- **Backtest senza dati futuri.** Qualità (`as_of=cutoff`, anche nei pick: `book.py`, `stats/ratings.py`),
  ATA/ALSA, modello del mazzo, λ e spareggio, wheel, flusso dei colori, `arch_pop`: tutto stimato fino al taglio.
  `final_colors` usa i game data solo per i draft di stima.
- **Stima e verifica disgiunte.** `until=cutoff` e `since=cutoff+1` nel backtest, in `imitationcheck`,
  `affinitycheck` e `imitationfit`. `fit-imitation` toglie il set verificato dai set del prior. Il modello dei pick
  delle verifiche esclude i draft di stima dello strato.
- **Campione fisso contro strato.**
  - Draft del campione usati per i coefficienti dello strato in uso: FRA Premier 5 su 700, FRA Pick Two 14 su 700, EOE
    Premier 12 su 700 (`probe/sample_overlap.py`).
  - `sample-check` usa `recommend`, quindi misura la configurazione dal vivo: rete di sicurezza e terre base in
    fondo comprese.
  - Usa però qualità e popolarità di tutto il periodo del set: è un riferimento, non una verifica senza dati
    futuri, come già detto nella Fase 18.
- **Bootstrap appaiato.** `paired_ci` ricampiona i draft, come serve con pick correlati nello stesso draft. È
  usato in `imitationcheck`, `affinitycheck`, `imitationfit` e nel backtest.
- **Nota su crc32.**
  - Le selezioni "casuali" usano crc32 dell'ID (con un prefisso per seme). crc32 è lineare: selezioni con semi
    diversi non sono indipendenti.
  - Su ID casuali i primi 2.000 per un seme e i primi 600 per un altro non si sovrappongono mai, contro 60 attesi.
    Lo stesso spiega lo 0 su 300 tra campione fisso e draft di verifica dello strato.
  - Non è legato al contenuto dei draft (gli ID sono casuali), quindi non distorce le stime. Rende solo i campioni
    disgiunti, il che qui va bene.

**Motore**
- **Progressione del draft.**
  - Stessa formula in stima (`(busta × pick per busta + pick)/(totale − 1)`) e dal vivo (`len(pool)/carte per
    turno/(totale − 1)`).
  - In Pick Two `pick_number` è il turno 0-6, verificato su FRA.
- **Pick Two.** `_recommend` valuta tutte le coppie (`itertools.combinations`, coppie deduplicate con i nomi
  ordinati, copie gestite). La perdita del modello dei pick conta la coppia. `pack_size` e `picks_per_turn`
  vengono dalla configurazione del formato (`format_for`, con le eccezioni del set).
- **Unità.** Frazioni nel motore, ×100 solo nelle variabili dello strato (`option_features`) e nella UI.
  `GUARD_GAP` = 0,001 (0,1 punti), coerente con il report della Fase 15.
- **Rete di sicurezza e terre base.** `guard_committed` e la regola delle terre base (`rerank`) sono applicate
  dopo lo strato e prima di `engine_best`, uguali dal vivo e in `sample-check`.
- **Catalogo condiviso.** `wr_uncertainty` cambia per un momento le qualità nel catalogo del motore, ma tutte le
  chiamate (lettura del log, revisione, preparazione) avvengono sotto lo stesso lock in `ui/server.py`: nessuna
  corsa tra thread.

**Dati**
- **Pool completi.** I pool `pool_` di TRK, FRA e HOB Pick Two sono completi: 100% delle righe con il pool
  atteso. Il problema è solo di OM1 e MSH.

**Aggiornamento e avvio**
- Controllo dei percorsi nello ZIP.
- `data/`, `.venv` e cartelle con il punto mai toccate.
- Copia di sicurezza prima della copia.
- Script di avvio rinnovati come `.nuovo`.
- Ciclo di riavvio con il codice 75 corretto nel `.bat`.
- Dopo il riavvio il server rilegge `Player-prev.log` e `Player.log` dall'inizio e ritrova il draft in corso.

**Lettura del log**
- Rotazione riconosciuta da dimensione o inode.
- Righe parziali tenute nel buffer (test esistente).

**Pulizia dei dati personali**
- Chiavi sensibili, JWT, email, utente nei percorsi Windows/macOS, nomi visualizzati, UUID e ID account; controllo
  finale delle righe.
- Nei log archiviati restano solo le righe di draft.

**Test**
- 184 test esistenti passati con i dati rigenerati.
- Il test che vieta dati specifici di un set nel codice passa anche dopo le correzioni.

---

## Script di prova usati

In `scripts/revisione/`. Si lanciano dalla radice del repository, con i dati rigenerati (es.
`python scripts/revisione/alt_variants.py FRA premier 120 now`):

| Script | Cosa misura |
|---|---|
| `affinity_sample_bias.py` | distribuzione per settimana dei draft scelti da `read_picks` |
| `affinity_bias_effect.py` | accordo con modello dei pick da campione del tool, uniforme o recente |
| `alt_positive.py`, `alt_variants.py` | alternative positive del costruttore e loro cause |
| `wheel_display.py` | probabilità di ritorno mostrate contro esiti reali |
| `baseline_stale.py` | baseline dei segnali con qualità vecchie |
| `sample_overlap.py` | sovrapposizione tra campione fisso e draft dello strato |
| `om1_pool.py` | strato Pick Two su OM1 con pool a metà o ricostruiti |
| `dup_build.py`, `archive_probe.py` | casi minimi del costruttore e dell'archivio |

Si possono rifare in una sessione nuova con i dati rigenerati; i numeri dipendono dai dati 17Lands scaricati il
2026-12-04.

Dati: 17Lands (https://www.17lands.com), licenza CC BY 4.0.
