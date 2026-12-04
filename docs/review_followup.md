# Seguito della revisione: proposte realizzate e misurate (2026-12-04)

Sessione che realizza le proposte di `docs/review_report.md` seguendo `docs/followup_istruzioni.md`. Branch
`claude/followup-istruzioni-8t6o16` (partito da `main` dopo la PR #3, con il merge di `claude/jolly-franklin-rp6zzz`).

## Riassunto

| Punto | Che cosa | Commit | Cambia il punteggio? | Esito |
|---|---|---|---|---|
| 2a B13 | Una funzione per la progressione del draft | a8061e5 | no | backtest FRA identico |
| 2b B3 | Chiavi complete per le cache delle verifiche | aa4d102 | no | |
| 2c B14 | `sample-check --vs`, `--csv` (differenze appaiate) | 01e2c19 | no | |
| 2d B12 | Stato ricaricato alla riconnessione del WebSocket | 82bd1fc | no (UI) | |
| 2e B7 | `LogTailer` in byte | 96686e1 | no | |
| 3 M5b | `"removed"` in `update.json`, regola in `CLAUDE.md` | 77fb8d5 | no | |
| 4 A1 | Pool a meta' ricostruiti nel modello dei pick | 7c7b7ee | solo MSH/OM1 Pick Two (e 4 draft EOE) | modelli identici dove i pool erano completi; strato: nessun effetto misurabile (punto 8) |
| 5 M2 | Costruttore: stesse candidate di splash (opzione spenta) | 4d52d35 | si' (spento) | alternative positive 211 -> 14; +0,1 punti di win rate attesa; build-check neutro |
| 6 M1 | Campione del modello dei pick (opzione spenta) | 225443e | si' (spento) | Premier `recenti` +0,5/+1,2 (4 set, significativo); Pick Two neutro |
| 7 | Qualita' senza i primi giorni (opzione spenta) | 5d21749 | si' (spento) | Pick Two -0,65/-1,1: no |
| 8 | Strato ristimato: opzioni e candidati | 4187772 | si' (spento) | coefficienti nuovi senza effetto (Pick Two) o non migliori fuori campione (Premier TRK -0,36 n.s.) |
| 9 B8 | Build distinte come multiinsieme | 202cc19 | no (solo build mostrate) | |
| 9 B5 | Copie nella stessa busta nel bonus di wheel (opzione spenta) | cf572bf | si' (spento) | nessun pick cambia |
| 9 B6 | Pool dal corso per draft ripresi | - | | non fatto: serve un log reale |

`python -m pytest`: 212 test, tutti passano. `git diff f74f3f8 -- priors/` vuoto; `update.json` non cambiato.

**Da accendere (proposte, non accese):**
1. **Modello dei pick `recenti`** (`priors/affinity_options.yaml` con `sampling: recenti`): e' la risposta alla
   domanda sulla prima settimana; vedi la sezione "Prima settimana".
2. Facoltativo: `build.SPLASH_ALL_CANDIDATES = True` (punto 5): toglie le "quasi equivalenti" con delta positivo;
   effetto sulle verifiche neutro.
3. Facoltativo: `pick.WHEEL_COPIES_FIX = True` (B5): corretto ma senza effetto misurabile.
4. **Non** accendere: qualita' senza prima settimana (punto 7), coefficienti in `docs/candidati/` (punto 8),
   esclusione fissa dei primi 7 giorni dal modello dei pick (fa male sui set giovani).

**Regole rispettate.**
- Il punteggio predefinito non cambia: tutto quello che lo cambierebbe e' dietro un'opzione spenta. `priors/` alla
  fine e' identica a quella di partenza (controllo: `git diff f74f3f8 -- priors/` vuoto); i coefficienti candidati
  sono in `docs/candidati/`.
- Ogni correzione ha un test che fallisce sul codice di prima (verificato tornando indietro solo i file del codice)
  e passa dopo. `python -m pytest` passa a ogni commit (da 193 a 212 test).
- Dati: solo i file pubblici 17Lands (draft data e game data, scaricati il 2026-12-04 con `update-data`).
- Unita': "punti" = punti percentuali (di top-1 o di win rate attesa). Intervalli al 95% appaiati sui draft
  (`imitation.paired_ci`, bootstrap su 1000 ricampionamenti dei draft) salvo dove detto.
- Esiti per draft delle misure dei punti 5-8: `docs/candidati/esiti/` (CSV; le colonne sono descritte in ogni sezione).
  Gli script delle misure sono in `scripts/followup/`.

Dati usati (giorno di inizio = primo giorno del set nei dati 17Lands, il piu' presto tra i formati):

| Set | Formato | Primo giorno | Ultimo giorno | Draft | Nella prima settimana | Dopo | Taglio | Draft fino al taglio | ... dopo la prima settimana |
|---|---|---|---|---|---|---|---|---|---|
| FRA | Premier | 2026-09-29 | 2026-11-01 | 81.677 | 27.857 | 53.820 | 2026-10-13 | 50.318 | 22.461 |
| FRA | Pick Two | 2026-09-29 | 2026-11-01 | 37.018 | 9.261 | 27.757 | 2026-10-13 | 19.046 | 9.785 |
| HOB | Premier | 2026-08-11 | 2026-09-22 | 58.017 | 25.190 | 32.827 | 2026-08-25 (*) | | |
| HOB | Pick Two | 2026-08-11 | 2026-09-22 | 49.821 | 14.433 | 35.388 | 2026-08-25 (*) | | |
| MSH | Premier | 2026-06-23 | 2026-07-24 | 68.633 | 25.969 | 42.664 | 2026-07-07 (*) | | |
| MSH | Pick Two | 2026-06-23 | 2026-07-24 | 30.838 | 8.108 | 22.730 | 2026-07-07 (*) | | |
| EOE | Premier | 2025-07-29 | 2025-09-01 | 104.377 | 38.300 | 66.077 | 2025-08-14 | 70.559 | 32.259 |
| OM1 | Pick Two | 2025-09-23 | 2025-10-25 | 59.587 | 26.803 | 32.784 | 2025-10-09 | 44.643 | 17.840 |
| TRK | Premier | 2026-11-10 | 2026-11-22 | 23.785 | 15.128 | 8.657 | 2026-11-17 | 16.833 | 1.705 |
| TRK | Pick Two | 2026-11-10 | 2026-11-22 | 12.359 | 7.270 | 5.089 | 2026-11-17 | 8.328 | 1.058 |

(`scripts/followup/draft_counts.py`, `docs/candidati/esiti/draft_counts.csv`. Prima settimana = giorni 0-6 dal primo
giorno. (*) Tagli scelti in questa sessione per le verifiche del modello dei pick su HOB e MSH: primo giorno + 14,
come FRA; non erano nel repository. TRK: la prima settimana e' il 64% dei draft Premier e il 59% dei Pick Two;
senza, restano 8.657 e 5.089 draft.)

---

## 2. Correzioni che non cambiano il punteggio

### 2a. B13: una sola funzione per la progressione del draft

- `draftbot/engine/progress.py`: `of_pick` (busta e pick 0-based, dati 17Lands), `of_pool` (dimensione del pool,
  dal vivo), `turn_of`/`turn_in_pack` (inverse). Le usano `pick.recommend`, `live.pick_event` (spiegazione del
  modello dei pick), `imitationcheck.collect`, `affinity.read_picks`, `affinityexamples`, `imitationfit.is_late`,
  `latecheck` (due punti). Nessuna altra formula della progressione resta nel codice
  (`grep -rn "total_picks - 1" draftbot` trova solo `progress.py`).
- `live.pool_before` e `live.pick_progress`: il pool e la progressione con cui si consiglia un pick dal vivo.
- Test: `tests/test_live.py::test_progress_live_equals_estimate_on_real_logs`: sui due log reali di
  `tests/fixtures/logs` (Premier, 42 pick; Pick Two, 21 turni) la progressione dal vivo e quella della stima sono
  uguali (uguaglianza esatta tra float) a ogni pick, e l'inversa ridà il pick.
- Backtest prima e dopo:

Backtest FRA Premier, taglio 2026-10-13, prior HOB MSH, 300 draft, 12.600 pick, codice prima (f74f3f8) e dopo:
uscita **identica** (top-1 motore 50,8%, stesse righe). Comando:
`python -m draftbot backtest FRA --format premier --cutoff 2026-10-13 --prior-sets HOB MSH` nei due alberi.

### 2b. B3: chiavi complete per le cache delle verifiche

- `draftbot/engine/cachekey.py`: firma corta di parti + `CODE_VERSION` (da alzare quando cambia il codice che
  produce le variabili in cache; alzata una volta in questa sessione, con la ricostruzione dei pool del punto 4).
- `imitationcheck.cache_tag`: `<SET>_<fmt>_<taglio>_v14|v22_<firma>.pkl` con set dei prior (in ordine
  indifferente), `n_train`, `n_test`, opzioni dei punti 7-8 se diverse da 0, versione del codice.
- `imitationfit.verify_tag`: `_verifica_<taglio>_<firma>` con hash dei draft esclusi, `MAX_DRAFTS`, campione e
  giorni esclusi del modello dei pick, versione.
- `sample.campione_tag`: `_campione_<firma>` con hash dei draft del campione, `MAX_DRAFTS`, opzioni, versione.
- Il modello dal vivo resta `data/affinity/<SET>_<fmt>.npz` con le opzioni predefinite.
- Test: `tests/test_engine.py::test_verification_cache_keys_are_complete` (con altri set dei prior, altri numeri
  di draft, altri draft esclusi o altre opzioni il nome cambia; il modello dal vivo no).
- Conseguenza pratica: le cache vecchie (`*_v14.pkl`, `*_v22.pkl`, `_verifica_<taglio>.npz`, `_campione.npz`) non
  si usano piu'; si possono cancellare.

### 2c. B14: `sample-check` appaiato

- `sample-check ... --vs off|campione`: due configurazioni sugli stessi draft e differenza appaiata
  (`sample.paired`, da `per_draft`), anche sui soli draft con mazzo forte. `--csv`: esito per draft
  (`draft_id, mazzo_forte, pick, ok_<configurazione>`).
- Test: `tests/test_engine.py::test_sample_check_paired_difference`.
- Per confrontare configurazioni che richiedono `priors/` diversi (punto 8) si scrivono due CSV e si usa
  `scripts/followup/paired_csv.py`.

### 2d. B12: riconnessione del WebSocket

- `index.html` e `panel.html`: alla riapertura del WebSocket (non alla prima) si richiama `loadState()`
  (`/api/state`).
- Test: `tests/test_ui.py::test_reconnect_reloads_state[index.html|panel.html]`: esegue lo script della pagina
  con node su un DOM finto, con WebSocket, fetch e setTimeout finti; dopo chiusura e riapertura c'e' una
  richiesta in piu' a `/api/state`.
- Nota: `tests/test_ui.py::test_tail_reports_missing_log_reads_prev_and_preloads` aspettava al massimo 5 s la
  build di un draft; con la macchina carica (download e calcoli in parallelo) falliva a volte anche sul codice di
  partenza. Attesa massima portata a 20 s (il ciclo esce appena la condizione e' vera).

### 2e. B7: `LogTailer` in byte

- `live.LogTailer` legge byte e li decodifica con `codecs.getincrementaldecoder("utf-8")`; il decoder si azzera
  quando il file ruota o si accorcia.
- Test: `tests/test_live.py::test_tailer_multibyte_character_split_between_reads` ("è" diviso a meta' tra due
  letture).

## 3. Aggiornamento: file tolti dal repository (M5b)

- `update.json` puo' avere `"removed": ["percorso/relativo", ...]`. `updater.apply_removed(root)` sposta i file
  elencati in `data/updates/removed-<AAAA-MM-GG>/<percorso>` (se il nome c'e' gia', aggiunge `.1`, `.2`...).
- Quando: all'avvio del server (`ui/server.py`, nella `lifespan`, solo con `check_updates`, cioe' nel tool vero:
  gira con il codice nuovo anche se l'installazione l'ha fatta il codice vecchio) e alla fine di `install`.
- Rifiutati (e scritti nei messaggi): percorsi assoluti (POSIX o Windows, anche con lettera di unita'), con `..`,
  che dopo `resolve` escono dalla cartella del tool (collegamenti), in `data/` o nelle cartelle protette
  (`PROTECTED`, nomi con il punto, `__pycache__`), `update.json` stesso, le cartelle.
- Ripetibile: un file gia' spostato non c'e' piu' e non succede niente. Un errore su un file non ferma gli altri,
  un `update.json` rotto non ferma niente.
- Test (`tests/test_update.py`): `test_removed_files_moved_not_deleted_and_idempotent`,
  `test_removed_rejects_absolute_and_dotdot`, `test_removed_rejects_outside_data_and_protected` (con un
  collegamento che esce dalla cartella), `test_removed_rejects_directories`, `test_removed_error_does_not_raise`,
  `test_install_applies_removed_of_new_version`.
- `CLAUDE.md`, Note tecniche: regola "chi toglie un file dal repository lo aggiunge a `"removed"`".
- `update.json` non e' cambiato (regola delle istruzioni). Da ricordare: la prima versione con questo codice deve
  arrivare all'utente prima che un `"removed"` serva; un file tolto prima di allora va elencato nella versione
  successiva.

## 4. Pool a meta' nel modello dei pick (A1)

- `affinity.read_picks` ricostruisce i pool con `rebuild_pool_array` (stessa regola di `backtest.rebuild_pools`: il
  pool di una riga diventa quello delle carte prese prima nello stesso draft se il pool di 17Lands ne e' un
  sottoinsieme incompleto). Lavora sugli array gia' letti, quindi anche quando le righe di un draft stanno in pezzi
  diversi del file; prima di togliere gli ultimi pick (`skip_late`), che servono alla ricostruzione (prima si
  toglievano durante la lettura). Righe ripetute dello stesso turno: il draft resta com'e'.
- Controllo rapido: si guardano solo le righe con il pool piu' corto delle carte gia' prese; con i pool completi
  nessuna riga e l'array non cambia.
- Test: `tests/test_engine.py::test_read_picks_rebuilds_half_pools` (draft data finti nel formato 17Lands, Pick
  Two, pool completi e "a meta'" come OM1, pezzi da 10 righe: stessi pool e stesse scelte, con e senza
  `skip_late`; su pool completi `rebuild_pool_array` non cambia niente).
- `CODE_VERSION` delle cache alzata (i modelli `_verifica_` e `_campione` si ristimano).

Controllo prima/dopo: modelli come `fit-affinity --force` (`affinity.fit_for_set`, 20.000 draft, seme 17), codice
del commit 77fb8d5 (prima) e 7c7b7ee (dopo), stessi draft data:

```
PYTHONPATH=<albero> python scripts/followup/affinity_pools_check.py <cartella> TRK:premier TRK:pick_two \
    HOB:pick_two FRA:pick_two MSH:pick_two HOB:premier MSH:premier FRA:premier EOE:premier OM1:pick_two
python scripts/followup/affinity_pools_check.py --compare <cartella prima> <cartella dopo>
```

| Set e formato | Draft / pick | Righe con il pool ricostruito | Modello |
|---|---|---|---|
| FRA Premier | 20.000 / 659.972 | 0 | identico |
| HOB Premier | 20.000 / 659.989 | 0 | identico |
| MSH Premier | 20.000 / 659.978 | 0 | identico |
| TRK Premier | 20.000 / 660.000 | 0 | identico |
| EOE Premier | 20.000 / 599.972 | 59 su 1.165.598 (4 draft) | quasi identico: differenza massima dei parametri 0,0039 (b: 0,0001) |
| FRA Pick Two | 20.000 / 300.000 | 0 | identico |
| HOB Pick Two | 20.000 / 299.999 | 0 | identico |
| TRK Pick Two | 12.359 / 185.385 | 0 | identico |
| MSH Pick Two | 20.000 / 299.999 | 578.928 su 607.875 | diverso: correlazione di b 0,9997, differenza media di b 0,025 |
| OM1 Pick Two | 20.000 / 299.910 | 633.904 su 665.637 | diverso: correlazione di b 0,9997, differenza media di b 0,026 |

(Le righe ricostruite si contano prima di togliere gli ultimi pick; i pick sono quelli dopo.)

**EOE Premier, non previsto.** In 4 draft la carta presa "Burgeoning" non compare nelle colonne `pool_` dei draft
data 17Lands (c'e' nelle colonne `pack_card_`): da quel pick in poi il pool di 17Lands e' una carta piu' corto.
La ricostruzione la rimette, ed e' giusto cosi' (`scripts/followup/pool_probe.py`: le 59 righe sono tutte di quei 4
draft e la carta mancante e' sempre "Burgeoning"). Effetto sul modello trascurabile. Per gli altri Premier e per
TRK, FRA e HOB Pick Two i modelli sono identici bit per bit.

Aperto: l'effetto della ricostruzione sull'accordo di OM1 e MSH Pick Two non e' misurato da solo; entra nelle
misure del punto 8 (strato ristimato con i pool corretti).

## 5. Alternative con delta positivo nel costruttore (M2)

**Che cosa.** Le "quasi equivalenti" sotto i mazzi proposti mostravano a volte scambi con delta positivo (es. +0,58):
la ricerca locale non trovava l'ottimo. Causa trovata: la ricerca locale prova come carte di splash solo le prime
`MAX_SPLASH` per qualita' (con `q >= SPLASH_MIN_Q`), mentre `alternatives` prova tutte quelle permesse. Su 211
alternative positive, **195** fanno entrare una carta di splash che la ricerca non prova.

- Opzione spenta `build.SPLASH_ALL_CANDIDATES = False` (o `Builder(splash_all=True)`): la ricerca locale prova
  tutte le carte di splash permesse ("stesse candidate" di `alternatives`), sempre al massimo `MAX_SPLASH` nel mazzo.
- Strumenti: `build-check ... --splash-all --csv <file>`; `scripts/followup/alt_variants.py FRA premier 120 now|stesse --csv`.
- Test: `tests/test_build.py::test_splash_all_candidates_option` (pool costruito in cui una quarta carta di splash,
  economica, migliora la build: senza opzione non entra mai, con l'opzione entra e il punteggio sale; mai piu' di
  `MAX_SPLASH` carte di splash; opzione spenta per predefinito).

**Misure** (FRA Premier, motore dal vivo, giocatori high, seme 5; codice del commit 4d52d35):

| FRA Premier, 120 draft (`alt_variants.py`) | Attuale | Stesse candidate |
|---|---|---|
| Build proposte (prime 3 per draft) | 330 | 333 |
| Build con almeno un'alternativa positiva | 97 | 8 |
| Draft in cui la prima build ne ha | 5 | 1 |
| Alternative positive (mediana / massimo, punti) | 211 (0,30 / 1,27) | 14 (0,04 / 0,68) |
| Win rate attesa della prima build, differenza | | +0,08 punti [+0,05, +0,12]; migliora in 19% dei draft |
| Stessi colori e splash della prima build | | 83% dei draft |
| Prima build con splash | 15% | 31% |

`build-check FRA --format premier --cutoff 2026-10-13 --prior-sets HOB MSH [--splash-all] --csv ...` (297 draft
high, mazzo reale = prima build giocata; differenze appaiate sui draft, bootstrap):

| | Attuale | Stesse candidate | Differenza [IC 95%] |
|---|---|---|---|
| Stessi colori principali del mazzo reale | 80,8% | 78,1% | -2,7 [-5,4, 0,0] |
| Stessa scelta di splash | 56,2% | 55,6% | -0,7 [-4,4, +3,0] |
| Magie in comune | 84,9% | 84,6% | -0,3 [-0,7, +0,1] |
| Stesse terre | 73,7% | 72,7% | -1,0 [-2,4, 0,0] |
| Splash (reale 47%) | 16,8% | 26,9% | +10,1 [+6,7, +13,5] |
| Tre colori principali (reale 26%) | 16,5% | 11,1% | -5,4 [-8,1, -3,0] |
| Win rate attesa della build | 58,22% | 58,31% | +0,10 [+0,07, +0,13] |
| Test sui risultati: reale - prevista, stessi colori | -2,09 +- 1,41 (n 240) | -1,76 +- 1,43 (n 232) | |
| ... colori diversi | -5,82 +- 3,04 (n 57) | -7,09 +- 2,84 (n 65) | |

Esiti per draft: `docs/candidati/esiti/p5_alt_now.csv`, `p5_alt_stesse.csv`, `p5_buildcheck_FRA_premier_attuale.csv`,
`p5_buildcheck_FRA_premier_stesse.csv`.

**Lettura.** L'opzione fa quello che deve: le alternative positive quasi spariscono (le 14 rimaste sono piccole,
mediana 0,04, e vengono dai limiti della ricerca a scambi singoli). Il guadagno atteso e' piccolo (+0,1 punti di
win rate attesa in media, +0,5 nei 57 draft in cui la prima build cambia). Sui mazzi reali: un po' piu' di splash
(piu' vicino al 47% dei giocatori), un po' meno accordo sui colori principali (-2,7 punti, al limite). La win rate
vera di una build che il giocatore non ha giocato non si osserva: il test sui risultati confronta solo i draft
"stessi colori / colori diversi" e la differenza tra le due versioni e' dentro il rumore. **Non misurato**: Pick Two
e altri set (il build-check di un set richiede circa 1 ora con l'opzione). **Proposta**: si puo' accendere (corregge
un'incoerenza visibile all'utente, costo trascurabile, effetto neutro sulle verifiche), ma non e' un guadagno
dimostrato; resta spenta.

## 6. Campione del modello dei pick (M1) e prima settimana

**Che cosa.** `affinity.read_picks(..., sampling=, skip_days=)` e `fit_for_set(..., sampling=, skip_days=)`:
- `primi` (come sempre): i primi `MAX_DRAFTS` = 20.000 draft del file, in ordine; con i draft data di 17Lands sono i
  primi giorni del set;
- `caso`: 20.000 draft a caso tra tutti quelli fino al taglio (seme 17);
- `recenti`: gli ultimi 20.000 draft fino al taglio (per giorno);
- `skip_days=N` (scritto `caso:7` nelle tabelle): prima si tolgono i draft dei primi N giorni del set (inizio = primo
  giorno nei dati 17Lands, il piu' presto tra i formati); se ne restano meno di `MIN_DRAFTS` si usano tutti, e lo
  si scrive.

Con meno di 20.000 draft fino al taglio `primi`, `caso` e `recenti` coincidono (tutti i draft). Dal vivo le opzioni
si leggono da `priors/affinity_options.yaml` (`sampling`, `skip_days`), che **non c'e'**: il tool resta com'era; con
un'opzione diversa il file del modello prende un suffisso (`<SET>_<fmt>_recenti.npz`) e Prepara lo stima di nuovo.
- Strumenti: `python -m draftbot.engine.affinitycheck SET FMT TAGLIO PRIOR... --samplings primi caso recenti caso:7
  --csv ...` (stessi pick di verifica e stesso strato per tutte le configurazioni: cambia solo il modello dei pick);
  `sample-check ... --sampling ... --skip-days ...`; `scripts/followup/draft_counts.py`, `windows.py`.
- Test: `tests/test_engine.py::test_read_picks_sampling_and_skipped_days` (draft data finti su 20 giorni: quali draft
  entrano con ogni campione, mai dopo il taglio, giorni esclusi, ripiego con pochi draft, predefinito invariato).

**Finestre dei draft** (dalle uscite di `affinitycheck`; tagli: FRA 2026-10-13, EOE 2025-08-14, OM1 2025-10-09, HOB
2026-08-25, MSH 2026-07-07, cioe' 14-16 giorni dopo l'inizio):

| Set e formato | Config. | Draft | Dal | Al | Giorno mediano |
|---|---|---|---|---|---|
| EOE_premier | primi | 20.000 | 2025-07-29 | 2025-08-09 | 2025-07-31 |
| EOE_premier | caso | 20.000 | 2025-07-29 | 2025-08-14 | 2025-08-04 |
| EOE_premier | recenti | 20.000 | 2025-08-07 | 2025-08-14 | 2025-08-11 |
| EOE_premier | caso:7 | 20.000 | 2025-08-05 | 2025-08-14 | 2025-08-08 |
| FRA_pick_two | primi | 18.646 | 2026-09-29 | 2026-10-13 | 2026-10-06 |
| FRA_pick_two | caso | 18.646 | 2026-09-29 | 2026-10-13 | 2026-10-06 |
| FRA_pick_two | recenti | 18.646 | 2026-09-29 | 2026-10-13 | 2026-10-06 |
| FRA_pick_two | caso:7 | 9.586 | 2026-10-06 | 2026-10-13 | 2026-10-09 |
| FRA_premier | primi | 20.000 | 2026-09-29 | 2026-10-13 | 2026-10-02 |
| FRA_premier | caso | 20.000 | 2026-09-29 | 2026-10-13 | 2026-10-04 |
| FRA_premier | recenti | 20.000 | 2026-10-06 | 2026-10-13 | 2026-10-10 |
| FRA_premier | caso:7 | 20.000 | 2026-10-06 | 2026-10-13 | 2026-10-10 |
| HOB_pick_two | primi | 20.000 | 2026-08-11 | 2026-08-25 | 2026-08-17 |
| HOB_pick_two | caso | 20.000 | 2026-08-11 | 2026-08-25 | 2026-08-17 |
| HOB_pick_two | recenti | 20.000 | 2026-08-14 | 2026-08-25 | 2026-08-19 |
| HOB_pick_two | caso:7 | 12.214 | 2026-08-18 | 2026-08-25 | 2026-08-21 |
| HOB_premier | primi | 20.000 | 2026-08-11 | 2026-08-25 | 2026-08-14 |
| HOB_premier | caso | 20.000 | 2026-08-11 | 2026-08-25 | 2026-08-16 |
| HOB_premier | recenti | 20.000 | 2026-08-16 | 2026-08-25 | 2026-08-20 |
| HOB_premier | caso:7 | 14.918 | 2026-08-18 | 2026-08-25 | 2026-08-21 |
| MSH_pick_two | primi | 15.514 | 2026-06-23 | 2026-07-07 | 2026-06-29 |
| MSH_pick_two | caso | 15.514 | 2026-06-23 | 2026-07-07 | 2026-06-29 |
| MSH_pick_two | recenti | 15.514 | 2026-06-23 | 2026-07-07 | 2026-06-29 |
| MSH_pick_two | caso:7 | 7.611 | 2026-06-30 | 2026-07-07 | 2026-07-03 |
| MSH_premier | primi | 20.000 | 2026-06-23 | 2026-07-07 | 2026-06-26 |
| MSH_premier | caso | 20.000 | 2026-06-23 | 2026-07-07 | 2026-06-28 |
| MSH_premier | recenti | 20.000 | 2026-06-29 | 2026-07-07 | 2026-07-03 |
| MSH_premier | caso:7 | 18.037 | 2026-06-30 | 2026-07-07 | 2026-07-03 |
| OM1_pick_two | primi | 20.000 | 2025-09-23 | 2025-10-09 | 2025-09-26 |
| OM1_pick_two | caso | 20.000 | 2025-09-23 | 2025-10-09 | 2025-09-28 |
| OM1_pick_two | recenti | 20.000 | 2025-09-29 | 2025-10-09 | 2025-10-03 |
| OM1_pick_two | caso:7 | 17.681 | 2025-09-30 | 2025-10-09 | 2025-10-03 |

**Verifica senza dati futuri** (`affinitycheck`: modello dei pick e strato stimati fino al taglio, verifica sui 300
draft dei forti dopo il taglio; tutti i pick e "pick che contano" = senza gli ultimi 3 di ogni busta in Premier, 2
turni in Pick Two; differenze appaiate sui draft contro `primi`). Esiti per draft:
`docs/candidati/esiti/p6_affinity_<SET>_<fmt>.csv`, uscite in `docs/candidati/esiti/log/`.

| Set e formato | Config. | Top-1 tutti | Diff. contro primi | Pick che contano | Diff. contro primi |
|---|---|---|---|---|---|
| EOE_premier | primi | 66.26% |  | 61.18% |  |
| EOE_premier | caso | 66.42% | +0.16 [-0.12, +0.46] | 61.34% | +0.17 [-0.14, +0.50] |
| EOE_premier | recenti | 66.62% | +0.37 [-0.01, +0.74] | 61.66% | +0.48 [+0.04, +0.96] |
| EOE_premier | caso:7 | 66.77% | +0.51 [+0.16, +0.87] | 61.79% | +0.61 [+0.22, +1.04] |
| FRA_pick_two | primi | 49.00% |  | 36.56% |  |
| FRA_pick_two | caso | 49.00% | +0.00 [+0.00, +0.00] | 36.56% | +0.00 [+0.00, +0.00] |
| FRA_pick_two | recenti | 49.00% | +0.00 [+0.00, +0.00] | 36.56% | +0.00 [+0.00, +0.00] |
| FRA_pick_two | caso:7 | 49.25% | +0.25 [-0.21, +0.71] | 36.84% | +0.29 [-0.24, +0.87] |
| FRA_premier | primi | 64.74% |  | 58.77% |  |
| FRA_premier | caso | 65.03% | +0.29 [-0.00, +0.59] | 59.15% | +0.38 [+0.01, +0.74] |
| FRA_premier | recenti | 65.68% | +0.94 [+0.56, +1.35] | 59.97% | +1.20 [+0.72, +1.71] |
| FRA_premier | caso:7 | 65.27% | +0.53 [+0.11, +0.94] | 59.62% | +0.85 [+0.34, +1.33] |
| HOB_pick_two | primi | 54.98% |  | 44.18% |  |
| HOB_pick_two | caso | 55.24% | +0.25 [-0.08, +0.60] | 44.47% | +0.29 [-0.13, +0.73] |
| HOB_pick_two | recenti | 54.95% | -0.03 [-0.40, +0.35] | 44.33% | +0.16 [-0.31, +0.64] |
| HOB_pick_two | caso:7 | 55.10% | +0.11 [-0.32, +0.54] | 44.51% | +0.33 [-0.20, +0.87] |
| HOB_premier | primi | 66.94% |  | 61.46% |  |
| HOB_premier | caso | 67.33% | +0.39 [+0.13, +0.67] | 61.96% | +0.49 [+0.16, +0.84] |
| HOB_premier | recenti | 67.59% | +0.64 [+0.30, +0.98] | 62.24% | +0.78 [+0.36, +1.20] |
| HOB_premier | caso:7 | 67.63% | +0.69 [+0.33, +1.06] | 62.41% | +0.95 [+0.51, +1.40] |
| MSH_pick_two | primi | 49.98% |  | 37.44% |  |
| MSH_pick_two | caso | 49.98% | +0.00 [+0.00, +0.00] | 37.44% | +0.00 [+0.00, +0.00] |
| MSH_pick_two | recenti | 49.98% | +0.00 [+0.00, +0.00] | 37.44% | +0.00 [+0.00, +0.00] |
| MSH_pick_two | caso:7 | 50.33% | +0.35 [-0.14, +0.86] | 37.69% | +0.24 [-0.36, +0.87] |
| MSH_premier | primi | 64.39% |  | 57.99% |  |
| MSH_premier | caso | 64.52% | +0.13 [-0.19, +0.44] | 58.14% | +0.15 [-0.24, +0.52] |
| MSH_premier | recenti | 64.95% | +0.56 [+0.12, +0.97] | 58.68% | +0.69 [+0.16, +1.19] |
| MSH_premier | caso:7 | 65.17% | +0.79 [+0.36, +1.21] | 59.01% | +1.02 [+0.56, +1.53] |
| OM1_pick_two | primi | 54.58% |  | 43.46% |  |
| OM1_pick_two | caso | 54.51% | -0.06 [-0.43, +0.27] | 43.37% | -0.09 [-0.57, +0.34] |
| OM1_pick_two | recenti | 54.56% | -0.02 [-0.58, +0.47] | 43.46% | +0.00 [-0.70, +0.61] |
| OM1_pick_two | caso:7 | 54.69% | +0.11 [-0.42, +0.60] | 43.60% | +0.14 [-0.55, +0.79] |

**Campione fisso** (`sample-check <SET> --format <fmt> --sampling ... [--skip-days 7]`: 300 draft dei forti dalla
terza settimana; modello dei pick stimato su tutto il set senza i draft del campione, quindi anche con draft
successivi al campione; "mazzi forti" = Premier almeno 5 vittorie, Pick Two almeno 4). Esiti per draft:
`docs/candidati/esiti/p6_sample_<SET>_<fmt>_<config>.csv`.

| Set e formato | Config. | Top-1 (300 draft) | Diff. contro primi | Mazzi forti | Diff. contro primi |
|---|---|---|---|---|---|
| EOE_premier | primi | 66.21% |  | 66.26% (101 draft) |  |
| EOE_premier | caso | 66.58% | +0.37 [+0.05, +0.72] | 66.82% (101 draft) | +0.56 [+0.00, +1.17] |
| EOE_premier | recenti | 66.34% | +0.13 [-0.35, +0.62] | 66.54% (101 draft) | +0.28 [-0.51, +1.09] |
| EOE_premier | caso_s7 | 66.25% | +0.03 [-0.42, +0.48] | 66.82% (101 draft) | +0.56 [-0.23, +1.27] |
| FRA_pick_two | primi | 48.32% |  | 47.07% (104 draft) |  |
| FRA_pick_two | caso | 48.43% | +0.11 [-0.22, +0.43] | 47.12% (104 draft) | +0.05 [-0.50, +0.60] |
| FRA_pick_two | recenti | 48.62% | +0.30 [-0.14, +0.75] | 47.57% (104 draft) | +0.50 [-0.27, +1.28] |
| FRA_pick_two | caso_s7 | 48.62% | +0.30 [-0.08, +0.71] | 47.71% (104 draft) | +0.64 [-0.05, +1.33] |
| FRA_premier | primi | 62.54% |  | 64.07% (98 draft) |  |
| FRA_premier | caso | 63.18% | +0.64 [+0.28, +1.03] | 64.65% (98 draft) | +0.58 [+0.02, +1.14] |
| FRA_premier | recenti | 63.40% | +0.86 [+0.39, +1.34] | 64.70% (98 draft) | +0.63 [-0.17, +1.41] |
| FRA_premier | caso_s7 | 63.36% | +0.82 [+0.39, +1.27] | 64.65% (98 draft) | +0.58 [-0.19, +1.29] |
| HOB_pick_two | primi | 53.67% |  | 55.20% (113 draft) |  |
| HOB_pick_two | caso | 53.98% | +0.32 [-0.05, +0.75] | 55.71% (113 draft) | +0.51 [-0.21, +1.31] |
| HOB_pick_two | recenti | 54.10% | +0.43 [-0.14, +1.03] | 55.54% (113 draft) | +0.34 [-0.55, +1.26] |
| HOB_pick_two | caso_s7 | 53.84% | +0.17 [-0.30, +0.70] | 55.12% (113 draft) | -0.08 [-0.93, +0.76] |
| HOB_premier | primi | 67.11% |  | 68.41% (115 draft) |  |
| HOB_premier | caso | 67.39% | +0.28 [+0.02, +0.55] | 68.78% (115 draft) | +0.37 [-0.06, +0.83] |
| HOB_premier | recenti | 67.31% | +0.20 [-0.17, +0.60] | 68.63% (115 draft) | +0.23 [-0.39, +0.85] |
| HOB_premier | caso_s7 | 67.28% | +0.17 [-0.19, +0.55] | 68.57% (115 draft) | +0.17 [-0.33, +0.72] |
| MSH_pick_two | primi | 47.46% |  | 47.88% (92 draft) |  |
| MSH_pick_two | caso | 47.60% | +0.14 [-0.16, +0.48] | 47.93% (92 draft) | +0.05 [-0.47, +0.62] |
| MSH_pick_two | recenti | 47.52% | +0.06 [-0.37, +0.48] | 47.83% (92 draft) | -0.05 [-0.78, +0.67] |
| MSH_pick_two | caso_s7 | 47.57% | +0.11 [-0.27, +0.51] | 47.88% (92 draft) | +0.00 [-0.57, +0.57] |
| MSH_premier | primi | 63.46% |  | 64.06% (93 draft) |  |
| MSH_premier | caso | 63.42% | -0.04 [-0.34, +0.26] | 64.36% (93 draft) | +0.31 [-0.23, +0.84] |
| MSH_premier | recenti | 63.44% | -0.02 [-0.47, +0.44] | 64.52% (93 draft) | +0.46 [-0.36, +1.26] |
| MSH_premier | caso_s7 | 63.53% | +0.07 [-0.35, +0.49] | 64.54% (93 draft) | +0.49 [-0.28, +1.26] |
**TRK fuori campione, Premier** (`layer_eval.py TRK premier 2026-11-17 --prior FRA HOB MSH --coef
priors/premier_imitation_affinity.yaml [--aff-sampling caso --aff-skip-days 7]`, coefficienti in uso, 300 draft
dopo il taglio, 12.600 pick, 9.900 che contano). Al taglio TRK Premier ha 16.833 draft (meno di 20.000: `primi` =
`caso` = `recenti`, verificato: stesso risultato); senza la prima settimana ne restano 1.654:

| | Tutti i pick | Pick che contano | Diff. contro primi (pick che contano) |
|---|---|---|---|
| primi (= caso = recenti) | 62,95% | 56,81% | |
| caso:7 (1.654 draft) | 62,51% | 56,45% | -0,35 [-0,86, +0,16] (tutti i pick -0,44 [-0,88, +0,00]) |

Per TRK Pick Two vedi il punto 8: senza la prima settimana restano 1.012 draft e lo strato perde 1,6 punti.

**Lettura.**
- **Premier**: usare draft piu' recenti aiuta, su tutti e quattro i set nella verifica senza dati futuri. `recenti`:
  +0,5/+1,2 punti sui pick che contano (EOE +0,48, FRA +1,20, HOB +0,78, MSH +0,69; tutti con l'intervallo sopra 0).
  `caso:7`: +0,6/+1,0 (idem). `caso`: circa la meta'. Sul campione fisso il guadagno si vede bene solo su FRA
  (+0,6/+0,9); EOE, HOB e MSH stanno tra 0 e +0,4, quasi sempre dentro il rumore (con il campione fisso "recenti"
  vuol dire la fine del set, dopo il campione: per questa domanda e' una verifica meno adatta).
- **Pick Two**: niente di misurabile in nessuna configurazione (-0,1/+0,4, intervalli che contengono 0). Con meno di
  20.000 draft fino al taglio (FRA, MSH) le configurazioni senza esclusione coincidono.
- **Set giovane** (TRK al taglio, 7 giorni dopo l'inizio): togliere la prima settimana lascia 1.000-1.700 draft e
  peggiora (Premier -0,35, non significativo; Pick Two -1,6, significativo). `recenti` invece non toglie niente
  quando i draft sono meno di 20.000.
- Dove i dati abbondano `recenti` e `caso:7` guadagnano circa lo stesso: conta non usare *solo* i primi giorni, non
  togliere la prima settimana in se'.

## 7. Qualita' delle carte senza la prima settimana

**Che cosa.** Opzione `skip_days` nella qualita' delle carte (`book.load_book(..., skip_days=)`,
`book.quality_since`): si usano solo partite e pick dal giorno `inizio + skip_days` (inizio = primo giorno del set
nei dati 17Lands, `affinity.set_start_day`). Se dopo l'esclusione restano meno di `min_drafts` draft, si usa tutto
(e lo si scrive). Predefinito 0, letto da `priors/quality_options.yaml` (che non c'e': per accenderla basta
scrivere `skip_days: 7` in quel file). Riportata anche negli archetipi (`_arch_stats`).
- `backtest ... --skip-days N --csv`, `imitationcheck.setup(quality_skip_days=)`, `fit-imitation --quality-skip-days`.
- Test: `tests/test_engine.py::test_quality_since_skips_first_days_with_fallback` (pick finti: il primo giorno e'
  il piu' presto tra i formati; con 7 giorni il filtro parte dal giorno giusto; se restano dati per meno di
  `MIN_DRAFTS` draft si usa tutto e lo si scrive; con 0 nessun filtro).

**Backtest** FRA, prior HOB MSH, 300 draft di verifica dopo il taglio (giocatori high), `python -m draftbot backtest
FRA --format <fmt> --cutoff <taglio> --prior-sets HOB MSH --skip-days 0|7 --csv ...`. Al taglio 2026-10-13 con 7
giorni esclusi restano i game data di una settimana (06-13 ottobre); al taglio 2026-10-27, tre settimane su quattro.

| Formato | Taglio | Giorni esclusi | Draft / pick | Top-1 motore | Diff. contro 0 [IC 95%] |
|---|---|---|---|---|---|
| Premier | 2026-10-13 | 0 | 300 / 12.600 | 50,85% | |
| Premier | 2026-10-13 | 7 | 300 / 12.600 | 50,79% | -0,06 [-0,38, +0,29] |
| Premier | 2026-10-27 | 0 | 300 / 12.600 | 50,73% | |
| Premier | 2026-10-27 | 7 | 300 / 12.600 | 50,54% | -0,19 [-0,38, -0,01] |
| Pick Two | 2026-10-13 | 0 | 300 / 6.300 | 35,75% | |
| Pick Two | 2026-10-13 | 7 | 300 / 6.300 | 34,63% | **-1,11 [-1,62, -0,57]** |
| Pick Two | 2026-10-27 | 0 | 300 / 6.300 | 37,05% | |
| Pick Two | 2026-10-27 | 7 | 300 / 6.300 | 36,40% | **-0,65 [-1,00, -0,27]** |

Il "valore perso" del backtest e' misurato con la qualita' di ciascuna configurazione, quindi non si confronta tra
configurazioni (e' nei CSV, colonna `valore_perso_punti`, ma non e' una misura della differenza).
Esiti per draft: `docs/candidati/esiti/p7_backtest_FRA_<fmt>_<taglio>_s<giorni>.csv` (`draft_id, pick, top1,
valore_perso_punti`).

**TRK** (niente game data; la qualita' viene dai draft data, `scripts/followup/trk_quality.py TRK 7 --csv
docs/candidati/esiti/p7_qualita_TRK.csv`): Premier correlazione tra le qualita' 0,987, differenza media -0,17
punti, media dei valori assoluti 0,49, draft da 23.785 a 8.657; Pick Two correlazione 0,979, -0,13 punti, draft da
12.359 a 5.089. Le classifiche cambiano poco; quale delle due sia giusta su TRK non si puo' misurare senza game data.

**Lettura.** Togliere la prima settimana dalla qualita' non aiuta: in Premier e' neutro o appena peggio, in Pick Two
peggiora in modo chiaro (meno partite: Pick Two ha meno draft e la qualita' e' piu' rumorosa). **Non misurato**: altri
set come set di verifica del backtest (il backtest con i game data serve un set con game data e prior: qui solo FRA).

## 8. Strato di imitazione del Pick Two ristimato

**Che cosa.** Opzioni di `fit-imitation` (spente per predefinito): `--aff-sampling primi|caso|recenti` e
`--aff-skip-days N` (modello dei pick usato nella stima, punto 6), `--quality-skip-days N` (punto 7),
`--layer-skip-days N` (draft di stima dello strato solo dopo i primi N giorni del set). Valutazione di un file di
coefficienti su un set e un taglio: `imitationfit.evaluate_layer`, `scripts/followup/layer_eval.py` (TRK e' fuori
campione: i coefficienti non l'hanno mai visto). Le configurazioni con `priors/` diversi si confrontano con due CSV
per draft e `scripts/followup/paired_csv.py`.
- Test: `tests/test_engine.py::test_verification_cache_keys_are_complete` (le opzioni diverse da 0 cambiano la
  cache; con 0 il nome e' quello di prima) e `test_layer_since_skips_first_days_with_fallback` (draft di stima dello
  strato dal giorno giusto, ripiego se non ne restano abbastanza; con 0 nessun filtro).

**Varianti stimate** (`fit-imitation FRA:2026-10-13 OM1:2025-10-09 --format pick_two --prior-sets FRA HOB MSH
--affinity ...`, in un albero separato; i coefficienti sono in `docs/candidati/`):
- **(a)** pool corretti (punto 4) e nient'altro: `pick_two_imitation_affinity_a.yaml`
  (`docs/candidati/esiti/p8a_fit_pick_two.txt`).
- **(b)** (a) + modello dei pick "caso" senza i primi 7 giorni + draft di stima dello strato senza i primi 7 giorni;
  qualita' invariata (il punto 7 dice che toglierli dalla qualita' peggiora il Pick Two):
  `pick_two_imitation_affinity_b.yaml` (`docs/candidati/esiti/p8b_fit_pick_two.txt`), opzioni
  `--aff-sampling caso --aff-skip-days 7 --layer-skip-days 7`.

Verifica fuori campione stampata dalla stima (coefficienti sui soli pick di stima, 300 draft dopo il taglio; non
appaiata tra (a) e (b), sono due esecuzioni):

| | Temperatura | FRA: strato in uso -> con il modello, pick che contano | OM1: idem |
|---|---|---|---|
| Fase 22c (in uso) | 0,96 | +7,5 | |
| (a) | 0,96 | 29,6% -> 36,2% (+6,6 [+5,2, +7,9]) | 35,0% -> 43,6% (+8,6 [+7,1, +10,1]) |
| (b) | 1,00 | 29,6% -> 37,9% (+8,3 [+7,0, +9,6]) | 35,0% -> 44,1% (+9,1 [+7,5, +10,6]) |

Coefficienti: (a) value +0,787, pop -0,320, fit +0,848, pop_early +1,269, affinity +1,026; (b) value +0,844,
pop -0,618, fit +0,784, pop_early +1,347, affinity +1,054 (tutti nei file). Calibrazione di (b) sopra l'80%: detta
84-94%, reale 70-88% (come in uso: resta un po' troppo sicuro sopra l'80%).

**Campione fisso** (`sample-check <SET> --format pick_two`, 300 draft, forti, tutti i pick; per (b) anche
`--sampling caso --skip-days 7`). "In uso" = coefficienti di `priors/` e modello dei pick "primi" (con i pool
corretti, come dopo il punto 4):

| Set | In uso | (a) | (a) - in uso | (b) | (b) - in uso | (b) - solo modello "caso:7" con i coefficienti in uso |
|---|---|---|---|---|---|---|
| FRA | 48,32% | 48,32% | +0,00 [-0,13, +0,11] | 48,59% | +0,27 [-0,14, +0,62] | -0,03 [-0,27, +0,19] |
| HOB | 53,67% | 53,65% | -0,02 [-0,13, +0,10] | 53,87% | +0,21 [-0,29, +0,73] | +0,03 [-0,17, +0,25] |
| MSH | 47,46% | 47,44% | -0,02 [-0,13, +0,11] | 47,68% | +0,22 [-0,14, +0,62] | +0,11 [-0,14, +0,35] |

(FRA e' nella stima dei coefficienti; HOB e MSH no. Il campione fisso esclude i suoi draft dal modello dei pick
ma non e' "senza dati futuri" per il modello dei pick: i draft usati possono essere successivi a quelli del
campione.)

**TRK fuori campione** (`layer_eval.py TRK pick_two 2026-11-17 --prior FRA HOB MSH --coef ...`, 300 draft dopo il
taglio, 6.300 pick, 4.500 che contano; modello dei pick stimato fino al taglio):

| | Tutti i pick | Pick che contano | Diff. contro in uso (pick che contano) |
|---|---|---|---|
| In uso (Fase 22c) | 47,29% | 34,51% | |
| (a) | 47,32% | 34,56% | +0,04 [-0,09, +0,18] |
| (b) coefficienti, modello dei pick su tutti i draft | 47,43% | 34,64% | +0,13 [-0,24, +0,49] |
| (b) completo (modello dei pick senza la prima settimana: **1.012 draft**) | 45,90% | 32,93% | **-1,58 [-2,58, -0,53]** |

Esiti per draft: `docs/candidati/esiti/p8_sample_<SET>_pick_two_{a,b}.csv`, `p8_TRK_pick_two_{attuale,a,b,b_primi}.csv`.

**Lettura.**
- I coefficienti ristimati, (a) o (b), non cambiano niente di misurabile (differenze 0,0-0,1 punti). Il guadagno di
  (b) sul campione fisso (+0,2/+0,3, non significativo) viene tutto dal modello dei pick "caso:7".
- Il pool corretto (punto 4) non sposta l'accordo dello strato su MSH (l'unico dei tre con pool a meta').
- Su un set giovane togliere la prima settimana dal modello dei pick fa male: TRK Pick Two al taglio ha 8.328
  draft, di cui 1.058 dopo la prima settimana; il modello stimato su ~1.000 draft perde 1,6 punti sui pick che contano.
- **Proposta: nessun cambio dei coefficienti del Pick Two.** Si possono tenere i file in `docs/candidati/` per la
  prossima ristima.
- **Non misurato**: (b) su OM1 come campione fisso (OM1 non ha campione); effetto del solo `--layer-skip-days` da
  solo (e' dentro (b) e l'effetto di (b) senza il modello "caso:7" e' nullo).

### 8b. Premier: strato ristimato con il modello dei pick "recenti"

Il punto 6 cambia il Premier (il modello dei pick `recenti` migliora), quindi lo strato Premier e' stato ristimato
con quel modello: `fit-imitation FRA:2026-10-13 EOE:2025-08-14 --format premier --prior-sets FRA HOB MSH --affinity
--aff-sampling recenti` (albero separato). Coefficienti: `docs/candidati/premier_imitation_affinity_recenti.yaml`;
uscita: `docs/candidati/esiti/p8p_fit_premier.txt`. Temperatura 0,94 (in uso 0,96).

Verifica fuori campione stampata dalla stima (pick che contano; non appaiata con la Fase 22c):

| | Fase 22c (in uso) | Recenti, ristimato |
|---|---|---|
| FRA Premier, strato in uso -> con il modello | 53,4% -> 58,6% (+5,3) | 53,4% -> 59,7% (+6,3 [+5,5, +7,2]) |
| EOE Premier | 59,6% -> 60,7% (+1,1) | 59,6% -> 61,7% (+2,1 [+1,2, +2,9]) |

Coefficienti principali (in uso -> ristimato): value +1,56 -> +1,30, pop -0,25 -> -0,01, fit +1,47 -> +1,49,
pop_early +2,12 -> +2,45, affinity +0,88 -> +0,91.

Campione fisso (`sample-check <SET> --format premier --sampling recenti`, nell'albero con i coefficienti nuovi;
esiti `docs/candidati/esiti/p8_sample_<SET>_premier_recenti_coef.csv`) e TRK fuori campione (`layer_eval.py TRK
premier 2026-11-17 --coef docs/candidati/premier_imitation_affinity_recenti.yaml`):

| Set | In uso (primi) | Recenti, coefficienti in uso | Recenti, coefficienti nuovi | Nuovi - in uso | Solo i coefficienti (nuovi - recenti con coefficienti in uso) |
|---|---|---|---|---|---|
| FRA | 62,54% | 63,40% | 63,33% | +0,79 [+0,31, +1,21] | -0,07 [-0,40, +0,22] |
| HOB | 67,11% | 67,31% | 67,55% | +0,44 [+0,08, +0,79] | +0,24 [-0,08, +0,54] |
| MSH | 63,46% | 63,44% | 63,71% | +0,25 [-0,16, +0,67] | +0,27 [-0,05, +0,55] |
| EOE | 66,21% | 66,34% | 66,69% | +0,48 [+0,08, +0,91] | +0,35 [+0,03, +0,68] |
| TRK, tutti i pick | 62,95% | 62,95% | 62,82% | -0,13 [-0,52, +0,25] | (uguale alla colonna prima) |
| TRK, pick che contano | 56,81% | 56,81% | 56,44% | -0,36 [-0,80, +0,11] | |

(FRA ed EOE sono nella stima dei coefficienti; HOB, MSH e TRK no. Su TRK, con meno di 20.000 draft, `recenti` =
`primi`: la differenza e' solo dei coefficienti.)

**Lettura.** Il guadagno viene quasi tutto dal modello dei pick `recenti`. I coefficienti ristimati aggiungono
+0,2/+0,35 sul campione fisso di HOB, MSH, EOE ma su TRK, l'unico set fuori campione e senza dati futuri, vanno
-0,36 (non significativo). **Proposta**: modello dei pick `recenti` con i coefficienti in uso; i coefficienti nuovi
restano in `docs/candidati/` da riprovare quando TRK avra' piu' draft dopo il taglio o con un altro set nuovo.


## 9. Punti facoltativi (B5, B6, B8)

**B8 (fatto, commit 202cc19).** `build.distinct_builds`: le build si deduplicano come multiinsieme (nome e numero di
copie). Prima due build che differivano solo per il numero di copie contavano come una, e la seconda spariva dalle
proposte. Non cambia il punteggio dei pick ne' la prima build; puo' cambiare la seconda o la terza build mostrata.
Test: `tests/test_build.py::test_distinct_builds_count_copies`. Il secondo dettaglio di B8 (riordino per qualita'
dopo un cambio del numero di terre) e' la stessa questione del punto 5 e non e' stato toccato.

**B5 (fatto come opzione spenta, commit cf572bf).** `pick.WHEEL_COPIES_FIX = False`; con `True` prendere una copia
di una carta lascia le altre copie della busta tra le carte che possono tornare. `sample-check --wheel-copies`.
Test: `tests/test_engine.py::test_wheel_bonus_copies_option`.
- `sample-check FRA --format premier --wheel-copies --csv docs/candidati/esiti/p9_sample_FRA_premier_wheelcopies.csv`
  contro `p6_sample_FRA_premier_primi.csv` (300 draft, 12.600 pick): 62,54% contro 62,54%, differenza **+0,00
  [+0,00, +0,00]**: nessun pick cambia.
- `scripts/followup/b5_probe.py` (FRA Premier, 100 draft high, motore dal vivo): 14 pick su 4.200 hanno copie della
  stessa carta in busta; la prima scelta del motore non cambia in nessuno; il valore della prima opzione cambia in
  media di 0,002 punti (massimo 0,018). Corretto ma senza effetto misurabile: si puo' accendere o lasciare spento.

**B6 (non fatto).** Per ricostruire il pool di un draft ripreso dal `CardPool` del corso serve vedere com'e' fatto
quel messaggio a draft in corso; nei log di `tests/fixtures/logs` ci sono solo corsi a draft finito. Serve un
`Player.log` in cui Arena (o il tool) e' stato riavviato a meta' draft, ripulito con `log-clean`.

## Prima settimana: raccomandazione

Domanda dell'utente: non usare la prima settimana di un set per tarare il tool. Risposta per parte, dalle misure dei
punti 6, 7 e 8:

| Dove | Togliere la prima settimana? | Perche' (pick che contano / top-1, differenze appaiate) |
|---|---|---|
| **Modello dei pick, Premier** | **Si', ma nella forma "draft piu' recenti"** (`sampling: recenti`), non come esclusione fissa | Verifica senza dati futuri su 4 set: `recenti` +0,5/+1,2 punti, `caso:7` +0,6/+1,0, tutti significativi. Ma su un set giovane (TRK al taglio) l'esclusione fissa lascia 1.654 draft: -0,35. `recenti` prende gli ultimi 20.000 draft: quando ce ne sono di piu' lascia fuori proprio i primi giorni, quando ce ne sono di meno (set appena uscito) li usa tutti, quindi non peggiora mai (TRK: identico). |
| Modello dei pick, Pick Two | Indifferente; `recenti` va bene anche qui | Nessuna differenza misurabile (-0,1/+0,4). Fino al taglio quasi sempre meno di 20.000 draft: `recenti` = come oggi. Esclusione fissa su TRK: -1,6 (1.012 draft). |
| Qualita' delle carte | **No** | Premier -0,06 / -0,19; Pick Two **-1,11 / -0,65** (tagli 2026-10-13 / 2026-10-27, FRA). Meno partite = qualita' piu' rumorosa. |
| Draft di stima dello strato (coefficienti) | **No** (inutile) | I coefficienti ristimati senza la prima settimana non cambiano niente di misurabile (Pick Two: 0,0-0,1 punti). |

**Raccomandazione: si', solo nel modello dei pick e nella forma `recenti`.** Per accenderla basta un file
`priors/affinity_options.yaml` con una riga:

```yaml
sampling: recenti
```

Effetto atteso: Premier circa +0,5/+1 punto di accordo con i forti a set maturo (dalla terza settimana in poi, quando
il set ha piu' di 20.000 draft Premier fino a quel giorno); Pick Two e set giovani invariati. Al primo avvio Prepara
ristima il modello dei pick (1-3 minuti per set e formato, file `data/affinity/<SET>_<fmt>_recenti.npz`). Con TRK oggi
(23.785 draft Premier in tutto, 12.359 Pick Two) cambierebbe solo il Premier, e di poco (lascia fuori i primi ~3.800
draft). Non e' acceso: decide l'utente.

Costo: nessuno nel tempo di calcolo; il modello dei pick dal vivo si ristima comunque quando cambiano i draft data.
