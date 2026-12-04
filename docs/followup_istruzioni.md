# Istruzioni per la sessione che realizza le proposte della revisione (2026-12-04)

Una revisione indipendente del progetto (`docs/review_report.md`) ha trovato problemi e proposto miglioramenti.
Il tuo compito è realizzarli e misurarli. Dopo di te un'altra sessione verificherà tutto il lavoro: scrivi ogni
cosa in modo che si possa ricontrollare senza rifare i calcoli.

L'utente ha aggiunto una richiesta: **non usare la prima settimana di un set per calibrare il tool**, perché i
giocatori stanno ancora imparando il set. Va realizzata come opzione e misurata nei punti 6, 7 e 8. La decisione
di accenderla si prende dopo la verifica.

Leggi prima `CLAUDE.md` e `docs/review_report.md` (sezioni 2 e 4). Fai tutti i punti di fila, senza fermarti per
l'approvazione tra un punto e l'altro: l'utente approva alla fine, dopo la verifica. Fermati prima solo se serve
una decisione dell'utente.

## Regole

- Il branch di questa sessione contiene già il lavoro della revisione (merge di `claude/jolly-franklin-rp6zzz`).
  Commit e push solo su questo branch. Non toccare `main`, non aprire pull request, non cambiare `update.json`.
- Il punteggio predefinito non cambia: quello che lo cambierebbe va dietro un'opzione spenta. Alla fine `priors/`
  deve essere identica a quella di partenza; i coefficienti candidati vanno in `docs/candidati/`.
- Ogni correzione ha un test che fallisce prima e passa dopo. `python -m pytest` deve passare a ogni commit. Un
  commit per punto.
- Solo dati pubblici 17Lands (CC BY 4.0). Mai `/api/card_data`, `/card_ratings/data`, `/color_ratings/data`.
  Nessun codice di set in `draftbot/`. Mai log di Arena grezzi nel repository.
- Ogni numero va dato con set, formato, taglio, numero di draft e di pick, e intervallo appaiato sui draft
  (`paired_ci` in `draftbot/engine/backtest.py`). Tagli e set dei prior come in `CLAUDE.md`. Quello che non
  misuri, scrivi che non l'hai misurato.
- Le cache in `data/affinity/` e `data/imitation/` hanno chiavi incomplete. Finché il punto 2b non è fatto,
  cancellale prima di ogni misura che dipende da codice cambiato.
- I calcoli lunghi vanno in background, con Monitor per aspettare; quelli indipendenti in parallelo.

## 1. Preparazione

`pip install -e .[dev,ui]`. Poi, in background, `add-set` e `update-data` per FRA, HOB, MSH, TRK, EOE, OM1
(30-40 minuti, vedi `CLAUDE.md`, "Ambiente cloud"). Intanto fai i punti 2 e 3, che non hanno bisogno dei dati.

## 2. Correzioni che non cambiano il punteggio (report, sezione 2)

a) **B13**: una sola funzione per la progressione del draft, usata in tutti i punti elencati nel report.
   - Test: su un log di `tests/fixtures`, Premier e Pick Two, la progressione dal vivo (`LiveSession`) e quella
     della stima coincidono a ogni pick.
   - Quando ci sono i dati: `backtest FRA --format premier --cutoff 2026-10-13 --prior-sets HOB MSH` deve dare
     esattamente gli stessi numeri prima e dopo.

b) **B3**: chiavi complete per le cache delle verifiche (`imitationcheck`, `affinitycheck`, `imitationfit`
   `_verifica_`, `_campione`).
   - Le chiavi contengono: set dei prior, numeri di draft, hash dei draft esclusi, versione del codice.
   - Il nome della cache del modello dal vivo (`data/affinity/<SET>_<fmt>.npz`) non cambia.
   - Test: con altri set dei prior il file di cache cambia.

c) **B14**: `sample-check` con intervallo appaiato tra due configurazioni (per esempio `--pick-model campione`
   contro `off`), calcolato dai `per_draft` che restituisce già.

