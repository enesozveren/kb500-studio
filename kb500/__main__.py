"""KB500 Studio giriş noktası.

  (argümansız)     arka plan hizmetini başlat (çalışmıyorsa) ve pencereyi aç
  --background     yalnızca arka plan hizmeti + tepsi simgesi (Windows açılışı için)
  --window         yalnızca pencere (hizmet zaten çalışırken; dahili)
  --uninstall      kurulu sürümü kaldır
"""
from __future__ import annotations

import argparse
import ctypes
import sys
import threading
import time

from .paths import APP_NAME, DEFAULT_PORT, FROZEN


def _message(text: str, flags: int = 0x40) -> None:
    if sys.platform == 'win32':
        ctypes.windll.user32.MessageBoxW(None, text, APP_NAME, flags)


def main() -> None:
    ap = argparse.ArgumentParser(prog='kb500')
    ap.add_argument('--background', action='store_true')
    ap.add_argument('--window', action='store_true')
    ap.add_argument('--uninstall', action='store_true')
    ap.add_argument('--silent', action='store_true')
    ap.add_argument('--port', type=int, default=DEFAULT_PORT)
    args = ap.parse_args()

    if args.uninstall:
        from .uninstall import uninstall
        uninstall(silent=args.silent)
        return

    from .window import run_window, service_alive, spawn_window
    if args.window:
        run_window(args.port)
        return

    from .paths import single_instance
    if not single_instance():
        # hizmet zaten çalışıyor (ya da şu an açılıyor): ikinci bir ışık motoru başlatma, yalnızca pencereyi aç
        if not args.background:
            for _ in range(20):
                if service_alive(args.port):
                    run_window(args.port)
                    break
                time.sleep(0.25)
        return

    from .engine import Engine
    from .hotkeys import Hotkeys
    from .server import make_server
    from .store import Store
    from .tray import run_tray

    store = Store()
    engine = Engine(store)
    hotkeys = Hotkeys(store)
    done = threading.Event()
    stoppers: list = []

    def quit_app() -> None:
        done.set()
        for fn in list(stoppers):
            try:
                fn()
            except Exception:
                pass

    try:
        srv = make_server(store, engine, hotkeys, args.port, quit_app)
    except OSError:
        # port dolu: büyük olasılıkla hizmet zaten çalışıyor -> yalnızca pencereyi aç
        if service_alive(args.port):
            if not args.background:
                run_window(args.port)
        elif not args.background:
            _message(f'{args.port} numaralı bağlantı noktası başka bir program tarafından kullanılıyor; '
                     f'{APP_NAME} başlatılamadı.', 0x30)
        return

    engine.start()
    hotkeys.start()
    threading.Thread(target=srv.serve_forever, daemon=True, name='kb500-http').start()
    if not args.background:
        spawn_window(args.port)
    try:
        if done.is_set() or not run_tray(store, lambda: spawn_window(args.port), stoppers.append):
            done.wait()
    except KeyboardInterrupt:
        pass
    hotkeys.stop()
    engine.stop()
    store.flush()
    srv.shutdown()


if __name__ == '__main__':
    main()
