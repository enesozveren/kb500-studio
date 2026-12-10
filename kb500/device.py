"""DeepCool KB500 (Witmod K191UKDPLRGB, VID 0416 / PID B23C) HID sürücüsü.

Protokol, orijinal "Deepcool Gaming Keyboard" yazılımından çıkarıldı. Yalnızca
aydınlatma komutları kullanılır; firmware güncelleme, seri no yazma, fabrika
ayarı ve tuş atama komutları bu modülde bilerek YOKTUR.

Paket: 64 bayt  ->  [0]=0x01 (report id)  [1]=komut  [2]=arg  [3]=0  [4]=paket no
                    [5]=veri uzunluğu      [6..]=veri
"""
from __future__ import annotations

import threading
import time
from collections import deque

import hid

VID = 0x0416
PID = 0xB23C
USAGE_PAGE = 0xFF1B

ROWS = 6
COLS = 22
LED_COUNT = ROWS * COLS          # 132 konumlu matris (boş hücreler dahil)
SIDE_LED_COUNT = 33              # yan ışık şeridi
LEDS_PER_PACKET = 18

CMD_SIDE_MODE_INFO = 0x02
CMD_SET_MODE = 0x07
CMD_SET_SIDE_MODE = 0x08
CMD_WRITE_CUSTOM = 0x09
CMD_MODE_INFO = 0x0A
CMD_DEVICE_INFO = 0x0D
CMD_DIRECT = 0x0F
CMD_SERIAL = 0x15
CMD_SYNC = 0x17

ZONE_KEYS = 0
ZONE_SIDE = 1


class DeviceError(Exception):
    pass


def _packet(cmd: int, payload: bytes = b"", arg: int = 0, index: int = 0, length: int | None = None) -> bytes:
    if len(payload) > 58:
        raise ValueError("payload too long")
    head = bytes([0x01, cmd, arg & 0xFF, 0x00, index & 0xFF, len(payload) if length is None else length])
    return (head + payload).ljust(64, b"\x00")


