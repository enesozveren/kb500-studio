'use strict';
// Metinler Türkçe yazılır ve t() ile seçili dile çevrilir (bkz. i18n.js).
const $ = (s) => document.querySelector(s);
const SVGNS = 'http://www.w3.org/2000/svg';

let S = null;                 // sunucudan gelen durum
const sel = new Set();        // seçili tuşlar (LED indeksleri)
let curLayer = null;          // düzenlenen katmanın id'si
let paintColor = '#ff2a00';
let saveTimer = null;
const keyEls = new Map();     // idx -> {g, rect, text}

const BLEND_LABELS = { normal: 'Normal', add: 'Ekle (parlat)', multiply: 'Çarp (karart)', screen: 'Ekran' };
const PALETTE_LABELS = { rainbow: 'Gökkuşağı', ocean: 'Okyanus', sunset: 'Gün batımı', fire: 'Ateş', forest: 'Orman',
  neon: 'Neon', ice: 'Buz', candy: 'Şeker' };
const GROUP_LABELS = { wasd: 'WASD', arrows: 'Oklar', frow: 'F tuşları', numbers: 'Rakamlar', letters: 'Harfler',
  mods: 'Kontrol tuşları', nav: 'Gezinme' };
const ICONS = { plus: 'M12 5v14M5 12h14', up: 'M6 14l6-6 6 6', down: 'M6 10l6 6 6-6', x: 'M6 6l12 12M18 6L6 18',
  live: 'M3 12h4l3-7 4 14 3-7h4',
  chip: 'M7 7h10v10H7zM10 3v4M14 3v4M10 17v4M14 17v4M3 10h4M3 14h4M17 10h4M17 14h4' };
const SWATCHES = ['#ffffff', '#ff0000', '#ff7a00', '#ffd500', '#00ff3c', '#00e5ff', '#0050ff', '#a020ff', '#ff2fd0'];

// ---------------------------------------------------------------- yardımcılar
function syncRange(input) {   // kaydırıcının dolu kısmını boya
  const min = +input.min || 0, max = input.max === '' ? 100 : +input.max;
  input.style.setProperty('--p', (max > min ? ((+input.value - min) / (max - min)) * 100 : 0) + '%');
}
document.addEventListener('input', (e) => { if (e.target.type === 'range') syncRange(e.target); });

function el(tag, props, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v === undefined || v === null || v === false) continue;
    if (k === 'class') n.className = v;
    else if (k === 'text') n.textContent = v;
    else if (k.startsWith('on')) n.addEventListener(k.slice(2), v);
    else if (k in n && k !== 'list') n[k] = v;
    else n.setAttribute(k, v);
  }
  for (const c of kids.flat()) if (c !== null && c !== undefined && c !== false) n.append(c);
  if (tag === 'input' && n.type === 'range') syncRange(n);
  return n;
}
function icon(name) {
  const s = document.createElementNS(SVGNS, 'svg');
  s.setAttribute('viewBox', '0 0 24 24'); s.setAttribute('class', 'ic');
  const p = document.createElementNS(SVGNS, 'path');
  p.setAttribute('d', ICONS[name]);
  s.append(p);
  return s;
}
const uid = () => Math.random().toString(36).slice(2, 12);
const clone = (o) => JSON.parse(JSON.stringify(o));
const prof = () => S.store.profiles.find((p) => p.id === S.store.active) || S.store.profiles[0];
const effect = (type) => S.effects.find((e) => e.type === type);
const pad2 = (n) => String(n).padStart(2, '0');

async function api(path, body) {
  const opt = body === undefined ? {} : {
    method: 'POST', headers: { 'Content-Type': 'application/json', 'X-KB500': '1' }, body: JSON.stringify(body) };
  const r = await fetch(path, opt);
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || r.statusText);
  return r.json();
}

function toast(msg) {
  document.querySelectorAll('.toast').forEach((x) => x.remove());
  const n = el('div', { class: 'toast', text: msg });
  document.body.append(n);
  setTimeout(() => n.remove(), 3500);
}

let saving = 0;
function save() {
  syncBright();
  clearTimeout(saveTimer);
  saveTimer = setTimeout(async () => {
    saveTimer = null;
    saving++;
    try {
      const r = await api('/api/store', S.store);
      S.rev = Math.max(S.rev || 0, r.rev || 0);
    } catch (e) { toast(t('Kaydedilemedi: {e}', { e: e.message })); }
    saving--;
  }, 80);
}

