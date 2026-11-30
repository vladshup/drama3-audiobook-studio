const $ = id => document.getElementById(id);
const STORAGE_KEY = 'drama3-audiobook-ui-v1';
let cfg = null;
let polling = null;
let runtimeBusy = false;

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
      if ([...el.options].some(o => o.value === v)) el.value = v;  // модель/голос могли исчезнуть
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
  setOptions($('voice'), d.voices, d.defaults.voice_ref);
  Object.entries(d.defaults).forEach(([k, v]) => {
    const el = $(k);
    if (!el) return;
    if (typeof v === 'boolean') el.value = v ? '1' : '0';
    else el.value = v;
  });
  const v = d.voices.find(x => x.path === d.defaults.voice_ref);
  if (v) $('voice_text').value = v.transcript;
  syncLabels();
}

function collect() {
  return {
    backend: $('backend').value,
    input_dir: $('input_dir').value.trim(),
    output_dir: $('output_dir').value.trim(),
    model: $('model').value,
    mmproj: $('mmproj').value,
    voice_ref: $('voice').value,
    voice_text: $('voice_text').value.trim(),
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

async function pickFolder(target) {
  const r = await fetch('/api/pick', { method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ target }) });
  const j = await r.json();
  if (j.path) { $(target).value = j.path; saveState(); }
}

async function preview() {
  const r = await fetch('/api/preview', { method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ input_dir: $('input_dir').value.trim() }) });
  const j = await r.json();
  const box = $('preview');
  if (!j.files || !j.files.length) { box.innerHTML = '<div class="hint">файлы не найдены</div>'; return; }
  const rows = j.files.map(f => f.error
    ? `<tr><td>${f.file}</td><td colspan="2" style="color:var(--danger)">${f.error}</td></tr>`
    : `<tr><td>${f.file}</td><td>${f.chapters} глав</td><td>${(f.chars/1000).toFixed(1)}k знаков · ${f.first}</td></tr>`).join('');
  box.innerHTML = `<table>${rows}</table>`;
}

async function refreshServer() {
  const pill = $('server-pill');
  try {
    const rt = await (await fetch('/api/runtime')).json();
    if (['checking', 'downloading'].includes(rt.status)) {
      runtimeBusy = true;
      pill.textContent = `runtime: ${rt.progress || 0}%`;
      pill.className = 'pill';
      $('btn_start').disabled = true;
      return;
    }
    runtimeBusy = false;
    $('btn_start').disabled = false;
    const j = await (await fetch('/api/server')).json();
    pill.textContent = j.running ? ('движок: ' + (j.mode || 'готов')) : 'движок: выключен';
    pill.className = 'pill ' + (j.running ? 'on' : 'off');
  } catch (e) {}
}

function fmtEta(sec, status) {
  if (status !== 'running' && status !== 'starting') return '';
  if (!sec || !isFinite(sec)) return 'ETA: считаем…';
  sec = Math.max(0, Math.round(sec));
  if (sec < 60) return `ETA ≈ ${sec} с`;
  const m = Math.floor(sec / 60), s = sec % 60;
  if (m < 60) return `ETA ≈ ${m} мин ${s} с`;
  return `ETA ≈ ${Math.floor(m / 60)} ч ${m % 60} мин`;
}

async function poll() {
  const j = await (await fetch('/api/status')).json();
  const active = ['starting', 'running'].includes(j.status);
  $('status_text').textContent = ({
    idle: 'ожидание', starting: 'загрузка модели…', running: 'озвучивание…',
    done: 'готово', error: 'ошибка', cancelled: 'остановлено'
  })[j.status] || j.status;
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

async function cancelJob() {
  await fetch('/api/cancel', { method: 'POST' });
}

document.addEventListener('DOMContentLoaded', async () => {
  cfg = await (await fetch('/api/defaults')).json();
  applyDefaults(cfg.defaults ? { ...cfg, ...cfg.defaults } : cfg);
  restoreState(loadState());
  syncLabels();
  ['temperature', 'top_p', 'repeat_penalty'].forEach(id => $(id).addEventListener('input', syncLabels));
  document.querySelectorAll('input, select, textarea').forEach(el => {
    el.addEventListener('change', saveState);
    el.addEventListener('input', saveState);
  });
  $('voice').addEventListener('change', () => {
    const v = cfg.voices.find(x => x.path === $('voice').value);
    $('voice_text').value = v ? v.transcript : '';
    saveState();
  });
  document.querySelectorAll('[data-pick]').forEach(b =>
    b.addEventListener('click', () => pickFolder(b.dataset.pick)));
  $('btn_preview').addEventListener('click', preview);
  $('btn_start').addEventListener('click', startJob);
  $('btn_cancel').addEventListener('click', cancelJob);
  $('btn_reset').addEventListener('click', () => {
    localStorage.removeItem(STORAGE_KEY);
    location.reload();
  });
  $('btn_exit').addEventListener('click', async () => {
    await fetch('/api/shutdown', { method: 'POST' });
    document.body.innerHTML = '<div style="padding:40px;font:16px sans-serif">Приложение закрыто. Можно закрыть вкладку.</div>';
  });
  refreshServer();
  setInterval(refreshServer, 5000);
  poll();
});
