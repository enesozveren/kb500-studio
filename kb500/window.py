"""Uygulama penceresi: yerel arayüzü tarayıcı yerine kendi penceresinde gösterir.

Pencere ayrı bir süreçte çalışır; kapatılınca belleği boşalır, arka plandaki ışık motoru
(tepsi simgesi) çalışmaya devam eder. Windows'un yerleşik WebView2 bileşenini kullanır,
bulunamazsa arayüz varsayılan tarayıcıda açılır.
"""
from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import urllib.request
import webbrowser
from pathlib import Path

from .paths import APP_NAME, FROZEN, WEB, launch_command

_MUTEX = 'Local\\KB500StudioWindow'
_mutex_handle = None


def service_alive(port: int) -> bool:
    try:
        with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/ping', timeout=1.5) as r:
            return r.read(64).startswith(b'{"app": "kb500"')
    except Exception:
        return False


def spawn_window(port: int) -> None:
    """Pencereyi ayrı süreçte aç (zaten açıksa öne getirir)."""
    try:
        if sys.platform == 'win32':     # açılan pencere öne gelebilsin (tepsi simgesine tıklanınca)
            ctypes.windll.user32.AllowSetForegroundWindow(-1)
        flags = 0x00000008 | 0x08000000 if sys.platform == 'win32' else 0   # DETACHED_PROCESS | CREATE_NO_WINDOW
        subprocess.Popen(launch_command('--window', '--port', str(port)), close_fds=True, creationflags=flags)
    except OSError:
        webbrowser.open(f'http://127.0.0.1:{port}/')


def _focus_existing() -> bool:
    """Başka bir pencere süreci varsa onu öne getir."""
    global _mutex_handle
    if sys.platform != 'win32':
        return False
    k32, u32 = ctypes.WinDLL('kernel32', use_last_error=True), ctypes.windll.user32
    k32.CreateMutexW.restype = ctypes.c_void_p
    k32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
    _mutex_handle = k32.CreateMutexW(None, False, _MUTEX)
    if ctypes.get_last_error() != 183:      # ERROR_ALREADY_EXISTS
        return False
    u32.FindWindowW.restype = ctypes.c_void_p
    hwnd = u32.FindWindowW(None, APP_NAME)
    if hwnd:
        hwnd = ctypes.c_void_p(hwnd)
        if u32.IsIconic(hwnd):
            u32.ShowWindow(hwnd, 9)    # SW_RESTORE
        u32.SetForegroundWindow(hwnd)
    return True


class _Api:
    """Sayfadaki JavaScript'in çağırabildiği tek şey: pencereyi kapatmak."""

    def __init__(self) -> None:
        self._window = None

    def close(self) -> None:
        if self._window is not None:
            self._window.destroy()


def run_window(port: int) -> None:
    url = f'http://127.0.0.1:{port}/'
    if _focus_existing():
        return
    try:
        import webview
    except Exception:
        webbrowser.open(url)
        return
    api = _Api()
    try:
        webview.settings['ALLOW_DOWNLOADS'] = True          # profil yedeğini kaydedebilmek için
        webview.settings['OPEN_EXTERNAL_LINKS_IN_BROWSER'] = True
        win = webview.create_window(APP_NAME, url, js_api=api, width=1240, height=940, min_size=(920, 620),
                                    background_color='#0a0a0b', text_select=False)
        api._window = win
        kw = {}
        if FROZEN:
            base = os.environ.get('LOCALAPPDATA') or os.environ.get('APPDATA')
            if base:
                kw['storage_path'] = str(Path(base) / APP_NAME / 'webview')
        else:
            ico = WEB / 'icon.ico'
            if ico.exists():
                kw['icon'] = str(ico)
        webview.start(**kw)
    except Exception:
        webbrowser.open(url)
