const $ = id => document.getElementById(id);
const STORAGE_KEY = 'drama3-audiobook-ui-v1';
const LANG_KEY = 'drama3-lang-v1';
let cfg = null;
let polling = null;
let runtimeBusy = false;
let _voiceLists = { male: [], female: [] };
let LANG = localStorage.getItem(LANG_KEY) || 'ru';

const I18N = {
  ru: {
    page_title: 'Drama 3 · Аудиокниги', title_suffix: 'Аудиокниги',
    subtitle: 'Локальная озвучка книг на llama.cpp · голос из референса · главы в MP3',
    sec_folders: '1. Папки', input_dir: 'Входная папка (.txt, .fb2, .fb2.zip)',
    browse: 'Выбрать…', output_dir: 'Выходная папка',
    preview: 'Предпросмотр глав', preview_hint: 'Главы → внутренние куски ~1200 знаков → один MP3 на главу',
    sec_model: '2. Модель и голос', engine: 'Движок',
    engine_server: 'llama-server /tts (по умолчанию)', engine_cli: 'llama-tts CLI (резервный)',
    backbone: 'Бэкбон', voice: 'Референсный голос (клонирование)',
    voice_text: 'Транскрипт ♂', voice_text_hint: '(можно оставить пустым)',
    voice_dir_male: 'Папка мужских голосов', voice_dir_female: 'Папка женских голосов',
    voice_female: 'Женский голос (♀)', voice_female_text: 'Транскрипт ♀',
    voice_marks_hint: 'Метки ♂ и ♀ в начале реплики переключают голос. Без меток используется ♂.',
    sec_sampling: '3. Параметры генерации', seed: 'Seed', max_frames: 'Макс. кадров (n_predict)',
    ctx: 'Контекст', ngl: 'Слоёв на GPU', skip_existing: 'Пропускать готовые MP3',
    yes: 'да', no: 'нет',
    sampling_hint: 'Для GGUF через llama.cpp оставляем собственное сэмплирование модели (top_k=0, top_p=1) и небольшой repeat_penalty 1.05 против зацикливания. Значения Fish Audio (top_k=30, top_p=0.9) относятся к их SGLang/vLLM-движку и здесь ухудшали ударения. max_new_tokens=3500 нужен для кусков ~1200 знаков.',
    sec_mp3: '4. MP3', mode: 'Режим', cbr_bitrate: 'Битрейт CBR',
    vbr_quality: 'Качество VBR', vbr_hint: '(0 — лучшее)',
    stop: 'Остановить', reset: 'Сбросить настройки', exit: 'Выход', start: 'Начать озвучивание', listen: 'Послушать',
    no_files: 'файлы не найдены', chapters: 'глав', chars: 'знаков',
    engine_label: 'движок:', engine_srv_short: 'llama-server /tts', engine_cli_short: 'llama-tts CLI',
    engine_off: 'движок: выключен', runtime: 'runtime:',
    st_idle: 'ожидание', st_starting: 'загрузка модели…', st_running: 'озвучивание…',
    st_done: 'готово', st_error: 'ошибка', st_cancelled: 'остановлено',
    eta_calc: 'ETA: считаем…', unit_s: 'с', unit_min: 'мин', unit_h: 'ч',
    closed: 'Приложение закрыто. Можно закрыть вкладку.',
  },
  en: {
    page_title: 'Drama 3 · Audiobooks', title_suffix: 'Audiobooks',
    subtitle: 'Local book narration with llama.cpp · voice cloning · one MP3 per chapter',
    sec_folders: '1. Folders', input_dir: 'Input folder (.txt, .fb2, .fb2.zip)',
    browse: 'Browse…', output_dir: 'Output folder',
    preview: 'Preview chapters', preview_hint: 'Chapters → internal ~1200-char chunks → one MP3 per chapter',
    sec_model: '2. Model and voice', engine: 'Engine',
    engine_server: 'llama-server /tts (default)', engine_cli: 'llama-tts CLI (fallback)',
    backbone: 'Backbone', voice: 'Reference voice (cloning)',
    voice_text: 'Male transcript (♂)', voice_text_hint: '(can be left empty)',
    voice_dir_male: 'Male voice folder', voice_dir_female: 'Female voice folder',
    voice_female: 'Female voice (♀)', voice_female_text: 'Female transcript (♀)',
    voice_marks_hint: '♂ and ♀ at the start of a reply switch the voice. Unmarked text uses ♂.',
    sec_sampling: '3. Sampling', seed: 'Seed', max_frames: 'Max frames (n_predict)',
    ctx: 'Context', ngl: 'GPU layers', skip_existing: 'Skip existing MP3',
    yes: 'yes', no: 'no',
    sampling_hint: 'For GGUF in llama.cpp we keep the model\'s own audio sampling (top_k=0, top_p=1) and a small repeat_penalty 1.05 against loops. Fish Audio values (top_k=30, top_p=0.9) are for their SGLang/vLLM runtime and caused stress errors here. max_new_tokens=3500 is needed for ~1200-char chunks.',
    sec_mp3: '4. MP3', mode: 'Mode', cbr_bitrate: 'CBR bitrate',
    vbr_quality: 'VBR quality', vbr_hint: '(0 = best)',
    stop: 'Stop', reset: 'Reset settings', exit: 'Exit', start: 'Start narration', listen: 'Listen',
    no_files: 'no files found', chapters: 'chapters', chars: 'chars',
    engine_label: 'engine:', engine_srv_short: 'llama-server /tts', engine_cli_short: 'llama-tts CLI',
    engine_off: 'engine: off', runtime: 'runtime:',
    st_idle: 'idle', st_starting: 'loading model…', st_running: 'narrating…',
    st_done: 'done', st_error: 'error', st_cancelled: 'stopped',
    eta_calc: 'ETA: estimating…', unit_s: 's', unit_min: 'min', unit_h: 'h',
    closed: 'Application closed. You can close this tab.',
  },
};

