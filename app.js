/* Deep Research Agent UI
 * Talks to POST {API}/api/research and reads a newline-delimited JSON stream:
 *   {"type":"stage","stage":"search|reader|writer|critic","status":"running|done|error"}
 *   {"type":"data","key":"search_result|scraped_content|report|feedback","content":"..."}
 *   {"type":"error","message":"..."}
 *   {"type":"done"}
 */
const STAGES = [
  { id: 'search', title: 'Search agent', desc: 'Finding sources' },
  { id: 'reader', title: 'Reader agent', desc: 'Scraping top source' },
  { id: 'writer', title: 'Writer', desc: 'Drafting report' },
  { id: 'critic', title: 'Critic', desc: 'Reviewing draft' },
];
const DATA_KEYS = ['report', 'feedback', 'search_result', 'scraped_content'];
const EMPTY_MSG = {
  report: 'The report will appear here once the writer finishes.',
  feedback: "The critic's review will appear here.",
  search_result: 'Raw search agent output will appear here.',
  scraped_content: 'Scraped page content will appear here.',
};

const $ = (s) => document.querySelector(s);
const el = {
  sidebar: $('#sidebar'), history: $('#history'), hero: $('#hero'), work: $('#work'),
  heroForm: $('#heroForm'), heroInput: $('#heroInput'), crumb: $('#crumb'),
  statusPill: $('#statusPill'), statusText: $('#statusText'), topicTitle: $('#topicTitle'),
  stepper: $('#stepper'), log: $('#log'), content: $('#content'), tabs: $('#tabs'),
  timer: $('#timer'), stopBtn: $('#stopBtn'), scoreBadge: $('#scoreBadge'),
  demo: $('#demoToggle'), api: $('#apiUrl'), toast: $('#toast'),
};

let session = null;      // current research session
let activeTab = 'report';
let ctrl = null;         // AbortController
let timerId = null;
let history = load('dr_history', []);

function load(k, d) { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch { return d; } }
function save(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} }

/* ---------- Settings ---------- */
el.demo.checked = load('dr_demo', false);
el.api.value = load('dr_api', '');
el.demo.onchange = () => save('dr_demo', el.demo.checked);
el.api.onchange = () => save('dr_api', el.api.value.trim());
document.documentElement.dataset.theme = load('dr_theme', 'dark');
$('#themeBtn').onclick = () => {
  const t = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
  document.documentElement.dataset.theme = t; save('dr_theme', t);
};
$('#menuBtn').onclick = () => el.sidebar.classList.toggle('open');

/* ---------- Helpers ---------- */
function toast(msg) {
  el.toast.textContent = msg; el.toast.classList.add('show');
  clearTimeout(toast.t); toast.t = setTimeout(() => el.toast.classList.remove('show'), 1800);
}
const esc = (s) => s.replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const clock = () => new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });

