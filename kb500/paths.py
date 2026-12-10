"""Uygulama sabitleri ve yolları: hem kaynak koddan hem de kurulu .exe olarak çalışırken."""
from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = 'KB500 Studio'
VERSION = '1.2.0'
DEFAULT_PORT = 47500
FROZEN = bool(getattr(sys, 'frozen', False))
PKG = Path(__file__).resolve().parent
ROOT = PKG.parent
WEB = PKG / 'web'
RUN_KEY = r'Software\Microsoft\Windows\CurrentVersion\Run'
UNINSTALL_KEY = r'Software\Microsoft\Windows\CurrentVersion\Uninstall\KB500 Studio'
MARKER = 'kb500-install.json'      # kurulum klasörünü tanımak için (kaldırırken yanlış klasör silinmesin)


def data_dir() -> Path:
    """Profillerin durduğu klasör.

    Kurulu sürüm: %APPDATA%\\KB500 Studio (program güncellense de profiller kalır).
    Kaynak koddan: proje içindeki data\\ (Microsoft Store Python'u %APPDATA% yazımlarını
    gizli bir konuma yönlendirdiği için orası kullanılmıyor).
    """
    if FROZEN:
        d = Path(os.environ.get('APPDATA') or Path.home()) / APP_NAME
    else:
        d = ROOT / 'data'
    d.mkdir(parents=True, exist_ok=True)
    return d


def default_lang() -> str:
    """Windows arayüz dili Türkçe ise 'tr', değilse 'en'."""
    try:
        import ctypes
        return 'tr' if (ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF) == 0x1F else 'en'
    except Exception:
        return 'tr'


_instance_mutex = None


def single_instance() -> bool:
    """Arka plan hizmetinin tek kopyası olmamızı sağlar; başka bir kopya çalışıyorsa False."""
    global _instance_mutex
    if sys.platform != 'win32':
        return True
    import ctypes
    k32 = ctypes.WinDLL('kernel32', use_last_error=True)
    k32.CreateMutexW.restype = ctypes.c_void_p
    k32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
    handle = k32.CreateMutexW(None, False, 'Local\\KB500StudioService')
    if ctypes.get_last_error() == 183:      # ERROR_ALREADY_EXISTS
        if handle:
            k32.CloseHandle(ctypes.c_void_p(handle))
        return False
    _instance_mutex = handle                # süreç yaşadıkça tutulur
    return True


def launch_command(*args: str) -> list[str]:
    """Bu uygulamayı verilen argümanlarla yeniden başlatan komut."""
    if FROZEN:
        return [sys.executable, *args]
    exe = Path(sys.executable)
    pyw = exe.with_name('pythonw.exe')
    return [str(pyw if pyw.exists() else exe), str(ROOT / 'kb500_studio.pyw'), *args]


def command_line(*args: str) -> str:
    return ' '.join(f'"{a}"' if ' ' in a or '\\' in a else a for a in launch_command(*args))