function t(key) {
  return (I18N[LANG] && I18N[LANG][key]) || I18N.ru[key] || key;
}

function applyLang(lang) {
  LANG = lang;
  localStorage.setItem(LANG_KEY, lang);
  document.documentElement.lang = lang;
  document.querySelectorAll('[data-i18n]').forEach(el => { el.textContent = t(el.dataset.i18n); });
  $('btn_lang').textContent = lang === 'ru' ? 'EN' : 'RU';
  $('btn_lang').title = lang === 'ru' ? 'Switch to English' : 'Переключиться на русский';
  refreshServer();
  poll();
}

function saveState() {
  try { localStorage.setItem(STORAGE_KEY, JSON.stringify(collect())); } catch (e) {}
}

function loadState() {
  try { return JSON.parse(localStorage.getItem(STORAGE_KEY) || 'null'); } catch (e) { return null; }
}

function restoreState(saved) {
  if (!saved) return;
  for (const [k, v] of Object.entries(saved)) {
    const el = $(k);
    if (!el) continue;
    if (k === 'skip_existing') { el.value = v ? '1' : '0'; continue; }
    if (el.tagName === 'SELECT') {
      if ([...el.options].some(o => o.value === v)) el.value = v;
    } else if (el.type === 'checkbox') {
      el.checked = !!v;
    } else {
      el.value = v;
    }
  }
}

function setOptions(el, items, selected, labelFn = x => x.split('\\').pop()) {
  el.innerHTML = '';
  items.forEach(x => {
    const o = document.createElement('option');
    o.value = typeof x === 'string' ? x : x.path;
    o.textContent = typeof x === 'string' ? labelFn(x) : (x.name || x.path.split('\\').pop());
    if (o.value === selected) o.selected = true;
    el.appendChild(o);
  });
}

function syncLabels() {
  ['temperature', 'top_p', 'repeat_penalty'].forEach(id => {
    $(id + '_v').textContent = Number($(id).value).toFixed(2);
  });
}

function applyDefaults(d) {
  $('input_dir').value = d.input_dir;
  $('output_dir').value = d.output_dir;
  setOptions($('model'), d.models, d.defaults.model);
  setOptions($('mmproj'), d.mmprojs, d.defaults.mmproj);
  cfg = d;
  setOptions($('voice'), d.male_voices || [], d.defaults.voice_ref);
  setOptions($('voice_female'), d.female_voices || [], d.defaults.voice_female_ref);
  Object.entries(d.defaults).forEach(([k, v]) => {
    const el = $(k);
    if (!el) return;
    if (typeof v === 'boolean') el.value = v ? '1' : '0';
    else el.value = v;
  });
  const v = (d.male_voices || []).find(x => x.path === d.defaults.voice_ref);
  if (v) $('voice_text').value = v.transcript;
  const vf = (d.female_voices || []).find(x => x.path === d.defaults.voice_female_ref);
  if (vf) $('voice_female_text').value = vf.transcript;
  syncLabels();
}