/* Small, safe markdown renderer (escapes HTML first) */
function md(src) {
  if (!src) return '';
  const blocks = [];
  let text = esc(src).replace(/```(\w*)\n([\s\S]*?)```/g, (_, l, c) => { blocks.push(`<pre><code>${c}</code></pre>`); return `\u0000${blocks.length - 1}\u0000`; });
  const inline = (s) => s
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
    .replace(/(^|[^*])\*([^*\n]+)\*/g, '$1<em>$2</em>')
    .replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>')
    .replace(/(^|[\s(])(https?:\/\/[^\s<)]+)/g, '$1<a href="$2" target="_blank" rel="noopener noreferrer">$2</a>');
  const out = []; let list = null, para = [];
  const flushP = () => { if (para.length) { out.push(`<p>${inline(para.join(' '))}</p>`); para = []; } };
  const flushL = () => { if (list) { out.push(`</${list}>`); list = null; } };
  for (const raw of text.split('\n')) {
    const line = raw.trimEnd(); let m;
    if (!line.trim()) { flushP(); flushL(); continue; }
    if (/^\u0000\d+\u0000$/.test(line.trim())) { flushP(); flushL(); out.push(line.trim()); continue; }
    if ((m = line.match(/^(#{1,4})\s+(.*)/))) { flushP(); flushL(); out.push(`<h${m[1].length}>${inline(m[2])}</h${m[1].length}>`); continue; }
    if (/^(-{3,}|\*{3,})$/.test(line.trim())) { flushP(); flushL(); out.push('<hr>'); continue; }
    if ((m = line.match(/^&gt;\s?(.*)/))) { flushP(); flushL(); out.push(`<blockquote>${inline(m[1])}</blockquote>`); continue; }
    if ((m = line.match(/^\s*[-*•]\s+(.*)/))) { flushP(); if (list !== 'ul') { flushL(); out.push('<ul>'); list = 'ul'; } out.push(`<li>${inline(m[1])}</li>`); continue; }
    if ((m = line.match(/^\s*\d+[.)]\s+(.*)/))) { flushP(); if (list !== 'ol') { flushL(); out.push('<ol>'); list = 'ol'; } out.push(`<li>${inline(m[1])}</li>`); continue; }
    flushL(); para.push(line.trim());
  }
  flushP(); flushL();
  return out.join('\n').replace(/\u0000(\d+)\u0000/g, (_, i) => blocks[i]);
}

/* ---------- Rendering ---------- */
function renderStepper() {
  el.stepper.innerHTML = STAGES.map((s, i) => {
    const st = session.stages[s.id];
    const icon = st === 'done' ? '✓' : st === 'error' ? '!' : st === 'running' ? '<span class="spin"></span>' : i + 1;
    return `<li class="step ${st}"><div class="ico">${icon}</div><div><div class="t">${s.title}</div><div class="d">${s.desc}</div></div></li>`;
  }).join('');
}

function renderContent() {
  const text = session.data[activeTab];
  if (text) { el.content.innerHTML = md(text); return; }
  const waiting = session.running;
  el.content.innerHTML = waiting
    ? `<div class="skeleton"><i style="width:40%"></i><i></i><i></i><i style="width:85%"></i><i style="width:60%"></i></div>`
    : `<div class="placeholder">${EMPTY_MSG[activeTab]}</div>`;
}

function renderScore() {
  const m = (session.data.feedback || '').match(/(\d+(?:\.\d+)?)\s*\/\s*10/);
  if (!m) { el.scoreBadge.classList.add('hidden'); return; }
  const v = parseFloat(m[1]);
  el.scoreBadge.textContent = `${m[1]}/10`;
  el.scoreBadge.className = 'badge' + (v < 5 ? ' low' : v < 7.5 ? ' mid' : '');
}

function setStatus(kind, text) {
  el.statusPill.className = 'status-pill ' + kind; el.statusText.textContent = text;
}

function addLog(text, kind = '') {
  const li = document.createElement('li');
  li.className = kind; li.innerHTML = `${esc(text)}<time>${clock()}</time>`;
  el.log.prepend(li);
}

function renderHistory() {
  if (!history.length) { el.history.innerHTML = '<div class="empty-hist">No research yet</div>'; return; }
  el.history.innerHTML = history.map((h) =>
    `<button class="h-item ${session && session.id === h.id ? 'active' : ''}" data-id="${h.id}"><span class="t">${esc(h.topic)}</span><span class="x" data-del="${h.id}" title="Delete">×</span></button>`).join('');
}

function showView(name) {
  el.hero.classList.toggle('hidden', name !== 'hero');
  el.work.classList.toggle('hidden', name !== 'work');
}

function setTab(tab) {
  activeTab = tab;
  el.tabs.querySelectorAll('.tab').forEach((b) => b.classList.toggle('active', b.dataset.tab === tab));
  if (session) renderContent();
}

/* ---------- Events ---------- */
function startTimer() {
  const t0 = Date.now(); clearInterval(timerId);
  timerId = setInterval(() => {
    const s = Math.floor((Date.now() - t0) / 1000);
    el.timer.textContent = String(Math.floor(s / 60)).padStart(2, '0') + ':' + String(s % 60).padStart(2, '0');
  }, 500);
}

function handle(ev) {
  if (ev.type === 'stage') {
    const s = STAGES.find((x) => x.id === ev.stage); if (!s) return;
    session.stages[ev.stage] = ev.status; renderStepper();
    addLog(`${s.title}: ${ev.status === 'running' ? s.desc + '…' : ev.status}`, ev.status === 'done' ? 'ok' : ev.status === 'error' ? 'err' : 'run');
    if (ev.status === 'running') setStatus('running', s.title + ' working');
  } else if (ev.type === 'data' && DATA_KEYS.includes(ev.key)) {
    session.data[ev.key] = ev.content;
    if (ev.key === 'report') setTab('report');
    if (ev.key === 'feedback') renderScore();
    if (ev.key === activeTab) renderContent();
  } else if (ev.type === 'error') {
    throw new Error(ev.message || 'Pipeline error');
  }
}

async function run(topic) {
  topic = topic.trim(); if (!topic) return;
  stop(true);
  session = { id: String(Date.now()), topic, ts: Date.now(), stages: Object.fromEntries(STAGES.map((s) => [s.id, 'pending'])), data: {}, running: true };
  el.log.innerHTML = ''; el.scoreBadge.classList.add('hidden');
  el.topicTitle.textContent = topic; el.crumb.textContent = topic; el.stopBtn.classList.remove('hidden');
  showView('work'); setTab('report'); renderStepper(); renderContent(); renderHistory();
  setStatus('running', 'Starting'); startTimer(); el.sidebar.classList.remove('open');
  addLog('Pipeline started', 'run');

  ctrl = new AbortController();
  try {
    if (el.demo.checked) await demo(topic, ctrl.signal); else await stream(topic, ctrl.signal);
    session.running = false; setStatus('done', 'Complete'); addLog('Research complete', 'ok');
    history = [{ id: session.id, topic, ts: session.ts, stages: session.stages, data: session.data }, ...history.filter((h) => h.id !== session.id)].slice(0, 30);
    save('dr_history', history);
  } catch (e) {
    session.running = false;
    if (e.name === 'AbortError') { setStatus('', 'Stopped'); addLog('Stopped by user', 'err'); }
    else {
      setStatus('error', 'Failed'); addLog(e.message, 'err');
      for (const s of STAGES) if (session.stages[s.id] === 'running') session.stages[s.id] = 'error';
      renderStepper(); toast(e.message);
    }
  } finally {
    clearInterval(timerId); el.stopBtn.classList.add('hidden'); renderContent(); renderHistory(); ctrl = null;
  }
}

function stop(silent) { if (ctrl) { ctrl.abort(); ctrl = null; } if (silent) clearInterval(timerId); }

async function stream(topic, signal) {
  const base = (el.api.value.trim() || '').replace(/\/$/, '');
  const res = await fetch(base + '/api/research', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ topic }), signal,
  }).catch((e) => { if (e.name === 'AbortError') throw e; throw new Error('Cannot reach backend. Start server.py or enable Demo mode.'); });
  if (!res.ok || !res.body) throw new Error(`Backend returned ${res.status}`);
  const reader = res.body.getReader(), dec = new TextDecoder(); let buf = '';
  for (;;) {
    const { done, value } = await reader.read(); if (done) break;
    buf += dec.decode(value, { stream: true }); let i;
    while ((i = buf.indexOf('\n')) >= 0) {
      const line = buf.slice(0, i).trim(); buf = buf.slice(i + 1);
      if (line) handle(JSON.parse(line));
    }
  }
}