// Kısayol tuşu veya tepsi menüsü profili değiştirdiyse arayüzü sunucudaki duruma eşitle
async function syncStore() {
  const r = await api('/api/store');
  S.store = r.store; S.rev = r.rev;
  if (S.store.settings.lang !== LANG) setLang(S.store.settings.lang); else renderAll();
}

// Tarayıcının prompt()/confirm() kutuları yerine sayfa içi iletişim kutusu.
// value verilirse metin sorar (iptalde null), verilmezse yalnızca onay ister (true / null).
function ask(text, value) {
  return new Promise((resolve) => {
    const d = $('#ask'), inp = $('#askInput');
    $('#askText').textContent = text;
    inp.hidden = value === undefined;
    inp.value = value || '';
    const done = (v) => { resolve(v); d.close(); };
    $('#askOk').onclick = () => done(value === undefined ? true : (inp.value.trim() || null));
    $('#askCancel').onclick = () => done(null);
    d.onclose = () => resolve(null);          // Esc
    inp.onkeydown = (e) => { if (e.key === 'Enter') { e.preventDefault(); $('#askOk').click(); } };
    d.showModal();
    if (inp.hidden) $('#askOk').focus(); else { inp.focus(); inp.select(); }
  });
}

function closeWindow() {
  // kendi penceremizde çalışıyorsak pencereyi kapat (tarayıcı sekmesinde bir şey yapmaz)
  try { if (window.pywebview && window.pywebview.api) window.pywebview.api.close(); } catch (e) { /* tarayıcı */ }
}

function defaults(type) {
  const p = {};
  for (const spec of effect(type).params) p[spec.key] = clone(spec.default);
  return p;
}

function newLayer(type) {
  return { id: uid(), name: t(effect(type).label), type, enabled: true, opacity: 1, blend: 'normal', keys: null,
    params: defaults(type) };
}

// ---------------------------------------------------------------- klavye çizimi
function buildKeyboard() {
  const svg = $('#kb');
  const L = S.layout;
  const W = L.width, H = L.height;
  const sv = (tag, attrs) => {
    const n = document.createElementNS(SVGNS, tag);
    for (const [k, v] of Object.entries(attrs || {})) n.setAttribute(k, v);
    return n;
  };
  // gerçek KB500 gibi: gümüş kenarlı düz gövde, siyah plaka; tuşlar koyu, ışık tuşların üst kenarından sızar
  const x0 = -10, y0 = -7, x1 = W + 10, y1 = H + 7;
  svg.setAttribute('viewBox', `${x0 - 2} ${y0 - 2} ${x1 - x0 + 4} ${y1 - y0 + 4}`);
  svg.replaceChildren();
  const defs = sv('defs');
  defs.innerHTML =
    '<filter id="kbglow" x="-6%" y="-14%" width="112%" height="128%"><feGaussianBlur stdDeviation="4.2"/></filter>' +
    '<linearGradient id="kbcap" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#26262c"/><stop offset="1" stop-color="#141417"/></linearGradient>' +
    '<linearGradient id="kbrim" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#d4d7dc"/><stop offset=".5" stop-color="#8f939a"/><stop offset="1" stop-color="#b4b7bd"/></linearGradient>';
  const glows = sv('g', { filter: 'url(#kbglow)', opacity: '.85' });
  const keys = sv('g');
  svg.append(defs,
    sv('rect', { class: 'rim', x: x0, y: y0, width: x1 - x0, height: y1 - y0, rx: 7 }),
    sv('rect', { class: 'plate', x: x0 + 3.5, y: y0 + 1.6, width: x1 - x0 - 7, height: y1 - y0 - 3.2, rx: 5 }),
    glows, keys);
  keyEls.clear();
  for (const k of L.keys) {
    const left = k.name === 'Enter' ? 0 : 4;   // ISO Enter soldaki tuşun üstüne binmesin
    const bx = k.x - left, by = k.y - 4, bw = k.w + 4 + left, bh = k.h + 8;
    const glow = sv('rect', { x: bx, y: by - 1, width: bw, height: bh * 0.62, rx: 3, fill: '#000' });
    const lit = sv('rect', { x: bx + 0.6, y: by + 0.4, width: bw - 1.2, height: bh - 1, rx: 3, fill: '#000' });
    const cap = sv('rect', { class: 'cap', x: bx + 1.9, y: by + 3.6, width: bw - 3.8, height: bh - 5, rx: 2.5 });
    const text = sv('text', { x: k.x + k.w / 2, y: by + 13.2, fill: '#5d5d66' });
    text.textContent = k.label;
    const title = sv('title');
    title.textContent = k.name;
    const g = sv('g', { class: 'key' });
    g.dataset.idx = k.idx;
    g.append(lit, cap, text, title);
    glows.append(glow);
    keys.append(g);
    keyEls.set(k.idx, { g, glow, lit, text, last: -1 });
  }
  let drag = null;   // 'add' | 'remove'
  const apply = (target) => {
    const g = target.closest && target.closest('.key');
    if (!g || !drag) return;
    const idx = +g.dataset.idx;
    if (drag === 'add') sel.add(idx); else sel.delete(idx);
    updateSel();
  };
  svg.addEventListener('pointerdown', (e) => {
    const g = e.target.closest('.key');
    if (!g) return;
    e.preventDefault();
    drag = sel.has(+g.dataset.idx) ? 'remove' : 'add';
    apply(e.target);
  });
  svg.addEventListener('pointerover', (e) => apply(e.target));
  window.addEventListener('pointerup', () => { drag = null; });
  buildChips();
  updateSel();
}

