"""Profil ve ayarların doğrulanması + diske kaydı (paths.data_dir() içinde profiles.json)."""
from __future__ import annotations

import json
import os
import threading
import uuid
from pathlib import Path

from .effects import EFFECTS, PALETTES, _HEX, clean_keymap, clean_params
from .layout import BY_NAME, KEYS
from .paths import data_dir, default_lang

HW_MODES = [
    {'id': 0, 'name': 'Sabit', 'color': True, 'colorful': False, 'direction': False, 'speed': False},
    {'id': 1, 'name': 'Nefes', 'color': True, 'colorful': True, 'direction': False, 'speed': True},
    {'id': 2, 'name': 'Dalga', 'color': True, 'colorful': True, 'direction': True, 'speed': True},
    {'id': 3, 'name': 'Neon', 'color': True, 'colorful': True, 'direction': False, 'speed': True},
    {'id': 4, 'name': 'Radar', 'color': True, 'colorful': True, 'direction': True, 'speed': True},
    {'id': 5, 'name': 'Yılan', 'color': True, 'colorful': True, 'direction': False, 'speed': True},
    {'id': 6, 'name': 'Tuşa tepki', 'keys': True, 'color': True, 'colorful': True, 'direction': False, 'speed': True},
    {'id': 7, 'name': 'Aurora', 'keys': True, 'color': True, 'colorful': True, 'direction': False, 'speed': True},
    {'id': 8, 'name': 'Halka', 'keys': True, 'color': True, 'colorful': True, 'direction': False, 'speed': True},
    {'id': 9, 'name': 'Yıldızlar', 'color': True, 'colorful': True, 'direction': False, 'speed': True},
    {'id': 10, 'name': 'Özel (tuş başına)', 'color': False, 'colorful': False, 'direction': False, 'speed': False},
    {'id': 11, 'name': 'Çapraz', 'keys': True, 'color': True, 'colorful': True, 'direction': False, 'speed': True},
    {'id': 12, 'name': 'Hız tepkisi', 'keys': True, 'color': True, 'colorful': True, 'direction': False, 'speed': True},
]
BLENDS = ['normal', 'add', 'multiply', 'screen']
VALID_IDX = {k.idx for k in KEYS}


def _id() -> str:
    return uuid.uuid4().hex[:10]


def _num(v, lo, hi, default):
    try:
        return min(max(float(v), lo), hi)
    except (TypeError, ValueError):
        return default


def _text(v, default, limit=60):
    return v.strip()[:limit] if isinstance(v, str) and v.strip() else default


def clean_layer(raw) -> dict | None:
    if not isinstance(raw, dict) or raw.get('type') not in EFFECTS:
        return None
    etype = raw['type']
    keys = raw.get('keys')
    if isinstance(keys, list):
        keys = sorted({int(i) for i in keys if isinstance(i, (int, float)) and int(i) in VALID_IDX})
    else:
        keys = None
    return {
        'id': _text(raw.get('id'), _id(), 20),
        'name': _text(raw.get('name'), EFFECTS[etype].label),
        'type': etype,
        'enabled': bool(raw.get('enabled', True)),
        'opacity': _num(raw.get('opacity'), 0, 1, 1.0),
        'blend': raw.get('blend') if raw.get('blend') in BLENDS else 'normal',
        'keys': keys,
        'params': clean_params(etype, raw.get('params')),
    }


def clean_hw(raw) -> dict:
    raw = raw if isinstance(raw, dict) else {}
    color = raw.get('color')
    return {
        'mode': int(_num(raw.get('mode'), 0, 12, 2)),
        'brightness': int(_num(raw.get('brightness'), 0, 4, 4)),
        'speed': int(_num(raw.get('speed'), 0, 4, 2)),
        'color': color if isinstance(color, str) and _HEX.match(color) else '#00a2ff',
        'colorful': bool(raw.get('colorful', True)),
        'direction': int(_num(raw.get('direction'), 0, 3, 0)),
        'custom': clean_keymap(raw.get('custom')),
    }


def clean_profile(raw) -> dict | None:
    if not isinstance(raw, dict):
        return None
    layers = [l for l in (clean_layer(x) for x in (raw.get('layers') or [])[:24]) if l]
    return {
        'id': _text(raw.get('id'), _id(), 20),
        'name': _text(raw.get('name'), 'Profil'),
        'kind': 'hardware' if raw.get('kind') == 'hardware' else 'software',
        'enabled': bool(raw.get('enabled', True)),
        'brightness': _num(raw.get('brightness'), 0, 1, 1.0),
        'layers': layers,
        'hw': clean_hw(raw.get('hw')),
    }


def clean_store(raw) -> dict:
    raw = raw if isinstance(raw, dict) else {}
    profiles = [p for p in (clean_profile(x) for x in (raw.get('profiles') or [])[:60]) if p]
    if not profiles:
        profiles = default_profiles()
    ids = set()
    for p in profiles:
        while p['id'] in ids:
            p['id'] = _id()
        ids.add(p['id'])
    active = raw.get('active') if raw.get('active') in ids else profiles[0]['id']
    s = raw.get('settings') if isinstance(raw.get('settings'), dict) else {}
    return {
        'version': 1,
        'active': active,
        'settings': {
            'fps': int(_num(s.get('fps'), 10, 60, 30)),
            'onExit': s.get('onExit') if s.get('onExit') in ('hardware', 'keep') else 'hardware',
            'hotkeys': bool(s.get('hotkeys', True)),
            'lang': s.get('lang') if s.get('lang') in ('tr', 'en') else default_lang(),
        },
        'profiles': profiles,
    }


