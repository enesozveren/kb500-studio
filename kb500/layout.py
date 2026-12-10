"""KB500 (88 tuş, ISO) fiziksel yerleşimi ve LED matrisi eşlemesi.

LED matrisi 6 satır x 22 sütundur; bir tuşun LED indeksi = satır * 22 + sütun.
Tablo: (satır, sütun, x, y, genişlik, yükseklik, HID kodu, ad)
"""
from __future__ import annotations

import ctypes
import sys
from dataclasses import dataclass

from .device import COLS

_RAW = [
    (0, 0, 10, 12, 25, 27, 41, 'Esc'), (0, 2, 82, 12, 25, 27, 58, 'F1'), (0, 3, 117, 12, 25, 27, 59, 'F2'),
    (0, 4, 153, 12, 25, 27, 60, 'F3'), (0, 5, 189, 12, 25, 27, 61, 'F4'), (0, 7, 243, 12, 25, 27, 62, 'F5'),
    (0, 8, 279, 12, 25, 27, 63, 'F6'), (0, 9, 314, 12, 25, 27, 64, 'F7'), (0, 10, 351, 12, 25, 27, 65, 'F8'),
    (0, 11, 405, 12, 25, 27, 66, 'F9'), (0, 12, 440, 12, 25, 27, 67, 'F10'), (0, 13, 476, 12, 25, 27, 68, 'F11'),
    (0, 14, 512, 12, 25, 27, 69, 'F12'), (0, 15, 556, 12, 25, 27, 70, 'PrtSc'), (0, 16, 592, 12, 25, 27, 71, 'ScrLk'),
    (0, 17, 628, 12, 25, 27, 72, 'Pause'),
    (1, 0, 10, 56, 25, 27, 53, 'Backquote'), (1, 1, 46, 56, 25, 27, 30, '1'), (1, 2, 82, 56, 25, 27, 31, '2'),
    (1, 3, 118, 56, 25, 27, 32, '3'), (1, 4, 154, 56, 25, 27, 33, '4'), (1, 5, 189, 56, 25, 27, 34, '5'),
    (1, 6, 225, 56, 25, 27, 35, '6'), (1, 7, 261, 56, 25, 27, 36, '7'), (1, 8, 297, 56, 25, 27, 37, '8'),
    (1, 9, 332, 56, 25, 27, 38, '9'), (1, 10, 369, 56, 25, 27, 39, '0'), (1, 11, 405, 56, 25, 27, 45, 'Minus'),
    (1, 12, 440, 56, 25, 27, 46, 'Equal'), (1, 14, 476, 56, 60, 27, 42, 'Backspace'),
    (1, 15, 556, 56, 25, 27, 73, 'Insert'), (1, 16, 592, 56, 25, 27, 74, 'Home'), (1, 17, 628, 56, 25, 27, 75, 'PageUp'),
    (2, 0, 10, 92, 44, 27, 43, 'Tab'), (2, 1, 65, 92, 25, 27, 20, 'Q'), (2, 2, 100, 92, 25, 27, 26, 'W'),
    (2, 3, 136, 92, 25, 27, 8, 'E'), (2, 4, 172, 92, 25, 27, 21, 'R'), (2, 5, 208, 92, 25, 27, 23, 'T'),
    (2, 6, 244, 92, 25, 27, 28, 'Y'), (2, 7, 279, 92, 25, 27, 24, 'U'), (2, 8, 315, 92, 25, 27, 12, 'I'),
    (2, 9, 350, 92, 25, 27, 18, 'O'), (2, 10, 387, 92, 25, 27, 19, 'P'), (2, 11, 422, 92, 25, 27, 47, 'BracketL'),
    (2, 12, 458, 92, 25, 27, 48, 'BracketR'), (2, 15, 556, 92, 25, 27, 76, 'Delete'), (2, 16, 592, 92, 25, 27, 77, 'End'),
    (2, 17, 628, 92, 25, 27, 78, 'PageDown'),
    (3, 0, 10, 127, 52, 27, 57, 'CapsLock'), (3, 2, 74, 127, 25, 27, 4, 'A'), (3, 3, 110, 127, 25, 27, 22, 'S'),
    (3, 4, 145, 127, 25, 27, 7, 'D'), (3, 5, 180, 127, 25, 27, 9, 'F'), (3, 6, 217, 127, 25, 27, 10, 'G'),
    (3, 7, 253, 127, 25, 27, 11, 'H'), (3, 8, 288, 127, 25, 27, 13, 'J'), (3, 9, 324, 127, 25, 27, 14, 'K'),
    (3, 10, 360, 127, 25, 27, 15, 'L'), (3, 11, 396, 127, 25, 27, 51, 'Semicolon'), (3, 12, 431, 127, 25, 27, 52, 'Quote'),
    (3, 13, 466, 127, 25, 27, 50, 'Hash'), (3, 14, 494, 92, 42, 62, 40, 'Enter'),
    (4, 0, 10, 163, 34, 27, 225, 'ShiftL'), (4, 1, 56, 163, 25, 27, 100, 'IsoBackslash'), (4, 2, 91, 163, 25, 27, 29, 'Z'),
    (4, 3, 127, 163, 25, 27, 27, 'X'), (4, 4, 163, 163, 25, 27, 6, 'C'), (4, 5, 199, 163, 25, 27, 25, 'V'),
    (4, 6, 235, 163, 25, 27, 5, 'B'), (4, 7, 271, 163, 25, 27, 17, 'N'), (4, 8, 305, 163, 25, 27, 16, 'M'),
    (4, 9, 341, 163, 25, 27, 54, 'Comma'), (4, 10, 377, 163, 25, 27, 55, 'Period'), (4, 11, 413, 163, 25, 27, 56, 'Slash'),
    (4, 14, 448, 163, 87, 27, 229, 'ShiftR'), (4, 16, 590, 163, 25, 27, 82, 'Up'),
    (5, 0, 10, 198, 34, 28, 224, 'CtrlL'), (5, 1, 56, 198, 34, 28, 227, 'WinL'), (5, 2, 101, 198, 34, 28, 226, 'AltL'),
    (5, 6, 144, 198, 213, 28, 44, 'Space'), (5, 10, 368, 198, 34, 28, 230, 'AltR'), (5, 11, 413, 198, 34, 28, -10, 'Fn'),
    (5, 12, 458, 198, 34, 28, 101, 'Menu'), (5, 13, 502, 198, 34, 28, 228, 'CtrlR'), (5, 15, 554, 198, 25, 27, 80, 'Left'),
    (5, 16, 591, 198, 25, 27, 81, 'Down'), (5, 17, 625, 198, 25, 27, 79, 'Right'),
]