function buildChips() {
  const L = S.layout;
  $('#chips').replaceChildren(
    el('button', { class: 'chip', text: t('Tümü'), onclick: () => { L.keys.forEach((k) => sel.add(k.idx)); updateSel(); } }),
    el('button', { class: 'chip', text: t('Hiçbiri'), onclick: () => { sel.clear(); updateSel(); } }),
    el('button', { class: 'chip', text: t('Tersi'), onclick: () => {
      L.keys.forEach((k) => (sel.has(k.idx) ? sel.delete(k.idx) : sel.add(k.idx))); updateSel(); } }),
    ...Object.entries(L.groups).map(([g, idxs]) => el('button', {
      class: 'chip', text: t(GROUP_LABELS[g] || g), title: t('Shift ile tıkla: seçime ekle'),
      onclick: (e) => { if (!e.shiftKey) sel.clear(); idxs.forEach((i) => sel.add(i)); updateSel(); } })),
  );
}

function updateSel() {
  for (const [idx, k] of keyEls) k.g.classList.toggle('sel', sel.has(idx));
  $('#selCount').textContent = sel.size ? t('{n} tuş seçili', { n: sel.size }) : t('Tıkla veya sürükleyerek tuş seç');
}

function paintFrame(buf) {
  for (const [idx, k] of keyEls) {
    const r = buf[idx * 3], g = buf[idx * 3 + 1], b = buf[idx * 3 + 2];
    const packed = (r << 16) | (g << 8) | b;
    if (packed === k.last) continue;
    k.last = packed;
    const led = `rgb(${r},${g},${b})`;
    k.lit.setAttribute('fill', led);
    k.glow.setAttribute('fill', led);
    // tuş yazısı: LED renginin tam parlak hâli, biraz beyaza çekilmiş; LED sönükse gri
    const top = Math.max(r, g, b);
    if (top < 20) { k.text.setAttribute('fill', '#5d5d66'); continue; }
    const s = 255 / top, w = 0.4, lvl = 0.45 + 0.55 * (top / 255);
    const mix = (v) => ((v * s + (255 - v * s) * w) * lvl) | 0;
    k.text.setAttribute('fill', `rgb(${mix(r)},${mix(g)},${mix(b)})`);
  }
}

async function pollFrame() {
  try {
    const r = await fetch('/api/frame');
    if (r.ok) paintFrame(new Uint8Array(await r.arrayBuffer()));
  } catch (e) { /* sunucu kapalı */ }
  setTimeout(pollFrame, 66);
}

let statusFails = 0;
let serviceDown = false;
function renderStatus() {
  const st = S.status || {}, info = st.info || {};
  const box = $('#status');
  box.className = 'dev ' + (st.connected && !serviceDown ? 'on' : 'off');
  $('#stState').textContent = serviceDown ? t('Yazılım kapalı')
    : st.connected ? t('Bağlı') : t(st.error || 'Klavye bulunamadı');
  const live = st.connected && !serviceDown && prof().kind === 'software' && prof().enabled;
  const rows = [[t('Model'), info.model || '—'], ['Firmware', info.firmware || '—'],
    [t('Kare hızı'), live ? `${st.fps} fps` : '—']];
  $('#devinfo').replaceChildren(...rows.flatMap(([k, v]) => [el('dt', { text: k }), el('dd', { text: v })]));
}