def _layer(etype, name=None, keys=None, opacity=1.0, blend='normal', **params) -> dict:
    return clean_layer({'type': etype, 'name': name, 'keys': keys, 'opacity': opacity, 'blend': blend,
                        'params': params})


def _idx(*names):
    return [BY_NAME[n].idx for n in names]


def default_profiles() -> list:
    wasd = _idx('W', 'A', 'S', 'D')
    arrows = _idx('Up', 'Down', 'Left', 'Right')
    return [clean_profile(p) for p in [
        {'name': 'Gökkuşağı dalgası', 'layers': [
            _layer('gradient', palette=PALETTES['rainbow'], speed=0.25, size=1.2, angle=15),
            _layer('reactive', 'Tuşa tepki (beyaz)', palette=['#ffffff'], fade=0.6, blend='add')]},
        {'name': 'Okyanus', 'layers': [
            _layer('plasma', palette=PALETTES['ocean'], speed=0.4, scale=0.3),
            _layer('ripple', palette=['#ffffff', '#7dffd8'], speed=16, blend='add')]},
        {'name': 'Ateş', 'layers': [_layer('fire')]},
        {'name': 'Yıldızlı gece', 'layers': [
            _layer('solid', 'Zemin', color='#05051e'),
            _layer('twinkle', palette=PALETTES['ice'], density=14, fade=1.4)]},
        {'name': 'Oyun (WASD)', 'layers': [
            _layer('solid', 'Zemin', color='#1a0033'),
            _layer('breathe', 'WASD + oklar', keys=wasd + arrows, palette=['#ff2a00'], speed=0.4, floor=0.45),
            _layer('reactive', palette=['#00e1ff'], fade=0.5, spread=1)]},
        {'name': 'Klavye hafızası: Dalga', 'kind': 'hardware',
         'hw': {'mode': 2, 'brightness': 4, 'speed': 2, 'colorful': True}},
    ]]


class Store:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or (data_dir() / 'profiles.json')
        self._lock = threading.Lock()
        self._timer: threading.Timer | None = None
        self.rev = 0                       # her değişiklikte artar; arayüz bununla eşitlenir
        self.listeners: list = []          # değişiklikten sonra çağrılır (tepsi menüsü, kısayollar)
        try:
            self.data = clean_store(json.loads(self.path.read_text('utf-8')))
        except (OSError, ValueError):
            self.data = clean_store({})

    def active_profile(self) -> dict:
        d = self.data
        for p in d['profiles']:
            if p['id'] == d['active']:
                return p
        return d['profiles'][0]

    def replace(self, raw) -> dict:
        data = clean_store(raw)
        with self._lock:
            self.data = data
            self.rev += 1
            if self._timer:
                self._timer.cancel()
            self._timer = threading.Timer(0.6, self.flush)
            self._timer.daemon = True
            self._timer.start()
        for fn in list(self.listeners):
            try:
                fn()
            except Exception:
                pass
        return data

    # ---- arayüz dışından (kısayol tuşu, tepsi menüsü) yapılan küçük değişiklikler
    def _edit(self, fn) -> None:
        data = json.loads(json.dumps(self.data))
        fn(data)
        self.replace(data)

    def set_active(self, pid: str) -> None:
        self._edit(lambda d: d.update(active=pid))

    def cycle_profile(self, step: int) -> str:
        def go(d):
            ids = [p['id'] for p in d['profiles']]
            i = ids.index(d['active']) if d['active'] in ids else 0
            d['active'] = ids[(i + step) % len(ids)]
        self._edit(go)
        return self.active_profile()['name']

    def toggle_power(self) -> bool:
        def go(d):
            for p in d['profiles']:
                if p['id'] == d['active']:
                    p['enabled'] = not p['enabled']
        self._edit(go)
        return self.active_profile()['enabled']

    def nudge_brightness(self, step: int) -> None:
        """Etkin profilin parlaklığını bir kademe artır/azalt (canlı: %10, klavye hafızası: 1/4)."""
        def go(d):
            for p in d['profiles']:
                if p['id'] != d['active']:
                    continue
                if p['kind'] == 'hardware':
                    p['hw']['brightness'] = min(max(p['hw']['brightness'] + step, 0), 4)
                else:
                    p['brightness'] = min(max(round(p['brightness'] * 10) + step, 0), 10) / 10
                p['enabled'] = True
        self._edit(go)

    def flush(self) -> None:
        with self._lock:
            data = self.data
            if self._timer:
                self._timer.cancel()
                self._timer = None
        tmp = self.path.with_suffix('.tmp')
        try:
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), 'utf-8')
            os.replace(tmp, self.path)
        except OSError:
            pass
