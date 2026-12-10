"""Canlı (PC tarafında hesaplanan) aydınlatma efektleri.

Her efekt, her tuş için (r, g, b, alfa) döndürür (0..1). Katmanlar motor
tarafından üst üste bindirilir. Parametre şemaları arayüzü otomatik üretir.
"""
from __future__ import annotations

import math
import random
import re

from .layout import KEYS

RGBA = tuple  # (r, g, b, a)
CLEAR = (0.0, 0.0, 0.0, 0.0)

_HEX = re.compile(r'^#?([0-9a-fA-F]{6})$')

PALETTES = {
    'rainbow': ['#ff0000', '#ff8800', '#ffee00', '#00ff00', '#00ddff', '#0044ff', '#aa00ff', '#ff00aa'],
    'ocean': ['#001a66', '#0066ff', '#00e5ff', '#7dffd8'],
    'sunset': ['#2b0a5c', '#b3128a', '#ff3d3d', '#ff9a1f', '#ffd84d'],
    'fire': ['#000000', '#5a0000', '#ff2200', '#ff8a00', '#ffe066'],
    'forest': ['#003311', '#0b8a2e', '#7dff3a', '#d4ff7a'],
    'neon': ['#ff00c8', '#7a00ff', '#00e1ff', '#00ff85'],
    'ice': ['#ffffff', '#9fdcff', '#3a7bff', '#12229d'],
    'candy': ['#ff5fa2', '#ffc75f', '#f9f871', '#7afcff', '#b28dff'],
}


def hex_rgb(h, default=(1.0, 1.0, 1.0)):
    m = _HEX.match(h) if isinstance(h, str) else None
    if not m:
        return default
    v = int(m.group(1), 16)
    return ((v >> 16) / 255.0, ((v >> 8) & 255) / 255.0, (v & 255) / 255.0)


def to_pal(stops):
    pal = [hex_rgb(s) for s in stops if isinstance(s, str) and _HEX.match(s)]
    return pal or [(1.0, 1.0, 1.0)]


def sample(pal, u, loop=True, hard=False):
    """Paletten renk örnekle. loop=True ise u dairesel (0..1) kabul edilir."""
    n = len(pal)
    if n == 1:
        return pal[0]
    if loop:
        f = (u % 1.0) * n
        i = int(f) % n
        if hard:
            return pal[i]
        j = (i + 1) % n
    else:
        f = min(max(u, 0.0), 1.0) * (n - 1)
        i = min(int(f), n - 2)
        if hard:
            return pal[min(int(f + 0.5), n - 1)]
        j = i + 1
    k = f - int(f) if loop else f - i
    a, b = pal[i], pal[j]
    return (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k)


# ---------------------------------------------------------------- gürültü
def _hash(ix, iy):
    n = (ix * 374761393 + iy * 668265263) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0


def noise(x, y):
    ix, iy = math.floor(x), math.floor(y)
    fx, fy = x - ix, y - iy
    fx = fx * fx * (3 - 2 * fx)
    fy = fy * fy * (3 - 2 * fy)
    a, b = _hash(ix, iy), _hash(ix + 1, iy)
    c, d = _hash(ix, iy + 1), _hash(ix + 1, iy + 1)
    return a + (b - a) * fx + (c - a) * fy + (a - b - c + d) * fx * fy


# ---------------------------------------------------------------- şema yardımcıları
def P_color(key, label, default):
    return {'key': key, 'label': label, 'type': 'color', 'default': default}


def P_palette(key, label, default):
    return {'key': key, 'label': label, 'type': 'palette', 'default': list(PALETTES[default])}


def P_range(key, label, lo, hi, step, default, unit=''):
    return {'key': key, 'label': label, 'type': 'range', 'min': lo, 'max': hi, 'step': step,
            'default': default, 'unit': unit}


def P_select(key, label, options, default):
    return {'key': key, 'label': label, 'type': 'select', 'options': options, 'default': default}


def P_bool(key, label, default):
    return {'key': key, 'label': label, 'type': 'bool', 'default': default}