async function pollStatus() {
  try {
    const st = await api('/api/status');
    if (S.status && S.status.boot && st.boot !== S.status.boot) return location.reload();   // yazılım yeniden başladı
    S.status = st;
    statusFails = 0; serviceDown = false;
    if (st.rev > (S.rev || 0) && !saveTimer && !saving) await syncStore();
  } catch (e) {
    serviceDown = true;
    if (++statusFails >= 3) closeWindow();     // tepsiden "Çıkış" denmiş: pencere de kapansın
  }
  renderStatus();
  setTimeout(pollStatus, 700);
}

// ---------------------------------------------------------------- üst çubuk ve profil listesi
function syncBright() {
  const p = prof(), b = $('#brightness'), hw = p.kind === 'hardware';
  if (document.activeElement !== b) {
    b.max = hw ? 4 : 1; b.step = hw ? 1 : 0.01;
    b.value = hw ? p.hw.brightness : p.brightness;
  }
  $('#brightOut').textContent = hw ? `${p.hw.brightness}/4` : Math.round(p.brightness * 100) + '%';
  syncRange(b);
}

function renderHeader() {
  const p = prof();
  $('#profiles').replaceChildren(...S.store.profiles.map((x) => el('button', {
    class: 'prow' + (x.id === p.id ? ' active' : ''),
    title: `${x.name} — ${t(x.kind === 'software' ? 'Canlı efektler' : 'Klavye hafızası')}`,
    onclick: () => { if (x.id !== S.store.active) { S.store.active = x.id; curLayer = null; renderAll(); save(); } } },
    icon(x.kind === 'software' ? 'live' : 'chip'),
    el('span', { class: 'pn', text: x.name }))));
  syncBright();
  $('#power').classList.toggle('on', p.enabled);
  $('#powerText').textContent = t(p.enabled ? 'Açık' : 'Kapalı');
  $('#pDel').disabled = S.store.profiles.length < 2;
  $('#tabSw').classList.toggle('active', p.kind === 'software');
  $('#tabHw').classList.toggle('active', p.kind === 'hardware');
}

function renderAll() { renderHeader(); renderView(); renderStatus(); }

function setLang(lang) {
  LANG = lang === 'en' ? 'en' : 'tr';
  applyStatic();
  buildChips();
  updateSel();
  renderAll();
}

