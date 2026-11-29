#!/bin/bash
# draftbot - avvio con doppio clic (macOS).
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

if [ ! -x .venv/bin/python ]; then
  echo "Prima installazione: creo l'ambiente Python in .venv ..."
  "$PY" -m venv .venv || { echo "Creazione dell'ambiente non riuscita."; pausa; exit 1; }
fi
# shellcheck disable=SC1091
source .venv/bin/activate

STAMP=.venv/.draftbot-installato
if [ ! -f "$STAMP" ] || [ pyproject.toml -nt "$STAMP" ]; then
  echo "Installo le dipendenze (solo la prima volta o dopo un aggiornamento)..."
  python -m pip install -q --upgrade pip > .venv/installazione.log 2>&1
  if python -m pip install -q -e ".[ui]" >> .venv/installazione.log 2>&1; then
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
python -m draftbot ui --open
pausa
