# Contesto per Claude Code

Assistente locale (Python 3.11+) per i draft di MTG Arena: legge `Player.log`, suggerisce i pick spiegando il
punteggio, aiuta col mazzo finale. Formati: Premier Draft e Pick Two Draft. Set di test: TRK (Star Trek, con il
foglio bonus SDS). Set per sviluppo e verifica delle statistiche: FRA (game data Premier e Pick Two); prior da
FRA, HOB, MSH; test di generalita' su EOE (Premier) e OM1 (Pick Two).

Documenti: `docs/plan.md` (piano approvato), `docs/phase0_report.md` ... `docs/phase22_report.md` (uno per fase),
`docs/curve_report.md`, `docs/synergy_report.md`, `docs/interaction_report.md`. Guida d'uso: `docs/guida.md`.
Revisione indipendente del 2026-12-04 (problemi, correzioni fatte, proposte): `docs/review_report.md`; seguito
(proposte realizzate e misurate): `docs/review_followup.md`; verifica indipendente del seguito:
`docs/review_followup_verifica.md`.

## Modalita' di lavoro richiesta dall'utente

- Si lavora in italiano.
- Fase per fase: a fine fase test, esempio di output, poi **fermarsi per l'approvazione**.
- Se un dato o una fonte non c'e', dirlo invece di inventarlo. Dire sempre quanto e' grande un effetto misurato.
- Nessun dato specifico di un set nel codice (un test lo controlla): tutto in `sets/<CODICE>.yaml`,
  `sets/<CODICE>.tags.yaml`, `sets/<CODICE>.archetypes.yaml`, `formats/<nome>.yaml`.
- Una modifica entra nel punteggio solo se le verifiche senza dati futuri non peggiorano (backtest su FRA,
  verifica dello strato di imitazione su FRA/EOE/OM1). Eccezioni decise con l'utente: vedi "Decisioni".