d) **B12**: alla riconnessione del WebSocket, pagina e pannello chiedono lo stato attuale.
   - Test come `tests/test_ui.py` (node su un DOM finto).

e) **B7**: `LogTailer` legge byte e li decodifica con un decoder UTF-8 incrementale.
   - Test con un carattere multibyte diviso tra due letture.

## 3. Aggiornamento: file tolti dal repository (M5b)

Oggi un file tolto dal repository fuori da `draftbot/` resta dall'utente: per esempio, togliere
`priors/*_imitation_affinity.yaml` non spegne il modello dei pick. L'installazione la fa il codice vecchio, quindi
la soluzione deve funzionare già dalla prima versione che la contiene.

- In `update.json`, un elenco facoltativo `"removed"` di percorsi relativi.
- All'avvio del server (cioè con il codice nuovo) e alla fine di `install`, i file elencati si spostano in
  `data/updates/removed-<data>/`, senza cancellarli.
- Si rifiutano:
  - percorsi assoluti o con `..`;
  - percorsi fuori dalla cartella del tool, dentro `data/` o nelle cartelle protette;
  - le cartelle.
- L'operazione si può ripetere senza effetti. Un errore non ferma l'avvio.

Un test per ognuno di questi casi. In `CLAUDE.md` (Note tecniche) aggiungi la regola: chi toglie un file dal
repository lo aggiunge a `"removed"`.

## 4. Pool a metà nel modello dei pick (A1)

`affinity.read_picks` usa le colonne `pool_`, che per OM1 e MSH Pick Two hanno solo la prima carta di ogni turno.
Usa la stessa ricostruzione di `backtest.rebuild_pools`, con un test.

Controllo:
- per tutti i Premier e per TRK, FRA e HOB Pick Two i pool sono già completi, quindi `fit-affinity --force` deve
  dare modelli identici prima e dopo;
- per OM1 e MSH Pick Two invece i modelli cambiano.

## 5. Costruttore: alternative con delta positivo (M2)

Gli script della revisione sono in `scripts/revisione/`. Con `alt_variants.py` (FRA Premier, 120 draft):

- conta quante delle 211 alternative positive hanno in panchina una carta di splash che la ricerca non prova
  (oltre le prime `MAX_SPLASH`, o con `q < SPLASH_MIN_Q`);
- aggiungi la variante "stesse candidate": la ricerca prova tutte le carte di splash permesse, sempre al massimo
  `MAX_SPLASH` nel mazzo;
- per la variante misura le alternative positive rimaste e `build-check FRA --cutoff 2026-10-13` contro il
  codice attuale.

Nel codice la variante va solo dietro un'opzione spenta.

## 6. Campione del modello dei pick e prima settimana (M1)

Oltre circa 26.000 draft, `read_picks` tiene quasi solo quelli dei primi giorni, perché i file 17Lands sono in
ordine di data. Per FRA Premier, il 94% dei draft usati è della prima settimana.

Aggiungi due opzioni indipendenti, con i valori di oggi come predefiniti.

**Campionamento:**
- `primi`: com'è oggi;
- `caso`: uniforme sui draft della finestra;
- `recenti`: i più recenti della finestra. Nelle verifiche con taglio vuol dire i più recenti PRIMA del taglio:
  mai un draft dopo.

**Giorni iniziali esclusi:**
- oggi 0; la proposta dell'utente è 7;
- il primo giorno è quello in cui il set compare nei dati 17Lands, il più presto tra i formati;
- se dopo l'esclusione restano meno di `MIN_DRAFTS` draft, si usano anche i primi giorni e Prepara lo scrive (in un
  set appena uscito altrimenti non ci sarebbero dati).

Entrambe le opzioni entrano nella chiave delle cache delle verifiche. Con i valori predefiniti la cache del modello
dal vivo non cambia nome.

**Conteggi.** Per ogni set e formato scrivi:
- il giorno di inizio;
- i draft totali;
- i draft nella prima settimana.

Per TRK scrivi anche quanti draft restano senza la prima settimana.

