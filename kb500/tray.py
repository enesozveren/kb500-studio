"""Bildirim alanı (saat yanındaki) simgesi: pencereyi aç, profil değiştir, ışıkları kapat, çık."""
from __future__ import annotations

from .paths import APP_NAME, WEB
from .store import Store


def run_tray(store: Store, on_open, register_stop) -> bool:
    """Simgeyi gösterir ve çıkış istenene kadar bekler. Kurulamazsa False döner.

    register_stop(fn): fn çağrıldığında simge kaldırılır ve bu fonksiyon döner.
    """
    try:
        import pystray
        from PIL import Image
        image = Image.open(WEB / 'icon.png')
        image.load()
    except Exception:
        return False

    def profile_items():
        d = store.data
        out = []
        for p in d['profiles'][:40]:
            pid = p['id']
            out.append(pystray.MenuItem(
                p['name'].replace('&', '&&'),
                (lambda _i, _it, pid=pid: store.set_active(pid)),
                checked=(lambda _it, pid=pid: store.data['active'] == pid),
                radio=True))
        return out

    def items():
        return (
            pystray.MenuItem(f'{APP_NAME} penceresini aç', lambda _i, _it: on_open(), default=True),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem('Profil', pystray.Menu(profile_items)),
            pystray.MenuItem('Işıklar açık', lambda _i, _it: store.toggle_power(),
                             checked=lambda _it: store.active_profile()['enabled']),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem('Çıkış', lambda icon, _it: icon.stop()),
        )

    icon = pystray.Icon('kb500-studio', image, APP_NAME, pystray.Menu(items))

    def refresh():
        try:
            icon.title = f"{APP_NAME} — {store.active_profile()['name']}"
            icon.update_menu()
        except Exception:
            pass

    store.listeners.append(refresh)
    register_stop(icon.stop)
    try:
        icon.run(setup=lambda ic: (setattr(ic, 'visible', True), refresh()))
    except Exception:
        return False
    finally:
        if refresh in store.listeners:
            store.listeners.remove(refresh)
    return True
