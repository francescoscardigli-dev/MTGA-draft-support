# Contesto per Claude Code (una pagina; dettagli in `docs/storia.md` e nei report di fase)

Assistente locale (Python 3.11+) per i draft di MTG Arena: legge `Player.log`, suggerisce i pick spiegando il
punteggio, propone il mazzo finale. Formati: Premier Draft e Pick Two Draft. Set in uso dall'utente: TRK (Pick Two)
e FRA (Premier). Verifiche statistiche: FRA; prior da FRA, HOB, MSH; generalita' su EOE (Premier) e OM1 (Pick Two).
Documenti: `docs/plan.md`, `docs/phase0_report.md` ... `docs/phase22_report.md`, guida d'uso `docs/guida.md`,
archivio delle note e storia dei draft dell'utente `docs/storia.md`.

## Regole di lavoro (dell'utente)

- In italiano. Fase per fase: test, esempio di output, poi **fermarsi per l'approvazione** (salvo mandato esplicito).
- Se un dato o una fonte non c'e', dirlo. Dire sempre quanto e' grande un effetto misurato (con intervallo).
- Nessun dato specifico di un set nel codice (un test lo controlla): `sets/*.yaml`, `formats/*.yaml`, `priors/`.
- Una modifica entra nel punteggio solo se le verifiche senza dati futuri non peggiorano: backtest FRA, strato di
  imitazione FRA/EOE/OM1, campione fisso (`sample-check`). Solo UI/informazione: basta la richiesta dell'utente.
- Solo dati pubblici 17Lands (CC BY 4.0): indice `https://www.17lands.com/api/public_datasets`, file su
  `data.17landscapes.com`. **Mai** `/api/card_data`, `/card_ratings/data`, `/color_ratings/data`.
- Mai committare un `Player.log` grezzo (`log-clean`). Nessun ID di modello nei commit.
- `main` e' il canale di aggiornamento dell'utente: solo via PR che l'utente unisce (spesso da iPhone). Per farle
  arrivare: alzare `version` in `update.json` (con `date` e `notes`). Branch di lavoro: quello della sessione.

## Stato (2026-12-23): `main` = versione 6 (PR della versione 7 aperta); aggiornamento 2 -> 3 riuscito su Windows

- **Pick**: valore atteso sul mazzo finale proiettato (qualita' bayesiane da GIH WR con prior ATA/ALSA; per TRK,
  ora anche con game data, senza decadimento), wheel, flusso dei colori per colore e coppia, segnali.
- **Strato di imitazione** (ordina le opzioni per "scelta dei forti"): 13 variabili, l'ultima e' il **modello dei
  pick del set** (Fase 22c: preferenza per carta + affinita' con il pool, vettori da 12, numpy, stimato da Prepara su
  max 20.000 draft, `data/affinity/<SET>_<fmt>.npz`; coefficienti `priors/<fmt>_imitation_affinity.yaml`; per
  spegnerlo togliere quei due yaml). Rete di sicurezza sui colori decisi; terre base in fondo.
- **Costruttore di mazzi** (valutatore del set se c'e', media con il comune; versione 7): fixing, splash, drop a due, interazione, morso/lotta (+0,13 per creatura), penalita'
  copie leggendarie; alternative quasi equivalenti sotto i mazzi.
- **UI** (FastAPI, `Avvia draft.bat`): pagina completa + pannello compatto sempre in primo piano. Colori nei
  consigli: verde = forti e motore d'accordo; arancio = forti, blu = prima del motore (mostrata sempre). Riga "dai
  pick dei giocatori". Incertezza (± per carta e mazzo). Storico dei draft con risultato scrivibile a mano (✎).
  **Log ripulito di ogni draft salvato da solo** in `data/drafts/`. Aggiornamento con finestra di avanzamento.
- Spenti per scelta (peggiorano le verifiche): interazione al pick, payoff/enabler e sinergie nel punteggio,
  bonus per pick speculativi, qualita' dalle sole partite dei forti.
- Numeri di riferimento, campione fisso (top-1 con i forti, Premier / Pick Two; versione 6): FRA 62,5 / 48,5%, HOB 67,2 /
  53,6%, MSH 63,4 / 47,5%, EOE 65,9% (senza modello dei pick: 58,7 / 44,1, 63,0 / 47,5, 59,7 / 43,6, 64,3).
- Tempi di Prepara sul PC dell'utente: TRK Pick Two 21 s; FRA Premier circa 3 min (download + 94 s lettura + 64 s
  stima), solo quando 17Lands ripubblica. Per l'utente vanno bene.

## Da fare quando riprendiamo (in ordine)