PITCH = 36.0  # bir tuş aralığı (çizim birimi)

# HID kodu -> PS/2 set-1 tarama kodu (karakter tuşları; etiket ve basılma takibi için)
_SCAN = {53: 0x29, 45: 0x0C, 46: 0x0D, 47: 0x1A, 48: 0x1B, 50: 0x2B, 51: 0x27, 52: 0x28, 54: 0x33, 55: 0x34,
         56: 0x35, 100: 0x56, 44: 0x39, 43: 0x0F, 42: 0x0E, 40: 0x1C, 41: 0x01, 57: 0x3A}
_SCAN.update({4 + i: sc for i, sc in enumerate(
    [0x1E, 0x30, 0x2E, 0x20, 0x12, 0x21, 0x22, 0x23, 0x17, 0x24, 0x25, 0x26, 0x32,
     0x31, 0x18, 0x19, 0x10, 0x13, 0x1F, 0x14, 0x16, 0x2F, 0x11, 0x2D, 0x15, 0x2C])})
_SCAN.update({30 + i: 0x02 + i for i in range(10)})

# Düzenden bağımsız tuşlar: HID kodu -> Windows sanal tuş kodu
_VK = {41: 0x1B, 43: 0x09, 42: 0x08, 40: 0x0D, 44: 0x20, 57: 0x14, 70: 0x2C, 71: 0x91, 72: 0x13, 73: 0x2D,
       74: 0x24, 75: 0x21, 76: 0x2E, 77: 0x23, 78: 0x22, 79: 0x27, 80: 0x25, 81: 0x28, 82: 0x26, 101: 0x5D,
       224: 0xA2, 225: 0xA0, 226: 0xA4, 227: 0x5B, 228: 0xA3, 229: 0xA1, 230: 0xA5}
_VK.update({58 + i: 0x70 + i for i in range(12)})