function collect() {
  return {
    backend: $('backend').value,
    input_dir: $('input_dir').value.trim(),
    output_dir: $('output_dir').value.trim(),
    model: $('model').value,
    mmproj: $('mmproj').value,
    voice_dir_male: $('voice_dir_male').value.trim(),
    voice_dir_female: $('voice_dir_female').value.trim(),
    voice_ref: $('voice').value,
    voice_text: $('voice_text').value.trim(),
    voice_female_ref: $('voice_female').value,
    voice_female_text: $('voice_female_text').value.trim(),
    temperature: Number($('temperature').value),
    top_k: Number($('top_k').value),
    top_p: Number($('top_p').value),
    seed: Number($('seed').value),
    repeat_penalty: Number($('repeat_penalty').value),
    n_predict: Number($('n_predict').value),
    ctx: Number($('ctx').value),
    ngl: Number($('ngl').value),
    mp3_mode: $('mp3_mode').value,
    mp3_kbps: Number($('mp3_kbps').value),
    mp3_vbr_q: Number($('mp3_vbr_q').value),
    skip_existing: $('skip_existing').value === '1',
  };
}

async function syncBackend() {
  try {
    await fetch('/api/backend', { method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({ backend: $('backend').value }) });
  } catch (e) {}
  refreshServer();
}

async function refreshVoiceLists() {
  const r = await fetch('/api/voices', { method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ male: $('voice_dir_male').value.trim(),
                           female: $('voice_dir_female').value.trim() }) });
  const j = await r.json();
  const male = j.male || [], female = j.female || [];
  _voiceLists = { male, female };
  const selM = male.some(x => x.path === $('voice').value) ? $('voice').value : cfg?.defaults?.voice_ref;
  const selF = female.some(x => x.path === $('voice_female').value) ? $('voice_female').value : cfg?.defaults?.voice_female_ref;
  setOptions($('voice'), male, selM);
  setOptions($('voice_female'), female, selF);
  const vm = male.find(x => x.path === $('voice').value);
  const vf = female.find(x => x.path === $('voice_female').value);
  $('voice_text').value = vm ? vm.transcript : '';
  $('voice_female_text').value = vf ? vf.transcript : '';
}

async function pickFolder(target) {
  const r = await fetch('/api/pick', { method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ target }) });
  const j = await r.json();
  if (j.path) { $(target).value = j.path; saveState(); refreshVoiceLists(); }
}

async function preview() {
  const r = await fetch('/api/preview', { method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ input_dir: $('input_dir').value.trim() }) });
  const j = await r.json();
  const box = $('preview');
  if (!j.files || !j.files.length) { box.innerHTML = `<div class="hint">${t('no_files')}</div>`; return; }
  const rows = j.files.map(f => f.error
    ? `<tr><td>${f.file}</td><td colspan="2" style="color:var(--danger)">${f.error}</td></tr>`
    : `<tr><td>${f.file}</td><td>${f.chapters} ${t('chapters')}</td><td>${(f.chars/1000).toFixed(1)}k ${t('chars')} · ${f.first}</td></tr>`).join('');
  box.innerHTML = `<table>${rows}</table>`;
}

async function refreshServer() {
  const pill = $('server-pill');
  try {
    const rt = await (await fetch('/api/runtime')).json();
    if (['checking', 'downloading'].includes(rt.status)) {
      runtimeBusy = true;
      pill.textContent = `${t('runtime')} ${rt.progress || 0}%`;
      pill.className = 'pill';
      $('btn_start').disabled = true;
      return;
    }
    runtimeBusy = false;
    $('btn_start').disabled = false;
    const j = await (await fetch('/api/server')).json();
    const name = j.mode === 'llama-server /tts' ? t('engine_srv_short') : t('engine_cli_short');
    pill.textContent = j.running ? `${t('engine_label')} ${name}` : t('engine_off');
    pill.className = 'pill ' + (j.running ? 'on' : 'off');
  } catch (e) {}
}

function fmtEta(sec, status) {
  if (status !== 'running' && status !== 'starting') return '';
  if (!sec || !isFinite(sec)) return t('eta_calc');
  sec = Math.max(0, Math.round(sec));
  if (sec < 60) return `ETA ≈ ${sec} ${t('unit_s')}`;
  const m = Math.floor(sec / 60), s = sec % 60;
  if (m < 60) return `ETA ≈ ${m} ${t('unit_min')} ${s} ${t('unit_s')}`;
  return `ETA ≈ ${Math.floor(m / 60)} ${t('unit_h')} ${m % 60} ${t('unit_min')}`;
}