1. Draft TRK Premier del 2026-12-19 rivisto (`docs/storia.md`): chiedere il risultato e se ha giocato La'An al
   posto di Death Is Irrelevant. Poi chiedere all'utente il log del prossimo draft: ora e' in `data\drafts\<data>_<SET>_<fmt>_<id>.log` (gia'
   ripulito). Revisione con `review --log`; contare nei pick divergenti quante volte ha seguito arancio/blu; sue
   impressioni sui colori e sulla riga "dai pick dei giocatori" (nel pannello compatto c'e', puo' essere lunga).
2. **Da verificare su log reale**: che Arena riscriva il corso con vittorie/sconfitte dopo le partite (anche giocate
   da iPhone, quando riapre Arena sul PC). Se no, resta il risultato a mano nello Storico.
3. Pannello compatto con Arena **a schermo intero**: flag anti-occlusione mai provati dal vivo (in finestra va bene).
4. **TRK game data pubblicati il 2026-12-08** (partite dal 2026-11-10 al 2026-12-05: Premier 194.362, Pick Two
   72.485). Il Premier TRK esiste solo come `PremierDraftCombined` (PremierDraft + ContenderDraft, 3%): il tool lo
   usa tenendo le righe PremierDraft (`Dataset.source_event`, versione 5). **Versione 6** (2026-12-09, decisioni
   dell'utente; dettagli in `docs/trk_coefficienti.md`): TRK senza decadimento (`half_life` in `sets/TRK.yaml`);
   strato di imitazione ristimato con TRK (FRA+EOE+TRK / FRA+OM1+TRK, taglio TRK 2026-11-24); valutatore del
   mazzo ristimato su FRA+HOB+MSH+TRK. Campione fisso invariato (entro 0,2 punti). Restano: `connections TRK`,
   confronto col bilancio TRK dell'utente (circa 2-6 contro attese 62-67%), splash Pick Two della Fase 19.
5. **Valutatore del mazzo per set** (versione 7, 2026-12-23): `priors/premier_deck_TRK.yaml`, coefficienti =
   0,5 TRK + 0,5 comune (`set_weight`), **solo nel costruttore del mazzo finale** (`enginecli.builder_model`); al
   pick peggiorava (top-1 -2,25 punti). Verifiche in `docs/curve_report.md`. Da decidere: Pick Two TRK (gli splash
   calano dal 20% al 12%). Da ristimare (`fit-deck-model --format premier --sets TRK --for-set`) se 17Lands
   ripubblica TRK.
6. Costruttore: tra le "quasi equivalenti" compaiono scambi con delta positivo (ricerca locale non ottimale).
7. Proposte in attesa: creature presto nel valutatore (l'utente ha perso con UB lento contro aggro); consiglio sul
   mulligan dai game data; database del client Arena su Windows. Idea dell'utente: Contender/Qualifier non sono nei
   dati pubblici; il Traditional Draft (Bo3) si', come aggiunta ai pick (da misurare, non per le qualita').
8. Minori: payoff/enabler solo nel costruttore; tag dei temi (cimitero, token); rarita' delle carte ospiti.

## Utente

- Windows, Arena da Steam; tool in una cartella propria, avvio `Avvia draft.bat` (pagina + pannello), aggiornamenti
  dal pulsante "Aggiorna ora" (la cartella `data/` resta). Log: `%USERPROFILE%\AppData\LocalLow\Wizards Of The
  Coast\MTGA\Player.log`. Costruisce i mazzi dal PC, gioca spesso le partite da iPhone (log non leggibile).
- Draft: TRK Pick Two circa 2-6 in partite; FRA Premier 10-9 (5-3, 3-3, 2-3), in linea con le attese 57-63%.
  Dettagli pick per pick in `docs/storia.md`.

## Note tecniche

- `format_for(fmt, set)` per i set con buste diverse (`format_overrides`). Premier: 8 giocatori, wheel al pick 9;
  Pick Two: 4 giocatori, 2 carte per pick, coppie.
- Aggiornamento (`draftbot/updater.py`): confronta `update.json` con `main`; dopo l'installazione il server esce
  con codice 75 e lo script di avvio lo rilancia; script di avvio cambiati arrivano come `<nome>.nuovo`.
- `update-data` riscarica se cambia la data dell'indice o la firma del file (Last-Modified, dimensione).
- Cache non versionate in `data/`: `affinity/` (`_campione` per sample-check, `_verifica_<taglio>` per le verifiche,
  `.pochi.json` sotto 1.000 draft), `imitation/*_v22.pkl`, `draftfit/`, `signal_baseline_*_v16.json`, `drafts/`.
- Ambiente cloud: rete solo verso Scryfall e 17Lands (+ gestori di pacchetti). `data/` va rigenerata: `add-set` e
  `update-data` per FRA, HOB, MSH, TRK (EOE, OM1 solo per ristimare lo strato): circa 30 minuti.

## Comandi

```bash
pip install -e .[dev,ui]
python -m pytest                                   # 207 test
python -m draftbot add-set TRK && python -m draftbot update-data TRK
python -m draftbot ui                              # oppure recommend / review --log FILE / history
python -m draftbot fit-affinity TRK --format pick_two [--force]
python -m draftbot sample-check FRA --format premier [--pick-model campione|off]
python -m draftbot backtest FRA --format premier --cutoff 2026-10-13 --prior-sets HOB MSH
python -m draftbot fit-imitation FRA:2026-10-13 EOE:2025-08-14 --format premier --prior-sets FRA HOB MSH --affinity
python -m draftbot fit-imitation FRA:2026-10-13 OM1:2025-10-09 --format pick_two --prior-sets FRA HOB MSH --affinity
python -m draftbot.engine.affinitycheck FRA premier 2026-10-13 HOB MSH
python -m draftbot.engine.latecheck FRA premier 2026-10-13 HOB MSH
```
