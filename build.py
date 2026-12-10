"""Kurulum dosyasını üretir:  dist/KB500-Studio-Setup.exe

Gerekenler (bir sanal ortamda):  pip install hidapi pywebview pystray pillow pyinstaller
Kullanım:                        python build.py [--work GEÇİCİ_KLASÖR]

Adımlar: simge -> "KB500 Studio.exe" (klasör halinde) -> app.zip -> tek dosyalık kurulum programı.
Ara dosyalar kısa yollu bir geçici klasörde tutulur (Windows'un 260 karakter yol sınırı yüzünden).
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from kb500.paths import APP_NAME, VERSION  # noqa: E402

EXCLUDES = ['unittest', 'pydoc', 'doctest', 'test', 'lib2to3', 'numpy', 'setuptools', 'pip']


def run(*cmd: str) -> None:
    print('>', ' '.join(str(c) for c in cmd[:6]), '…', flush=True)
    subprocess.run([str(c) for c in cmd], check=True)


def pyinstaller(work: Path, *args) -> None:
    run(sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--log-level', 'WARN',
        '--specpath', work, '--paths', ROOT, *args)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--work', default=str(Path(tempfile.gettempdir()) / 'kb500-build'))
    args = ap.parse_args()
    work = Path(args.work).resolve()
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    web = ROOT / 'kb500' / 'web'
    icon = web / 'icon.ico'

    run(sys.executable, ROOT / 'installer' / 'make_icon.py', web)

    # 1) uygulama (klasör halinde: açılışı tek dosyalık sürümden hızlıdır)
    ex = [a for m in EXCLUDES + ['tkinter'] for a in ('--exclude-module', m)]
    pyinstaller(work, '--windowed', '--name', APP_NAME, '--icon', icon,
                '--add-data', f'{web};kb500/web', '--hidden-import', 'pystray._win32', *ex,
                '--distpath', work / 'dist', '--workpath', work / 'build-app', ROOT / 'installer' / 'entry.py')
    app_dir = work / 'dist' / APP_NAME
    if not (app_dir / f'{APP_NAME}.exe').is_file():
        sys.exit('uygulama derlenemedi')

    # 2) paketi sıkıştır
    payload = work / 'app.zip'
    with zipfile.ZipFile(payload, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in sorted(app_dir.rglob('*')):
            if f.is_file():
                z.write(f, f.relative_to(app_dir).as_posix())
    print(f'app.zip: {payload.stat().st_size / 1e6:.1f} MB', flush=True)

    # 3) kurulum programı (tek dosya)
    ex = [a for m in EXCLUDES for a in ('--exclude-module', m)]
    out = ROOT / 'dist'
    out.mkdir(exist_ok=True)
    name = 'KB500-Studio-Setup'
    pyinstaller(work, '--onefile', '--windowed', '--name', name, '--icon', icon,
                '--add-data', f'{payload};.', '--add-data', f'{icon};.', *ex,
                '--distpath', work / 'dist-setup', '--workpath', work / 'build-setup', ROOT / 'installer' / 'setup.py')
    final = out / f'{name}.exe'
    shutil.copy2(work / 'dist-setup' / f'{name}.exe', final)
    print(f'HAZIR: {final}  ({final.stat().st_size / 1e6:.1f} MB, sürüm {VERSION})')


if __name__ == '__main__':
    main()