/* ---------- Demo mode (simulated pipeline) ---------- */
const sleep = (ms, signal) => new Promise((res, rej) => {
  const t = setTimeout(res, ms);
  signal.addEventListener('abort', () => { clearTimeout(t); rej(new DOMException('Aborted', 'AbortError')); }, { once: true });
});
async function demo(topic, signal) {
  const run = async (id, ms, key, content) => {
    handle({ type: 'stage', stage: id, status: 'running' }); await sleep(ms, signal);
    handle({ type: 'data', key, content }); handle({ type: 'stage', stage: id, status: 'done' });
  };
  await run('search', 1800, 'search_result', `### Top results for "${topic}"\n\n1. **Overview and recent developments** — https://example.com/overview\n   A broad summary of the latest progress and key players.\n2. **Industry analysis 2026** — https://example.com/analysis\n   Market size, trends and forecasts from analysts.\n3. **Expert commentary** — https://example.com/experts\n   Perspectives on risks, limitations and open questions.\n\n> Demo data. Connect the backend to get real results.`);
  await run('reader', 1800, 'scraped_content', `## Scraped: Overview and recent developments\n\nThis is placeholder scraped text for **${topic}**. In live mode, the reader agent picks the most relevant URL from the search results and returns its extracted content here.\n\n- Key point one about the topic\n- Key point two with supporting detail\n- Key point three on outlook`);
  await run('writer', 2200, 'report', `# ${topic}\n\n## Executive summary\n\nThis demo report shows how a finished write-up renders: headings, lists, quotes, links and emphasis. Replace it with real output by turning off **Demo mode** and running the Flask backend.\n\n## Key findings\n\n- **Finding one:** a concise, evidence-backed statement.\n- **Finding two:** another insight with context.\n- **Finding three:** implications and trade-offs.\n\n## Analysis\n\nThe writer chain receives the search results and scraped content, then synthesises them into a structured narrative. Sections, tables of evidence and citations are all rendered here.\n\n> A good report separates what is known from what is still uncertain.\n\n## Conclusion\n\nSummarise the outlook and recommended next steps.\n\n## Sources\n\n- https://example.com/overview\n- https://example.com/analysis`);
  await run('critic', 1600, 'feedback', `## Critic review\n\n**Score: 8/10**\n\n### Strengths\n- Clear structure and logical flow\n- Claims are tied to sources\n\n### Weaknesses\n- Needs more quantitative evidence\n- Few opposing viewpoints\n\n### Suggestions\n1. Add recent statistics with dates\n2. Include a counter-argument section`);
}