W_UNITS = max(k.cx for k in KEYS) - min(k.cx for k in KEYS)
CENTER = (sum(k.cx for k in KEYS) / len(KEYS), sum(k.cy for k in KEYS) / len(KEYS))


class Effect:
    type = ''
    label = ''
    desc = ''
    params: list = []
    needs_keys = False      # tuş basışlarını izlemesi gerekir mi?
    animated = True

    def render(self, ctx, p) -> list:
        raise NotImplementedError


class Solid(Effect):
    type, label, desc = 'solid', 'Düz renk', 'Tüm tuşlar tek renk.'
    animated = False
    params = [P_color('color', 'Renk', '#00a2ff')]

    def render(self, ctx, p):
        r, g, b = hex_rgb(p['color'])
        return [(r, g, b, 1.0)] * len(ctx.keys)


class Paint(Effect):
    type, label, desc = 'paint', 'Tuş boyama', 'Her tuşa ayrı renk ver. Tuşları seçip boya.'
    animated = False
    params = [{'key': 'colors', 'label': 'Tuş renkleri', 'type': 'keymap', 'default': {}}]

    def render(self, ctx, p):
        cm = p['colors']
        out = []
        for k in ctx.keys:
            h = cm.get(str(k.idx))
            if h:
                r, g, b = hex_rgb(h)
                out.append((r, g, b, 1.0))
            else:
                out.append(CLEAR)
        return out


class Gradient(Effect):
    type, label, desc = 'gradient', 'Renk geçişi / dalga', 'Klavye boyunca akan çok renkli geçiş.'
    params = [
        P_palette('palette', 'Renkler', 'rainbow'),
        P_select('shape', 'Şekil', [['linear', 'Doğrusal'], ['radial', 'Merkezden dışa'], ['rows', 'Satır satır']], 'linear'),
        P_range('angle', 'Açı', 0, 360, 5, 0, '°'),
        P_range('size', 'Genişlik', 0.2, 4, 0.05, 1, '×'),
        P_range('speed', 'Hız', -2, 2, 0.05, 0.25, ''),
        P_bool('hard', 'Keskin geçiş', False),
    ]

    def render(self, ctx, p):
        pal = to_pal(p['palette'])
        size = max(0.05, p['size']) * W_UNITS
        shift = ctx.t * p['speed']
        hard = p['hard']
        shape = p['shape']
        out = []
        if shape == 'radial':
            cx0, cy0 = CENTER
            for k in ctx.keys:
                u = math.hypot(k.cx - cx0, (k.cy - cy0) * 1.6) / (size / 2) - shift
                out.append((*sample(pal, u, hard=hard), 1.0))
        elif shape == 'rows':
            for k in ctx.keys:
                u = k.row / 6.0 / max(0.05, p['size']) - shift
                out.append((*sample(pal, u, hard=hard), 1.0))
        else:
            a = math.radians(p['angle'])
            ca, sa = math.cos(a), math.sin(a)
            for k in ctx.keys:
                u = (k.cx * ca + k.cy * sa) / size - shift
                out.append((*sample(pal, u, hard=hard), 1.0))
        return out


class Cycle(Effect):
    type, label, desc = 'cycle', 'Renk döngüsü', 'Tüm klavye aynı anda renkler arasında yumuşakça döner.'
    params = [P_palette('palette', 'Renkler', 'rainbow'), P_range('speed', 'Hız', 0.01, 2, 0.01, 0.1, '')]

    def render(self, ctx, p):
        c = sample(to_pal(p['palette']), ctx.t * p['speed'])
        return [(*c, 1.0)] * len(ctx.keys)


class Breathe(Effect):
    type, label, desc = 'breathe', 'Nefes', 'Işık yavaşça yanıp söner; her nefeste renk değişebilir.'
    params = [P_palette('palette', 'Renkler', 'ocean'), P_range('speed', 'Hız', 0.05, 2, 0.05, 0.3, ''),
              P_range('floor', 'En düşük parlaklık', 0, 1, 0.05, 0.0, '')]

    def render(self, ctx, p):
        pal = to_pal(p['palette'])
        ph = ctx.t * p['speed']
        c = pal[int(ph) % len(pal)]
        a = p['floor'] + (1 - p['floor']) * (0.5 - 0.5 * math.cos(2 * math.pi * ph))
        return [(*c, a)] * len(ctx.keys)


