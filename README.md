# KB500 Studio

DeepCool KB500 (model `K191UKDPLRGB`, USB `0416:B23C`) için sıfırdan yazılmış RGB aydınlatma yazılımı.
Orijinal “Deepcool Gaming Keyboard” programının yerine kullanılır; ikisini aynı anda çalıştırma.

## Kurulum

[Sürümler sayfasından](https://github.com/enesozveren/kb500-studio/releases/latest) `KB500-Studio-Setup.exe`
dosyasını indirip çalıştır. Yönetici izni istemez, yalnızca senin kullanıcına kurar
(`%LOCALAPPDATA%\Programs\KB500 Studio`). Python veya başka bir şey kurmana gerek yok; her şey dosyanın içinde.

- Dosya imzasız olduğu için Windows SmartScreen uyarabilir: **Ek bilgi → Yine de çalıştır**.
- Kaldırmak için: Windows Ayarları → Uygulamalar → KB500 Studio → Kaldır.
- Sessiz kurulum: `KB500-Studio-Setup.exe --silent [--dir KLASÖR] [--no-desktop] [--no-autostart] [--no-launch]`
- Format atmadan önce: ⚙ Ayarlar → **Yedeği kaydet**. Kurduktan sonra **Yedekten geri yükle**.
  Setup dosyasını ve yedeği bilgisayarın dışında (USB, bulut) sakla.

## Kullanım

- Program arka planda çalışır; saatin yanındaki simgeye tıklayınca penceresi açılır. Pencereyi kapatmak
  ışıkları durdurmaz. Tamamen kapatmak için simgeye sağ tıkla → **Çıkış**.
- Simgenin menüsünden profil değiştirilir, ışıklar açılıp kapatılır.
- Arayüz dili Türkçe veya İngilizce olabilir: ⚙ Ayarlar → **Dil · Language**. İlk açılışta Windows'un diline göre seçilir.
- Kısayollar (⚙ Ayarlar’dan kapatılabilir):

  | Kısayol | İşlev |
  |---|---|
  | `Ctrl + Alt + Page Down` / `Page Up` | Sonraki / önceki profil |
  | `Ctrl + Alt + Home` / `End` | Parlaklığı artır / azalt |
  | `Ctrl + Alt + Insert` | Işıkları aç / kapat |

- Klavyedeki `Fn` kısayolları klavyenin kendi modlarını değiştirir, bu yüzden yalnızca “Klavye hafızası”
  profillerinde işe yarar. Canlı efektlerde ışıkları yazılım çizdiği için yukarıdaki kısayollar kullanılır.

## İki çalışma biçimi

| | Canlı efektler | Klavye hafızası |
|---|---|---|
| Efekti kim çalıştırır | Bu yazılım (saniyede 30 kare gönderir) | Klavyenin kendisi |
| Yazılım kapalıyken | Çalışmaz | Çalışır |
| Özelleştirme | Sınırsız: katmanlar, paletler, tuş maskeleri | Klavyedeki 13 hazır mod + tuş başına sabit renk |

**Canlı efektler** katmanlardan oluşur. Her katmanın bir efekti (düz renk, tuş boyama, renk geçişi/dalga, renk döngüsü,
nefes, tuşa tepki, halka dalgası, yıldızlar, yağmur, ateş, plazma, tarayıcı), opaklığı, karışım modu ve isteğe bağlı
tuş maskesi vardır. Klavye resminden tuş seçip “Seçili tuşlarla sınırla” dersen katman yalnızca o tuşlara uygulanır.

Klavyenin hazır modlarından Tuşa tepki, Aurora, Halka, Çapraz ve Hız tepkisi yalnızca tuşa basınca yanar;
hiçbir tuşa basmazken klavye karanlık kalır.

Yazılım kapanırken klavye, etkin profilin “Klavye hafızası” sekmesindeki ayara döner (Ayarlar’dan değiştirilebilir).

Profiller kurulu sürümde `%APPDATA%\KB500 Studio\profiles.json` dosyasında, kaynaktan çalıştırırken `data/` klasöründe tutulur.

## Kaynaktan çalıştırma ve derleme

- Çalıştırma: Python 3.10+ kuruluyken `KB500 Studio.bat` (kendi `.venv` ortamını kurar, `requirements.txt` içindekileri
  yükler). Arayüz adresi: <http://127.0.0.1:47500/>
- Setup’ı yeniden üretme: `requirements.txt` + `pyinstaller` kurulu bir Python ile
  `python build.py --work KISA_BİR_KLASÖR` → `dist/KB500-Studio-Setup.exe`.
  Ortamı ve `--work` klasörünü kısa bir yola koy; Windows’un 260 karakter sınırı derlemeyi bozabiliyor.

| Dosya | Görev |
|---|---|
| `kb500/device.py` | USB HID sürücüsü (yalnızca aydınlatma komutları) |
| `kb500/layout.py` | 88 tuşun konumu ve LED matrisi eşlemesi |
| `kb500/effects.py` | Canlı efektler ve parametre şemaları |
| `kb500/engine.py` | Katmanları birleştirip klavyeye gönderen döngü |
| `kb500/store.py` | Profillerin doğrulanması ve kaydı |
| `kb500/server.py` | Yerel web sunucusu (yalnızca 127.0.0.1) |
| `kb500/hotkeys.py` | Genel kısayollar |
| `kb500/tray.py`, `kb500/window.py` | Tepsi simgesi ve uygulama penceresi |
| `kb500/uninstall.py` | Kaldırıcı |
| `kb500/web/` | Arayüz (HTML/CSS/JS); `i18n.js` İngilizce çeviri tablosu |
| `installer/`, `build.py` | Setup programı ve derleme betiği |

## Protokol notları

Orijinal yazılımın incelenmesiyle çıkarıldı. Satıcıya özel HID arayüzü (usage page `0xFF1B`), 64 baytlık paketler:

```
[0]=0x01  [1]=komut  [2]=argüman  [3]=0  [4]=paket no  [5]=veri uzunluğu  [6..]=veri
```

| Komut | İşlev |
|---|---|
| `0x0D` | Cihaz bilgisi (model, firmware) — sorgu |
| `0x0A` | Desteklenen mod listesi + en yüksek parlaklık/hız — sorgu |
| `0x07` | Mod ayarla: mod, parlaklık (0-4), hız (0-4), RGB, arka plan RGB, yön, çok renkli, kapalı |
| `0x09` | Tuş başına renk haritasını klavye hafızasına yaz (Özel mod; 18 LED/paket, 8 paket) |
| `0x17` | Canlı (PC kontrollü) moda gir `[6]=1` / çık `[6]=0`; birkaç saniyede bir yinelenir |
| `0x0F` | Canlı kare gönder: `[2]=0` tuşlar (6×22 LED, satır öncelikli RGB, 18 LED/paket, 8 paket), `[2]=1` yan bölge (33 LED, 2 paket) |

**Önemli:** klavye tuş karesini, yan bölgenin (`[2]=1`) son paketi gelince ekrana basar. Yalnızca tuş paketleri
gönderilirse klavye her paketi onaylar ama görüntü değişmez. Bu yüzden her karede tuşlardan sonra yan bölgenin
en azından son paketi gönderilir.

Mod numaraları: 0 Sabit, 1 Nefes, 2 Dalga, 3 Neon, 4 Radar, 5 Yılan, 6 Tuşa tepki, 7 Aurora, 8 Halka, 9 Yıldızlar,
10 Özel, 11 Çapraz, 12 Hız tepkisi.

Bilerek kullanılmayan komutlar: `0x14` (fabrika ayarı), `0x16` (seri no yazma), `0x18/0x19` (tuş atama) ve
firmware güncelleme. Bu yazılım klavyenin firmware’ine ve tuş atamalarına dokunmaz.