class KB500:
    def __init__(self) -> None:
        self._dev: hid.device | None = None
        self._lock = threading.RLock()
        self.info: dict = {}
        self.sync_active = False
        self.notes: deque = deque(maxlen=30)
        self._side = bytes(SIDE_LED_COUNT * 3)
        self._side_dirty = True

    # ---------------------------------------------------------------- bağlantı
    @staticmethod
    def find_path() -> bytes | None:
        for d in hid.enumerate(VID, PID):
            if d.get("usage_page") == USAGE_PAGE:
                return d["path"]
        return None

    @property
    def connected(self) -> bool:
        return self._dev is not None

    def open(self) -> None:
        with self._lock:
            if self._dev is not None:
                return
            path = self.find_path()
            if path is None:
                raise DeviceError("KB500 bulunamadı (USB bağlı mı?)")
            dev = hid.device()
            try:
                dev.open_path(path)
            except OSError as e:
                raise DeviceError(f"Klavye açılamadı: {e}") from e
            self._dev = dev
            self.sync_active = False
            try:
                self.info = self._read_info()
            except DeviceError:
                self.close()
                raise

    def close(self) -> None:
        with self._lock:
            if self._dev is not None:
                try:
                    self._dev.close()
                except Exception:
                    pass
            self._dev = None
            self.sync_active = False

    # ---------------------------------------------------------------- ham g/ç
    def _write(self, pkt: bytes) -> None:
        if self._dev is None:
            raise DeviceError("Klavye bağlı değil")
        try:
            n = self._dev.write(pkt)
        except (OSError, ValueError) as e:
            self.close()
            raise DeviceError(f"Yazma hatası: {e}") from e
        if n < 0:
            self.close()
            raise DeviceError("Yazma hatası")

    def _drain(self) -> None:
        try:
            # timeout 0 hidapi'de "sonsuza dek bekle" demektir; 1 ms kullan
            for _ in range(64):
                r = self._dev.read(64, 1) if self._dev is not None else None
                if not r:
                    break
                if len(r) > 1 and r[1] != CMD_DIRECT:
                    # kare onayı dışında klavyenin kendiliğinden gönderdiği her şey (tanılama için)
                    self.notes.append((time.strftime("%H:%M:%S"), bytes(r[:16]).hex(" ")))
        except (OSError, ValueError):
            pass

    def drain(self) -> None:
        """Klavyenin gönderdiği onay paketlerini boşalt (giriş kuyruğu dolmasın)."""
        with self._lock:
            self._drain()

    def _query(self, cmd: int, timeout: float = 0.5, replies: int = 1) -> list[bytes]:
        """Salt-okunur sorgu gönder, aynı komut numaralı yanıt(lar)ı topla."""
        with self._lock:
            self._drain()
            self._write(_packet(cmd))
            out: list[bytes] = []
            end = time.monotonic() + timeout
            while time.monotonic() < end and len(out) < replies:
                try:
                    r = self._dev.read(64, 50) if self._dev else None
                except (OSError, ValueError) as e:
                    self.close()
                    raise DeviceError(f"Okuma hatası: {e}") from e
                if r and len(r) > 1 and r[1] == cmd:
                    out.append(bytes(r))
            if not out:
                raise DeviceError(f"Klavye 0x{cmd:02x} sorgusuna yanıt vermedi")
            return out

    def _read_info(self) -> dict:
        info: dict = {}
        rep = self._query(CMD_DEVICE_INFO, replies=2)
        texts = [r[6:].split(b"\x00")[0].decode("ascii", "replace") for r in rep]
        parts = texts[0].split(",")
        info["model"] = parts[4] if len(parts) > 4 else texts[0]
        info["firmware"] = parts[5] if len(parts) > 5 else ""
        info["build"] = texts[1] if len(texts) > 1 else ""
        r = self._query(CMD_MODE_INFO)[0]
        data = r[6:6 + r[5]]
        modes, bmax, smax = list(data), 4, 4
        if b"\xa5\x5a" in data:
            i = data.index(b"\xa5\x5a")
            modes = list(data[:i])
            tail = data[i + 2:]
            if len(tail) >= 2:
                bmax, smax = tail[0], tail[1]
        info["modes"] = modes
        info["brightness_max"] = bmax
        info["speed_max"] = smax
        return info

    # ---------------------------------------------------------------- yerleşik modlar
    def set_mode(self, mode: int, brightness: int = 4, speed: int = 2,
                 color: tuple[int, int, int] = (255, 0, 0), bg: tuple[int, int, int] = (0, 0, 0),
                 direction: int = 0, colorful: bool = False, off: bool = False) -> None:
        """Klavyenin kendi (firmware) efektini ayarlar. Kalıcıdır, yazılım kapalıyken de çalışır."""
        payload = bytes([mode & 0xFF, brightness & 0xFF, speed & 0xFF, *color, *bg,
                         direction & 0xFF, 1 if colorful else 0, 1 if off else 0])
        with self._lock:
            self._write(_packet(CMD_SET_MODE, payload, length=0x0E))
            self.sync_active = False

    def set_side_mode(self, mode: int, brightness: int = 4, speed: int = 2,
                      color: tuple[int, int, int] = (255, 0, 0), bg: tuple[int, int, int] = (0, 0, 0),
                      direction: int = 0, colorful: bool = False, off: bool = False) -> None:
        payload = bytes([mode & 0xFF, brightness & 0xFF, speed & 0xFF, *color, *bg,
                         direction & 0xFF, 1 if colorful else 0, 1 if off else 0])
        with self._lock:
            self._write(_packet(CMD_SET_SIDE_MODE, payload, length=0x0D))

    # ---------------------------------------------------------------- canlı (PC kontrollü) renk
    def set_sync(self, on: bool) -> None:
        with self._lock:
            self._write(_packet(CMD_SYNC, bytes([1 if on else 0]), length=1))
            if on and not self.sync_active:
                self._side_dirty = True       # canlı moda ilk girişte yan bölgeyi de eksiksiz gönder
            self.sync_active = on

    def _send_leds(self, cmd: int, arg: int, rgb: bytes) -> None:
        step = LEDS_PER_PACKET * 3
        for i in range(0, len(rgb), step):
            chunk = rgb[i:i + step]
            self._write(_packet(cmd, chunk, arg=arg, index=i // step))

    def send_frame(self, rgb: bytes) -> None:
        """132 LED x RGB (396 bayt, satır öncelikli 6x22) tek kare gönder."""
        if len(rgb) != LED_COUNT * 3:
            raise ValueError("frame must be 396 bytes")
        with self._lock:
            if not self.sync_active:
                self.set_sync(True)
            self._send_leds(CMD_DIRECT, ZONE_KEYS, rgb)
            # Klavye, tuş karesini ancak yan bölgenin SON paketi gelince ekrana basar (kamerayla
            # doğrulandı: bu paket olmadan canlı modda görüntü donuk kalır). Orijinal yazılım da
            # her karede tuşların ardından yan bölgeyi gönderir.
            step = LEDS_PER_PACKET * 3
            if self._side_dirty:
                self._send_leds(CMD_DIRECT, ZONE_SIDE, self._side)
                self._side_dirty = False
            else:
                last = (len(self._side) - 1) // step
                self._write(_packet(CMD_DIRECT, self._side[last * step:], arg=ZONE_SIDE, index=last))

    def set_side_frame(self, rgb: bytes) -> None:
        """Yan şeridin renkleri (33 LED x RGB); bir sonraki send_frame ile birlikte gider."""
        if len(rgb) != SIDE_LED_COUNT * 3:
            raise ValueError("side frame must be 99 bytes")
        with self._lock:
            self._side = bytes(rgb)
            self._side_dirty = True

    # ---------------------------------------------------------------- klavyeye kalıcı özel renk
    def write_custom(self, slot: int, rgb: bytes) -> None:
        """Tuş başına renk haritasını klavyenin kendi hafızasına yazar (Özel mod için)."""
        if len(rgb) != LED_COUNT * 3:
            raise ValueError("frame must be 396 bytes")
        with self._lock:
            self._send_leds(CMD_WRITE_CUSTOM, slot, rgb)
            time.sleep(0.005)