class Reactive(Effect):
    type, label, desc = 'reactive', 'Tuşa tepki', 'Bastığın tuş parlar ve yavaşça söner.'
    needs_keys = True
    params = [P_palette('palette', 'Renkler', 'neon'),
              P_select('pick', 'Renk seçimi', [['random', 'Rastgele'], ['order', 'Sırayla'], ['position', 'Konuma göre']], 'order'),
              P_range('fade', 'Sönme süresi', 0.1, 4, 0.05, 0.8, ' sn'),
              P_range('spread', 'Yayılma', 0, 4, 0.25, 0, ' tuş')]

    def __init__(self):
        self.e = {}
        self.n = 0

    def render(self, ctx, p):
        pal = to_pal(p['palette'])
        for hit in ctx.hits:
            if p['pick'] == 'random':
                c = random.choice(pal)
            elif p['pick'] == 'position':
                c = sample(pal, hit.nx * 0.999, loop=False)
            else:
                c = pal[self.n % len(pal)]
                self.n += 1
            self.e[hit.idx] = [1.0, c]
            sp = p['spread']
            if sp > 0:
                for k in ctx.keys:
                    d = math.hypot(k.cx - hit.cx, k.cy - hit.cy)
                    if 0 < d <= sp:
                        v = 1 - d / (sp + 0.75)
                        if v > self.e.get(k.idx, [0])[0]:
                            self.e[k.idx] = [v, c]
        dec = ctx.dt / max(0.05, p['fade'])
        out = []
        for k in ctx.keys:
            s = self.e.get(k.idx)
            if not s:
                out.append(CLEAR)
                continue
            if k.idx in ctx.pressed and s[0] >= 0.99:
                pass  # basılı tutulurken sönmesin
            else:
                s[0] -= dec
            if s[0] <= 0:
                del self.e[k.idx]
                out.append(CLEAR)
            else:
                out.append((*s[1], s[0] ** 1.5))
        return out


class Ripple(Effect):
    type, label, desc = 'ripple', 'Halka dalgası', 'Basılan tuştan dışarı doğru yayılan halkalar.'
    needs_keys = True
    params = [P_palette('palette', 'Renkler', 'ocean'), P_range('speed', 'Hız', 2, 40, 1, 14, ' tuş/sn'),
              P_range('width', 'Halka kalınlığı', 0.5, 5, 0.25, 1.75, ' tuş'),
              P_range('reach', 'Menzil', 3, 25, 1, 14, ' tuş'),
              P_range('auto', 'Kendiliğinden halka', 0, 4, 0.1, 0, '/sn')]

    def __init__(self):
        self.rings = []
        self.n = 0

    def render(self, ctx, p):
        pal = to_pal(p['palette'])
        for hit in ctx.hits:
            self.rings.append((hit.cx, hit.cy, ctx.t, pal[self.n % len(pal)]))
            self.n += 1
        if p['auto'] > 0 and random.random() < p['auto'] * ctx.dt:
            k = random.choice(ctx.keys)
            self.rings.append((k.cx, k.cy, ctx.t, random.choice(pal)))
        reach, width, speed = p['reach'], max(0.1, p['width']), p['speed']
        self.rings = [r for r in self.rings if (ctx.t - r[2]) * speed < reach + width][-24:]
        if not self.rings:
            return [CLEAR] * len(ctx.keys)
        out = []
        for k in ctx.keys:
            best, col = 0.0, None
            for (x, y, t0, c) in self.rings:
                rad = (ctx.t - t0) * speed
                a = (1 - abs(math.hypot(k.cx - x, k.cy - y) - rad) / width) * (1 - rad / (reach + width))
                if a > best:
                    best, col = a, c
            out.append((*col, best) if col else CLEAR)
        return out