/* ---------- Wiring ---------- */
el.heroForm.onsubmit = (e) => { e.preventDefault(); run(el.heroInput.value); el.heroInput.value = ''; };
el.heroInput.onkeydown = (e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); el.heroForm.requestSubmit(); } };
$('#chips').onclick = (e) => { const c = e.target.closest('.chip'); if (c) run(c.textContent); };
el.tabs.onclick = (e) => { const b = e.target.closest('.tab'); if (b) setTab(b.dataset.tab); };
el.stopBtn.onclick = () => stop();
$('#newBtn').onclick = () => { stop(true); session = null; showView('hero'); el.crumb.textContent = 'New research'; setStatus('', 'Idle'); renderHistory(); el.sidebar.classList.remove('open'); el.heroInput.focus(); };
$('#copyBtn').onclick = async () => { const t = session?.data[activeTab]; if (!t) return toast('Nothing to copy yet'); await navigator.clipboard.writeText(t); toast('Copied'); };
$('#dlBtn').onclick = () => {
  const t = session?.data.report; if (!t) return toast('Report not ready yet');
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([t], { type: 'text/markdown' }));
  a.download = session.topic.slice(0, 50).replace(/[^\w]+/g, '-').toLowerCase() + '.md'; a.click(); URL.revokeObjectURL(a.href);
};
el.history.onclick = (e) => {
  const del = e.target.closest('[data-del]');
  if (del) { e.stopPropagation(); history = history.filter((h) => h.id !== del.dataset.del); save('dr_history', history); renderHistory(); return; }
  const item = e.target.closest('.h-item'); if (!item) return;
  const h = history.find((x) => x.id === item.dataset.id); if (!h) return;
  stop(true); session = { ...h, running: false };
  el.log.innerHTML = ''; el.topicTitle.textContent = h.topic; el.crumb.textContent = h.topic; el.stopBtn.classList.add('hidden'); el.timer.textContent = '--:--';
  showView('work'); setTab('report'); renderStepper(); renderScore(); renderContent(); renderHistory(); setStatus('done', 'Loaded'); el.sidebar.classList.remove('open');
};

renderHistory();
