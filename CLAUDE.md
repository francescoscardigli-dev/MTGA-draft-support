# Contesto per Claude Code

Assistente locale (Python 3.11+) per i draft di MTG Arena: legge `Player.log`, suggerisce i pick
spiegando il punteggio, aiuta col mazzo finale. Formati: solo Premier Draft e Pick Two Draft.
Set di test: TRK (Star Trek, con il foglio bonus SDS). Set per il test di generalità e lo sviluppo
delle statistiche: FRA.

Documenti da leggere prima di lavorare: `docs/plan.md` (piano approvato),
`docs/phase0_report.md` (verifiche), `docs/phase1_report.md` (database carte),
`docs/phase2_report.md` (parser del log), `docs/phase3_report.md` (statistiche),
`docs/phase4_report.md` (motore di pick e backtest), `docs/phase5_report.md` (sinergie),
`docs/phase6_report.md` (costruzione del mazzo), `docs/phase7_report.md` (wheel, segnali, live), `docs/phase8_report.md` (UI), `docs/phase9_report.md` (generalità, cose aperte), `docs/phase10_report.md` (imitazione, fixing, splash), `docs/phase11_report.md` (drop a due, connessioni, tag TRK), `docs/phase12_report.md` (avvio con doppio clic), `docs/phase13_report.md` (interazione), `docs/phase14_report.md` (archetipi dai draft data).
Guida d'uso: `docs/guida.md`.

## Modalità di lavoro richiesta dall'utente

- Si lavora in italiano.
- Si procede fase per fase. A fine fase: eseguire i test, mostrare un esempio di output e
  **fermarsi per l'approvazione** prima della fase successiva.
