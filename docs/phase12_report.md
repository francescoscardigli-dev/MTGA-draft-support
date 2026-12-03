# Fase 12 — Avvio con doppio clic e preparazione guidata

Data: 2026-11-29. Richiesta dell'utente: un programma che si avvia, fa scegliere il draft (espansione e
formato), scarica i dati, prepara il motore e dice quando e' pronto; poi si apre Arena e si inizia il draft.

## Scelta

Un eseguibile macOS vero (`.app` con PyInstaller) si puo' compilare solo su un Mac, va firmato per non essere
bloccato da macOS e ricompilato a ogni aggiornamento. Concordato con l'utente: **avvio con doppio clic** su uno
script, con la stessa esperienza. L'`.app` resta possibile in futuro.

## Cosa c'e'

- **`Avvia draft.command`** (macOS) e **`Avvia draft.bat`** (Windows), nella radice del progetto:
  - cercano Python >= 3.11;
  - la prima volta creano `.venv` e installano `.[ui]`; reinstallano se `pyproject.toml` cambia, con l'output
    di pip in `.venv/installazione.log`;
  - avviano `python -m draftbot ui --open`, che apre il browser.
- **Schermata iniziale nella UI** ("Prepara il draft"):
  - si sceglie l'espansione (le config in `sets/`, oppure un codice nuovo) e il formato;
  - con "Prepara" il server esegue `add-set` (solo se le carte mancano), poi `update-data` del formato (se
    l'aggiornamento fallisce, usa i dati gia' presenti), poi carica il motore;
  - ogni riga stampata arriva alla pagina e alla fine compare **"Pronto: apri Arena e inizia il draft"**.
- **API:** `GET /api/setup`, `POST /api/prepare`; eventi WebSocket `setup` e `ready`.
- **Draft nel log diverso dalla scelta:** la scelta e' una preferenza, non un obbligo
  (`LiveSession.preferred`). Se il draft letto dal log e' di un altro set o formato, la pagina lo dice e usa
  quello del log.
- `ui` parte anche se il percorso di Player.log non e' noto: si puo' preparare, ma per seguire il draft serve
  `--log`.

## Prove

- Copia pulita del progetto (senza `data/` ne' `.venv`), avvio dello script: ambiente e dipendenze installati,
  server su.
- "Prepara" TRK Pick Two da zero: carte importate, dati scaricati, motore pronto in 27 s (qui; sul MacBook 2015
  servono alcuni minuti).
- Dopo "Pronto", il log reale del Pick Two dell'utente e' stato scritto a pezzi nel file seguito: draft
  trovato, consigli e mazzi proposti alla fine.
- Screenshot della schermata: corretto un errore trovato cosi' (dopo "Pronto" il riquadro si chiudeva e il
  messaggio non si vedeva).
- Test: `tests/test_ui.py` (preparazione fino a "ready", avviso se il draft nel log e' diverso); 109 test
  passano.

## Da provare sul Mac dell'utente

- Doppio clic sullo script: Gatekeeper (tasto destro > Apri la prima volta) e bit di esecuzione dopo lo ZIP
  (altrimenti `chmod +x`).
- Tempo di preparazione sul MacBook 2015.