class Twinkle(Effect):
    type, label, desc = 'twinkle', 'Yıldızlar', 'Rastgele tuşlar parlayıp söner.'
    params = [P_palette('palette', 'Renkler', 'ice'), P_range('density', 'Yoğunluk', 1, 80, 1, 18, '/sn'),
              P_range('fade', 'Sönme süresi', 0.15, 4, 0.05, 1.2, ' sn')]

    def __init__(self):
        self.e = {}
        self.acc = 0.0

    def render(self, ctx, p):
        pal = to_pal(p['palette'])
        self.acc += p['density'] * ctx.dt
        while self.acc >= 1:
            self.acc -= 1
            k = random.choice(ctx.keys)
            self.e[k.idx] = [0.0, 1.0, random.choice(pal)]  # [yükselme, enerji, renk]
        dec = ctx.dt / max(0.05, p['fade'])
        out = []
        for k in ctx.keys:
            s = self.e.get(k.idx)
            if not s:
                out.append(CLEAR)
                continue
            if s[0] < 1:
                s[0] = min(1.0, s[0] + ctx.dt * 8)
                a = s[0]
            else:
                s[1] -= dec
                a = s[1]
            if a <= 0:
                del self.e[k.idx]
                out.append(CLEAR)
            else:
                out.append((*s[2], a * a))
        return out


class Rain(Effect):
    type, label, desc = 'rain', 'Yağmur', 'Yukarıdan aşağı süzülen damlalar.'
    params = [P_palette('palette', 'Renkler', 'ocean'), P_range('speed', 'Hız', 1, 20, 0.5, 7, ' satır/sn'),
              P_range('density', 'Yoğunluk', 0.5, 40, 0.5, 9, '/sn'), P_range('tail', 'Kuyruk', 0.5, 6, 0.25, 2.5, ' satır'),
              P_select('dir', 'Yön', [['down', 'Aşağı'], ['up', 'Yukarı'], ['right', 'Sağa'], ['left', 'Sola']], 'down')]

    def __init__(self):
        self.drops = []
        self.acc = 0.0

    def render(self, ctx, p):
        pal = to_pal(p['palette'])
        horiz = p['dir'] in ('left', 'right')
        span = W_UNITS + 1 if horiz else 6.5
        self.acc += p['density'] * ctx.dt
        while self.acc >= 1:
            self.acc -= 1
            k = random.choice(ctx.keys)
            self.drops.append([k.cy if horiz else k.cx, -0.5, random.choice(pal)])
        tail = max(0.1, p['tail'])
        for d in self.drops:
            d[1] += p['speed'] * ctx.dt
        self.drops = [d for d in self.drops if d[1] - tail < span][-80:]
        out = []
        rev = p['dir'] in ('up', 'left')
        for k in ctx.keys:
            lane, pos = (k.cy, k.cx) if horiz else (k.cx, k.cy)
            if rev:
                pos = span - 0.5 - pos
            best, col = 0.0, None
            for d in self.drops:
                if abs(lane - d[0]) < 0.55:
                    dy = d[1] - pos
                    if 0 <= dy <= tail:
                        a = 1 - dy / tail
                        if a > best:
                            best, col = a, d[2]
            out.append((*col, best) if col else CLEAR)
        return out


class Fire(Effect):
    type, label, desc = 'fire', 'Ateş', 'Alttan yükselen alevler.'
    params = [P_palette('palette', 'Renkler (soğuk → sıcak)', 'fire'), P_range('speed', 'Hız', 0.1, 4, 0.1, 1.2, ''),
              P_range('height', 'Alev yüksekliği', 0.3, 2.5, 0.05, 1.0, '')]

    def render(self, ctx, p):
        pal = to_pal(p['palette'])
        t = ctx.t * p['speed']
        out = []
        for k in ctx.keys:
            n = noise(k.cx * 0.55, k.cy * 0.8 + t * 2.2) * 0.65 + noise(k.cx * 1.3 + 7, k.cy * 1.7 + t * 3.4) * 0.35
            heat = (k.ny ** (1.0 / p['height'])) * 1.15 + (n - 0.5) * 1.1
            heat = min(max(heat, 0.0), 1.0)
            out.append((*sample(pal, heat, loop=False), 1.0))
        return out