function bindHeader() {
  $('#pNew').onclick = async () => {
    const name = await ask(t('Yeni profilin adı:'), t('Yeni profil'));
    if (!name) return;
    const p = { id: uid(), name, kind: 'software', enabled: true, brightness: 1, layers: [newLayer('gradient')],
      hw: clone(prof().hw) };
    S.store.profiles.push(p); S.store.active = p.id; curLayer = null; renderAll(); save();
  };
  $('#pDup').onclick = () => {
    const p = clone(prof());
    p.id = uid(); p.name += t(' (kopya)'); p.layers.forEach((l) => { l.id = uid(); });
    S.store.profiles.push(p); S.store.active = p.id; curLayer = null; renderAll(); save();
  };
  $('#pRen').onclick = async () => {
    const name = await ask(t('Profil adı:'), prof().name);
    if (name) { prof().name = name; renderHeader(); save(); }
  };
  $('#pDel').onclick = async () => {
    if (S.store.profiles.length < 2 || !(await ask(t('“{name}” profili silinsin mi?', { name: prof().name })))) return;
    S.store.profiles = S.store.profiles.filter((x) => x.id !== S.store.active);
    S.store.active = S.store.profiles[0].id; curLayer = null; renderAll(); save();
  };
  $('#brightness').oninput = (e) => {
    const p = prof();
    if (p.kind === 'hardware') { p.hw.brightness = +e.target.value; renderView(); } else p.brightness = +e.target.value;
    save();
  };
  $('#power').onclick = () => { prof().enabled = !prof().enabled; renderHeader(); save(); };
  $('#tabSw').onclick = () => { prof().kind = 'software'; renderAll(); save(); };
  $('#tabHw').onclick = () => { prof().kind = 'hardware'; renderAll(); save(); };

  const dlg = $('#settings');
  const drawSettings = () => {
    const st = S.store.settings;
    const on = st.hotkeys;
    const failed = (S.status && S.status.hotkeysFailed) || [];
    document.querySelectorAll('#lang button').forEach((b) => b.classList.toggle('active', b.dataset.lang === LANG));
    $('#fpsOut').textContent = st.fps + ' fps';
    $('#hotkeys').checked = on;
    $('#hotkeyList').className = 'keys' + (on ? '' : ' off');
    $('#hotkeyList').replaceChildren(...(S.hotkeys || []).flatMap((h) => [
      el('kbd', { text: h.keys }),
      el('span', { text: t(h.action) + (on && failed.includes(h.keys) ? t(' — başka bir program kullanıyor') : '') })]));
    const i = (S.status && S.status.info) || {};
    $('#about').textContent = `KB500 Studio ${S.version || ''}` + (i.model ? ` · ${i.model} · firmware ${i.firmware}` : '');
  };
  $('#settingsBtn').onclick = () => {
    const st = S.store.settings;
    $('#fps').value = st.fps; syncRange($('#fps'));
    $('#onExit').value = st.onExit;
    $('#autostart').checked = S.autostart;
    drawSettings();
    dlg.showModal();
  };
  document.querySelectorAll('#lang button').forEach((b) => {
    b.onclick = () => { S.store.settings.lang = b.dataset.lang; save(); setLang(b.dataset.lang); drawSettings(); };
  });
  $('#hotkeys').onchange = (e) => {
    S.store.settings.hotkeys = e.target.checked; save();
    setTimeout(drawSettings, 1000);     // kayıt sonucunu (başka program kullanıyor mu) göster
    drawSettings();
  };
  $('#import').onclick = () => $('#importFile').click();
  $('#importFile').onchange = async (e) => {
    const file = e.target.files[0];
    e.target.value = '';
    if (!file) return;
    let data;
    try { data = JSON.parse(await file.text()); } catch (err) { return toast(t('Bu dosya okunamadı.')); }
    if (!data || !Array.isArray(data.profiles) || !data.profiles.length) return toast(t('Bu dosyada profil yok.'));
    if (!(await ask(t('Yedekteki {n} profil, şu anki profillerin yerine yüklensin mi?', { n: data.profiles.length })))) return;
    try {
      clearTimeout(saveTimer); saveTimer = null;
      await api('/api/store', data);
      curLayer = null;
      await syncStore();
      renderAll(); drawSettings();
      toast(t('Yedek geri yüklendi.'));
    } catch (err) { toast(t('Yüklenemedi: {e}', { e: err.message })); }
  };
  $('#settingsClose').onclick = () => dlg.close();
  $('#fps').oninput = (e) => { S.store.settings.fps = +e.target.value; $('#fpsOut').textContent = e.target.value + ' fps'; save(); };
  $('#onExit').onchange = (e) => { S.store.settings.onExit = e.target.value; save(); };
  $('#autostart').onchange = async (e) => {
    try { S.autostart = (await api('/api/autostart', { enabled: e.target.checked })).autostart; }
    catch (err) { toast(t('Ayarlanamadı: {e}', { e: err.message })); }
    e.target.checked = S.autostart;
  };
  $('#quit').onclick = async () => {
    if (!(await ask(t('KB500 Studio tamamen kapatılsın mı?\nCanlı efektler durur; klavye kendi hafızasındaki ayara döner.')))) return;
    await api('/api/quit', {}).catch(() => {});
    dlg.close();
    document.body.replaceChildren(el('div', { class: 'empty', text: t('KB500 Studio kapatıldı. Bu pencereyi kapatabilirsin.') }));
    closeWindow();
  };
}

// ---------------------------------------------------------------- alan üreticileri
function field(label, control, opts = {}) {
  const out = opts.value !== undefined ? el('output', { text: opts.value }) : null;
  const f = el('label', { class: 'field' + (opts.wide ? ' wide' : '') + (opts.inline ? ' inline' : '') },
    el('span', {}, label, out), control);
  f.out = out;
  return f;
}

function rangeField(label, obj, key, min, max, step, unit = '', fmt = (v) => v) {
  const input = el('input', { type: 'range', min, max, step, value: obj[key] });
  const f = field(label, input, { value: fmt(obj[key]) + unit });
  input.oninput = () => { obj[key] = +input.value; f.out.textContent = fmt(obj[key]) + unit; save(); };
  return f;
}

