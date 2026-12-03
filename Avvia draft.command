#!/bin/bash
# draftbot - avvio con doppio clic (macOS).
# Dopo un aggiornamento dalla pagina, la nuova versione di questo script e' in "Avvia draft.command.nuovo": la si
# mette al suo posto e la si avvia (un solo comando composto: bash lo legge intero prima di eseguirlo).
if [ -f "$0.nuovo" ]; then mv -f "$0.nuovo" "$0" && chmod +x "$0" && exec "$0" "$@"; fi
# La prima volta crea l'ambiente Python e installa le dipendenze; poi apre la pagina nel browser, dove si
# sceglie espansione e formato. Per chiudere: Control+C in questa finestra, oppure chiudi la finestra.
cd "$(dirname "$0")" || exit 1

pausa() { read -r -n 1 -p "Premi un tasto per chiudere..."; echo; }

PY=""
for c in python3.14 python3.13 python3.12 python3.11 python3; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)'; then
    PY="$c"; break
  fi
done
if [ -z "$PY" ]; then
  echo "Serve Python 3.11 o successivo: installalo da https://www.python.org (poi, nella cartella"
  echo "/Applicazioni/Python 3.x, doppio clic su 'Install Certificates.command')."
  pausa; exit 1
fi

# l'ambiente Python funziona solo nella cartella dove e' stato creato: se la cartella e' stata spostata o
# rinominata (o l'ambiente e' rotto) lo si ricrea
VPY=.venv/bin/python
if [ -d .venv ] && ! "$VPY" -c 'import sys, pathlib; sys.exit(0 if pathlib.Path(sys.prefix).resolve() == pathlib.Path(".venv").resolve() else 1)' >/dev/null 2>&1; then
  echo "L'ambiente Python non corrisponde a questa cartella (spostata o rinominata?): lo ricreo..."
  rm -rf .venv
fi
if [ ! -x "$VPY" ]; then
  echo "Prima installazione: creo l'ambiente Python in .venv ..."
  "$PY" -m venv .venv || { echo "Creazione dell'ambiente non riuscita."; pausa; exit 1; }
fi

STAMP=.venv/.draftbot-installato
# reinstalla se manca il segno, se pyproject.toml e' cambiato o se draftbot non viene da questa cartella
if [ ! -f "$STAMP" ] || [ pyproject.toml -nt "$STAMP" ] || \
   ! "$VPY" -I -c 'import sys, pathlib, draftbot; sys.exit(0 if pathlib.Path(draftbot.__file__).resolve().parent.parent == pathlib.Path(".").resolve() else 1)' >/dev/null 2>&1; then
  echo "Installo le dipendenze (solo la prima volta o dopo un aggiornamento)..."
  "$VPY" -m pip install -q --upgrade pip > .venv/installazione.log 2>&1
  if "$VPY" -m pip install -q -e ".[ui]" >> .venv/installazione.log 2>&1; then
    touch "$STAMP"
  else
    tail -n 20 .venv/installazione.log
    echo "Installazione delle dipendenze non riuscita: controlla la connessione e riprova."
    echo "(dettagli in .venv/installazione.log)"
    pausa; exit 1
  fi
fi

echo ""
echo "Avvio draftbot: la pagina si apre nel browser (se non si apre: http://127.0.0.1:8765)."
echo "Scegli espansione e formato, premi Prepara, aspetta 'Pronto', poi apri Arena e inizia il draft."
echo "Per chiudere draftbot: Control+C qui (non Cmd+C), oppure chiudi questa finestra."
echo ""
# codice 75: il server si e' aggiornato e chiede di essere rilanciato (la pagina resta aperta e si ricarica)
export DRAFTBOT_LAUNCHER=1
ARGS=(--open)
while true; do
  "$VPY" -m draftbot ui "${ARGS[@]}"
  [ $? -eq 75 ] || break
  echo "Riavvio dopo l'aggiornamento..."
  ARGS=()
done
pausa