- Se un dato o una fonte non è disponibile, dirlo invece di inventarlo.
- Nessun dato specifico di un set nel codice del motore (c'è un test che lo controlla): tutto
  sta in `sets/<CODICE>.yaml` e `formats/<nome>.yaml`.
- Branch di lavoro: quello assegnato alla sessione. Fasi 0-1 su `claude/mtg-draft-tool-review-kse14y`,
  Fasi 2-6 (e seguenti) su `claude/blissful-tesla-2atj16` (che contiene anche le fasi precedenti).

## Decisioni prese (approvate)

- **Solo dati pubblici 17Lands** (CC BY 4.0): l'indice `https://www.17lands.com/api/public_datasets`,
  i file su `data.17landscapes.com` e `cards.csv`. **Non usare** `/api/card_data`,
  `/card_ratings/data`, `/color_ratings/data`: la loro risposta dice che sono solo per 17Lands.com.
- Le statistiche si sviluppano e calibrano su **FRA** (ha game data Premier e Pick Two). Per TRK si
  aggiornano quando 17Lands pubblica i game data (al 2026-11-26 ci sono solo i draft data).
- UI: web locale (FastAPI con WebSocket). Modulo regole: rinviato.
- Config di formato separata. Struttura verificata sui dati: Premier ha tavolo da 8 e wheel al
  pick 9; Pick Two ha tavolo da 4, 2 carte per pick e wheel al pick 5.
- Il suggerimento restituisce k carte (in Pick Two si valutano le coppie).
- I tag LLM di meccaniche e archetipi si fanno nella fase delle sinergie (Fase 5).

## Stato al 2026-11-29 (tutte le fasi del piano completate)

| Fase | Stato |
|---|---|
| 0 Verifiche e scheletro | completata |
| 1 Database carte, ID Arena, `add-set` | completata (TRK 341 carte, FRA 295, nessun problema di mappatura) |
| 2 Parser di Player.log | **verificato su log reali Premier e Pick Two TRK** (macOS, Steam; fixture in `tests/fixtures/logs/`) |
| 3 Statistiche 17Lands | completata (sviluppo e calibrazione su FRA, prior da FRA+HOB+MSH) |
| 4 Valutatore di mazzo, pick, backtest | completata |
| 5 Sinergie | completata: misurate, ma fuori dal punteggio di default (peggiorano il backtest) |
| 6 Costruzione del mazzo | completata |
| 7 Segnali, wheel, live | completata: wheel attivo; flusso dei colori attivo (revisione su indicazione dell'utente); impegno ridotto provato, nessun vantaggio |
| 8 UI web locale, revisione | completata (verificata su log sintetici) |
| 9 Generalità, rifinitura | completata (test su OM1 ed EOE da zero; 3 problemi di generalità corretti) |
| 10 Idee da altri tool | strato di imitazione (+3/+9 top-1), fixing nel valutatore e al pick, splash dai dati: vedi `docs/phase10_report.md` |
| 12 Avvio con doppio clic | `Avvia draft.command` (macOS) / `.bat` (Windows) + schermata iniziale nella UI (espansione, formato, Prepara -> Pronto); provato da zero qui e **funzionante sul Mac dell'utente** (2026-11-29: Prepara TRK Pick Two -> Pronto); resta da vedere un draft dal vivo |
| 13 Interazione | riconoscimento dal testo; `n_inter` e `splash_inter` nel valutatore (costruttore di mazzi) **attivi**; interazione al pick **spenta** (peggiora il backtest; con obiettivo 4 quasi neutra: da decidere con l'utente); UI con conteggi: vedi `docs/phase13_report.md` |
| 14 Archetipi | qualita' per coppia dai **draft data** (`synergy/draftfit.py`, attiva per TRK, vale quanto quella dei game data su FRA); popolarita' per archetipo `pop_arch` nello strato di imitazione (Premier +0,4 top-1); database a mano `sets/TRK.archetypes.yaml` (`reviewed: false`): vedi `docs/phase14_report.md` |
| 11 Drop a due, connessioni | `short2` attivo; qualita' per coppia di colori attiva (dal Premier, anche in Pick Two); payoff/enabler solo informazione (peggiorano il backtest); tag TRK rivisti: vedi `docs/phase11_report.md` |

Cose aperte (aggiornato 2026-11-29, Fase 14), in ordine:
0. **Fase 14 (2026-11-29) da approvare dall'utente.** Richiesta: pesare ogni carta secondo l'archetipo (es.
   First Contact ottima in BG, scarsa in RG), la bomba prevale. Fatto: vedi `docs/phase14_report.md`. Da fare:
   revisione del database a mano con l'utente; ristimare lo strato di imitazione anche su EOE e OM1 (ora solo FRA);
   dirgli che l'effetto misurato e' piu' piccolo dell'intuizione (al massimo circa 1,5 punti).
   Database a mano rivisto e approvato dall'utente (`reviewed: true`).
0b. **Da fare dopo (chiesto dall'utente, 2026-11-29):** qualita' delle carte del Pick Two stimata anche con le
   partite Premier (FRA: GIH WR Premier vs Pick Two correlazione 0,95, massimo atteso 0,96, pendenza 0,96; Premier
   ha 3,4 volte le partite). Provare pooling o Premier come base + correzione Pick Two, backtest FRA Pick Two;
   per TRK anche il prior dalle scelte di entrambi i formati. Restano dal Pick Two le parti strutturali (tavolo,
   wheel, short2). Il top-1 Pick Two e' piu' basso perche' si sceglie tra coppie, non per dati peggiori.
1. **Log reali: verificati entrambi i formati.** Premier TRK (`tests/fixtures/logs/premier_trk_real.log`,
   `test_real_premier_log`) e Pick Two TRK (`pick_two_trk_real.log`, `test_real_pick_two_log`): il parser
   legge 21/21 pick senza note. Per nuovi log: `log-clean <log> tests/fixtures/logs/<nome>.log` (il nome
   utente non compare nei log di macOS/Steam visti finora), controllo a mano, test. Mai committare il log grezzo.
2. **UI dal vivo: FUNZIONA** (draft Pick Two TRK del 2026-11-29: pick uguali al motore 81%, top-3 100%; log in
   `Player.log` dell'utente, non versionato). Storia: il 2026-11-28 la pagina restava vuota. Riprodotto qui:
   parser e motore funzionano riga per riga; la causa piu' probabile e' il primo caricamento del motore per
   un formato nuovo (cache di `signal_baseline`: 17-19 s qui, di piu' sul MacBook 2015), fatto solo alla prima
   busta e senza alcun messaggio, con il timer di Arena sotto il minuto. Corretto: con `--set/--format` il
   motore si carica all'avvio (`LiveSession.preload`); messaggi di stato nel Terminale e nella pagina
   (caricamento, motore pronto, log seguito o non trovato, draft trovato); senza `--log` la UI legge prima
   `Player-prev.log`. **Da confermare sul Mac dell'utente al prossimo draft** (il log caricato il 2026-11-28 e'
   quello del draft precedente, non dice se la UI ha funzionato) (se resta vuota: chiedere le
   righe stampate nel Terminale). Durante il draft l'utente ha usato i consigli via screenshot in chat.
3. **Installazione dell'utente** (dal 2026-11-29 reinstallato da zero in `~/Documents/MTGA-draft-support`,
   branch `claude/focused-lovelace-emqan7`; consigliato ora l'avvio con `Avvia draft.command`): macOS Monterey, MacBook Pro 2015 Intel, Python 3.14 da python.org, Arena
   da Steam; codice scaricato come ZIP del branch in `~/Documents/MTGA-draft-support`, venv `.venv`.
   Funzionano `add-set`, `update-data`, `status`, `ui` (dopo `pip install websockets`, ora nelle dipendenze
   `[ui]`). Ancora da provare dall'utente: `build --log` sul suo draft. Ricordargli: Control+C (non Cmd+C)
   per fermare il server; la pagina non si apre da sola. Per avere le correzioni deve riscaricare lo ZIP.
4. **Database del client Arena** (`update-cards --arena-db`): non verificato; con Arena da Steam su macOS la
   cartella `Raw` non e' quella standard ("Database del client Arena non trovato"). Da cercare con l'utente.
5. **Pick Two:** il formato piu' difficile (top-1 40-43% con lo strato di imitazione, Premier 56-64%).
6. **Fixing nei primi pick:** il motore da solo prende poche terre a inizio busta; lo strato di imitazione
   corregge in gran parte (Fase 10).
7. **Splash:** ora 13-25% dei mazzi proposti (reale 28-47%); i dati dicono che costa 2-3 punti a parita' di
   qualita' (Fase 10). Le build "2 colori + splash" hanno sostituito parte di quelle a 3 colori.
8. **TRK:** qualita' dal solo prior finche' 17Lands non pubblica i game data; allora `update-data TRK`,
   ricontrollare calibrazione e, se serve, ristimare i modelli (`fit-deck-model`, `fit-imitation`).
9. **Tag dei temi** (`sets/*.tags.yaml`): generati con regole, `reviewed: false`, da rivedere a mano.
10. **Drop a due (Fase 11, fatto):** `short2` nel valutatore (Pick Two -0,62 punti per giocata da 2 mana
    mancante sotto 6). Il mazzo BR dell'utente ne aveva 9: la curva non era il problema (Garak senza dilemmi).
11. **Payoff ed enabler (Fase 11):** misurati (`docs/synergy_report.md`, `priors/<SET>_connections.yaml`) ma
    **fuori dal punteggio**: nel backtest FRA peggiorano il top-1 di 2-3 punti, come le sinergie della Fase 5.
    Mostrati nella UI e nelle note dei mazzi. Da provare: peso ridotto o solo nella costruzione finale.
12. **Qualita' per coppia di colori (Fase 11, attiva):** stimata sul Premier dello stesso set e usata anche in
    Pick Two; backtest Premier +0,3 top-1, Pick Two invariato. TRK: manca finche' non ci sono i game data
    (allora `python -m draftbot connections TRK`).
13. **Interazione (Fase 13, 2026-11-29).** Fatto: costruttore con `n_inter` (+0,43 P2 / +0,51 Premier per
    carta) e `splash_inter`. **Punto aperto con l'utente:** al pick e' spento. L'utente vorrebbe che una
    rimozione valga molto quando se ne hanno poche e niente oltre 4-5. Implementato come obiettivo
    (`INTER_TARGET` in `projection.py`); backtest con obiettivo 4: -0,7 (P2) / -0,8 (Premier) punti di top-1;
    obiettivo 5 e lineare peggio. Proposta: opzione nella UI ("spingi le interazioni fino a 4"), spenta di
    default, oppure accenderla se l'utente accetta il piccolo calo. I dati dei mazzi non mostrano la soglia
    (lineare fino a 7+): dirlo sempre.
14. **Aggiornamenti dell'utente:** non copiare lo ZIP sopra la cartella col Finder (crea copie "file 2" e mescola
    versioni; successo il 2026-11-29). Procedura in `docs/guida.md` sezione 0: cartella nuova, spostare `data`,
    doppio clic su `Avvia draft.command` (ricrea `.venv` se la cartella e' stata spostata).
15. Minori: rarita' delle carte ospiti (stampa originale, effetto piccolo).

Note tecniche da ricordare:
- Set con buste diverse: `format_overrides` in `sets/<CODICE>.yaml` (EOE: Premier 13 carte); usare sempre
  `format_for(formato, set)`, non `load_format`, dove il set e' noto.
- Modelli generici in `priors/`: prior, mazzo (con fixing e splash), extras (wheel, flusso), imitazione.
  Rigenerazione: vedi `docs/guida.md` sezione 7 e `docs/phase10_report.md`.
- Le cache delle verifiche dello strato di imitazione stanno in `data/imitation/` (non versionate).

Opzioni proposte all'utente per proseguire: (a) Fase 2 sulla struttura documentata, marcata come
non verificata, più lo script di pulizia; (b) Fase 3 (statistiche su FRA) mentre arrivano i log.
L'utente ha scelto (a): fatta. Poi ha chiesto le Fasi 3 e 4, poi di procedere in autonomia con 5-9:
fatte. Elenco ordinato delle cose aperte in `docs/phase9_report.md`; la prima è la verifica sui log
reali di Arena (Fase 2), che sblocca anche la verifica di live e UI.

## Sessione 2026-11-29 (Fase 14)

- Branch `claude/sweet-wright-g3vo9g` (contiene tutto il lavoro precedente); l'utente lo installa e lo prova dal 2026-11-29. La cache `data/draftfit/` si rigenera
  da sola (circa 2-4 minuti per set). `python -m draftbot connections TRK` per rigenerare `pick_dev` e qualita' per coppia.

## Ultima sessione (2026-11-28/29) e ripresa

- Fasi 11-13 fatte in questa sessione (branch `claude/focused-lovelace-emqan7`, che contiene tutto il lavoro
  precedente). Report: `docs/curve_report.md`, `docs/synergy_report.md`, `docs/interaction_report.md`,
  `docs/phase11_report.md`, `docs/phase12_report.md`, `docs/phase13_report.md`.
- Ultimo draft dell'utente (Pick Two TRK, 2026-11-29 notte): pool RG; build proposta RG 62,5% con 5
  interazioni, alternativa RG + splash B con 6. Risultato (riferito il 2026-11-29): 0-2, secondo l'utente per le
  pescate, mazzo giudicato molto buono. Log del mazzo giocato non ricevuto.
- Per riprendere: chiedere all'utente la decisione sull'interazione al pick (punto 13). Altre idee in coda:
  payoff/enabler con peso ridotto o solo nel costruttore (punto 11); TRK game data quando 17Lands li pubblica
  (punti 8 e 12); `.app` vera per macOS (rinviata, vedi `docs/phase12_report.md`).
- Nuova sessione cloud: rigenerare `data/` con `add-set` e `update-data` per FRA, HOB, MSH, TRK (circa 10 min),
  (le connessioni sono gia' in `priors/`: rigenerarle con `connections` solo se cambiano i dati o i tag).

## Comandi

```bash
pip install -e .[dev]          # dipendenze: PyYAML, numpy, pandas; dev: pytest, fastapi, httpx
python -m pytest               # i test usano una cartella dati temporanea
python -m draftbot add-set TRK # ricrea la cache locale (data/ non è versionata)
python -m draftbot add-set FRA
python -m draftbot add-set HOB && python -m draftbot add-set MSH   # set dei prior
python -m draftbot update-data FRA             # anche HOB, MSH, TRK (circa 10 minuti in totale)
python -m draftbot stats FRA --format premier
python -m draftbot recommend FRA --format premier --pack "..." --pool "..."
python -m draftbot status TRK
python -m draftbot cards TRK --mv 2 --color W
python -m draftbot ui                          # UI web locale (pip install -e .[ui])
# set nuovi del test di generalita': OM1 (Pick Two), EOE (Premier, buste da 13)
```

## Ambiente cloud

L'ambiente "mtga-draft-support" consente solo `api.scryfall.com`, `data.scryfall.io`,
`www.17lands.com` e `data.17landscapes.com` (oltre ai gestori di pacchetti). La cartella `data/`
non è nel repository: in una sessione nuova va rigenerata con `add-set` e `update-data`.
