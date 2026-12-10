"""Uygulama simgesini üretir: kb500/web/icon.png (256 px) ve kb500/web/icon.ico (çok boyutlu)."""
from __future__ import annotations

import colorsys
import sys
from pathlib import Path

from PIL import Image, ImageDraw


def make(size: int = 256) -> Image.Image:
    s = 4                                  # kenar yumuşatma için 4 kat büyük çiz, sonra küçült
    n = size * s
    img = Image.new('RGBA', (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, n - 1, n - 1), radius=int(n * 0.22), fill=(13, 15, 20, 255))
    rows, cols = 3, 4
    pad, gap = n * 0.14, n * 0.045
    key = (n - 2 * pad - (cols - 1) * gap) / cols
    top = (n - (rows * key + (rows - 1) * gap)) / 2
    for r in range(rows):
        for c in range(cols):
            x = pad + c * (key + gap)
            y = top + r * (key + gap)
            hue = ((c + r * 0.55) / (cols + 1.2) + 0.52) % 1.0
            rgb = tuple(int(v * 255) for v in colorsys.hsv_to_rgb(hue, 0.85, 1.0))
            if r == rows - 1 and c in (1, 2):
                if c == 2:
                    continue                # boşluk tuşu iki hücre genişliğinde
                d.rounded_rectangle((x, y, x + 2 * key + gap, y + key), radius=int(key * 0.26), fill=rgb + (255,))
            else:
                d.rounded_rectangle((x, y, x + key, y + key), radius=int(key * 0.26), fill=rgb + (255,))
    return img.resize((size, size), Image.LANCZOS)


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / 'kb500' / 'web'
    img = make(256)
    img.save(out / 'icon.png')
    img.save(out / 'icon.ico', sizes=[(16, 16), (20, 20), (24, 24), (32, 32), (40, 40), (48, 48), (64, 64), (128, 128), (256, 256)])
    print('simge yazıldı:', out)


if __name__ == '__main__':
    main()
