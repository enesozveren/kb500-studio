"""Çizim motoru: etkin profili kare kare hesaplar ve klavyeye gönderir."""
from __future__ import annotations

import ctypes
import sys
import threading
import time

from .device import KB500, LED_COUNT, DeviceError
from .effects import EFFECTS, PALETTES, hex_rgb, sample, to_pal
from .layout import KEYS
from .store import Store


class Ctx:
    __slots__ = ('t', 'dt', 'keys', 'pressed', 'hits')


class Engine(threading.Thread):
    def __init__(self, store: Store, device: KB500 | None = None) -> None:
        super().__init__(daemon=True, name='kb500-engine')
        self.store = store
        self.dev = device or KB500()
        self.running = True
        self.frame = bytes(LED_COUNT * 3)     # arayüz önizlemesi için son kare
        self.fps = 0.0
        self.error = ''
        self._fx: dict = {}                   # katman id -> (tür, efekt nesnesi)
        self._hw_applied = None               # klavyeye en son yazılan donanım ayarı
        self._hw_pending_since = 0.0
        self._custom_written = None
        self._force_custom = False
        self._last_sent = b''
        self._last_send_t = 0.0
        self._last_sync_t = 0.0
        self._prev_pressed: set = set()
        self._next_open = 0.0
        self._user32 = ctypes.windll.user32 if sys.platform == 'win32' else None
        self._stopped = threading.Event()

    # ------------------------------------------------------------ dış arayüz
    def status(self) -> dict:
        return {'connected': self.dev.connected, 'info': self.dev.info, 'fps': round(self.fps, 1),
                'error': self.error, 'rev': self.store.rev}

    def write_custom_now(self) -> None:
        """Özel tuş haritasını bir sonraki turda klavye hafızasına yeniden yaz."""
        self._force_custom = True
        self._hw_applied = None

    def stop(self) -> None:
        self.running = False
        self._stopped.wait(3)

    # ------------------------------------------------------------ yardımcılar
    def _poll_keys(self) -> set:
        if self._user32 is None:
            return set()
        get = self._user32.GetAsyncKeyState
        return {k.idx for k in KEYS if k.vk and get(k.vk) & 0x8000}

    def _ensure_device(self) -> bool:
        if self.dev.connected:
            return True
        now = time.monotonic()
        if now < self._next_open:
            return False
        self._next_open = now + 2.0
        try:
            self.dev.open()
            self.error = ''
            self._hw_applied = None
            self._last_sent = b''
            return True
        except DeviceError as e:
            self.error = str(e)
            return False

    def _render_software(self, prof: dict, t: float, dt: float) -> bytes:
        layers = [l for l in prof['layers'] if l['enabled'] and l['opacity'] > 0]
        live = {l['id'] for l in prof['layers']}
        for lid in [x for x in self._fx if x not in live]:
            del self._fx[lid]
        ctx = Ctx()
        ctx.t, ctx.dt, ctx.keys = t, dt, KEYS
        if any(EFFECTS[l['type']].needs_keys for l in layers):
            pressed = self._poll_keys()
            ctx.pressed = pressed
            ctx.hits = [k for k in KEYS if k.idx in pressed and k.idx not in self._prev_pressed]
            self._prev_pressed = pressed
        else:
            ctx.pressed, ctx.hits = set(), []
            self._prev_pressed = set()
        acc = [[0.0, 0.0, 0.0] for _ in KEYS]
        for l in layers:
            cur = self._fx.get(l['id'])
            if cur is None or cur[0] != l['type']:
                cur = (l['type'], EFFECTS[l['type']]())
                self._fx[l['id']] = cur
            try:
                px = cur[1].render(ctx, l['params'])
            except Exception as e:  # tek bir efektin hatası her şeyi durdurmasın
                self.error = f"Efekt hatası ({l['name']}): {e}"
                continue
            mask = set(l['keys']) if l['keys'] is not None else None
            op, blend = l['opacity'], l['blend']
            for i, k in enumerate(KEYS):
                if mask is not None and k.idx not in mask:
                    continue
                r, g, b, a = px[i]
                a *= op
                if a <= 0:
                    continue
                if a > 1:
                    a = 1.0
                d = acc[i]
                if blend == 'add':
                    d[0] += r * a
                    d[1] += g * a
                    d[2] += b * a
                elif blend == 'multiply':
                    d[0] *= 1 - a + r * a
                    d[1] *= 1 - a + g * a
                    d[2] *= 1 - a + b * a
                elif blend == 'screen':
                    d[0] = 1 - (1 - d[0]) * (1 - r * a)
                    d[1] = 1 - (1 - d[1]) * (1 - g * a)
                    d[2] = 1 - (1 - d[2]) * (1 - b * a)
                else:
                    ia = 1 - a
                    d[0] = d[0] * ia + r * a
                    d[1] = d[1] * ia + g * a
                    d[2] = d[2] * ia + b * a
        buf = bytearray(LED_COUNT * 3)
        br = prof['brightness'] * 255.0
        for i, k in enumerate(KEYS):
            d = acc[i]
            o = k.idx * 3
            buf[o] = int(min(max(d[0], 0.0), 1.0) * br + 0.5)
            buf[o + 1] = int(min(max(d[1], 0.0), 1.0) * br + 0.5)
            buf[o + 2] = int(min(max(d[2], 0.0), 1.0) * br + 0.5)
        return bytes(buf)

    @staticmethod
    def _custom_frame(hw: dict, scale: float = 1.0) -> bytes:
        buf = bytearray(LED_COUNT * 3)
        for k in KEYS:
            h = hw['custom'].get(str(k.idx))
            if h:
                r, g, b = hex_rgb(h)
                buf[k.idx * 3:k.idx * 3 + 3] = bytes((int(r * 255 * scale), int(g * 255 * scale), int(b * 255 * scale)))
        return bytes(buf)

    def _hw_preview(self, prof: dict, t: float) -> bytes:
        """Donanım modunun arayüzdeki kaba temsili (gerçek efekt klavyenin içinde çalışır)."""
        hw = prof['hw']
        if not prof['enabled']:
            return bytes(LED_COUNT * 3)
        scale = (hw['brightness'] / 4.0)
        if hw['mode'] == 10:
            return self._custom_frame(hw, scale)
        buf = bytearray(LED_COUNT * 3)
        rainbow = to_pal(PALETTES['rainbow'])
        single = hex_rgb(hw['color'])
        multi = hw['mode'] == 3 or (hw['colorful'] and hw['mode'] != 0)
        for k in KEYS:
            c = sample(rainbow, k.nx * 0.8 - t * 0.15) if multi else single
            buf[k.idx * 3:k.idx * 3 + 3] = bytes(int(x * 255 * scale) for x in c)
        return bytes(buf)

    def _apply_hw(self, prof: dict, force: bool = False) -> None:
        hw = prof['hw']
        sig = (hw['mode'], hw['brightness'], hw['speed'], hw['color'], hw['colorful'], hw['direction'],
               prof['enabled'], tuple(sorted(hw['custom'].items())) if hw['mode'] == 10 else None)
        if sig == self._hw_applied and not force:
            return
        now = time.monotonic()
        if not force:
            # kaydırıcı sürüklenirken klavye hafızasına art arda yazmamak için kısa bekleme
            if self._hw_pending_since == 0.0:
                self._hw_pending_since = now
            if now - self._hw_pending_since < 0.2:
                return
        self._hw_pending_since = 0.0
        # klavye önceki oturumdan canlı modda kalmış olabilir; her zaman çık
        self.dev.set_sync(False)
        time.sleep(0.02)
        if hw['mode'] == 10:
            cm = tuple(sorted(hw['custom'].items()))
            if cm != self._custom_written or self._force_custom:
                self.dev.write_custom(0, self._custom_frame(hw))
                self._custom_written = cm
                self._force_custom = False
        self.dev.set_mode(hw['mode'], hw['brightness'], hw['speed'], tuple(int(x * 255) for x in hex_rgb(hw['color'])),
                          direction=hw['direction'], colorful=hw['colorful'], off=not prof['enabled'])
        self._hw_applied = sig

    # ------------------------------------------------------------ ana döngü
    def run(self) -> None:
        t0 = time.monotonic()
        last = t0
        last_wall = time.time()
        frames, fps_t = 0, t0
        try:
            while self.running:
                now = time.monotonic()
                wall = time.time()
                if wall - last_wall > 3.0 or wall < last_wall - 1.0:
                    # bilgisayar uykudan döndü (veya döngü uzun süre durdu): klavye kendi moduna
                    # dönmüş olabilir, bağlantıyı baştan kur
                    self.dev.close()
                    self._next_open = 0.0
                last_wall = wall
                dt = min(now - last, 0.25)
                last = now
                t = now - t0
                prof = self.store.active_profile()
                fps = self.store.data['settings']['fps']
                ok = self._ensure_device()
                try:
                    if prof['kind'] == 'hardware':
                        self.frame = self._hw_preview(prof, t)
                        if ok:
                            self._apply_hw(prof)
                        self._last_sent = b''
                        delay = 1 / 15
                    else:
                        self._hw_applied = None
                        frame = self._render_software(prof, t, dt) if prof['enabled'] else bytes(LED_COUNT * 3)
                        self.frame = frame
                        if ok and (frame != self._last_sent or now - self._last_send_t > 1.0):
                            if now - self._last_sync_t > 2.0:
                                # Klavyedeki Fn kısayolları canlı moddan çıkarabilir ve klavye bunu
                                # bildirmez; canlı modu aralıklarla yeniden iste ki kontrol geri gelsin
                                self.dev.set_sync(True)
                                self._last_sync_t = now
                            self.dev.send_frame(frame)
                            self.dev.drain()
                            self._last_sent = frame
                            self._last_send_t = now
                            frames += 1
                        delay = 1 / fps
                except DeviceError as e:
                    self.error = str(e)
                    delay = 0.2
                if now - fps_t >= 1.0:
                    self.fps = frames / (now - fps_t)
                    frames, fps_t = 0, now
                spare = delay - (time.monotonic() - now)
                time.sleep(spare if spare > 0.001 else 0.001)
        finally:
            self._shutdown()
            self._stopped.set()

    def _shutdown(self) -> None:
        if not self.dev.connected:
            return
        try:
            if self.store.data['settings']['onExit'] == 'hardware':
                self._apply_hw(self.store.active_profile(), force=True)
        except DeviceError:
            pass
        self.dev.close()
