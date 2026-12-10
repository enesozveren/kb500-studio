'use strict';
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

// ---------------------------------------------------------------- yardımcılar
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
  return n;
}
const uid = () => Math.random().toString(36).slice(2, 12);
const clone = (o) => JSON.parse(JSON.stringify(o));
const prof = () => S.store.profiles.find((p) => p.id === S.store.active) || S.store.profiles[0];
const effect = (type) => S.effects.find((e) => e.type === type);

async function api(path, body) {
  const opt = body === undefined ? {} : {
    method: 'POST', headers: { 'Content-Type': 'application/json', 'X-KB500': '1' }, body: JSON.stringify(body) };
  const r = await fetch(path, opt);
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || r.statusText);
  return r.json();
}

function toast(msg) {
  document.querySelectorAll('.toast').forEach((t) => t.remove());
  const t = el('div', { class: 'toast', text: msg });
  document.body.append(t);
  setTimeout(() => t.remove(), 3500);
}

let saving = 0;
function save() {
  clearTimeout(saveTimer);
  saveTimer = setTimeout(async () => {
    saveTimer = null;
    saving++;
    try {
      const r = await api('/api/store', S.store);
      S.rev = Math.max(S.rev || 0, r.rev || 0);
    } catch (e) { toast('Kaydedilemedi: ' + e.message); }
    saving--;
  }, 80);
}

// Kısayol tuşu veya tepsi menüsü profili değiştirdiyse arayüzü sunucudaki duruma eşitle
async function syncStore() {
  const r = await api('/api/store');
  S.store = r.store; S.rev = r.rev;
  renderAll();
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
  return { id: uid(), name: effect(type).label, type, enabled: true, opacity: 1, blend: 'normal', keys: null,
    params: defaults(type) };
}