async function poll() {
  const j = await (await fetch('/api/status')).json();
  const active = ['starting', 'running'].includes(j.status);
  const statuses = { idle: t('st_idle'), starting: t('st_starting'), running: t('st_running'),
                     done: t('st_done'), error: t('st_error'), cancelled: t('st_cancelled') };
  $('status_text').textContent = statuses[j.status] || j.status;
  $('counter').textContent = `${j.done} / ${j.total || 0}`;
  $('eta').textContent = fmtEta(j.eta_seconds, j.status);
  $('rtf').textContent = j.rtf ? `RTF ${j.rtf.toFixed(3)}` : '';
  $('progress_bar').style.width = j.total ? `${100 * j.done / j.total}%` : '0%';
  $('current').textContent = [j.book, j.chapter].filter(Boolean).join(' · ');
  $('log').textContent = j.log.join('\n');
  $('log').scrollTop = $('log').scrollHeight;
  $('btn_start').disabled = active || runtimeBusy;
  $('btn_cancel').disabled = !active;
  if (!active && polling) { clearInterval(polling); polling = null; refreshServer(); }
}

async function startJob() {
  const r = await fetch('/api/start', { method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(collect()) });
  const j = await r.json();
  if (!j.ok) { alert(j.message); return; }
  $('btn_start').disabled = true;
  $('btn_cancel').disabled = false;
  if (!polling) polling = setInterval(poll, 1000);
  poll();
}

async function listenVoice(sel, folderId, btn) {
  const path = $(sel).value;
  const folder = $(folderId).value.trim();
  if (!path) return;
  const url = '/api/voice_file?path=' + encodeURIComponent(path) + '&dir=' + encodeURIComponent(folder);
  const audio = new Audio(url);
  audio.onerror = () => alert('WAV не найден: ' + path);
  await audio.play();
}

async function cancelJob() {
  await fetch('/api/cancel', { method: 'POST' });
}

document.addEventListener('DOMContentLoaded', async () => {
  cfg = await (await fetch('/api/defaults')).json();
  applyDefaults(cfg.defaults ? { ...cfg, ...cfg.defaults } : cfg);
  restoreState(loadState());
  applyLang(LANG);
  syncLabels();
  ['temperature', 'top_p', 'repeat_penalty'].forEach(id => $(id).addEventListener('input', syncLabels));
  document.querySelectorAll('input, select, textarea').forEach(el => {
    el.addEventListener('change', saveState);
    el.addEventListener('input', saveState);
  });
  [['voice', 'voice_text', 'male'], ['voice_female', 'voice_female_text', 'female']].forEach(([sel, area, kind]) => {
    $(sel).addEventListener('change', () => {
      const list = kind === 'male' ? (_voiceLists.male || []) : (_voiceLists.female || []);
      const v = list.find(x => x.path === $(sel).value);
      $(area).value = v ? v.transcript : '';
      saveState();
    });
  });
  ['voice_dir_male', 'voice_dir_female'].forEach(id => {
    $(id).addEventListener('change', refreshVoiceLists);
  });
  $('backend').addEventListener('change', () => { syncBackend(); saveState(); });
  document.querySelectorAll('[data-pick]').forEach(b =>
    b.addEventListener('click', () => pickFolder(b.dataset.pick)));
  $('btn_preview').addEventListener('click', preview);
  $('btn_start').addEventListener('click', startJob);
  $('btn_cancel').addEventListener('click', cancelJob);
  $('btn_listen_male').addEventListener('click', () => listenVoice('voice', 'voice_dir_male', $('btn_listen_male')));
  $('btn_listen_female').addEventListener('click', () => listenVoice('voice_female', 'voice_dir_female', $('btn_listen_female')));
  $('btn_lang').addEventListener('click', () => applyLang(LANG === 'ru' ? 'en' : 'ru'));
  $('btn_reset').addEventListener('click', () => {
    localStorage.removeItem(STORAGE_KEY);
    location.reload();
  });
  $('btn_exit').addEventListener('click', async () => {
    await fetch('/api/shutdown', { method: 'POST' });
    document.body.innerHTML = `<div style="padding:40px;font:16px sans-serif">${t('closed')}</div>`;
  });
  await refreshVoiceLists();
  syncBackend();
  setInterval(refreshServer, 5000);
  poll();
});
