"""Pannello compatto sempre in primo piano (Windows).

Apre ``/panel`` in una finestra "app" di Edge (o Chrome): senza barra degli indirizzi, stretta, in alto a
destra. Poi la mette sempre in primo piano con le API di Windows (``SetWindowPos`` con ``HWND_TOPMOST``) e lo
ripete ogni pochi secondi finche' la finestra esiste, cosi' resta sopra Arena anche quando si clicca nel gioco.

Funziona solo se Arena e' in finestra o a schermo intero "senza bordi": sopra lo schermo intero esclusivo
Windows non mostra altre finestre. Il pannello non clicca e non scrive nulla in Arena.

Su macOS e Linux il pannello si apre nel browser predefinito, senza la funzione "sempre in primo piano".
"""

from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
from pathlib import Path

TITLE = "draftbot pannello"          # il <title> di panel.html: serve a ritrovare la finestra
WIDTH, HEIGHT = 420, 640
MARGIN = 24


def find_browser(env: dict[str, str] | None = None) -> Path | None:
    """Edge (presente su Windows 10/11) o, in alternativa, Chrome."""
    env = os.environ if env is None else env
    roots = [env.get(k) for k in ("PROGRAMFILES(X86)", "PROGRAMFILES", "LOCALAPPDATA")]
    rels = [Path("Microsoft/Edge/Application/msedge.exe"), Path("Google/Chrome/Application/chrome.exe")]
    for rel in rels:
        for root in roots:
            if root and (Path(root) / rel).is_file():
                return Path(root) / rel
    return None


def browser_args(exe: Path, url: str, profile: Path, screen_width: int | None) -> list[str]:
    """Riga di comando della finestra app. Un profilo separato fa partire una finestra nuova con la
    dimensione chiesta anche se il browser e' gia' aperto, e ne ricorda posizione e dimensione."""
    args = [str(exe), f"--app={url}", f"--window-size={WIDTH},{HEIGHT}", f"--user-data-dir={profile}",
            "--no-first-run", "--no-default-browser-check",
            # Arena a schermo intero copre tutto lo schermo: Edge/Chrome considerano il pannello "nascosto" e
            # smettono di ridisegnarlo (rilevamento delle finestre coperte), anche se e' sempre in primo piano.
            # Visto dal vivo il 2026-11-30: il pannello restava fermo finche' Arena era a schermo intero.
            "--disable-features=CalculateNativeWinOcclusion", "--disable-backgrounding-occluded-windows",
            "--disable-renderer-backgrounding", "--disable-background-timer-throttling"]
    if screen_width:
        args.append(f"--window-position={max(0, screen_width - WIDTH - MARGIN)},{MARGIN}")
    return args


def _user32():
    """user32 con i tipi degli argomenti dichiarati (gli handle sono puntatori a 64 bit)."""
    import ctypes
    from ctypes import wintypes
    u = ctypes.windll.user32
    u.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    u.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    u.IsWindowVisible.argtypes = [wintypes.HWND]
    u.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                               ctypes.c_int, wintypes.UINT]
    return u


def _win_find(title: str) -> list[int]:
    import ctypes
    from ctypes import wintypes
    user32 = _user32()
    found: list[int] = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(hwnd, _):
        n = user32.GetWindowTextLengthW(hwnd)
        if n and user32.IsWindowVisible(hwnd):
            buf = ctypes.create_unicode_buffer(n + 1)
            user32.GetWindowTextW(hwnd, buf, n + 1)
            if buf.value.startswith(title):
                found.append(hwnd)
        return True

    user32.EnumWindows(cb, 0)
    return found


def _win_topmost(hwnd: int) -> None:
    HWND_TOPMOST = -1
    SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE = 0x0001, 0x0002, 0x0010
    _user32().SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE)


def keep_on_top(title: str = TITLE, wait: float = 20.0, every: float = 2.0) -> None:
    """Aspetta che la finestra compaia, poi la tiene sempre in primo piano finche' non viene chiusa."""
    t0 = time.monotonic()
    seen = False
    while True:
        hwnds = _win_find(title)
        if hwnds:
            if not seen:
                print("pannello: sempre in primo piano", flush=True)
            seen = True
            for h in hwnds:
                _win_topmost(h)
        elif seen or time.monotonic() - t0 > wait:
            if not seen:
                print("pannello: finestra non trovata, non posso tenerla in primo piano "
                      "(in alternativa: PowerToys, Win+Ctrl+T)", flush=True)
            return
        time.sleep(every)


def open_panel(url: str, profile: Path, background: bool = True) -> bool:
    """Apre il pannello. True se e' una finestra app sempre in primo piano (Windows). Con
    ``background=False`` resta qui finche' la finestra e' aperta (comando ``panel``)."""
    if sys.platform != "win32":
        import webbrowser
        webbrowser.open(url)
        print(f"pannello: aperto nel browser ({url}); 'sempre in primo piano' c'e' solo su Windows", flush=True)
        return False
    exe = find_browser()
    if exe is None:
        import webbrowser
        webbrowser.open(url)
        print("pannello: Edge/Chrome non trovati, aperto nel browser predefinito "
              "(per tenerlo in primo piano: PowerToys, Win+Ctrl+T)", flush=True)
        return False
    import ctypes
    screen_w = ctypes.windll.user32.GetSystemMetrics(0)
    profile.mkdir(parents=True, exist_ok=True)
    subprocess.Popen(browser_args(exe, url, profile, screen_w))
    if background:
        threading.Thread(target=keep_on_top, daemon=True).start()
    else:
        keep_on_top()
    return True