- Branch di lavoro: quello assegnato alla sessione. **Dal 2026-12-03 `main` contiene tutto** (PR #1: lavoro fino alla
  Fase 21 + aggiornamento del tool; PR #3 e #4, versioni 3 e 4, unite il 2026-12-04). Ultimo branch:
  `claude/jolly-franklin-rp6zzz` (revisione, seguito, verifica e versione 4 con il modello dei pick `recenti`; PR #4
  unita il 2026-12-04 sera). Una nuova sessione parte da `main`.
- `main` e' il canale degli aggiornamenti dell'utente: ci si arriva solo con pull request che l'utente unisce
  (spesso da iPhone). Per consigliare l'aggiornamento: alzare `version` in `update.json` (vedi Note tecniche).

## Decisioni prese (approvate)

- **Solo dati pubblici 17Lands** (CC BY 4.0): indice `https://www.17lands.com/api/public_datasets`, file su
  `data.17landscapes.com`, `cards.csv`. **Non usare** `/api/card_data`, `/card_ratings/data`, `/color_ratings/data`.
- UI web locale (FastAPI + WebSocket), avvio con doppio clic (`Avvia draft.command` / `.bat`). Modulo regole rinviato.
- Premier: tavolo da 8, wheel al pick 9. Pick Two: tavolo da 4, 2 carte per pick, wheel al pick 5; si valutano coppie.
- **Interazione al pick: spenta** (decisione dell'utente 2026-11-29, dopo i backtest della Fase 13). Resta nel
  costruttore di mazzi.
- **Rete di sicurezza dello strato di imitazione: attiva** (2026-11-29): con colori decisi non si scende sotto il
  valore del motore per carte popolari fuori colore; costa 0,4-1,1 punti di top-1, dimezza il valore perso.
- **Magie di morso/lotta nel costruttore: termine attivo** (2026-11-30, Fase 20): +0,13 punti per carta per creatura
  oltre 13,8 (supporto +0,03); `priors/dependency.yaml`.
- **Copie in piu' di leggendari: penalita' solo nel costruttore** (2026-12-01, Fase 21): -0,17 punti Premier,
  -0,35 Pick Two per copia; nei pick spenta (peggiora il top-1). `priors/copies.yaml`.
- **Terre base in fondo nello strato** (Fase 22b, 2026-12-03): un'opzione con una terra base va dopo quelle senza.
- **Modello dei pick nello strato di imitazione: attivo** (Fase 22c, 2026-12-04, deciso in autonomia su mandato
  dell'utente perche' tutte le verifiche migliorano): campione fisso +2,0/+6,2 punti di top-1 su 7 casi; TRK fuori
  campione +5,9 Premier, +7,2 Pick Two. Prepara stima `data/affinity/<SET>_<fmt>[_recenti].npz`; coefficienti in
  `priors/<fmt>_imitation_affinity.yaml`. Per spegnerlo: togliere quei due yaml e scriverli in `"removed"` di
  `update.json` (l'aggiornamento non toglie da solo i file che non ci sono piu').
- **Modello dei pick sui draft piu' recenti** (`sampling: recenti`, 2026-12-04, decisione dell'utente dopo revisione,
  seguito e verifica): gli ultimi 20.000 draft del set invece di quasi solo i primi giorni. Senza dati futuri:
  Premier +0,5/+1,2 punti di top-1 su 4 set (FRA con taglio 2026-10-20 +1,44 sui pick che contano), Pick Two e set
  giovani invariati. `priors/affinity_options.yaml`; per tornare indietro togliere il file e scriverlo in
  `"removed"`. Niente esclusione fissa della prima settimana (TRK Pick Two -1,6) ne' qualita' senza la prima
  settimana (Pick Two -0,65/-1,1).
- Database degli archetipi TRK scritto a mano rivisto con l'utente: `reviewed: true`.

## Stato del motore (2026-11-29)

| Parte | Stato |
|---|---|
| Parser log (Fase 2) | verificato su log reali Premier e Pick Two TRK (macOS, Steam) |
| Qualita' delle carte (3) | GIH WR bayesiana con prior da ATA/ALSA; **Pick Two anche dalle partite Premier** (Fase 15, neutra su FRA) |
| Valutatore e costruttore di mazzo (4, 6) | con fixing, splash, `short2` (drop a due), interazione (`n_inter`, `splash_inter`) |
| Pick (4) | valore atteso sul mazzo finale proiettato, probabilita' degli archetipi |
| Wheel, flusso dei colori (7, 16) | attivi; flusso per colore e per coppia (Premier 0,10/0,10, Pick Two 0,06/0,12) |
| Strato di imitazione (10) | attivo, con `pop_arch` (Fase 14) e rete di sicurezza (Fase 15); FRA+EOE / FRA+OM1; **con il modello dei pick del set** (Fase 22c; dal 2026-12-04 sui 20.000 draft piu' recenti), terre base in fondo |
| Qualita' per coppia (11, 14) | dai game data se ci sono, altrimenti dai **draft data** (TRK); vale uguale su FRA |
| Payoff/enabler, sinergie (5, 11) | solo informazione nella UI (peggiorano il backtest) |
| UI (8, 12, 16) | funziona dal vivo sul Mac dell'utente; pannello "piano" (Fase 16); pannello compatto a schede `/panel`, sempre in primo piano su Windows: ok con Arena in finestra; a schermo intero non si ridisegnava (flag anti-occlusione aggiunti il 2026-11-30, da riprovare) |

Numeri di riferimento (FRA, taglio 2026-10-13): motore top-1 Premier 51%, Pick Two 36%; con lo strato di
imitazione 57% e 41%. Campione fisso con il modello dei pick (Fase 22c): FRA 62,5% / 48,3%, HOB 67,1% / 53,7%,
MSH 63,5% / 47,4%, EOE 66,2% (senza: 58,7 / 44,1, 63,0 / 47,5, 59,7 / 43,6, 64,3). Il Pick Two e' piu' basso perche' si sceglie tra coppie (91 al primo pick), non per dati peggiori.

## Cose da fare quando riprendiamo (in ordine)

00. **Seguito della revisione (2026-12-04, branch `claude/followup-istruzioni-8t6o16`)**: `docs/review_followup.md`.
   Correzioni B3, B7, B12-B14, M5b, A1, B8 fatte; opzioni spente misurate (M1 campione del modello dei pick, M2
   splash nel costruttore, qualita' senza prima settimana, strato ristimato, B5). **Acceso su decisione dell'utente
   (2026-12-04 sera)**: il modello dei pick `recenti` (`priors/affinity_options.yaml` con `sampling: recenti`: Premier
   +0,5/+1,2 punti senza dati futuri su 4 set, Pick Two e set giovani invariati). Qualita' senza prima settimana: no
   (Pick Two -0,65/-1,1). Coefficienti candidati in `docs/candidati/`: non migliori. B6: serve un log con draft ripreso.
   **Verifica indipendente del seguito** (2026-12-04 sera, `docs/review_followup_verifica.md`, branch
   `claude/jolly-franklin-rp6zzz`, che contiene revisione, seguito e verifica):
   - lavoro corretto, numeri riprodotti dai CSV;
   - `recenti` confermato: FRA Premier con taglio 2026-10-20 +1,44 punti sui pick che contano; Pick Two neutro su
     3 set; rumore della stima piccolo (±0,15 tra semi);
   - `splash_all` no: -2,7 punti di accordo sui colori del mazzo giocato;
   - corretti le maiuscole in "removed" e la data mancante con `recenti`;
   - `recenti` acceso con l'ok dell'utente: `priors/affinity_options.yaml`, `update.json` **versione 4** (con le
     correzioni della revisione), **PR #4 unita** il 2026-12-04 sera; l'utente ha aggiornato il PC Windows e fatto
     Prepara su TRK Premier (foto della pagina 10 minuti dopo l'unione). Il primo Prepara dopo l'aggiornamento ristima il modello dei pick (file
     `_recenti`) e i segnali dei colori. **Visto sul PC (foto dell'utente)**, TRK Premier: lettura 51 s + stima 78 s,
     motore 76 s; nello stesso momento si caricava il motore FRA Premier dell'ultimo draft rimasto nel log di Arena
     (143 s, segnali dei colori ricalcolati una volta), quindi tempi un po' gonfiati. Qui: 33 + 48 s.
   - TRK oggi (dati 17Lands fermi al 2026-11-22, 23.785 draft Premier): con `recenti` la prima scelta e' identica a
     quella della versione 3 in 42/42 pick del log di prova Premier (prime 3 identiche in 38/42); sotto circa 26.000
     draft anche `primi` prendeva un campione uniforme. Il guadagno su TRK arrivera' con i draft dopo il 22 novembre.
   - Prima di un draft FRA serve Prepara su FRA: il modello `_recenti` di FRA non c'e' ancora sul PC dell'utente e,
     senza, il motore usa lo strato senza modello dei pick (Prepara ricarica il motore con il modello nuovo).
0a. **Sessione del 2026-12-03/04, seconda parte (fatto in autonomia, l'utente approva la PR al mattino)**:
   - **Fase 22c fatta e attiva** (`docs/phase22_report.md`, ultima parte): modello dei pick nello strato di
     imitazione, stimato da Prepara per set e formato (TRK: Premier ~100 s, Pick Two ~25 s qui); temperatura stimata
     0,96 (nessuna correzione: la troppa sicurezza della 22b veniva dagli ultimi pick nella stima); resta un po'
     troppo sicuro sopra l'80% in Pick Two (pochi pick). UI: riga "dai pick dei giocatori" sotto le opzioni.
   - **Colori nei consigli** (richiesta dell'utente 2026-12-04; solo UI): verde se la prima dei forti e' anche la
     prima del motore, altrimenti arancio (forti) e blu (motore), anche nella busta; la prima del motore si mostra
     sempre (quarta opzione se serve; `Option.engine_best`). Log di prova TRK: d'accordo 22/42 Premier, 13/21 Pick
     Two; la prima del motore fuori dalle prime 3 dello strato in 4/42 e 3/21 pick (differenze 0,00-0,12 punti).
     L'utente non vuole misurare con le vittorie quale delle due sia meglio (proposta fatta, non serve).
   - **Log ripulito di ogni draft salvato da solo** (richiesta dell'utente 2026-12-04): `LiveSession` tiene le righe
     che terrebbe `log-clean` e a ogni novita' del draft (build, corso, risultati) scrive
     `data/drafts/<data>_<SET>_<fmt>_<draft8>.log` (`archive_draft`). L'utente gioca spesso le partite da iPhone:
     il log iOS non e' leggibile; il risultato dovrebbe arrivare dal corso quando riapre Arena sul PC (da verificare).
   - **Risultato a mano nello storico** (stessa richiesta): pulsante ✎ nella scheda Storico, `POST /api/history/<id>`,
     `history.set_manual`; colonne `manual_*` aggiunte con ALTER TABLE; vale il risultato piu' avanti (piu' partite)
     tra log e mano, a parita' quello a mano. Il riepilogo usa solo i draft con mazzo registrato (`deck_wr`): va bene, l'utente costruisce i
     mazzi sempre dal PC (gioca solo le partite da iPhone).
   - `update.json` a **versione 3** (modello dei pick, terre base, finestra di avanzamento dell'aggiornamento).
     **PR #3 unita** dall'utente il 2026-12-04 mattina.
   - Da chiedere all'utente al prossimo uso: se la finestra di avanzamento dell'aggiornamento si vede bene; se la
     riga "dai pick dei giocatori" e' utile o troppo lunga (nel pannello compatto non c'e'). Tempo di Prepara su
     Windows: visto il 2026-12-04 (voce 00).
   - Ancora da fare dopo: storico dei draft su un log con partite (sotto); proposte 2, 3, 5 in attesa; ricerca
     locale del costruttore (scambi con delta positivo).
0. **Sessione del 2026-12-03** (branch `claude/serene-lovelace-fkzitj`, `update.json` versione 2):
   - **Storico dei draft** (`draftbot/history.py`, tabella `my_drafts`; scheda "Storico" della UI; `draftbot history`):
     mazzo registrato in Arena (`CourseDeck` del corso) con win rate attesa (valutatore, giocatore medio) e incertezza,
     build proposte, vittorie e sconfitte (`CurrentWins`/`CurrentLosses`), fine evento (`CurrentModule: Complete` o
     limiti del formato: Premier 7/3, Pick Two 4/2, dai draft data 17Lands TRK -> `formats/*.yaml`). Riepilogo per
     set e formato: win rate reale (±95%) contro attesa, vittorie negli eventi finiti contro attese.
     **Da verificare su un log reale con partite**: nei fixture ci sono solo i corsi fino alla scelta del mazzo
     (0-0); che Arena riscriva il corso con le vittorie dopo ogni partita e' atteso ma non visto. Chiedere
     all'utente il `Player.log` dopo il prossimo evento (ripulire con `log-clean`; `log-clean` tiene le righe dei corsi).
   - **Incertezza** (proposta 4): `q_sd` di ogni carta nella busta (±, banda sulla barra), `wr_sd` dei mazzi (Monte
     Carlo sulle qualita', 120 estrazioni, circa 0,1 s per mazzo qui), riquadro giallo se il set non ha game data
     (`Engine.game_data`, `Engine.q_sd`). TRK oggi: ±1,8 punti per carta in Premier, ±1,2 in Pick Two (le qualita'
     variano tra carte di circa ±3,3); mazzi circa ±1,4-1,5 punti. L'incertezza e' solo quella delle carte
     (indipendenti): la calibrazione assoluta del set la dice lo storico.
   - Corretto: su `main` (versione 1) l'avviso di aggiornamento resta visibile anche senza aggiornamenti
     (`#update` display flex vinceva su `.hidden`); il pulsante risponde "nessun aggiornamento disponibile". Innocuo.
   - **Aggiornamento automatico su Windows: funziona** (2026-12-03, da versione 1 a 2, PR #2 unita). Primo tentativo
     "nessun aggiornamento disponibile": il server era partito prima dell'unione e la versione 1 non ricontrolla.
     Versione 3: finestra di avanzamento a passi nella pagina, passi anche nella finestra nera, il pulsante rifa'
     il controllo (fatto, nella PR della versione 3).
   - Visto nei mazzi proposti (Fase 20, preesistente): tra le "quasi equivalenti" compaiono scambi con delta
     **positivo** (es. +0,58): la ricerca locale del costruttore non trova sempre l'ottimo. Da guardare.
   - **Fase 22 (2026-12-03, misura; integrata in Fase 22c)** (`docs/phase22_report.md`, `engine/affinity.py`,
     `engine/affinitycheck.py`): modello di pick leggero per set (preferenza per carta + affinita' con il pool,
     vettori da 12, numpy) stimato sui draft data. Come variabile in piu' nello strato: top-1 +7,8 FRA Premier,
     +7,8 FRA Pick Two, +1,8 EOE, +7,9 OM1, +7,1 TRK Premier, +6,3 TRK Pick Two (tutti con IC sopra 0); con 1.000
     draft circa tre quarti del guadagno. Costo: valore perso secondo il motore +0,3/0,6 punti per draft, piu'
     scelte fuori colore (sempre meno dei forti). Integrata in Fase 22c (sopra).
     **Fase 22b** (stesso report): ultimi pick di ogni busta quasi mai in mazzo (Premier pick 12-14: 24/14/9%;
     Pick Two turni 6-7: 30/15%); toglierli dalla stima: +0,0/+0,5 (mai negativo); le verifiche riportano ora anche
     l'accordo sui "pick che contano". **Terre base in fondo nello strato: attivo** (+0,2/+0,3 ovunque). Calibrazione:
     strato in uso ok; strato + modello troppo sicuro in Pick Two sopra il 60% (94% detto -> 69-74% reale): serve
     una temperatura all'integrazione (in 22c: non serviva, vedi sopra). Esempi pick per pick: `engine/affinityexamples.py` (draft UB dell'utente:
     accordo strato 37/42, con il modello 35/42).
   - Proposte fatte all'utente (2026-12-03), in attesa dopo queste: (2) creature presto nel valutatore (Fase 22),
     (3) consiglio sul mulligan dai game data 17Lands (idea da mulligan_coach, MIT; serve leggere le partite dal
     log), (5) database del client Arena su Windows, (6) modello di pick piu' flessibile (idea da RyanSaxe/mtg,
     Apache-2.0). Scartate: Monte Carlo del mazzo, overlay che legge la memoria di Arena.
   - Attivita' programmata (in questa sessione cloud): controllo giornaliero alle 11:17 dei game data TRK.

1. **Fase 16 (2026-11-29, approvata 2026-11-30)** (`docs/phase16_report.md`): pannello "piano" nella UI (`engine/plan.py`:
   coppia che si costruisce, mazzo atteso, apertura per coppia, carte utilizzabili, avviso di cambio oltre 0,2 punti,
   riga di spiegazione); peso piu' alto in busta 1 **non** giustificato; **segnale per coppia attivo** (neutro
   sull'accordo, migliora la previsione del mazzo; pesi Premier colore 0,10 / coppia 0,10, Pick Two 0,06 / 0,12).
   Sul draft RG dell'utente l'avviso sarebbe comparso al P1p3 (verde aperto, rosso chiuso).
2. **Fase 17 (2026-11-30, approvata la misura)** (`docs/phase17_report.md`, `engine/speccheck.py`, `engine/fixcheck.py`):
   pick speculativi e terre di fixing. I forti li prendono poco piu' degli altri (+1/+5 punti percentuali); la
   speculativa finisce nel mazzo 1 volta su 4-6 e si accompagna a -0,5/-0,9 punti di win rate -> nessun bonus.
   Il motore prende le terre quanto i forti; ridurre il fixing peggiora il top-1 Premier (-0,26 a fattore 0) ->
   `Projector.fix_scale` resta 1.
3. **Fase 18 (2026-11-30, approvata)** (`docs/phase18_report.md`, `engine/sample.py`): campione fisso in `samples/`
   (forti >= 58%, dalla terza settimana, 1000 draft per set/formato, vittorie salvate: mazzi forti = Premier >= 5,
   Pick Two = 4). Riferimento `sample-check` (300 draft, motore completo): FRA 56,2% / 42,1%, HOB 60,6% / 45,4%,
   MSH 56,4% / 41,0%, EOE 64,3% (Premier / Pick Two). MSH Pick Two: colonne `pool_` di 17Lands con la sola prima
   carta presa. TRK: da costruire quando ci sono dati dopo il 2026-11-24. Prossimo passo proposto: qualita' delle
   carte dalle sole partite dei forti: **scartata dall'utente** (correlazione 0,98 con tutti, +50-60% di rumore).
4. **Fase 19 (2026-11-30, nessuna modifica al tool; solo lo strumento di analisi)** (`docs/phase19_report.md`, `engine/splashcheck.py`): splash nel costruttore.
   Valutatore calibrato fuori campione: mazzi con splash - senza -0,3 +- 0,7 punti (6 casi); splash dei giocatori
   contro il costruttore -0,0 +- 0,9 -> nessuna modifica. Pick Two +1,7 +- 1,6: da ricontrollare con i game data TRK.
5. **Fase 20 (2026-11-30, approvata: termine acceso)** (`docs/phase20_report.md`, `engine/dependency.py`,
   `engine/creaturecheck.py`): (a) alternative quasi equivalenti (entro 1 punto) sotto i mazzi proposti, solo
   informazione, attive; (b) magie di morso/lotta valgono +0,13 punti per carta per creatura in piu' (15 set, 2 milioni
   di mazzi; 12 set su 15 positivi); termine nel costruttore in `priors/dependency.yaml`, **acceso** (decisione dell'utente
   2026-11-30); build-check FRA neutro. Per rifare la misura servono i game data dei 15 set (`update-data X --kind game`).
5b. **Fase 21 (2026-12-01, approvata: solo nel costruttore)** (`docs/phase21_report.md`, `engine/copycheck.py`,
   `engine/copies.py`): copie multiple. Le seconde copie che restano fuori sono carte deboli (gia' gestito dalla
   qualita'); unico effetto: leggendarie -0,21 punti per copia in piu' (Premier -0,17, Pick Two -0,35). Nei pick
   peggiora il top-1 (-0,1 / -0,3) -> no; nel costruttore neutro -> proposta solo nel costruttore
   (`priors/copies.yaml`: `active: true`, `in_builder: true`, `in_pick: false`). **Attenzione:** le verifiche con `--prior-sets HOB MSH` richiedono i
   **draft data** di HOB e MSH (`update-data X --kind draft`); senza, il prior era NaN e le qualita' 0 (corretto:
   ora errore esplicito; build-check della Fase 20 rifatto: neutro come prima).
6. **Draft dell'utente del 2026-11-30 sera (Windows, Pick Two TRK, primo uso del pannello compatto)**: fatto,
   vedi storia dei draft; Windows verificato dal vivo. Note originali:
   **Prossimo draft dell'utente (sera del 2026-11-30, Windows, Pick Two TRK, primo uso del pannello compatto)**:
   l'utente manda `Player.log` (o `Player-prev.log` se ha riavviato Arena) e le impressioni sul mazzo.
   - ripulire il log con `log-clean` prima di usarlo; non committare mai il log grezzo;
   - rifare la revisione (`review --log`) e contare le carte giocabili nei colori finali (draft del 2026-11-29:
     23 giocabili RG su 42, 16 fuori colore);
   - pannello: chiedere se e' rimasto sopra Arena **a schermo intero** (non verificato: funziona solo se lo schermo
     intero di Arena/Unity e' "senza bordi"; se no, Arena in finestra con Alt+Invio), posizione, leggibilita'.
     Annotare l'esito nella guida (`docs/guida.md`, sezione 3, "Pannello compatto").
   - primo uso su Windows in assoluto: il percorso del log (`arenalog/paths.py`, USERPROFILE) e l'avvio con
     `Avvia draft.bat` non sono mai stati provati dal vivo; se qualcosa non va, partire da li'.
7. **TRK game data:** quando 17Lands li pubblica: `update-data TRK`, `connections TRK` (passa ai game data),
   ricontrollare calibrazione; eventualmente `fit-deck-model`, `fit-imitation`.
8. Payoff/enabler con peso ridotto o solo nel costruttore (Fase 11, punto aperto da tempo).
9. Database del client Arena (`update-cards --arena-db`): non trovato su macOS con Arena da Steam.
10. ~~Splash~~: verificato in Fase 19, il costruttore e' corretto.
11. Tag dei temi (`sets/*.tags.yaml`) generati a regole: rivedere cimitero e token.
12. Minori: rarita' delle carte ospiti; `.app` vera per macOS.

## Storia dei draft dell'utente (Pick Two TRK, poi FRA Premier)

- 2026-11-28: BR, 2-2 (Fase 11: curva e Garak senza dilemmi).
- 2026-11-29 notte: RG proposto 62,5%; risultato 0-2, secondo l'utente per le pescate.
- 2026-11-29: RG, tutti i pick come il motore; pool con 16 carte fuori colore, mazzo RG da 23 giocabili esatte
  (motivo: lo strato di imitazione prendeva rare fuori colore -> rete di sicurezza, Fase 15).
- 2026-11-30 sera (primo draft su Windows, log letto senza problemi): RG, 20/21 pick come il motore (unica
  differenza P1p1, 0,15 punti); pool con 6 carte fuori colore (contro 16) e 30 giocabili RG non terre; build
  proposta RG 67,5% (12 creature, 3 Common Goal, Cleveland Booker escluso). Pannello sopra Arena in finestra:
  perfetto, posizione ok. Corretto: le terre base nella scheda Busta finivano sopra carte deboli (qualita' 0 per
  convenzione) -> ora in fondo e senza qualita' (`live.pack_order`). Risultato: **0-2** (partita 1: creatura
  blu avversaria che macina e torna in gioco 5 volte; partita 2: avversario primo e in curva, nessuna rimozione
  pescata con 9-10 nel mazzo). Bilancio TRK Pick Two dell'utente: circa 2-6 in partite, contro win rate attese
  ~62-67%: la win rate attesa assoluta non e' calibrata su TRK (niente game data) -> ricontrollare quando escono.
  Giocato il mazzo con Cleveland Booker; `Avvia draft.bat` e Prepara su Windows: **funzionano** (2026-11-30).
  Partita 1 persa contro 2 Ensign Pavel Chekov (1/5) rigiocati con beam me up: i danni rossi del pool (2-4) non
  uccidono una costituzione 5 da soli (solo Genesis Effect).
- 2026-11-30 notte, **FRA Premier** (primo Premier dal vivo, parser ok: 42/42 pick): pannello fermo per i primi
  pick con Arena a schermo intero (Edge non ridisegnava la finestra coperta) -> aggiunti a `ui/panel.py` i flag
  `--disable-features=CalculateNativeWinOcclusion` ecc. (non verificato dal vivo). Revisione: 81% top-1, 95% top-3,
  0,55 punti persi; pool sparso (B con R/G, molte terre doppie): build proposta BRG 57,2%.
  Risultato **5-3** (2026-12-01): secondo l'utente mazzo forte e sinergico, rimozioni giuste, terre e colori
  perfetti (mai problemi di mana). P1p1 Curse-Marred Demon (prima scelta anche del motore): mai giocato; GIH 55,3%,
  sotto la media dei pick alti (ATA 2,4), costo RR con il rosso colore minore.
- 2026-12-01 mattina, **FRA Premier**: 88% top-1, 100% top-3, 0,31 punti persi. Pool RG (P1p1 Way of the Mind
  Sculptor blu finito fuori: splash U -1,7 punti). Build RG 60,5%: 2 Craftwork Crusher (7 mana, +4,1), 16 creature,
  2 Compel Brutality; curva 13 da 2, nessun 4. Risultato **3-3**: secondo l'utente mazzo piu' forte del precedente,
  sconfitte per sfortuna e qualche errore di gioco suo. Pannello: versione vecchia, Arena sempre in finestra ->
  funzionava; i flag anti-occlusione restano da provare a schermo intero.
  Bilancio FRA Premier: 8-6 (57%), in linea con le win rate attese 57-60%.
- 2026-12-01, **FRA Premier** (terzo): 88% top-1, 98% top-3, 0,19 punti persi. UB controllo con Jace (6 creature,
  molte rimozioni e 2 Countersculpt); build UB + splash G (Vraska, Mind Meanderer) 63,1%, UB pulito 62,4%.
  Terminal Criticism (solo blu/rosso, GIH su 265 partite) nel mazzo per il peso dell'interazione. Risultato **2-3**:
  secondo l'utente ottimo ma lento, solo avversari aggro, mancavano creature presto per bloccare; dal turno 5 "un
  treno". Bilancio FRA Premier: 10-9. Idea collegata (proposta Fase 22): numero di creature nel valutatore di mazzo
  (in Fase 20, Premier +0,15 punti per creatura oltre il valutatore, Pick Two -0,16).

## Installazione dell'utente

- **Windows (in uso dal 2026-11-30)**: Arena da Steam. Codice come ZIP del branch in una cartella nuova, avvio con
  `Avvia draft.bat` (apre la pagina completa e il pannello compatto sempre in primo piano: `ui --open --panel`);
  nella pagina TRK + Pick Two -> Prepara -> Pronto. Log: `%USERPROFILE%\AppData\LocalLow\Wizards Of The Coast\MTGA\Player.log`.
- **macOS (usato fino al 2026-11-29)**: Monterey, MacBook Pro 2015 Intel, Python 3.14 da python.org, Arena da Steam,
  `~/Documents/MTGA-draft-support`, `Avvia draft.command`. Sul Mac il pannello si apre solo nel browser
  (`http://127.0.0.1:8765/panel`), senza "sempre in primo piano".
- Per aggiornare: cartella nuova (non copiare sopra), spostare `data/`, doppio clic (guida sezione 0). Control+C
  per fermare. Nei log macOS/Steam visti il nome utente non compare; non committare mai un log grezzo
  (`log-clean` per le fixture).

## Note tecniche

- Set con buste diverse: `format_overrides` in `sets/<CODICE>.yaml` (EOE Premier 13 carte); usare `format_for`.
- `priors/`: prior, mazzo, extras (wheel, flusso), imitazione, connessioni per set (`pair_dev`, `pick_dev`,
  payoff), `draftfit_prior.yaml` (conversione draft data -> punti).
- `update-data` riscarica un file 17Lands se cambia la data dell'indice **o** la firma del file sul server
  (Last-Modified, dimensione): l'indice non sempre cambia data quando 17Lands ripubblica (FRA, 2026-12-03).
- **Aggiornamento del tool per l'utente** (`draftbot/updater.py`, `update.json`, canale: branch `main`): la UI e
  `draftbot update` confrontano `update.json` locale con quello su `main`; pulsante "Aggiorna ora" nella pagina.
  Per consigliare una modifica all'utente: alzare `version`, aggiornare `date` e `notes`, portarla su `main`
  (pull request che l'utente unisce). Dopo l'installazione il server esce con codice 75 e gli script di avvio lo
  rilanciano; uno script di avvio cambiato arriva come `<nome>.nuovo` e si sostituisce al lancio successivo.
- **File tolti dal repository** (revisione, M5b): l'aggiornamento copia i file nuovi ma non toglie quelli che non
  ci sono piu' (fuori da `draftbot/`). **Chi toglie un file dal repository lo aggiunge a `"removed"` in `update.json`**
  (percorsi relativi, es. `"priors/pick_two_imitation_affinity.yaml"`): all'avvio del server e alla fine di `install`
  `updater.apply_removed` lo sposta in `data/updates/removed-<data>/` (rifiuta percorsi assoluti, con `..`, fuori dal
  tool, in `data/` o nelle cartelle protette, e le cartelle). Vale dalla prima versione che contiene questo codice.
- Cache non versionate in `data/`: `affinity/<SET>_<fmt>.npz` (modello dei pick del tool; `_campione` senza i draft
  del campione fisso, `_verifica_<taglio>` per le verifiche, `.pochi.json` se meno di 1.000 draft); `signal_baseline_<SET>_<fmt>_v16.json` (offerta attesa per colore e coppia), `draftfit/` (misure dai draft data, 2-4 min per set), `imitation/` (verifiche
  dello strato, `*_v14.pkl`).
- Analisi dei cambi di coppia: `python -m draftbot.engine.pivotcheck SET FORMATO`; segnali per taglio e per coppia:
  `python -m draftbot.engine.signalcheck FRA pick_two 2026-10-13 HOB MSH`.

## Comandi

```bash
pip install -e .[dev,ui]
python -m pytest                                  # 217 test
python -m draftbot history                        # storico dei draft (legge Player.log e Player-prev.log)
python -m draftbot update [--install]             # aggiornamento del tool da main
python -m draftbot add-set TRK                    # e FRA, HOB, MSH (prior), EOE, OM1 (verifiche)
python -m draftbot update-data TRK                # tutti i set: circa 10-15 minuti
python -m draftbot recommend TRK --format pick_two --pack "..." --pool "..."
python -m draftbot review --log Player.log        # revisione di un draft
python -m draftbot draftfit TRK --card "First Contact"
python -m draftbot connections TRK                # qualita' per coppia, pick_dev, payoff
python -m draftbot backtest FRA --format pick_two --cutoff 2026-10-13 --prior-sets HOB MSH [--draftfit] [--quality-pool]
python -m draftbot fit-imitation FRA:2026-10-13 EOE:2025-08-14 --format premier --prior-sets FRA HOB MSH
python -m draftbot fit-imitation FRA:2026-10-13 OM1:2025-10-09 --format pick_two --prior-sets FRA HOB MSH
python -m draftbot ui
python -m draftbot sample-check FRA --format premier [--pick-model campione|off]   # campione di forti (3-6 min)
python -m draftbot fit-affinity TRK --format pick_two [--force]   # modello dei pick del set (lo fa anche Prepara)
python -m draftbot fit-imitation FRA:2026-10-13 EOE:2025-08-14 --format premier --prior-sets FRA HOB MSH --affinity
python -m draftbot.engine.affinitycheck FRA premier 2026-10-13 HOB MSH          # verifica del modello dei pick
python -m draftbot.engine.latecheck FRA premier 2026-10-13 HOB MSH              # ultimi pick, terre base, calibrazione
```

## Ambiente cloud

L'ambiente consente solo `api.scryfall.com`, `data.scryfall.io`, `www.17lands.com`, `data.17landscapes.com`
(oltre ai gestori di pacchetti). `data/` non e' nel repository: in una sessione nuova rigenerarla con `add-set` e
`update-data` (FRA, HOB, MSH, TRK; EOE e OM1 solo per ristimare lo strato di imitazione). Tutti i set: circa 30
minuti. Le verifiche sul campione fisso (`sample-check`) non hanno bisogno dei dati grezzi 17Lands, ma del
database delle carte e dei dati del set (`add-set` + `update-data`) per caricare il motore.
