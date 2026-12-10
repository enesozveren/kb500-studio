"""KB500 Studio kurulum programı (tek .exe olarak paketlenir, içinde app.zip taşır).

Yönetici izni istemez; her şeyi geçerli kullanıcıya kurar:
  program   -> %LOCALAPPDATA%\\Programs\\KB500 Studio
  profiller -> %APPDATA%\\KB500 Studio            (kurulum bunlara dokunmaz)
  kısayol   -> Başlat menüsü (+ isteğe bağlı masaüstü)
  kayıt     -> HKCU ...\\Uninstall\\KB500 Studio  (Ayarlar > Uygulamalar'dan kaldırılabilir)

Sessiz kurulum:  KB500-Studio-Setup.exe --silent [--dir KLASÖR] [--no-desktop] [--no-autostart] [--no-launch]
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import winreg
import zipfile
from pathlib import Path

from kb500.paths import APP_NAME, DEFAULT_PORT, MARKER, RUN_KEY, UNINSTALL_KEY, VERSION
from kb500.uninstall import shortcut_paths, stop_running

NO_WINDOW = 0x08000000
HERE = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent))
PAYLOAD = HERE / 'app.zip'


class InstallError(Exception):
    pass


def default_dir() -> Path:
    base = os.environ.get('LOCALAPPDATA') or str(Path.home() / 'AppData' / 'Local')
    return Path(base) / 'Programs' / APP_NAME


def installed_version(target: Path) -> str | None:
    try:
        return json.loads((target / MARKER).read_text('utf-8')).get('version')
    except (OSError, ValueError):
        return None


def _migrate_profiles() -> None:
    """Çalışan bir KB500 Studio varsa ve kurulu sürümün henüz profili yoksa profilleri devral."""
    appdata = os.environ.get('APPDATA')
    if not appdata:
        return
    dest = Path(appdata) / APP_NAME / 'profiles.json'
    if dest.exists():
        return
    try:
        with urllib.request.urlopen(f'http://127.0.0.1:{DEFAULT_PORT}/api/export', timeout=2) as r:
            raw = r.read(4_000_000)
        if isinstance(json.loads(raw).get('profiles'), list):
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(raw)
    except Exception:
        pass


def _remove_tree(target: Path) -> None:
    for _ in range(10):
        shutil.rmtree(target, ignore_errors=True)
        if not target.exists():
            return
        time.sleep(0.5)
    raise InstallError(f'Eski sürüm silinemedi (dosyalar kullanımda olabilir):\n{target}')


def _shortcut(lnk: Path, exe: Path) -> None:
    env = dict(os.environ, KB_LNK=str(lnk), KB_EXE=str(exe), KB_DIR=str(exe.parent))
    ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:KB_LNK);"
          "$s.TargetPath=$env:KB_EXE;$s.WorkingDirectory=$env:KB_DIR;"
          "$s.IconLocation=$env:KB_EXE+',0';$s.Description='DeepCool KB500 RGB aydinlatma';$s.Save()")
    try:
        lnk.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command', ps], env=env,
                       capture_output=True, creationflags=NO_WINDOW, timeout=40)
    except Exception:
        pass   # kısayol oluşmazsa kurulum yine de geçerli


def _folder_size_kb(target: Path) -> int:
    total = 0
    for root, _dirs, files in os.walk(target):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total // 1024


def install(target: Path, desktop: bool = True, autostart: bool = True, progress=lambda frac, text: None) -> Path:
    if not PAYLOAD.is_file():
        raise InstallError('Kurulum dosyası bozuk: program paketi bulunamadı.')
    target = target.resolve()
    if target.exists() and any(target.iterdir()) and not (target / MARKER).exists():
        raise InstallError(f'Bu klasör boş değil ve bir {APP_NAME} kurulumu değil:\n{target}')

    progress(0.02, 'Çalışan sürüm kapatılıyor…')
    _migrate_profiles()
    stop_running()
    if target.exists():
        progress(0.08, 'Eski sürüm kaldırılıyor…')
        _remove_tree(target)
    target.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(PAYLOAD) as z:
        members = z.infolist()
        root = str(target) + os.sep
        for i, m in enumerate(members):
            dest = (target / m.filename).resolve()
            if not (str(dest) + os.sep).startswith(root) and dest != target:
                raise InstallError('Kurulum paketi geçersiz bir yol içeriyor.')
            z.extract(m, target)
            if i % 25 == 0:
                progress(0.10 + 0.75 * i / max(len(members), 1), 'Dosyalar kopyalanıyor…')
    exe = target / f'{APP_NAME}.exe'
    if not exe.is_file():
        raise InstallError('Kurulum paketi eksik: program dosyası çıkmadı.')
    (target / MARKER).write_text(json.dumps({'version': VERSION, 'installed': time.strftime('%Y-%m-%d %H:%M')}), 'utf-8')

    progress(0.88, 'Kısayollar oluşturuluyor…')
    links = shortcut_paths()
    if links:
        _shortcut(links[0], exe)                    # Başlat menüsü
    if len(links) > 1:
        if desktop:
            _shortcut(links[1], exe)
        else:
            try:
                links[1].unlink()
            except OSError:
                pass

    progress(0.95, 'Windows’a kaydediliyor…')
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as k:
        for name, val in (('DisplayName', APP_NAME), ('DisplayVersion', VERSION), ('Publisher', APP_NAME),
                          ('InstallLocation', str(target)), ('DisplayIcon', str(exe)),
                          ('UninstallString', f'"{exe}" --uninstall'),
                          ('QuietUninstallString', f'"{exe}" --uninstall --silent')):
            winreg.SetValueEx(k, name, 0, winreg.REG_SZ, val)
        for name, val in (('NoModify', 1), ('NoRepair', 1), ('EstimatedSize', _folder_size_kb(target))):
            winreg.SetValueEx(k, name, 0, winreg.REG_DWORD, val)
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if autostart:
            winreg.SetValueEx(k, APP_NAME, 0, winreg.REG_SZ, f'"{exe}" --background')
        else:
            try:
                winreg.DeleteValue(k, APP_NAME)
            except OSError:
                pass
    progress(1.0, 'Kurulum tamamlandı.')
    return exe


def launch(exe: Path, background: bool = False) -> None:
    subprocess.Popen([str(exe)] + (['--background'] if background else []), cwd=str(exe.parent),
                     close_fds=True, creationflags=0x00000008)


# --------------------------------------------------------------------------- pencere
def run_gui() -> None:
    import tkinter as tk
    from tkinter import messagebox, ttk

    target = default_dir()
    old = installed_version(target)
    root = tk.Tk()
    root.title(f'{APP_NAME} Kurulumu')
    root.resizable(False, False)
    try:
        root.iconbitmap(str(HERE / 'icon.ico'))
    except Exception:
        pass
    frm = ttk.Frame(root, padding=22)
    frm.grid()
    ttk.Label(frm, text=f'{APP_NAME} {VERSION}', font=('Segoe UI', 16, 'bold')).grid(sticky='w')
    ttk.Label(frm, wraplength=430, justify='left', text=(
        'DeepCool KB500 klavye için RGB aydınlatma yazılımı.\n\n'
        + (f'Bu bilgisayarda {old} sürümü kurulu; üzerine güncellenecek. Profillerin korunur.' if old else
           'Yalnızca senin kullanıcı hesabına kurulur, yönetici izni gerekmez.')
        + '\n\nOrijinal “Deepcool Gaming Keyboard” programı açıksa önce onu kapat; ikisi aynı anda çalışmamalı.'
    )).grid(sticky='w', pady=(8, 14))
    v_desktop, v_auto, v_run = tk.BooleanVar(value=True), tk.BooleanVar(value=True), tk.BooleanVar(value=True)
    checks = [ttk.Checkbutton(frm, text='Masaüstüne kısayol koy', variable=v_desktop),
              ttk.Checkbutton(frm, text='Windows açılınca arka planda başlat (canlı efektler için gerekli)', variable=v_auto),
              ttk.Checkbutton(frm, text=f'Kurulum bitince {APP_NAME}’yu aç', variable=v_run)]
    for c in checks:
        c.grid(sticky='w', pady=2)
    ttk.Label(frm, text=f'Kurulacağı yer: {target}', foreground='#666', wraplength=430, justify='left').grid(sticky='w', pady=(12, 6))
    bar = ttk.Progressbar(frm, length=430, maximum=1.0)
    bar.grid(sticky='we')
    status = ttk.Label(frm, text='')
    status.grid(sticky='w', pady=(4, 10))
    btns = ttk.Frame(frm)
    btns.grid(sticky='e')
    b_cancel = ttk.Button(btns, text='Vazgeç', command=root.destroy)
    b_cancel.grid(row=0, column=0, padx=(0, 8))
    b_go = ttk.Button(btns, text='Güncelle' if old else 'Kur')
    b_go.grid(row=0, column=1)
    state = {'exe': None, 'busy': False}

    def progress(frac, text):
        root.after(0, lambda: (bar.configure(value=frac), status.configure(text=text)))

    def finish(err):
        state['busy'] = False
        if err:
            status.configure(text='Kurulum tamamlanamadı.')
            messagebox.showerror(f'{APP_NAME} Kurulumu', str(err), parent=root)
            b_go.configure(state='normal')
            b_cancel.configure(state='normal')
            return
        status.configure(text='Kurulum tamamlandı.')
        b_cancel.grid_remove()

        def done():
            if v_run.get() and state['exe']:
                try:
                    launch(state['exe'])
                except OSError:
                    pass
            root.destroy()
        b_go.configure(text='Bitir', state='normal', command=done)

    def work():
        err = None
        try:
            state['exe'] = install(target, v_desktop.get(), v_auto.get(), progress)
        except InstallError as e:
            err = e
        except Exception as e:      # beklenmeyen hata: kullanıcıya göster
            err = f'{type(e).__name__}: {e}'
        root.after(0, lambda: finish(err))

    def go():
        state['busy'] = True
        b_go.configure(state='disabled')
        b_cancel.configure(state='disabled')
        for c in checks[:2]:
            c.configure(state='disabled')
        threading.Thread(target=work, daemon=True).start()

    b_go.configure(command=go)
    root.protocol('WM_DELETE_WINDOW', lambda: None if state['busy'] else root.destroy())
    root.update_idletasks()
    w, h = root.winfo_width(), root.winfo_height()
    root.geometry(f'+{(root.winfo_screenwidth() - w) // 2}+{(root.winfo_screenheight() - h) // 3}')
    root.mainloop()


def main() -> int:
    ap = argparse.ArgumentParser(prog='KB500-Studio-Setup')
    ap.add_argument('--silent', action='store_true')
    ap.add_argument('--dir')
    ap.add_argument('--no-desktop', action='store_true')
    ap.add_argument('--no-autostart', action='store_true')
    ap.add_argument('--no-launch', action='store_true')
    args = ap.parse_args()
    if not args.silent:
        run_gui()
        return 0
    log = Path(tempfile.gettempdir()) / 'kb500-setup.log'
    try:
        exe = install(Path(args.dir) if args.dir else default_dir(), not args.no_desktop, not args.no_autostart)
        if not args.no_launch:
            launch(exe, background=True)
        log.write_text(f'ok {VERSION} {exe}\n', 'utf-8')
        return 0
    except Exception as e:
        log.write_text(f'error {type(e).__name__}: {e}\n', 'utf-8')
        return 1


if __name__ == '__main__':
    sys.exit(main())
