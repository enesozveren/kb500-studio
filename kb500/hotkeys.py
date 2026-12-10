"""Genel kısayol tuşları (Windows RegisterHotKey).

Klavyenin kendi Fn kısayolları klavyenin içinde işlenir ve bilgisayara hiç ulaşmaz; canlı
efektler sırasında ışıkları yazılım çizdiği için de etkisizdirler. Onların yerine bu
kısayollar aynı işi yazılım tarafında yapar. Tuş basışları dinlenmez: yalnızca aşağıdaki
beş birleşim Windows'a kaydedilir ve Windows basıldıklarını haber verir.
"""
from __future__ import annotations

import ctypes
import sys
import threading
from ctypes import wintypes

from .store import Store

MOD_ALT, MOD_CONTROL, MOD_NOREPEAT = 0x0001, 0x0002, 0x4000
WM_HOTKEY, WM_QUIT, WM_APP = 0x0312, 0x0012, 0x8000

# (id, sanal tuş, tekrar edebilir mi, etiket, açıklama)
BINDINGS = [
    (1, 0x22, False, 'Ctrl + Alt + Page Down', 'Sonraki profil'),
    (2, 0x21, False, 'Ctrl + Alt + Page Up', 'Önceki profil'),
    (3, 0x24, True, 'Ctrl + Alt + Home', 'Parlaklığı artır'),
    (4, 0x23, True, 'Ctrl + Alt + End', 'Parlaklığı azalt'),
    (5, 0x2D, False, 'Ctrl + Alt + Insert', 'Işıkları aç / kapat'),
]


def describe() -> list:
    return [{'keys': b[3], 'action': b[4]} for b in BINDINGS]


class Hotkeys(threading.Thread):
    def __init__(self, store: Store) -> None:
        super().__init__(daemon=True, name='kb500-hotkeys')
        self.store = store
        self.failed: list = []          # başka bir programın kullandığı birleşimler
        self.fired: dict = {}           # kısayol no -> kaç kez tetiklendi (tanılama)
        self._tid = 0
        self._ready = threading.Event()
        self._registered: set = set()
        self._want = None
        store.listeners.append(self._changed)

    def _changed(self) -> None:
        if self._tid and self.store.data['settings']['hotkeys'] != self._want:
            ctypes.windll.user32.PostThreadMessageW(self._tid, WM_APP, 0, 0)

    def stop(self) -> None:
        if self._tid:
            ctypes.windll.user32.PostThreadMessageW(self._tid, WM_QUIT, 0, 0)
            self.join(1)

    def _apply(self, user32) -> None:
        want = bool(self.store.data['settings']['hotkeys'])
        self._want = want
        for hid_ in list(self._registered):
            user32.UnregisterHotKey(None, hid_)
        self._registered.clear()
        self.failed = []
        if not want:
            return
        for hid_, vk, repeat, label, _ in BINDINGS:
            mods = MOD_CONTROL | MOD_ALT | (0 if repeat else MOD_NOREPEAT)
            if user32.RegisterHotKey(None, hid_, mods, vk):
                self._registered.add(hid_)
            else:
                self.failed.append(label)

    def _fire(self, hid_: int) -> None:
        s = self.store
        if hid_ == 1:
            s.cycle_profile(1)
        elif hid_ == 2:
            s.cycle_profile(-1)
        elif hid_ == 3:
            s.nudge_brightness(1)
        elif hid_ == 4:
            s.nudge_brightness(-1)
        elif hid_ == 5:
            s.toggle_power()

    def run(self) -> None:
        if sys.platform != 'win32':
            return
        user32 = ctypes.windll.user32
        msg = wintypes.MSG()
        user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)     # bu iş parçacığına ileti kuyruğu aç
        self._tid = ctypes.windll.kernel32.GetCurrentThreadId()
        self._apply(user32)
        self._ready.set()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == WM_HOTKEY:
                self.fired[int(msg.wParam)] = self.fired.get(int(msg.wParam), 0) + 1
                try:
                    self._fire(int(msg.wParam))
                except Exception:
                    pass
            elif msg.message == WM_APP:
                self._apply(user32)
        for hid_ in list(self._registered):
            user32.UnregisterHotKey(None, hid_)
        self._registered.clear()
