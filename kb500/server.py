"""Yerel web arayüzü sunucusu (yalnızca 127.0.0.1)."""
from __future__ import annotations

import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import effects, hotkeys as hk, layout
from .engine import Engine
from .paths import APP_NAME, FROZEN, RUN_KEY, VERSION, WEB, command_line
from .store import BLENDS, HW_MODES, Store

TYPES = {'.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
         '.css': 'text/css; charset=utf-8', '.svg': 'image/svg+xml', '.png': 'image/png',
         '.ico': 'image/x-icon'}
RUN_NAME = APP_NAME


def autostart_get() -> bool:
    if sys.platform != 'win32':
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, RUN_NAME)
            return True
    except OSError:
        return False


def autostart_set(on: bool) -> None:
    if sys.platform != 'win32':
        return
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if on:
            winreg.SetValueEx(k, RUN_NAME, 0, winreg.REG_SZ, command_line('--background'))
        else:
            try:
                winreg.DeleteValue(k, RUN_NAME)
            except OSError:
                pass


def make_server(store: Store, engine: Engine, hotkeys, port: int, on_quit) -> ThreadingHTTPServer:
    allowed_hosts = {f'127.0.0.1:{port}', f'localhost:{port}'}
    boot = f'{time.time():.3f}'      # yazılım yeniden başlarsa açık pencere kendini yeniler

    def status() -> dict:
        st = engine.status()
        st['hotkeysFailed'] = list(hotkeys.failed) if hotkeys else []
        st['boot'] = boot
        return st

    class Handler(BaseHTTPRequestHandler):
        protocol_version = 'HTTP/1.1'

        def log_message(self, *a):  # pencereli (konsolsuz) çalışırken stderr yok
            pass

        def _send(self, code: int, body: bytes, ctype: str, extra: dict | None = None) -> None:
            self.send_response(code)
            self.send_header('Content-Type', ctype)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def _json(self, obj, code: int = 200) -> None:
            self._send(code, json.dumps(obj, ensure_ascii=False).encode('utf-8'), 'application/json; charset=utf-8')

        def _guard(self) -> bool:
            # başka sitelerin bu yerel sunucuya istek atmasını engelle (DNS rebinding / CSRF)
            if self.headers.get('Host') not in allowed_hosts:
                self._json({'error': 'forbidden'}, 403)
                return False
            return True

        def do_GET(self):
            if not self._guard():
                return
            path = self.path.split('?')[0]
            if path == '/api/frame':
                return self._send(200, engine.frame, 'application/octet-stream')
            if path == '/api/status':
                return self._json(status())
            if path == '/api/ping':
                return self._json({'app': 'kb500', 'version': VERSION})
            if path == '/api/store':
                return self._json({'store': store.data, 'rev': store.rev})
            if path == '/api/export':
                body = json.dumps(store.data, ensure_ascii=False, indent=1).encode('utf-8')
                name = f'kb500-profiller-{time.strftime("%Y-%m-%d")}.json'
                return self._send(200, body, 'application/json; charset=utf-8',
                                  {'Content-Disposition': f'attachment; filename="{name}"'})
            if path == '/api/debug':
                return self._json({'notes': list(engine.dev.notes),
                                   'hotkeysFired': dict(hotkeys.fired) if hotkeys else {}})
            if path == '/api/state':
                return self._json({
                    'status': status(), 'layout': layout.to_json(), 'effects': effects.schema(),
                    'palettes': effects.PALETTES, 'hwModes': HW_MODES, 'blends': BLENDS,
                    'store': store.data, 'rev': store.rev, 'autostart': autostart_get(),
                    'version': VERSION, 'installed': FROZEN, 'hotkeys': hk.describe(),
                })
            name = 'index.html' if path == '/' else path.lstrip('/')
            f = (WEB / name).resolve()
            if WEB.resolve() in f.parents and f.is_file() and f.suffix in TYPES:
                return self._send(200, f.read_bytes(), TYPES[f.suffix])
            self._json({'error': 'not found'}, 404)

        def do_POST(self):
            if not self._guard():
                return
            if self.headers.get('X-KB500') != '1':
                return self._json({'error': 'forbidden'}, 403)
            try:
                n = int(self.headers.get('Content-Length') or 0)
                if n > 4_000_000:
                    return self._json({'error': 'too large'}, 413)
                body = json.loads(self.rfile.read(n) or b'{}')
            except ValueError:
                return self._json({'error': 'bad json'}, 400)
            path = self.path.split('?')[0]
            if path == '/api/store':
                store.replace(body)
                return self._json({'ok': True, 'rev': store.rev})
            if path == '/api/autostart':
                try:
                    autostart_set(bool(body.get('enabled')))
                except OSError as e:
                    return self._json({'error': str(e)}, 500)
                return self._json({'ok': True, 'autostart': autostart_get()})
            if path == '/api/quit':
                self._json({'ok': True})
                threading.Thread(target=on_quit, daemon=True).start()
                return
            self._json({'error': 'not found'}, 404)

    class Server(ThreadingHTTPServer):
        # Windows'ta SO_REUSEADDR, aynı bağlantı noktasına ikinci bir sürecin de bağlanmasına izin verir;
        # kapalı olmalı ki ikinci kopya "port dolu" hatası alsın.
        allow_reuse_address = False

    srv = Server(('127.0.0.1', port), Handler)
    srv.daemon_threads = True
    return srv