// Renk seçici + hazır renkler
function colorPick(value, onpick) {
  const inp = el('input', { type: 'color', value, oninput: (e) => onpick(e.target.value) });
  return el('div', { class: 'cpick' }, inp, el('div', { class: 'sws' }, SWATCHES.map((c) => {
    const b = el('button', { class: 'swb', title: c, onclick: (e) => { e.preventDefault(); inp.value = c; onpick(c); } });
    b.style.background = c;
    return b;
  })));
}

function paletteField(label, obj, key) {
  const wrap = el('div', { class: 'field wide' });
  const grad = (pal) => `linear-gradient(90deg, ${pal.concat([pal[0]]).join(', ')})`;
  const draw = () => {
    const pal = obj[key];
    const bar = el('div', { class: 'palbar' });
    bar.style.background = grad(pal);
    wrap.replaceChildren(
      el('span', { text: label }),
      el('div', { class: 'pal' },
        pal.map((c, i) => el('span', { class: 'sw' },
          el('input', { type: 'color', value: c, oninput: (e) => { pal[i] = e.target.value; save(); bar.style.background = grad(pal); } }),
          pal.length > 1 && el('button', { text: '×', title: t('Rengi kaldır'), onclick: (e) => {
            e.preventDefault(); pal.splice(i, 1); save(); draw(); } }))),
        pal.length < 12 && el('button', { class: 'ib', title: t('Renk ekle'), onclick: (e) => {
          e.preventDefault(); pal.push(pal[pal.length - 1]); save(); draw(); } }, icon('plus')),
        el('select', { onchange: (e) => {
          if (e.target.value) { obj[key] = clone(S.palettes[e.target.value]); save(); draw(); } } },
          el('option', { value: '', text: t('Hazır palet…') }),
          Object.keys(S.palettes).map((n) => el('option', { value: n, text: t(PALETTE_LABELS[n] || n) })))),
      bar);
  };
  draw();
  return wrap;
}

function paintField(obj, key) {
  const wrap = el('div', { class: 'field wide' });
  const draw = () => {
    const map = obj[key];
    const used = [...new Set(Object.values(map))].slice(0, 14);
    wrap.replaceChildren(
      el('span', { text: t('Tuş boyama — önce yukarıdaki klavyeden tuş seç, sonra boya') }),
      el('div', { class: 'rowbtn' },
        colorPick(paintColor, (c) => { paintColor = c; }),
        el('button', { class: 'primary', text: t('Seçili tuşları boya'), onclick: () => {
          if (!sel.size) return toast(t('Önce klavyeden tuş seç.'));
          sel.forEach((i) => { map[i] = paintColor; }); save(); draw(); } }),
        el('button', { text: t('Seçililerin rengini sil'), onclick: () => { sel.forEach((i) => delete map[i]); save(); draw(); } }),
        el('button', { class: 'danger', text: t('Tümünü temizle'), onclick: async () => {
          if (await ask(t('Tüm tuş renkleri silinsin mi?'))) { obj[key] = {}; save(); draw(); } } })),
      used.length ? el('div', { class: 'pal' }, el('span', { class: 'muted', text: t('Kullanılan renkler:') }),
        used.map((c) => {
          const b = el('button', { class: 'used', title: t('{c} — bu renkteki tuşları seç (Shift: yalnızca rengi al)', { c }), onclick: (e) => {
            paintColor = c;
            if (!e.shiftKey) { sel.clear(); Object.entries(map).forEach(([i, v]) => { if (v === c) sel.add(+i); }); updateSel(); }
            draw(); } });
          b.style.background = c;
          return b;
        })) : null);
  };
  draw();
  return wrap;
}

function paramField(spec, obj) {
  const key = spec.key;
  const label = t(spec.label);
  if (spec.type === 'range') {
    return rangeField(label, obj, key, spec.min, spec.max, spec.step, t(spec.unit || ''),
      (v) => (Math.round(v * 100) / 100));
  }
  if (spec.type === 'color') {
    return field(label, colorPick(obj[key], (c) => { obj[key] = c; save(); }));
  }
  if (spec.type === 'select') {
    return field(label, el('select', { onchange: (e) => { obj[key] = e.target.value; save(); } },
      spec.options.map(([v, text]) => el('option', { value: v, text: t(text), selected: obj[key] === v }))));
  }
  if (spec.type === 'bool') {
    return field(label, el('input', { type: 'checkbox', checked: obj[key], onchange: (e) => { obj[key] = e.target.checked; save(); } }),
      { inline: true });
  }
  if (spec.type === 'palette') return paletteField(label, obj, key);
  if (spec.type === 'keymap') return paintField(obj, key);
  return null;
}

