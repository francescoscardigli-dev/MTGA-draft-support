@echo off
rem draftbot - avvio con doppio clic (Windows). Vedi "Avvia draft.command" per macOS.
rem Dopo un aggiornamento dalla pagina, la nuova versione di questo script e' in "Avvia draft.bat.nuovo":
rem la riga seguente la mette al suo posto e la avvia (tutto su una riga: cmd la legge intera prima di eseguirla).
if exist "%~f0.nuovo" (move /y "%~f0.nuovo" "%~f0" >nul & "%~f0" %*)
cd /d "%~dp0"
where py >nul 2>nul && (set PY=py -3) || (set PY=python)
if not exist .venv\Scripts\python.exe (
  echo Prima installazione: creo l'ambiente Python in .venv ...
  %PY% -m venv .venv || (echo Serve Python 3.11 o successivo da https://www.python.org & pause & exit /b 1)
)
call .venv\Scripts\activate.bat
if not exist .venv\.draftbot-installato (
  echo Installo le dipendenze...
  echo Qualche minuto: qui sotto si vede l'avanzamento.
  python -m pip install --upgrade pip --log .venv\installazione.log
  python -m pip install -e ".[ui]" --progress-bar on --log .venv\installazione.log || (echo Installazione non riuscita: dettagli in .venv\installazione.log & pause & exit /b 1)
  echo ok> .venv\.draftbot-installato
)
echo.
echo Avvio draftbot: la pagina si apre nel browser (se non si apre: http://127.0.0.1:8765).
echo Scegli espansione e formato, premi Prepara, aspetta "Pronto", poi apri Arena e inizia il draft.
echo Si apre anche il pannello compatto, sempre in primo piano: tieni Arena in finestra o "senza bordi".
echo Per chiudere: Ctrl+C qui, oppure chiudi questa finestra.
rem codice 75: il server si e' aggiornato e chiede di essere rilanciato (pagina e pannello restano aperti)
set DRAFTBOT_LAUNCHER=1
set ARGS=--open --panel
:avvio
python -m draftbot ui %ARGS%
if %errorlevel%==75 (set ARGS=& echo Riavvio dopo l'aggiornamento... & goto avvio)
pause