_LABELS = {'Esc': 'Esc', 'PrtSc': 'PrtSc', 'ScrLk': 'ScrLk', 'Pause': 'Pause', 'Backspace': '⌫', 'Insert': 'Ins',
           'Home': 'Home', 'PageUp': 'PgUp', 'Tab': 'Tab', 'Delete': 'Del', 'End': 'End', 'PageDown': 'PgDn',
           'CapsLock': 'Caps', 'Enter': '⏎', 'ShiftL': 'Shift', 'ShiftR': 'Shift', 'CtrlL': 'Ctrl', 'CtrlR': 'Ctrl',
           'WinL': 'Win', 'AltL': 'Alt', 'AltR': 'AltGr', 'Space': '', 'Fn': 'Fn', 'Menu': '☰',
           'Up': '↑', 'Down': '↓', 'Left': '←', 'Right': '→',
           'Backquote': '"', 'Minus': '*', 'Equal': '-', 'BracketL': 'Ğ', 'BracketR': 'Ü', 'Semicolon': 'Ş',
           'Quote': 'İ', 'Hash': ',', 'IsoBackslash': '<', 'Comma': 'Ö', 'Period': 'Ç', 'Slash': '.'}

GROUPS = {
    'wasd': ['W', 'A', 'S', 'D'],
    'arrows': ['Up', 'Down', 'Left', 'Right'],
    'frow': ['F%d' % i for i in range(1, 13)],
    'numbers': list('1234567890'),
    'letters': list('QWERTYUIOPASDFGHJKLZXCVBNM') + ['BracketL', 'BracketR', 'Semicolon', 'Quote', 'Comma', 'Period'],
    'mods': ['Esc', 'Tab', 'CapsLock', 'ShiftL', 'ShiftR', 'CtrlL', 'CtrlR', 'WinL', 'AltL', 'AltR', 'Fn', 'Menu',
             'Backspace', 'Enter', 'Space'],
    'nav': ['PrtSc', 'ScrLk', 'Pause', 'Insert', 'Home', 'PageUp', 'Delete', 'End', 'PageDown'],
}


@dataclass
class Key:
    idx: int            # LED matris indeksi (0..131)
    row: int
    col: int
    x: float
    y: float
    w: float
    h: float
    hid: int
    name: str
    label: str = ''
    vk: int = 0         # basılma takibi için sanal tuş kodu (0 = izlenemez)
    cx: float = 0.0     # merkez, tuş birimi cinsinden
    cy: float = 0.0
    nx: float = 0.0     # merkez, 0..1 normalleştirilmiş
    ny: float = 0.0


def _build() -> list[Key]:
    keys = [Key(r * COLS + c, r, c, x, y, w, h, hid, name) for r, c, x, y, w, h, hid, name in _RAW]
    user32 = None
    if sys.platform == 'win32':
        try:
            user32 = ctypes.windll.user32
        except Exception:
            user32 = None
    for k in keys:
        k.cx = (k.x + k.w / 2) / PITCH
        k.cy = (k.y + k.h / 2) / PITCH
        k.label = _LABELS.get(k.name, k.name)
        if k.hid in _VK:
            k.vk = _VK[k.hid]
        elif k.hid in _SCAN and user32 is not None:
            vk = user32.MapVirtualKeyW(_SCAN[k.hid], 1)  # tarama kodu -> VK (etkin düzene göre)
            k.vk = vk
            if vk and k.name not in ('Space', 'Tab', 'Backspace', 'Enter', 'Esc', 'CapsLock'):
                ch = user32.MapVirtualKeyW(vk, 2) & 0xFFFF  # VK -> karakter
                if ch > 32:
                    c = chr(ch)
                    k.label = {'i': 'İ', 'ı': 'I'}.get(c, c.upper())
    xs = [k.cx for k in keys]
    ys = [k.cy for k in keys]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    for k in keys:
        k.nx = (k.cx - x0) / (x1 - x0)
        k.ny = (k.cy - y0) / (y1 - y0)
    return keys


KEYS: list[Key] = _build()
BY_NAME = {k.name: k for k in KEYS}
WIDTH = 663
HEIGHT = 238


def to_json() -> dict:
    return {
        'width': WIDTH, 'height': HEIGHT,
        'keys': [{'idx': k.idx, 'x': k.x, 'y': k.y, 'w': k.w, 'h': k.h, 'name': k.name, 'label': k.label}
                 for k in KEYS],
        'groups': {g: [BY_NAME[n].idx for n in names] for g, names in GROUPS.items()},
    }
