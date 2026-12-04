# Guida d'uso

Assistente locale per i draft di MTG Arena (Premier Draft e Pick Two Draft). Legge `Player.log` in
sola lettura, suggerisce i pick spiegando il punteggio e propone il mazzo finale. Non clicca nulla e
non modifica il client.

## 0. Il modo piu' semplice: doppio clic (Fase 12)

1. Installa Python 3.11 o successivo da python.org (su macOS poi doppio clic su `Install Certificates.command`
   nella cartella `/Applicazioni/Python 3.x`).
2. Scarica il codice (ZIP del branch) e decomprimilo, per esempio in `Documenti/MTGA-draft-support`.
3. Doppio clic su **`Avvia draft.command`** (macOS) o **`Avvia draft.bat`** (Windows). La prima volta macOS
   puo' bloccarlo perche' scaricato da Internet: tasto destro sul file > Apri > Apri. Se dice che non e'
   eseguibile, nel Terminale: `chmod +x ~/Documents/MTGA-draft-support/"Avvia draft.command"`.
4. La prima volta lo script crea l'ambiente Python e installa le dipendenze (qualche minuto), poi apre la
   pagina nel browser (se non si apre: http://127.0.0.1:8765).
5. Nella pagina scegli **espansione** e **formato** e premi **Prepara**: il tool importa le carte se mancano,
   aggiorna i dati 17Lands e prepara il motore, mostrando ogni passo. Quando compare **"Pronto"**, apri Arena
   e inizia il draft: i consigli arrivano da soli.
6. Per chiudere: Control+C nella finestra del Terminale, oppure chiudi la finestra.

Se nel log c'e' un draft diverso da quello scelto (per esempio Premier invece di Pick Two), la pagina lo dice e
carica il motore giusto.

Per aggiornare il tool **non copiare lo ZIP sopra la cartella con il Finder**: macOS puo' tenere entrambe le
versioni dei file ("pick_two 2.yaml") e mescolare codice vecchio e nuovo. Invece:
1. rinomina la cartella attuale (es. `MTGA-draft-support-vecchia`);
2. decomprimi lo ZIP nuovo e chiamalo `MTGA-draft-support`;
3. sposta dentro i dati gia' scaricati: `mv ~/Documents/MTGA-draft-support-vecchia/data ~/Documents/MTGA-draft-support/`;
4. doppio clic su `Avvia draft.command` (ricrea da solo l'ambiente Python), poi cancella la cartella vecchia.

## 1. Installazione a mano (alternativa)

Serve Python 3.11 o successivo.

```bash
git clone <repository> && cd MTGA-draft-support
pip install -e .[ui]
```

In Arena: **Opzioni > Account > "Detailed Logs (Plugin Support)"** attivo. Senza questa opzione i
messaggi del draft non vengono scritti nel log.

### Su macOS (provato su Monterey)

1. Installa Python (3.11 o successivo; provato fino al 3.14) da python.org, poi apri `/Applicazioni/Python 3.x/` e fai doppio clic su
   `Install Certificates.command`: senza i certificati i download da 17Lands e Scryfall falliscono.
2. Scarica il codice dalla pagina GitHub del repository, branch di lavoro, con "Code > Download ZIP",
   e decomprimilo, per esempio in `Documenti/MTGA-draft-support`.
3. Nel Terminale:
   ```bash
   cd ~/Documents/MTGA-draft-support
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -e ".[ui]"
   ```
   In ogni nuovo Terminale ripeti `cd` e `source .venv/bin/activate`.

**Aggiornare il tool.** Quando c'è un aggiornamento consigliato, all'avvio della UI compare un avviso in cima
alla pagina (e nel Terminale) con il motivo e il pulsante **Aggiorna ora**: scarica la nuova versione da GitHub,
sostituisce il codice e riavvia il server; la pagina si ricarica da sola. Non usarlo durante un draft.
La cartella `data` (database e download) e la `.venv` non vengono toccate; una copia del codice precedente
resta in `data/updates/`. Senza UI: `python -m draftbot update` (controlla) e
`python -m draftbot update --install` (installa). Se hai una versione senza questa funzione, riscarica lo
ZIP una volta a mano, sostituendo i file nella cartella e lasciando `data` e `.venv`.

Il primo avvio del motore per un set impiega circa 30 secondi, anche di più su un Mac lento, perché
prepara le cache; dopo ne bastano 2.

## 2. Preparare i dati di un set (una volta per set, poi ogni tanto)

```bash
python -m draftbot add-set TRK          # carte (Scryfall), ID Arena, config del set
python -m draftbot update-data TRK      # dataset pubblici 17Lands (game e draft data)
python -m draftbot tag-set TRK          # tag dei temi di sinergia (da rivedere a mano)
python -m draftbot status TRK           # cosa c'e' e cosa manca
```

`update-data` va rilanciato quando 17Lands aggiorna i dati (circa ogni settimana); riscarica solo i
file cambiati.

Sul PC con Arena installato si può usare anche il database delle carte del client, che è più
aggiornato per i set appena usciti:

```bash
python -m draftbot update-cards TRK --arena-db "C:\Program Files\Wizards of the Coast\MTGA\MTGA_Data\Downloads\Raw"
```

I modelli generici (`priors/*.yaml`: prior delle carte, valutatore di mazzo, wheel) sono già nel
repository e valgono per tutti i set.

## 3. Durante il draft

```bash
python -m draftbot ui                   # poi apri http://127.0.0.1:8765
```

Indica sempre set e formato (`--set TRK --format pick_two` o `--format premier`): così il motore si
carica **subito**, prima del draft. Al primo uso di un formato può volerci qualche minuto su un computer
lento, e Arena in Pick Two dà meno di un minuto per pick. Avvia quindi la UI qualche minuto prima di
entrare nel draft e aspetta nel Terminale la riga `motore pronto`. Il Terminale e la pagina dicono anche
quale log stanno seguendo (`seguo il log: ...`), se non lo trovano (`log non trovato: ...`) e quando
trovano il draft (`draft trovato: ...`). Senza `--log` la UI legge prima `Player-prev.log`: dopo un
riavvio di Arena trova anche il draft appena fatto.

### Pannello compatto sopra Arena (Windows)

Con `Avvia draft.bat` si apre anche un **pannello compatto**, una finestra stretta in alto a destra
**sempre in primo piano**, da tenere sopra Arena mentre fai i pick. A mano si apre con
`python -m draftbot ui --panel`, oppure con `python -m draftbot panel` se la UI è già avviata. Si può
aprire anche nel browser: http://127.0.0.1:8765/panel.

Ha tre schede:
- **Consigli**: le opzioni migliori, con il loro valore. A fine draft qui compaiono i mazzi proposti.
- **Busta**: tutte le carte della busta, con qualità, costo e probabilità che tornino.
- **Piano**: la coppia da costruire, gli archetipi probabili, i colori aperti e il pool.

Per cambiare scheda: clic sulle linguette, tasti **1 · 2 · 3** oppure frecce **◀ ▶**. I tasti
funzionano quando il pannello ha il focus. Il pannello si ricorda l'ultima scheda aperta.

- **Arena va tenuta in finestra o "senza bordi"**: sopra lo schermo intero esclusivo Windows non mostra
  altre finestre. In Arena: Opzioni > Grafica, disattiva lo schermo intero, oppure premi Alt+Invio.
- Provato dal vivo (2026-11-30): **con Arena in finestra il pannello funziona** (sopra Arena, posizione giusta).
  Con Arena a schermo intero il pannello restava visibile ma **non si aggiornava**: Edge smetteva di ridisegnarlo
  perché lo considerava coperto. Dalla versione successiva il pannello si apre con le opzioni che lo impediscono;
  se resta fermo lo stesso, gioca con Arena in finestra (Alt+Invio). Il numero del pick in alto nel pannello
  (es. "P1 p3") deve corrispondere a quello di Arena: se non cambia, il pannello è fermo.
- Il pannello usa una finestra "app" di Edge, o di Chrome se Edge manca. Se nessuno dei due c'è, si apre
  nel browser predefinito e per tenerlo sopra Arena serve PowerToys ("Always On Top", Win+Ctrl+T).
- Il pannello non clicca e non scrive nulla in Arena: i pick li fai tu.
- Su macOS e Linux si apre nel browser, senza la funzione "sempre in primo piano".
- La preparazione del draft e la revisione restano nella pagina completa (link in alto nel pannello).

### Senza browser

```bash
python -m draftbot live
```

Il percorso standard del log è:
- Windows: `%USERPROFILE%\AppData\LocalLow\Wizards Of The Coast\MTGA\Player.log`
- macOS: `~/Library/Logs/Wizards Of The Coast/MTGA/Player.log`

Se è altrove, usa `--log <percorso>`. Se il set o il formato non vengono riconosciuti dal nome
dell'evento, usa `--set TRK --format premier`.

### Come leggere i numeri

- **Qualità** di una carta: di quanti punti la sua win rate (quando è in mano, GIH WR) supera la
  media del set. È una stima bayesiana: con pochi dati resta vicina al prior, calcolato da come i
  giocatori scelgono la carta (ATA, ALSA) sui set precedenti.
- **Valore di un'opzione**: di quanti punti migliora la win rate attesa del mazzo finale, mediato
  sugli archetipi con la loro probabilità. Una carta che non entrerebbe nelle 23 finali vale circa 0.
- **Ritorno atteso**: valore atteso della carta migliore che tornerà dopo un giro del tavolo.
- **Archetipi probabili**: probabilità di finire in ogni coppia di colori, dato il pool.
- **Colori aperti**: per ogni colore, quanta offerta di carte giocabili arriva in più (verde) o in
  meno (rosso) del previsto, per pick. Il motore ne tiene conto: un colore aperto alza il valore
  atteso delle carte future in quel colore, in proporzione a quanto i dati 17Lands mostrano che il
  flusso continua (stessi vicini nella busta 3).
- In Pick Two le opzioni sono coppie.
- **Scelta dei forti**: le opzioni sono ordinate per probabilità che un giocatore forte le scelga (strato di
  imitazione, Fase 10), che combina il valore del motore con la popolarità della carta e i colori probabili.
- **Dai pick dei giocatori** (dicembre 2026, Fase 22): per ogni set il tool impara dai draft data 17Lands come i
  giocatori scelgono, con un piccolo modello: una preferenza per ogni carta e quanto ogni carta "va con" quelle
  gia' prese. Entra nella scelta dei forti (accordo con i forti circa +6 punti sui pick che contano) e sotto
  le opzioni compare "dai pick dei giocatori: con il tuo pool +1,20 (la alzano X, Y)". E' imitazione, non
  win rate: il valore del motore resta visibile e i colori decisi restano protetti. Lo stima **Prepara** (1-3
  minuti, solo quando i draft data cambiano; servono almeno 1.000 draft, altrimenti non c'e'). Le terre base non
  vengono piu' consigliate se c'e' un'alternativa. Dalla versione 4 il modello usa i 20.000 draft piu' recenti
  del set (prima quasi solo quelli dei primi giorni): in Premier circa +1 punto di accordo con i forti, in Pick
  Two nessuna differenza. Il primo Prepara dopo l'aggiornamento lo ristima.
- **Colori delle opzioni** (dicembre 2026): **verde** se la prima scelta dei forti e' anche la prima del motore
  (valore piu' alto); se no la scelta dei forti e' **arancio** e la prima del motore **blu**, con la scritta accanto
  al nome e gli stessi colori nella tabella della busta (in Pick Two una carta presente in entrambe le coppie e'
  verde). La prima del motore si mostra sempre, anche se lo strato la mette oltre la terza (diventa la quarta
  opzione). Sui due draft TRK di prova le due scelte coincidevano in 22 pick su 42 (Premier) e 13 su 21 (Pick Two),
  con differenze di valore di 0,00-0,12 punti quando non coincidevano.
- Le **terre doppie** nei propri colori valgono circa quanto una buona magia giocabile (Fase 10).
- **Connessioni** (Fase 11), sotto il nome delle carte della busta:
  - "payoff ...: N enabler nel pool": la carta rende di piu' con piu' enabler. E' un'informazione per te: nel
    punteggio del motore i payoff non entrano, perche' sui draft passati peggiorano i consigli (Fase 11);
  - "fa girare X": la carta e' un enabler di un payoff che hai gia';
  - "rende di piu' in BR": la carta va meglio in quella coppia di colori (misurato sul Premier dello stesso set;
    vale anche per il Pick Two). Questa parte e' nel punteggio.
- **Archetipi** (Fase 14): una carta rende diversamente secondo la coppia di colori (es. First Contact meglio in
  BG che in RG). Per TRK si misura dai draft data (quanto i giocatori di ogni coppia mettono in mazzo e prendono
  la carta), e conta sia nel valore sia nella "scelta dei forti". Sotto le carte: "rende di piu' in BG: ..." e
  "in RG (archetipo probabile) rende meno". Una bomba prevale comunque. Per vedere i numeri:
  `python -m draftbot draftfit TRK --card "First Contact"`. Il database scritto a mano e' in
  `sets/TRK.archetypes.yaml`.
- **Piano** (Fase 16), sopra gli archetipi: la coppia che stai costruendo e, per le 4 coppie migliori, il mazzo
  atteso rispetto a quella (punti di win rate), quanto e' aperta (offerta di carte di quella coppia in piu' o in meno
  del previsto, per pick) e quante carte del pool sono gia' utilizzabili. "Cambio plausibile" compare solo quando il
  motore vede una coppia migliore di oltre 0,2 punti; se una coppia e' piu' aperta ma non conviene, una riga dice
  perche'. Nota: cambiare dopo i primi pick in media rende poco; i segnali contano soprattutto se letti presto.
- **Colori decisi** (Fase 15): quando un archetipo e' almeno al 50% e il draft e' oltre il primo terzo, il tool non
  consiglia piu' carte popolari fuori colore se c'e' un'opzione nei tuoi colori che vale di piu' nel mazzo; nella
  spiegazione compare "prima perche' i colori sono decisi".
- **Interazione** (Fase 13): sotto le carte della busta "interazione (rimozione o contromagia)"; nel titolo del
  pool il numero di interazioni prese; nei mazzi proposti il numero, con un avviso sotto 5. Il costruttore di
  mazzi conta circa mezzo punto di win rate per ogni interazione e preferisce splashare rimozioni; il valore dei
  pick invece non cambia (sui draft passati peggiorerebbe i consigli: `docs/phase13_report.md`).
- **Incertezza** (dicembre 2026): accanto alla qualita' di ogni carta c'e' "±" (in punti, una deviazione standard)
  e sulla barra una banda chiara della stessa ampiezza; nei mazzi proposti la win rate attesa ha accanto "±" (solo
  l'incertezza delle qualita' delle carte). Due carte con qualita' che differiscono meno del loro "±" vanno lette
  come quasi pari. Se il set non ha ancora partite pubblicate da 17Lands (TRK a inizio dicembre 2026) un riquadro
  giallo lo dice: le qualita' vengono dal modello generico (±1,8 punti per carta in Premier, ±1,2 in Pick Two) e
  la win rate attesa dei mazzi non e' calibrata su quel set.
- Nei **mazzi proposti** compaiono le giocate da 2 mana, con un avviso sotto 6: sotto quella soglia i dati
  mostrano circa mezzo punto di win rate perso per ogni giocata mancante (`docs/curve_report.md`).

### Limiti da tenere a mente

- Nei primi pick il motore da solo si impegnava troppo presto sui colori (Fase 4); lo strato di
  imitazione lo corregge in buona parte (Fase 10).
- Le sinergie si vedono come temi, ma non sono nel punteggio (Fase 5).
- Per un set senza game data (TRK al 2026-11-27) la qualità viene dal solo prior: l'ordine tra le
  carte è affidabile, i valori assoluti meno.
- Lo splash costa circa 2-3 punti secondo i dati: il costruttore lo propone solo quando le carte lo
  ripagano (Fase 10).

## 4. Dopo il draft

```bash
python -m draftbot build TRK --format premier --log      # 2-3 mazzi dal pool dell'ultimo draft
python -m draftbot review                                # pick per pick contro il motore
```

Entrambi sono anche nella UI: il riquadro "Mazzi proposti" e la scheda "Revisione".

**Storico** (scheda "Storico" della pagina, oppure `python -m draftbot history`): per ogni draft il mazzo che hai
registrato in Arena con la sua win rate attesa (± incertezza), il migliore proposto dal motore e il risultato
(vittorie-sconfitte, "in corso" finche' l'evento non finisce). In alto, per set e formato: win rate reale nelle
partite contro quella attesa, e vittorie negli eventi finiti contro quelle attese (Premier: fino a 7 vittorie o 3
sconfitte; Pick Two: 4 o 2, dai dati 17Lands). Serve a vedere se le stime del tool tornano con i tuoi risultati.
- Lo storico si aggiorna da solo mentre la pagina e' aperta: tienila aperta anche mentre giochi le partite
  dell'evento, oppure lancia `history` dopo (legge `Player.log` e `Player-prev.log`).
- Arena riscrive il log a ogni avvio e tiene solo la sessione precedente: un draft giocato con il tool chiuso e
  Arena riavviato due volte non e' piu' leggibile.
- **Log di ogni draft salvato da solo** (dicembre 2026): a fine draft il tool salva una copia ripulita del log
  (solo le righe del draft e del corso, senza nome, email, ID e token: come `log-clean`) in
  `data\drafts\<data>_<SET>_<formato>_<draft>.log`, e la riscrive quando cambiano mazzo o risultati. Restano
  anche dopo che Arena ha riscritto `Player.log`: per rivedere un draft `python -m draftbot review --log
  data\drafts\<file>.log`; per mandarlo a Claude basta allegare il file. Con gli aggiornamenti la cartella
  `data` resta.
- Partite giocate da **iPhone**: Arena su iOS non scrive un log leggibile, quindi il tool non vede le partite.
  Nella scheda Storico, accanto al risultato, il pulsante **✎** permette di scriverlo a mano (vittorie, sconfitte,
  "finito"; l'evento risulta finito da solo a 7 vittorie o 3 sconfitte in Premier, 4 o 2 in Pick Two). Il draft
  resta nello storico anche se Arena ha riscritto `Player.log` piu' volte. Se poi il log del PC mostra un
  risultato piu' avanti (Arena ricarica l'evento quando la riapri sul PC), vale quello; "togli" cancella il
  risultato scritto a mano. Nel riepilogo in alto entrano solo i draft con il mazzo registrato in Arena sul PC.
- Con poche partite l'intervallo della win rate reale e' largo (con 10 partite circa ±30 punti): conta il
  confronto su molti draft.

## 5. Comandi utili

| Comando | A cosa serve |
|---|---|
| `stats TRK --format premier` | qualità delle carte, GIH WR, IWD, ATA, ALSA |
| `stats TRK --format premier --colors WU` | per archetipo |
| `recommend TRK --format premier --pack "A;B;C" --pool "D;E"` | consiglio da elenchi di carte |
| `cards TRK --name Picard -v` | cercare una carta |
| `history` | storico dei tuoi draft: mazzo, win rate attesa, risultato |
| `log-drafts` | draft trovati nel log, con controlli di coerenza |
| `log-clean <in> <out> --redact "<nome>"` | copia del log senza dati personali |
| `sample-check FRA --format premier` | accordo del motore con il campione fisso di draft di giocatori forti (300 draft, pochi minuti; `--drafts 1000` per tutti) |
| `sample-build FRA --format premier` | ricostruisce il campione dai dati 17Lands (serve `update-data`) |

## 6. Aggiungere un nuovo set

1. `python -m draftbot add-set <CODICE>`. Se `sets/<CODICE>.yaml` non esiste, lo crea:
   - set principale ed eventuali fogli bonus da Scryfall;
   - formati con draft data pubblici su 17Lands;
   - fonti degli ID Arena.

   Poi scarica le carte e mappa gli ID. Una config esistente non viene mai sovrascritta.
2. Controlla `python -m draftbot issues <CODICE>`. Le differenze di nome tra le fonti si risolvono
   in `name_aliases` nella config.
3. `python -m draftbot update-data <CODICE>`.
4. `python -m draftbot tag-set <CODICE>`, poi rivedi a mano `sets/<CODICE>.tags.yaml`.
5. Se ci sono game data: `python -m draftbot synergy <CODICE> --format <f>` e
   `python -m draftbot connections <CODICE>` (qualita' per coppia di colori e payoff/enabler, dal Premier).
   Senza game data `connections` usa le pendenze medie dei temi dei set precedenti
   (`priors/connections_prior.yaml`, rigenerabile con `connections FRA HOB MSH --fit-prior`): conviene
   rivedere a mano i payoff in `sets/<CODICE>.tags.yaml`, come fatto per TRK.
6. `python -m draftbot status <CODICE>` per controllare.

Nessun passo richiede di modificare il codice: tutto ciò che dipende dal set sta in
`sets/<CODICE>.yaml` e `sets/<CODICE>.tags.yaml`, e un test lo verifica. Il test di generalità
della Fase 9 lo ha fatto su due set mai visti prima (vedi `phase9_report.md`).

## 7. Aggiornare i modelli generici (facoltativo)

Quando escono set nuovi con game data si possono ristimare i modelli generici:

```bash
python -m draftbot fit-prior --format premier --sets FRA HOB MSH --half-life 7
python -m draftbot fit-deck-model --format premier --sets FRA HOB MSH --lambda-set FRA
python -m draftbot fit-extras FRA --format premier
```

E verificarli senza dati futuri:

```bash
python -m draftbot calibrate FRA --format premier --prior-sets HOB MSH
python -m draftbot backtest FRA --format premier --cutoff 2026-10-13 --prior-sets HOB MSH
python -m draftbot build-check FRA --format premier --cutoff 2026-10-13 --prior-sets HOB MSH
python -m draftbot check-extras FRA --format premier --cutoff 2026-10-13 --prior-sets HOB MSH
```

Modello dei pick per set e strato con il modello (Fase 22):

```bash
python -m draftbot fit-affinity TRK                 # lo fa anche Prepara
python -m draftbot fit-imitation FRA:2026-10-13 EOE:2025-08-14 --format premier --prior-sets FRA HOB MSH --affinity
python -m draftbot fit-imitation FRA:2026-10-13 OM1:2025-10-09 --format pick_two --prior-sets FRA HOB MSH --affinity
python -m draftbot sample-check FRA --format premier [--pick-model off]
```

## Dati e condizioni d'uso

- Dati di gioco: [17Lands](https://www.17lands.com), dataset pubblici, licenza CC BY 4.0. Il tool non
  usa le API riservate al sito.
- Dati delle carte: [Scryfall](https://scryfall.com).
- Wizards non ha preso una posizione esplicita sui tool di supporto al draft. Questo tool legge solo
  il log e non automatizza nulla: usalo consapevolmente.
