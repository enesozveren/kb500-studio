"""Bildirim alanı (saat yanındaki) simgesi: pencereyi aç, profil değiştir, ışıkları kapat, çık."""
from __future__ import annotations

from .paths import APP_NAME, WEB
from .store import Store

TEXT = {
    'tr': {'open': f'{APP_NAME} penceresini aç', 'profile': 'Profil', 'lights': 'Işıklar açık', 'quit': 'Çıkış'},
    'en': {'open': f'Open {APP_NAME}', 'profile': 'Profile', 'lights': 'Lights on', 'quit': 'Quit'},
}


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

    def tx(key: str) -> str:
        return TEXT.get(store.data['settings'].get('lang'), TEXT['tr'])[key]

    # pystray, eylem fonksiyonlarının en çok iki parametre almasını şart koşar (fazlası ValueError
    # verir ve menü hiç kurulmaz); bu yüzden profil kimliği varsayılan parametreyle değil kapanışla taşınır.
    def pick(pid):
        return lambda _icon, _item: store.set_active(pid)

    def is_active(pid):
        return lambda _item: store.data['active'] == pid

    def profile_items():
        return [pystray.MenuItem(p['name'].replace('&', '&&'), pick(p['id']), checked=is_active(p['id']), radio=True)
                for p in store.data['profiles'][:40]]

    def items():
        return (
            pystray.MenuItem(tx('open'), lambda _icon, _item: on_open(), default=True),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(tx('profile'), pystray.Menu(profile_items)),
            pystray.MenuItem(tx('lights'), lambda _icon, _item: store.toggle_power(),
                             checked=lambda _item: store.active_profile()['enabled']),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(tx('quit'), lambda icon, _item: icon.stop()),
        )

    icon = pystray.Icon('kb500-studio', image, APP_NAME, pystray.Menu(items))

    def refresh():
        try:
            icon.title = f"{APP_NAME} — {store.active_profile()['name']}"[:120]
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