// ---------------------------------------------------------------- klavye çizimi
function buildKeyboard() {
  const svg = $('#kb');
  const L = S.layout;
  svg.setAttribute('viewBox', `0 0 ${L.width} ${L.height}`);
  svg.replaceChildren();
  for (const k of L.keys) {
    const g = document.createElementNS(SVGNS, 'g');
    g.setAttribute('class', 'key');
    g.dataset.idx = k.idx;
    const rect = document.createElementNS(SVGNS, 'rect');
    const left = k.name === 'Enter' ? 0 : 4;   // ISO Enter soldaki tuşun üstüne binmesin
    rect.setAttribute('x', k.x - left); rect.setAttribute('y', k.y - 4);
    rect.setAttribute('width', k.w + 4 + left); rect.setAttribute('height', k.h + 8);
    rect.setAttribute('rx', 5);
    const text = document.createElementNS(SVGNS, 'text');
    text.setAttribute('x', k.x + k.w / 2); text.setAttribute('y', k.y + k.h / 2);
    text.textContent = k.label;
    const title = document.createElementNS(SVGNS, 'title');
    title.textContent = k.name;
    g.append(rect, text, title);
    svg.append(g);
    keyEls.set(k.idx, { g, rect, text });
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

  const chips = $('#chips');
  chips.replaceChildren(
    el('button', { class: 'chip', text: 'Tümü', onclick: () => { L.keys.forEach((k) => sel.add(k.idx)); updateSel(); } }),
    el('button', { class: 'chip', text: 'Hiçbiri', onclick: () => { sel.clear(); updateSel(); } }),
    el('button', { class: 'chip', text: 'Tersi', onclick: () => {
      L.keys.forEach((k) => (sel.has(k.idx) ? sel.delete(k.idx) : sel.add(k.idx))); updateSel(); } }),
    ...Object.entries(L.groups).map(([g, idxs]) => el('button', {
      class: 'chip', text: GROUP_LABELS[g] || g, title: 'Shift ile tıkla: seçime ekle',
      onclick: (e) => { if (!e.shiftKey) sel.clear(); idxs.forEach((i) => sel.add(i)); updateSel(); } })),
  );
  updateSel();
}

function updateSel() {
  for (const [idx, k] of keyEls) k.g.classList.toggle('sel', sel.has(idx));
  $('#selCount').textContent = sel.size ? `${sel.size} tuş seçili` : 'Tıkla veya sürükleyerek tuş seç';
}

function paintFrame(buf) {
  for (const [idx, k] of keyEls) {
    const r = buf[idx * 3], g = buf[idx * 3 + 1], b = buf[idx * 3 + 2];
    const dr = 26 + r * 0.898, dg = 28 + g * 0.89, db = 34 + b * 0.866;
    k.rect.setAttribute('fill', `rgb(${dr | 0},${dg | 0},${db | 0})`);
    k.text.setAttribute('fill', 0.299 * dr + 0.587 * dg + 0.114 * db > 150 ? '#000' : '#fff');
  }
}

async function pollFrame() {
  try {
    const r = await fetch('/api/frame');
    if (r.ok) paintFrame(new Uint8Array(await r.arrayBuffer()));
  } catch (e) { /* sunucu kapalı */ }
  setTimeout(pollFrame, 66);
}

async function pollStatus() {
  const pill = $('#status');
  try {
    const st = await api('/api/status');
    if (S.status && S.status.boot && st.boot !== S.status.boot) return location.reload();   // yazılım yeniden başladı
    S.status = st;
    statusFails = 0;
    if (st.rev > (S.rev || 0) && !saveTimer && !saving) await syncStore();
    if (st.connected) {
      pill.className = 'pill on';
      pill.textContent = `Bağlı · ${st.info.model || 'KB500'} · FW ${st.info.firmware || '?'}` +
        (prof().kind === 'software' ? ` · ${st.fps} fps` : '');
    } else {
      pill.className = 'pill off';
      pill.textContent = st.error || 'Klavye bulunamadı';
    }
  } catch (e) {
    pill.className = 'pill off';
    pill.textContent = 'Yazılım kapalı';
    if (++statusFails >= 3) closeWindow();     // tepsiden "Çıkış" denmiş: pencere de kapansın
  }
  setTimeout(pollStatus, 700);
}
let statusFails = 0;

// ---------------------------------------------------------------- üst çubuk
function renderHeader() {
  const p = prof();
  $('#profile').replaceChildren(...S.store.profiles.map((x) =>
    el('option', { value: x.id, text: x.name, selected: x.id === p.id })));
  $('#brightness').value = p.brightness;
  $('#brightness').disabled = p.kind !== 'software';
  $('#power').classList.toggle('on', p.enabled);
  $('#pDel').disabled = S.store.profiles.length < 2;
  $('#tabSw').classList.toggle('active', p.kind === 'software');
  $('#tabHw').classList.toggle('active', p.kind === 'hardware');
}

function renderAll() { renderHeader(); renderView(); }

function bindHeader() {
  $('#profile').onchange = (e) => { S.store.active = e.target.value; curLayer = null; renderAll(); save(); };
  $('#pNew').onclick = async () => {
    const name = await ask('Yeni profilin adı:', 'Yeni profil');
    if (!name) return;
    const p = { id: uid(), name, kind: 'software', enabled: true, brightness: 1, layers: [newLayer('gradient')],
      hw: clone(prof().hw) };
    S.store.profiles.push(p); S.store.active = p.id; curLayer = null; renderAll(); save();
  };
  $('#pDup').onclick = () => {
    const p = clone(prof());
    p.id = uid(); p.name += ' (kopya)'; p.layers.forEach((l) => { l.id = uid(); });
    S.store.profiles.push(p); S.store.active = p.id; curLayer = null; renderAll(); save();
  };
  $('#pRen').onclick = async () => {
    const name = await ask('Profil adı:', prof().name);
    if (name) { prof().name = name; renderHeader(); save(); }
  };
  $('#pDel').onclick = async () => {
    if (S.store.profiles.length < 2 || !(await ask(`“${prof().name}” profili silinsin mi?`))) return;
    S.store.profiles = S.store.profiles.filter((x) => x.id !== S.store.active);
    S.store.active = S.store.profiles[0].id; curLayer = null; renderAll(); save();
  };
  $('#brightness').oninput = (e) => { prof().brightness = +e.target.value; save(); };
  $('#power').onclick = () => { prof().enabled = !prof().enabled; renderHeader(); save(); };
  $('#tabSw').onclick = () => { prof().kind = 'software'; renderAll(); save(); };
  $('#tabHw').onclick = () => { prof().kind = 'hardware'; renderAll(); save(); };

  const dlg = $('#settings');
  $('#settingsBtn').onclick = () => {
    const st = S.store.settings;
    $('#fps').value = st.fps; $('#fpsOut').textContent = st.fps + ' fps';
    $('#onExit').value = st.onExit;
    $('#autostart').checked = S.autostart;
    drawHotkeys();
    const i = (S.status && S.status.info) || {};
    $('#about').textContent = `KB500 Studio ${S.version || ''}` + (i.model ? ` · ${i.model} · firmware ${i.firmware}` : '');
    dlg.showModal();
  };
  const drawHotkeys = () => {
    const on = S.store.settings.hotkeys;
    const failed = (S.status && S.status.hotkeysFailed) || [];
    $('#hotkeys').checked = on;
    $('#hotkeyList').className = 'keys' + (on ? '' : ' off');
    $('#hotkeyList').replaceChildren(...(S.hotkeys || []).flatMap((h) => [
      el('kbd', { text: h.keys }), el('span', { text: h.action + (on && failed.includes(h.keys) ? ' — başka bir program kullanıyor' : '') })]));
    $('#hotkeyNote').textContent = 'Klavyedeki Fn kısayolları yalnızca “Klavye hafızası” profillerinde etkilidir; ' +
      'canlı efektlerde ışıkları yazılım çizdiği için bu kısayolları kullan.';
  };
  $('#hotkeys').onchange = (e) => {
    S.store.settings.hotkeys = e.target.checked; save();
    setTimeout(drawHotkeys, 1000);     // kayıt sonucunu (başka program kullanıyor mu) göster
    drawHotkeys();
  };
  $('#import').onclick = () => $('#importFile').click();
  $('#importFile').onchange = async (e) => {
    const file = e.target.files[0];
    e.target.value = '';
    if (!file) return;
    let data;
    try { data = JSON.parse(await file.text()); } catch (err) { return toast('Bu dosya okunamadı.'); }
    if (!data || !Array.isArray(data.profiles) || !data.profiles.length) return toast('Bu dosyada profil yok.');
    if (!(await ask(`Yedekteki ${data.profiles.length} profil, şu anki profillerin yerine yüklensin mi?`))) return;
    try {
      clearTimeout(saveTimer); saveTimer = null;
      await api('/api/store', data);
      await syncStore();
      curLayer = null; renderAll();
      toast('Yedek geri yüklendi.');
    } catch (err) { toast('Yüklenemedi: ' + err.message); }
  };
  $('#settingsClose').onclick = () => dlg.close();
  $('#fps').oninput = (e) => { S.store.settings.fps = +e.target.value; $('#fpsOut').textContent = e.target.value + ' fps'; save(); };
  $('#onExit').onchange = (e) => { S.store.settings.onExit = e.target.value; save(); };
  $('#autostart').onchange = async (e) => {
    try { S.autostart = (await api('/api/autostart', { enabled: e.target.checked })).autostart; }
    catch (err) { toast('Ayarlanamadı: ' + err.message); }
    e.target.checked = S.autostart;
  };
  $('#quit').onclick = async () => {
    if (!(await ask('KB500 Studio tamamen kapatılsın mı?\nCanlı efektler durur; klavye kendi hafızasındaki ayara döner.'))) return;
    await api('/api/quit', {}).catch(() => {});
    dlg.close();
    document.body.replaceChildren(el('div', { class: 'empty', text: 'KB500 Studio kapatıldı. Bu pencereyi kapatabilirsin.' }));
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

function paletteField(label, obj, key) {
  const wrap = el('div', { class: 'field wide' });
  const draw = () => {
    const pal = obj[key];
    const bar = el('div', { class: 'palbar' });
    bar.style.background = `linear-gradient(90deg, ${pal.concat(pal.length > 1 ? [pal[0]] : [pal[0]]).join(', ')})`;
    wrap.replaceChildren(
      el('span', { text: label }),
      el('div', { class: 'pal' },
        pal.map((c, i) => el('span', { class: 'sw' },
          el('input', { type: 'color', value: c, oninput: (e) => {
            pal[i] = e.target.value; save();
            bar.style.background = `linear-gradient(90deg, ${pal.concat([pal[0]]).join(', ')})`;
          } }),
          pal.length > 1 && el('button', { text: '×', title: 'Rengi kaldır', onclick: (e) => {
            e.preventDefault(); pal.splice(i, 1); save(); draw(); } }))),
        pal.length < 12 && el('button', { text: '＋', title: 'Renk ekle', onclick: (e) => {
          e.preventDefault(); pal.push(pal[pal.length - 1]); save(); draw(); } }),
        el('select', { onchange: (e) => {
          if (e.target.value) { obj[key] = clone(S.palettes[e.target.value]); save(); draw(); } } },
          el('option', { value: '', text: 'Hazır palet…' }),
          Object.keys(S.palettes).map((n) => el('option', { value: n, text: PALETTE_LABELS[n] || n })))),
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
      el('span', { text: 'Tuş boyama — önce yukarıdaki klavyeden tuş seç, sonra boya' }),
      el('div', { class: 'rowbtn' },
        el('input', { type: 'color', value: paintColor, oninput: (e) => { paintColor = e.target.value; } }),
        el('button', { class: 'primary', text: 'Seçili tuşları boya', onclick: () => {
          if (!sel.size) return toast('Önce klavyeden tuş seç.');
          sel.forEach((i) => { map[i] = paintColor; }); save(); draw(); } }),
        el('button', { text: 'Seçililerin rengini sil', onclick: () => { sel.forEach((i) => delete map[i]); save(); draw(); } }),
        el('button', { class: 'danger', text: 'Tümünü temizle', onclick: async () => {
          if (await ask('Tüm tuş renkleri silinsin mi?')) { obj[key] = {}; save(); draw(); } } })),
      used.length ? el('div', { class: 'pal' }, el('span', { class: 'muted', text: 'Kullanılan renkler:' }),
        used.map((c) => {
          const b = el('button', { title: c + ' — bu renkteki tuşları seç (Shift: yalnızca rengi al)', onclick: (e) => {
            paintColor = c;
            if (!e.shiftKey) { sel.clear(); Object.entries(map).forEach(([i, v]) => { if (v === c) sel.add(+i); }); updateSel(); }
            draw(); } });
          b.style.cssText = `background:${c};width:26px;height:22px;padding:0`;
          return b;
        })) : null);
  };
  draw();
  return wrap;
}

function paramField(spec, obj) {
  const key = spec.key;
  if (spec.type === 'range') {
    return rangeField(spec.label, obj, key, spec.min, spec.max, spec.step, spec.unit || '',
      (v) => (Math.round(v * 100) / 100));
  }
  if (spec.type === 'color') {
    return field(spec.label, el('input', { type: 'color', value: obj[key], oninput: (e) => { obj[key] = e.target.value; save(); } }));
  }
  if (spec.type === 'select') {
    return field(spec.label, el('select', { onchange: (e) => { obj[key] = e.target.value; save(); } },
      spec.options.map(([v, t]) => el('option', { value: v, text: t, selected: obj[key] === v }))));
  }
  if (spec.type === 'bool') {
    return field(spec.label, el('input', { type: 'checkbox', checked: obj[key], onchange: (e) => { obj[key] = e.target.checked; save(); } }),
      { inline: true });
  }
  if (spec.type === 'palette') return paletteField(spec.label, obj, key);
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
  const typeSel = el('select', {}, S.effects.map((e) => el('option', { value: e.type, text: e.label })));
  const move = (i, d) => {
    const j = i + d;
    if (j < 0 || j >= p.layers.length) return;
    [p.layers[i], p.layers[j]] = [p.layers[j], p.layers[i]];
    save(); renderView();
  };
  const rows = p.layers.map((l, i) => el('div', {
    class: 'layer' + (l.id === curLayer ? ' active' : '') + (l.enabled ? '' : ' dis'),
    onclick: () => { curLayer = l.id; renderView(); } },
    el('input', { type: 'checkbox', checked: l.enabled, title: 'Katmanı aç / kapat',
      onclick: (e) => e.stopPropagation(), onchange: (e) => { l.enabled = e.target.checked; save(); renderView(); } }),
    el('div', { class: 'nm' }, el('b', { text: l.name }),
      el('span', { text: effect(l.type).label + (l.keys ? ` · ${l.keys.length} tuş` : '') })),
    el('button', { text: '↑', title: 'Üste taşı', disabled: i === p.layers.length - 1, onclick: (e) => { e.stopPropagation(); move(i, 1); } }),
    el('button', { text: '↓', title: 'Alta taşı', disabled: i === 0, onclick: (e) => { e.stopPropagation(); move(i, -1); } }),
    el('button', { text: '✕', class: 'danger', title: 'Katmanı sil', onclick: (e) => {
      e.stopPropagation(); p.layers.splice(i, 1); save(); renderView(); } }),
  )).reverse();

  const left = el('div', {},
    el('div', { class: 'addrow' }, typeSel, el('button', { class: 'primary', text: '＋ Katman ekle', onclick: () => {
      const l = newLayer(typeSel.value);
      if (sel.size && sel.size < S.layout.keys.length && l.type !== 'paint') l.keys = [...sel].sort((a, b) => a - b);
      p.layers.push(l); curLayer = l.id; save(); renderView(); } })),
    el('div', { class: 'layers' }, rows.length ? rows : el('div', { class: 'empty', text: 'Henüz katman yok. Yukarıdan bir efekt ekle.' })),
    el('p', { class: 'note', text: 'Üstteki katman alttakinin üzerine çizilir. Tuş seçiliyken eklenen katman yalnızca o tuşlara uygulanır.' }));

  const layer = p.layers.find((l) => l.id === curLayer);
  return el('div', { class: 'cols' }, left, layer ? layerEditor(layer) : el('div', { class: 'empty', text: 'Düzenlemek için bir katman seç.' }));
}

function layerEditor(l) {
  const eff = effect(l.type);
  const keysInfo = el('span', { text: l.keys ? `${l.keys.length} tuş` : 'Tüm tuşlar' });
  return el('div', { class: 'editor' },
    el('h4', { text: eff.label }), el('p', { class: 'desc', text: eff.desc }),
    el('div', { class: 'grid' },
      field('Katman adı', el('input', { type: 'text', value: l.name, maxLength: 60, oninput: (e) => { l.name = e.target.value; save(); },
        onchange: () => renderView() })),
      field('Efekt', el('select', { onchange: (e) => {
        if (l.name === eff.label) l.name = effect(e.target.value).label;
        l.type = e.target.value; l.params = defaults(l.type); save(); renderView(); } },
        S.effects.map((e) => el('option', { value: e.type, text: e.label, selected: e.type === l.type })))),
      rangeField('Opaklık', l, 'opacity', 0, 1, 0.01, '%', (v) => Math.round(v * 100)),
      field('Karışım', el('select', { onchange: (e) => { l.blend = e.target.value; save(); } },
        S.blends.map((b) => el('option', { value: b, text: BLEND_LABELS[b] || b, selected: b === l.blend })))),
      l.type !== 'paint' && el('div', { class: 'field wide' },
        el('span', {}, 'Uygulanacak tuşlar', keysInfo),
        el('div', { class: 'rowbtn' },
          el('button', { text: 'Seçili tuşlarla sınırla', onclick: () => {
            if (!sel.size) return toast('Önce klavyeden tuş seç.');
            l.keys = [...sel].sort((a, b) => a - b); save(); renderView(); } }),
          el('button', { text: 'Tüm tuşlar', disabled: !l.keys, onclick: () => { l.keys = null; save(); renderView(); } }),
          el('button', { text: 'Bu katmanın tuşlarını seç', disabled: !l.keys, onclick: () => {
            sel.clear(); l.keys.forEach((i) => sel.add(i)); updateSel(); } }))),
    ),
    el('hr'),
    el('div', { class: 'grid' }, eff.params.map((spec) => paramField(spec, l.params))),
    eff.needsKeys && el('p', { class: 'note', text: 'Bu efekt, hangi tuşa bastığını yalnızca ışığı yakmak için anlık olarak okur; hiçbir şey kaydedilmez.' }),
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
    el('div', { class: 'modes' }, modes.map((m) => el('button', {
      class: m.id === hw.mode ? 'active' : '', text: m.name, onclick: () => { hw.mode = m.id; upd(); } }))),
    el('div', { class: 'grid' },
      rangeField('Parlaklık', hw, 'brightness', 0, 4, 1, ' / 4'),
      mode.speed && rangeField('Hız', hw, 'speed', 0, 4, 1, ' / 4'),
      mode.colorful && field('Çok renkli (gökkuşağı)', el('input', { type: 'checkbox', checked: hw.colorful,
        onchange: (e) => { hw.colorful = e.target.checked; upd(); } }), { inline: true }),
      mode.color && !(mode.colorful && hw.colorful) && field('Renk', el('input', { type: 'color', value: hw.color,
        oninput: (e) => { hw.color = e.target.value; save(); } })),
      mode.direction && field('Yön', el('div', { class: 'seg' }, [0, 1, 2, 3].map((d) => el('button', {
        class: hw.direction === d ? 'active' : '', text: String(d + 1), onclick: () => { hw.direction = d; upd(); } })))),
      mode.id === 10 && paintField(hw, 'custom'),
    ),
    mode.keys && el('p', { class: 'note', text: 'Bu mod tuşa bastıkça yanar; hiçbir tuşa basmazken klavye karanlık kalır.' }),
    el('p', { class: 'note', text: 'Bu sekmedeki ayarlar klavyenin kendi hafızasına yazılır: bilgisayar kapalıyken veya KB500 Studio ' +
      'çalışmıyorken de aynen görünür. Efektin kendisini klavye çalıştırdığı için yukarıdaki önizleme yalnızca yaklaşık bir temsildir.' }),
  );
}

// ---------------------------------------------------------------- başlat
(async function init() {
  try {
    S = await api('/api/state');
  } catch (e) {
    document.body.replaceChildren(el('div', { class: 'empty', text: 'KB500 Studio çalışmıyor. Başlatıp sayfayı yenile.' }));
    return;
  }
  buildKeyboard();
  bindHeader();
  renderAll();
  pollFrame();
  pollStatus();
})();