**Misure.** Su ogni set e formato con più di 26.000 draft, quattro configurazioni:
1. `primi`;
2. `caso`;
3. `recenti`;
4. `caso` senza la prima settimana.

Per ogni configurazione:
- `python -m draftbot.engine.affinitycheck <SET> <fmt> <taglio> <set dei prior>`: top-1 su tutti i pick e sui
  pick che contano, con differenze appaiate contro `primi`;
- `sample-check` con il modello `_campione` stimato con quella configurazione. Il campione fisso parte già dalla
  terza settimana.

**Riferimento della revisione** (FRA Premier, taglio 2026-10-13, 300 draft, pick che contano, contro `primi`;
script `scripts/revisione/affinity_bias_effect.py`):
- `caso`: +0,44 [+0,11, +0,80];
- `recenti`: +1,00 [+0,53, +1,52].

## 7. Qualità delle carte senza la prima settimana

Stessa opzione (giorni iniziali esclusi, predefinito 0) nel calcolo della qualità delle carte, dai game data e dai
draft data. Lo stesso ripiego del punto 6 quando i dati che restano non bastano.

Misura:
- `backtest FRA --format premier` e `--format pick_two`, `--cutoff 2026-10-13 --prior-sets HOB MSH`, con 0 e con 7
  giorni esclusi: top-1 e valore perso, appaiati sugli stessi draft. Se il tempo lo permette, ripeti con un taglio
  due settimane dopo.
- TRK con i dati di oggi:
  - correlazione tra le qualità con e senza la prima settimana;
  - differenza media in punti;
  - partite e draft che restano.

## 8. Strato di imitazione ristimato (proposta 1)

Dopo i punti 4, 6 e 7, esegui `fit-imitation FRA:2026-10-13 OM1:2025-10-09 --format pick_two --prior-sets FRA HOB
MSH --affinity` in due versioni:
- (a) pool corretti, tutto il resto come oggi;
- (b) pool corretti più le scelte migliori dei punti 6 e 7. Se togliere la prima settimana non peggiora, toglila
  anche dai draft di stima dello strato.

Per i coefficienti attuali, per (a) e per (b) misura:
- `sample-check` FRA, HOB e MSH Pick Two, appaiato contro gli attuali;
- TRK Pick Two fuori campione, come nella Fase 22c (`docs/phase22_report.md`).

Se i punti 6 o 7 cambiano qualcosa anche per il Premier, rifai lo stesso per il Premier: `fit-imitation
FRA:2026-10-13 EOE:2025-08-14 --format premier --prior-sets FRA HOB MSH --affinity`.

Durante le misure puoi mettere i candidati in `priors/`. Alla fine rimetti i file di partenza e salva i candidati
in `docs/candidati/`.

## 9. Facoltativi, solo se resta tempo

- **B6** (draft ripresi): solo se nelle fixture c'è un messaggio con il pool del corso a draft in corso.
  Altrimenti scrivi quale log servirebbe.
- **B8**: build deduplicate come multiinsieme, non come insieme di nomi.
- **B5** (copie nel bonus di wheel): cambia il punteggio, quindi va dietro un'opzione spenta, con backtest FRA
  Premier e Pick Two.

## Consegna

- `docs/review_followup.md`. Per ogni punto:
  - cosa hai fatto, file e test;
  - comandi esatti;
  - tabelle prima/dopo con intervalli appaiati;
  - cosa resta aperto e cosa non hai misurato.

  Aggiungi una sezione "Prima settimana" con le misure dei punti 6-8 e una raccomandazione chiara: sì o no, e
  dove (modello dei pick, qualità, strato).
- I risultati per draft delle misure dei punti 5-8 in `docs/candidati/esiti/` (CSV piccoli), per poterli
  ricontrollare.
- Push sul branch della sessione. Alla fine fermati e scrivi all'utente:
  - il nome del branch e i commit;
  - una tabella riassuntiva delle misure;
  - cosa proponi di accendere, senza accenderlo.