// ---------------------------------------------------------------- görünümler
function renderView() {
  $('#view').replaceChildren(prof().kind === 'software' ? softwareView() : hardwareView());
}

function softwareView() {
  const p = prof();
  if (!p.layers.find((l) => l.id === curLayer)) curLayer = p.layers.length ? p.layers[p.layers.length - 1].id : null;
  const typeSel = el('select', {}, S.effects.map((e) => el('option', { value: e.type, text: t(e.label) })));
  const move = (i, d) => {
    const j = i + d;
    if (j < 0 || j >= p.layers.length) return;
    [p.layers[i], p.layers[j]] = [p.layers[j], p.layers[i]];
    save(); renderView();
  };
  const rows = p.layers.map((l, i) => el('div', {
    class: 'layer' + (l.id === curLayer ? ' active' : '') + (l.enabled ? '' : ' dis'),
    onclick: () => { curLayer = l.id; renderView(); } },
    el('input', { type: 'checkbox', checked: l.enabled, title: t('Katmanı aç / kapat'),
      onclick: (e) => e.stopPropagation(), onchange: (e) => { l.enabled = e.target.checked; save(); renderView(); } }),
    el('div', { class: 'nm' }, el('b', { text: l.name }),
      el('span', { text: t(effect(l.type).label) + (l.keys ? ' · ' + t('{n} tuş', { n: l.keys.length }) : '') })),
    el('div', { class: 'acts' },
      el('button', { class: 'ib', title: t('Üste taşı'), disabled: i === p.layers.length - 1,
        onclick: (e) => { e.stopPropagation(); move(i, 1); } }, icon('up')),
      el('button', { class: 'ib', title: t('Alta taşı'), disabled: i === 0,
        onclick: (e) => { e.stopPropagation(); move(i, -1); } }, icon('down')),
      el('button', { class: 'ib danger', title: t('Katmanı sil'), onclick: (e) => {
        e.stopPropagation(); p.layers.splice(i, 1); save(); renderView(); } }, icon('x'))),
  )).reverse();

  const left = el('div', {},
    el('div', { class: 'cap sect', text: t('Katmanlar') }),
    el('div', { class: 'addrow' }, typeSel, el('button', { class: 'primary', text: t('Ekle'), title: t('Katman ekle'), onclick: () => {
      const l = newLayer(typeSel.value);
      if (sel.size && sel.size < S.layout.keys.length && l.type !== 'paint') l.keys = [...sel].sort((a, b) => a - b);
      p.layers.push(l); curLayer = l.id; save(); renderView(); } })),
    el('div', { class: 'layers' }, rows.length ? rows : el('div', { class: 'empty', text: t('Henüz katman yok. Yukarıdan bir efekt ekle.') })),
    el('p', { class: 'note', text: t('Üstteki katman alttakinin üzerine çizilir. Tuş seçiliyken eklenen katman yalnızca o tuşlara uygulanır.') }));

  const layer = p.layers.find((l) => l.id === curLayer);
  return el('div', { class: 'cols' }, left,
    layer ? layerEditor(layer) : el('div', { class: 'empty', text: t('Düzenlemek için bir katman seç.') }));
}

