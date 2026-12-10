"""Kurulu sürümü kaldırır:  "KB500 Studio.exe" --uninstall [--silent]

Yalnızca kurulum programının oluşturduğu şeyleri siler: program klasörü (içinde kurulum
işareti varsa), kısayollar, Windows açılış kaydı ve "Programlar" listesindeki satır.
Profiller (%APPDATA%\\KB500 Studio) yalnızca kullanıcı isterse silinir.
"""
from __future__ import annotations

import ctypes
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
import winreg
from pathlib import Path

from .paths import APP_NAME, DEFAULT_PORT, FROZEN, MARKER, RUN_KEY, UNINSTALL_KEY

MB_YESNO, MB_ICONQUESTION, MB_ICONINFO, MB_DEFBUTTON2, IDYES = 0x04, 0x20, 0x40, 0x100, 6
NO_WINDOW = 0x08000000


def _box(text: str, flags: int) -> int:
    return ctypes.windll.user32.MessageBoxW(None, text, f'{APP_NAME} — Kaldır', flags)


def stop_running(port: int = DEFAULT_PORT, exclude_pid: int | None = None) -> None:
    """Çalışan hizmeti düzgünce kapat, kalan pencere süreçlerini sonlandır."""
    try:
        req = urllib.request.Request(f'http://127.0.0.1:{port}/api/quit', data=b'{}', method='POST',
                                     headers={'X-KB500': '1', 'Content-Type': 'application/json'})
        urllib.request.urlopen(req, timeout=2).read()
        time.sleep(2.0)
    except Exception:
        pass
    cmd = ['taskkill', '/F', '/IM', f'{APP_NAME}.exe']
    if exclude_pid:
        cmd += ['/FI', f'PID ne {exclude_pid}']
    try:
        subprocess.run(cmd, capture_output=True, creationflags=NO_WINDOW, timeout=15)
        time.sleep(0.5)
    except Exception:
        pass


def shortcut_paths() -> list[Path]:
    out = []
    appdata = os.environ.get('APPDATA')
    if appdata:
        out.append(Path(appdata) / 'Microsoft' / 'Windows' / 'Start Menu' / 'Programs' / f'{APP_NAME}.lnk')
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r'Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders') as k:
            desk = os.path.expandvars(winreg.QueryValueEx(k, 'Desktop')[0])
            out.append(Path(desk) / f'{APP_NAME}.lnk')
    except OSError:
        pass
    return out


def remove_registration() -> None:
    for p in shortcut_paths():
        try:
            p.unlink()
        except OSError:
            pass
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, APP_NAME)
    except OSError:
        pass
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY)
    except OSError:
        pass


def uninstall(silent: bool = False) -> None:
    if not FROZEN:
        if not silent:
            _box('Bu komut yalnızca kurulu sürümde çalışır.', MB_ICONINFO)
        return
    app_dir = Path(sys.executable).resolve().parent
    marker = app_dir / MARKER
    remove_data = False
    if not silent:
        if _box(f'{APP_NAME} bu bilgisayardan kaldırılsın mı?', MB_YESNO | MB_ICONQUESTION) != IDYES:
            return
        remove_data = _box('Kaydettiğin profiller de silinsin mi?\n\n"Hayır" dersen profiller kalır; '
                           'yeniden kurduğunda geri gelir.', MB_YESNO | MB_ICONQUESTION | MB_DEFBUTTON2) == IDYES
    stop_running(exclude_pid=os.getpid())
    remove_registration()
    if remove_data:
        for base in (os.environ.get('APPDATA'), os.environ.get('LOCALAPPDATA')):
            d = Path(base) / APP_NAME if base else None
            if d and d.is_dir() and d != app_dir and not (d / MARKER).exists():
                shutil.rmtree(d, ignore_errors=True)
    else:
        local = os.environ.get('LOCALAPPDATA')
        if local:   # tarayıcı bileşeninin önbelleği; profil değil
            shutil.rmtree(Path(local) / APP_NAME / 'webview', ignore_errors=True)
    if not silent:
        _box(f'{APP_NAME} kaldırıldı.', MB_ICONINFO)
    # Çalışan .exe kendini silemez: klasörü, bu süreç kapandıktan sonra ayrı bir komut siler.
    # Güvenlik: yalnızca kurulum işaretini taşıyan klasör silinir.
    if marker.is_file():
        try:
            json.loads(marker.read_text('utf-8'))
            # tek dize olarak verilir: cmd, /c sonrasındaki ilk ve son tırnağı kendisi atar
            script = f'cmd /d /c "ping -n 4 127.0.0.1 >nul & rmdir /s /q "{app_dir}""'
            subprocess.Popen(script, cwd=os.environ.get('TEMP') or 'C:\\',
                             creationflags=NO_WINDOW | 0x00000200, close_fds=True)
        except (OSError, ValueError):
            pass