class Plasma(Effect):
    type, label, desc = 'plasma', 'Plazma', 'Yavaşça kıvrılan renk bulutları.'
    params = [P_palette('palette', 'Renkler', 'neon'), P_range('speed', 'Hız', 0.05, 3, 0.05, 0.6, ''),
              P_range('scale', 'Ölçek', 0.1, 1.5, 0.05, 0.35, '')]

    def render(self, ctx, p):
        pal = to_pal(p['palette'])
        t, s = ctx.t * p['speed'], p['scale']
        out = []
        for k in ctx.keys:
            v = (math.sin(k.cx * s + t) + math.sin(k.cy * s * 1.7 - t * 0.7)
                 + math.sin((k.cx + k.cy) * s * 0.8 + t * 1.3)
                 + math.sin(math.hypot(k.cx - CENTER[0], k.cy - CENTER[1]) * s * 1.2 - t * 1.1))
            out.append((*sample(pal, v / 8 + 0.5 + t * 0.05), 1.0))
        return out


class Scanner(Effect):
    type, label, desc = 'scanner', 'Tarayıcı', 'Klavyeyi bir uçtan diğerine tarayan ışık çubuğu.'
    params = [P_palette('palette', 'Renkler', 'fire'), P_range('speed', 'Hız', 0.05, 3, 0.05, 0.5, ' tur/sn'),
              P_range('width', 'Genişlik', 0.5, 8, 0.25, 2.5, ' tuş'), P_bool('bounce', 'Gidip gel', True),
              P_bool('vertical', 'Dikey', False)]

    def render(self, ctx, p):
        pal = to_pal(p['palette'])
        ph = ctx.t * p['speed']
        if p['bounce']:
            u = 1 - abs((ph % 2.0) - 1)
        else:
            u = ph % 1.0
        c = sample(pal, ph * 0.5) if len(pal) > 1 else pal[0]
        w = max(0.1, p['width'])
        out = []
        if p['vertical']:
            pos = -1 + u * 8.5
            for k in ctx.keys:
                a = 1 - abs(k.cy - pos) / (w * 0.6)
                out.append((*c, a * a) if a > 0 else CLEAR)
        else:
            pos = -w + u * (W_UNITS + 2 * w + 1)
            for k in ctx.keys:
                a = 1 - abs(k.cx - pos) / w
                out.append((*c, a * a) if a > 0 else CLEAR)
        return out


EFFECTS = {e.type: e for e in (Solid, Paint, Gradient, Cycle, Breathe, Reactive, Ripple, Twinkle, Rain, Fire,
                               Plasma, Scanner)}


def clean_params(etype: str, raw) -> dict:
    """Parametreleri şemaya göre doğrula / varsayılanlarla tamamla."""
    raw = raw if isinstance(raw, dict) else {}
    out = {}
    for spec in EFFECTS[etype].params:
        key, typ, v = spec['key'], spec['type'], raw.get(spec['key'])
        d = spec['default']
        if typ == 'color':
            out[key] = v if isinstance(v, str) and _HEX.match(v) else d
        elif typ == 'palette':
            pal = [c for c in v if isinstance(c, str) and _HEX.match(c)][:12] if isinstance(v, list) else []
            out[key] = pal or list(d)
        elif typ == 'range':
            try:
                out[key] = min(max(float(v), spec['min']), spec['max'])
            except (TypeError, ValueError):
                out[key] = d
        elif typ == 'select':
            out[key] = v if v in [o[0] for o in spec['options']] else d
        elif typ == 'bool':
            out[key] = bool(v) if v is not None else d
        elif typ == 'keymap':
            out[key] = clean_keymap(v)
    return out


def clean_keymap(v) -> dict:
    valid = {str(k.idx) for k in KEYS}
    if not isinstance(v, dict):
        return {}
    return {str(k): c for k, c in v.items() if str(k) in valid and isinstance(c, str) and _HEX.match(c)}


def schema() -> list:
    return [{'type': e.type, 'label': e.label, 'desc': e.desc, 'params': e.params, 'needsKeys': e.needs_keys}
            for e in EFFECTS.values()]