function layerEditor(l) {
  const eff = effect(l.type);
  const keysInfo = el('output', { text: l.keys ? t('{n} tuş', { n: l.keys.length }) : t('Tüm tuşlar') });
  return el('div', { class: 'editor' },
    el('h4', { text: t(eff.label) }), el('p', { class: 'desc', text: t(eff.desc) }),
    el('div', { class: 'grid' },
      field(t('Katman adı'), el('input', { type: 'text', value: l.name, maxLength: 60, oninput: (e) => { l.name = e.target.value; save(); },
        onchange: () => renderView() })),
      field(t('Efekt'), el('select', { onchange: (e) => {
        if (l.name === eff.label || l.name === t(eff.label)) l.name = t(effect(e.target.value).label);
        l.type = e.target.value; l.params = defaults(l.type); save(); renderView(); } },
        S.effects.map((e) => el('option', { value: e.type, text: t(e.label), selected: e.type === l.type })))),
      rangeField(t('Opaklık'), l, 'opacity', 0, 1, 0.01, '%', (v) => Math.round(v * 100)),
      field(t('Karışım'), el('select', { onchange: (e) => { l.blend = e.target.value; save(); } },
        S.blends.map((b) => el('option', { value: b, text: t(BLEND_LABELS[b] || b), selected: b === l.blend })))),
      l.type !== 'paint' && el('div', { class: 'field wide' },
        el('span', {}, t('Uygulanacak tuşlar'), keysInfo),
        el('div', { class: 'rowbtn' },
          el('button', { text: t('Seçili tuşlarla sınırla'), onclick: () => {
            if (!sel.size) return toast(t('Önce klavyeden tuş seç.'));
            l.keys = [...sel].sort((a, b) => a - b); save(); renderView(); } }),
          el('button', { text: t('Tüm tuşlar'), disabled: !l.keys, onclick: () => { l.keys = null; save(); renderView(); } }),
          el('button', { text: t('Bu katmanın tuşlarını seç'), disabled: !l.keys, onclick: () => {
            sel.clear(); l.keys.forEach((i) => sel.add(i)); updateSel(); } }))),
    ),
    el('hr'),
    el('div', { class: 'cap sect', text: t('Efekt ayarları') }),
    el('div', { class: 'grid' }, eff.params.map((spec) => paramField(spec, l.params))),
    eff.needsKeys && el('p', { class: 'note', text: t('Bu efekt, hangi tuşa bastığını yalnızca ışığı yakmak için anlık olarak okur; hiçbir şey kaydedilmez.') }),
  );
}

function hardwareView() {
  const p = prof();
  const hw = p.hw;
  const supported = (S.status && S.status.info && S.status.info.modes) || null;
  const modes = S.hwModes.filter((m) => !supported || supported.includes(m.id));
  const mode = S.hwModes.find((m) => m.id === hw.mode) || S.hwModes[0];
  const upd = () => { save(); renderView(); };
  return el('div', {},
    el('div', { class: 'cap sect', text: t('Klavye modları') }),
    el('div', { class: 'modes' }, modes.map((m) => el('button', {
      class: m.id === hw.mode ? 'active' : '', onclick: () => { hw.mode = m.id; upd(); } },
      el('span', { class: 'no', text: pad2(m.id + 1) }), el('span', { class: 'mn', text: t(m.name) })))),
    el('div', { class: 'cap sect', text: t('Mod ayarları') }),
    el('div', { class: 'grid' },
      rangeField(t('Parlaklık'), hw, 'brightness', 0, 4, 1, ' / 4'),
      mode.speed && rangeField(t('Hız'), hw, 'speed', 0, 4, 1, ' / 4'),
      mode.colorful && field(t('Çok renkli (gökkuşağı)'), el('input', { type: 'checkbox', checked: hw.colorful,
        onchange: (e) => { hw.colorful = e.target.checked; upd(); } }), { inline: true }),
      mode.color && !(mode.colorful && hw.colorful) && field(t('Renk'), colorPick(hw.color, (c) => { hw.color = c; save(); })),
      mode.direction && field(t('Yön'), el('div', { class: 'seg' }, [0, 1, 2, 3].map((d) => el('button', {
        class: hw.direction === d ? 'active' : '', text: String(d + 1), onclick: () => { hw.direction = d; upd(); } })))),
      mode.id === 10 && paintField(hw, 'custom'),
    ),
    mode.keys && el('p', { class: 'note', text: t('Bu mod tuşa bastıkça yanar; hiçbir tuşa basmazken klavye karanlık kalır.') }),
    el('p', { class: 'note', text: t('Bu sekmedeki ayarlar klavyenin kendi hafızasına yazılır: bilgisayar kapalıyken veya KB500 Studio ' +
      'çalışmıyorken de aynen görünür. Efektin kendisini klavye çalıştırdığı için yukarıdaki önizleme yalnızca yaklaşık bir temsildir.') }),
  );
}

// ---------------------------------------------------------------- başlat
(async function init() {
  try {
    S = await api('/api/state');
  } catch (e) {
    document.body.replaceChildren(el('div', { class: 'empty', text: t('KB500 Studio çalışmıyor. Başlatıp sayfayı yenile.') }));
    return;
  }
  LANG = S.store.settings.lang === 'en' ? 'en' : 'tr';
  applyStatic();
  buildKeyboard();
  bindHeader();
  renderAll();
  pollFrame();
  pollStatus();
})();
