'use strict';
// Arayüz dili. Kaynak metinler Türkçedir; İngilizce karşılıkları bu tabloda durur.
// t('metin') seçili dile göre çevirir, tabloda yoksa metni olduğu gibi döndürür.
let LANG = 'tr';

const EN = {
  // üst çubuk, kenar çubuğu
  'Parlaklık': 'Brightness',
  'Işıkları aç / kapat': 'Lights on / off',
  'Açık': 'On',
  'Kapalı': 'Off',
  'Profiller': 'Profiles',
  'Yeni profil': 'New profile',
  'Profili çoğalt': 'Duplicate profile',
  'Yeniden adlandır': 'Rename',
  'Profili sil': 'Delete profile',
  'Canlı': 'Live',
  'Hafıza': 'Onboard',
  'Ayarlar': 'Settings',
  'Model': 'Model',
  'Kare hızı': 'Frame rate',
  'Bağlı': 'Connected',
  'Bağlanıyor…': 'Connecting…',
  'Klavye bulunamadı': 'Keyboard not found',
  'KB500 bulunamadı (USB bağlı mı?)': 'KB500 not found (is the USB cable plugged in?)',
  'Klavye bağlı değil': 'Keyboard not connected',
  'Yazılım kapalı': 'App is not running',

  // önizleme
  'Önizleme': 'Preview',
  'Tuş seç': 'Select keys',
  'Tümü': 'All',
  'Hiçbiri': 'None',
  'Tersi': 'Invert',
  'Oklar': 'Arrows',
  'F tuşları': 'F keys',
  'Rakamlar': 'Numbers',
  'Harfler': 'Letters',
  'Kontrol tuşları': 'Modifiers',
  'Gezinme': 'Navigation',
  'Shift ile tıkla: seçime ekle': 'Shift-click: add to selection',
  '{n} tuş seçili': '{n} keys selected',
  'Tıkla veya sürükleyerek tuş seç': 'Click or drag to select keys',

  // sekmeler
  'Canlı efektler': 'Live effects',
  'yazılım açıkken · sınırsız özelleştirme': 'while the app runs · unlimited customisation',
  'Klavye hafızası': 'Onboard memory',
  'yazılım kapalıyken de çalışır': 'keeps working when the app is closed',

  // katmanlar
  'Katmanlar': 'Layers',
  'Katman ekle': 'Add layer',
  'Ekle': 'Add',
  'Katmanı aç / kapat': 'Enable / disable layer',
  'Üste taşı': 'Move up',
  'Alta taşı': 'Move down',
  'Katmanı sil': 'Delete layer',
  'Henüz katman yok. Yukarıdan bir efekt ekle.': 'No layers yet. Add an effect above.',
  'Üstteki katman alttakinin üzerine çizilir. Tuş seçiliyken eklenen katman yalnızca o tuşlara uygulanır.':
    'Upper layers are drawn over lower ones. A layer added while keys are selected applies only to those keys.',
  'Düzenlemek için bir katman seç.': 'Select a layer to edit.',
  '{n} tuş': '{n} keys',
  'Tüm tuşlar': 'All keys',
  'Katman adı': 'Layer name',
  'Efekt': 'Effect',
  'Opaklık': 'Opacity',
  'Karışım': 'Blend',
  'Normal': 'Normal',
  'Ekle (parlat)': 'Add (brighten)',
  'Çarp (karart)': 'Multiply (darken)',
  'Ekran': 'Screen',
  'Uygulanacak tuşlar': 'Applies to',
  'Seçili tuşlarla sınırla': 'Limit to selected keys',
  'Bu katmanın tuşlarını seç': 'Select this layer’s keys',
  'Önce klavyeden tuş seç.': 'Select some keys on the keyboard first.',
  'Efekt ayarları': 'Effect settings',
  'Bu efekt, hangi tuşa bastığını yalnızca ışığı yakmak için anlık olarak okur; hiçbir şey kaydedilmez.':
    'This effect reads which key is down only to light it up; nothing is recorded.',

  // palet ve boyama
  'Rengi kaldır': 'Remove colour',
  'Renk ekle': 'Add colour',
  'Hazır palet…': 'Preset palette…',
  'Gökkuşağı': 'Rainbow',
  'Okyanus': 'Ocean',
  'Gün batımı': 'Sunset',
  'Orman': 'Forest',
  'Buz': 'Ice',
  'Şeker': 'Candy',
  'Tuş boyama — önce yukarıdaki klavyeden tuş seç, sonra boya': 'Key painting — select keys on the keyboard above, then paint',
  'Seçili tuşları boya': 'Paint selected keys',
  'Seçililerin rengini sil': 'Clear selected keys',
  'Tümünü temizle': 'Clear all',
  'Tüm tuş renkleri silinsin mi?': 'Clear the colour of every key?',
  'Kullanılan renkler:': 'Colours in use:',
  '{c} — bu renkteki tuşları seç (Shift: yalnızca rengi al)': '{c} — select keys of this colour (Shift: pick the colour only)',

  // klavye hafızası
  'Klavye modları': 'Keyboard modes',
  'Mod ayarları': 'Mode settings',
  'Çok renkli (gökkuşağı)': 'Multicolour (rainbow)',
  'Bu mod tuşa bastıkça yanar; hiçbir tuşa basmazken klavye karanlık kalır.':
    'This mode lights up as you type; the keyboard stays dark while no key is pressed.',
  'Bu sekmedeki ayarlar klavyenin kendi hafızasına yazılır: bilgisayar kapalıyken veya KB500 Studio çalışmıyorken de aynen görünür. Efektin kendisini klavye çalıştırdığı için yukarıdaki önizleme yalnızca yaklaşık bir temsildir.':
    'Settings on this tab are written to the keyboard’s own memory: they look the same with the PC off or KB500 Studio closed. The keyboard runs the effect itself, so the preview above is only an approximation.',

  // ayarlar
  'Yazılım kapanınca': 'When the app closes',
  'Profilin “Klavye hafızası” ayarına dön': 'Switch to the profile’s “Onboard memory” setting',
  'Son görüntüyü bırak': 'Keep the last frame',
  'Windows açılınca arka planda başlat': 'Start in the background with Windows',
  'Kısayol tuşlarını kullan': 'Use hotkeys',
  ' — başka bir program kullanıyor': ' — in use by another program',
  'Klavyedeki Fn kısayolları yalnızca “Klavye hafızası” profillerinde etkilidir; canlı efektlerde ışıkları yazılım çizdiği için bu kısayolları kullan.':
    'The keyboard’s Fn shortcuts only work with “Onboard memory” profiles; with live effects the app draws the lights, so use these hotkeys instead.',
  'Profil yedeği (format atmadan önce kaydet, kurduktan sonra geri yükle)': 'Profile backup (save before reinstalling Windows, restore afterwards)',
  'Yedeği kaydet…': 'Save backup…',
  'Yedekten geri yükle…': 'Restore from backup…',
  'Yazılımı kapat': 'Quit app',
  'Tamam': 'OK',
  'Vazgeç': 'Cancel',
  'Sonraki profil': 'Next profile',
  'Önceki profil': 'Previous profile',
  'Parlaklığı artır': 'Brightness up',
  'Parlaklığı azalt': 'Brightness down',

  // iletişim kutuları, bildirimler
  'Yeni profilin adı:': 'Name of the new profile:',
  ' (kopya)': ' (copy)',
  'Profil adı:': 'Profile name:',
  '“{name}” profili silinsin mi?': 'Delete the profile “{name}”?',
  'Kaydedilemedi: {e}': 'Could not save: {e}',
  'Ayarlanamadı: {e}': 'Could not change: {e}',
  'Yüklenemedi: {e}': 'Could not load: {e}',
  'Bu dosya okunamadı.': 'This file could not be read.',
  'Bu dosyada profil yok.': 'This file contains no profiles.',
  'Yedekteki {n} profil, şu anki profillerin yerine yüklensin mi?': 'Replace your current profiles with the {n} profiles in the backup?',
  'Yedek geri yüklendi.': 'Backup restored.',
  'KB500 Studio tamamen kapatılsın mı?\nCanlı efektler durur; klavye kendi hafızasındaki ayara döner.':
    'Quit KB500 Studio completely?\nLive effects stop; the keyboard falls back to its onboard setting.',
  'KB500 Studio kapatıldı. Bu pencereyi kapatabilirsin.': 'KB500 Studio has quit. You can close this window.',
  'KB500 Studio çalışmıyor. Başlatıp sayfayı yenile.': 'KB500 Studio is not running. Start it and reload this page.',

  // efektler (sunucudan Türkçe gelir)
  'Düz renk': 'Solid colour',
  'Tüm tuşlar tek renk.': 'Every key in one colour.',
  'Renk': 'Colour',
  'Tuş boyama': 'Key painting',
  'Her tuşa ayrı renk ver. Tuşları seçip boya.': 'Give each key its own colour. Select keys, then paint.',
  'Tuş renkleri': 'Key colours',
  'Renk geçişi / dalga': 'Gradient / wave',
  'Klavye boyunca akan çok renkli geçiş.': 'A multicolour gradient flowing across the keyboard.',
  'Renkler': 'Colours',
  'Şekil': 'Shape',
  'Doğrusal': 'Linear',
  'Merkezden dışa': 'From the centre',
  'Satır satır': 'Row by row',
  'Açı': 'Angle',
  'Genişlik': 'Width',
  'Hız': 'Speed',
  'Keskin geçiş': 'Hard edges',
  'Renk döngüsü': 'Colour cycle',
  'Tüm klavye aynı anda renkler arasında yumuşakça döner.': 'The whole keyboard fades smoothly between colours.',
  'Nefes': 'Breathing',
  'Işık yavaşça yanıp söner; her nefeste renk değişebilir.': 'The light slowly pulses; the colour can change with each breath.',
  'En düşük parlaklık': 'Minimum brightness',
  'Tuşa tepki': 'Reactive',
  'Bastığın tuş parlar ve yavaşça söner.': 'The key you press lights up and slowly fades.',
  'Renk seçimi': 'Colour pick',
  'Rastgele': 'Random',
  'Sırayla': 'In order',
  'Konuma göre': 'By position',
  'Sönme süresi': 'Fade time',
  ' sn': ' s',
  'Yayılma': 'Spread',
  ' tuş': ' keys',
  'Halka dalgası': 'Ripple',
  'Basılan tuştan dışarı doğru yayılan halkalar.': 'Rings spreading out from the pressed key.',
  ' tuş/sn': ' keys/s',
  'Halka kalınlığı': 'Ring thickness',
  'Menzil': 'Range',
  'Kendiliğinden halka': 'Automatic ripples',
  '/sn': '/s',
  'Yıldızlar': 'Stars',
  'Rastgele tuşlar parlayıp söner.': 'Random keys twinkle on and off.',
  'Yoğunluk': 'Density',
  'Yağmur': 'Rain',
  'Yukarıdan aşağı süzülen damlalar.': 'Drops trickling down the keyboard.',
  ' satır/sn': ' rows/s',
  'Kuyruk': 'Tail',
  ' satır': ' rows',
  'Yön': 'Direction',
  'Aşağı': 'Down',
  'Yukarı': 'Up',
  'Sağa': 'Right',
  'Sola': 'Left',
  'Ateş': 'Fire',
  'Alttan yükselen alevler.': 'Flames rising from the bottom.',
  'Renkler (soğuk → sıcak)': 'Colours (cold → hot)',
  'Alev yüksekliği': 'Flame height',
  'Plazma': 'Plasma',
  'Yavaşça kıvrılan renk bulutları.': 'Slowly swirling clouds of colour.',
  'Ölçek': 'Scale',
  'Tarayıcı': 'Scanner',
  'Klavyeyi bir uçtan diğerine tarayan ışık çubuğu.': 'A bar of light sweeping from one end to the other.',
  ' tur/sn': ' sweeps/s',
  'Gidip gel': 'Bounce',
  'Dikey': 'Vertical',

  // klavye modları
  'Sabit': 'Static',
  'Dalga': 'Wave',
  'Yılan': 'Snake',
  'Halka': 'Ripple',
  'Özel (tuş başına)': 'Custom (per key)',
  'Çapraz': 'Cross',
  'Hız tepkisi': 'Speed response',
};

function t(s, vars) {
  let out = (LANG === 'en' && EN[s]) || s;
  if (vars) for (const k of Object.keys(vars)) out = out.split('{' + k + '}').join(vars[k]);
  return out;
}

// Sayfadaki sabit metinler: data-t (içerik) ve data-t-title (ipucu) taşıyan öğeler
function applyStatic() {
  document.documentElement.lang = LANG;
  document.querySelectorAll('[data-t]').forEach((n) => {
    if (!n.dataset.t) n.dataset.t = n.textContent.trim();
    n.textContent = t(n.dataset.t);
  });
  document.querySelectorAll('[data-t-title]').forEach((n) => { n.title = t(n.dataset.tTitle); });
}
