/* Deep Research Agent v2 UI — FastAPI + SSE Client */
const STAGES = [
  { id: 'planner', title: 'Planner', desc: 'Decomposing topic' },
  { id: 'search', title: 'Multi-Search', desc: 'Discovering URLs' },
  { id: 'verification', title: 'Verification', desc: 'Scoring credibility' },
  { id: 'reader', title: 'Reader', desc: 'Scraping sources' },
  { id: 'evidence', title: 'Evidence', desc: 'Extracting claims' },
  { id: 'writer', title: 'Writer', desc: 'Drafting report' },
  { id: 'critic', title: 'Critic', desc: 'Evaluating draft' },
  { id: 'revision', title: 'Revision', desc: 'Refining report' },
];

const $ = (s) => document.querySelector(s);
const el = {
  sidebar: $('#sidebar'), history: $('#history'), hero: $('#hero'), work: $('#work'),
  heroForm: $('#heroForm'), heroInput: $('#heroInput'), crumb: $('#crumb'),
  statusPill: $('#statusPill'), statusText: $('#statusText'), topicTitle: $('#topicTitle'),
  planPills: $('#planPills'), stepper: $('#stepper'), log: $('#log'), tabBody: $('#tabBody'),
  tabs: $('#tabs'), timer: $('#timer'), stopBtn: $('#stopBtn'), scoreBadge: $('#scoreBadge'),
  sourcesCount: $('#sourcesCount'), evidenceCount: $('#evidenceCount'),
  kpiSources: $('#kpiSources'), kpiEvidence: $('#kpiEvidence'), kpiScore: $('#kpiScore'),
  kpiRevisions: $('#kpiRevisions'), kpiCitation: $('#kpiCitation'), kpiTokens: $('#kpiTokens'),
  liveDot: $('#liveDot'), healthDot: $('#healthDot'), healthText: $('#healthText'),
  demo: $('#demoToggle'), api: $('#apiUrl'), toast: $('#toast'),
  maxSources: $('#maxSourcesSelect'), maxRevisions: $('#maxRevisionsSelect'),
  drawer: $('#citationDrawer'), backdrop: $('#citationBackdrop'),
  drawerTitle: $('#drawerTitle'), drawerBody: $('#drawerBody'),
};

let state = null;
let activeTab = 'report';
let sourceFilter = 'all';
let eventSource = null;
let timerId = null;
let demoAbort = null;

const load = (k, d) => { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch { return d; } };
const save = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} };
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const clock = () => new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
const apiBase = () => (el.api.value.trim() || '').replace(/\/$/, '');

function toast(msg) {
  el.toast.textContent = msg;
  el.toast.classList.add('show');
  clearTimeout(toast.t);
  toast.t = setTimeout(() => el.toast.classList.remove('show'), 2200);
}

/* ---------- Settings & Theme ---------- */
el.demo.checked = load('dr_demo', false);
el.api.value = load('dr_api', '');
el.demo.onchange = () => { save('dr_demo', el.demo.checked); checkHealth(); };
el.api.onchange = () => { save('dr_api', el.api.value.trim()); checkHealth(); loadHistory(); };
document.documentElement.dataset.theme = load('dr_theme', 'dark');
$('#themeBtn').onclick = () => {
  const t = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
  document.documentElement.dataset.theme = t;
  save('dr_theme', t);
};
$('#menuBtn').onclick = () => el.sidebar.classList.toggle('open');

/* ---------- Safe Markdown + Interactive [n] Citations ---------- */
function renderMarkdown(src) {
  if (!src) return '';
  const blocks = [];
  let text = esc(src).replace(/```(\w*)\n([\s\S]*?)```/g, (_, _l, c) => {
    blocks.push(`<pre><code>${c}</code></pre>`);
    return `\u0000${blocks.length - 1}\u0000`;
  });
  const inline = (s) => s
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
    .replace(/(^|[^*])\*([^*\n]+)\*/g, '$1<em>$2</em>')
    .replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>')
    .replace(/(^|[\s(])(https?:\/\/[^\s<)]+)/g, '$1<a href="$2" target="_blank" rel="noopener noreferrer">$2</a>')
    .replace(/\[(\d+)\]/g, '<button type="button" class="cite-btn" data-cite="$1" title="Inspect source [$1]">[$1]</button>');

  const out = [];
  let list = null, para = [];
  const flushP = () => { if (para.length) { out.push(`<p>${inline(para.join(' '))}</p>`); para = []; } };
  const flushL = () => { if (list) { out.push(`</${list}>`); list = null; } };

  for (const raw of text.split('\n')) {
    const line = raw.trimEnd();
    let m;
    if (!line.trim()) { flushP(); flushL(); continue; }
    if (/^\u0000\d+\u0000$/.test(line.trim())) { flushP(); flushL(); out.push(line.trim()); continue; }
    if ((m = line.match(/^(#{1,4})\s+(.*)/))) { flushP(); flushL(); out.push(`<h${m[1].length}>${inline(m[2])}</h${m[1].length}>`); continue; }
    if (/^(-{3,}|\*{3,})$/.test(line.trim())) { flushP(); flushL(); out.push('<hr>'); continue; }
    if ((m = line.match(/^&gt;\s?(.*)/))) { flushP(); flushL(); out.push(`<blockquote>${inline(m[1])}</blockquote>`); continue; }
    if ((m = line.match(/^\s*[-*•]\s+(.*)/))) { flushP(); if (list !== 'ul') { flushL(); out.push('<ul>'); list = 'ul'; } out.push(`<li>${inline(m[1])}</li>`); continue; }
    if ((m = line.match(/^\s*\d+[.)]\s+(.*)/))) { flushP(); if (list !== 'ol') { flushL(); out.push('<ol>'); list = 'ol'; } out.push(`<li>${inline(m[1])}</li>`); continue; }
    flushL();
    para.push(line.trim());
  }
  flushP();
  flushL();
  return out.join('\n').replace(/\u0000(\d+)\u0000/g, (_, i) => blocks[i]);
}

/* ---------- Health & History ---------- */
async function checkHealth() {
  if (el.demo.checked) {
    el.healthDot.className = 'health-dot ok';
    el.healthText.textContent = 'Demo Mode Active';
    return;
  }
  try {
    const res = await fetch(apiBase() + '/api/health');
    if (!res.ok) throw new Error();
    const h = await res.json();
    el.healthDot.className = 'health-dot ' + (h.status === 'ok' ? 'ok' : 'err');
    el.healthText.textContent = h.status === 'ok'
      ? `API Ready · DB ${h.database}`
      : 'API Degraded';
  } catch {
    el.healthDot.className = 'health-dot err';
    el.healthText.textContent = 'Backend offline (try Demo mode)';
  }
}

async function loadHistory() {
  if (el.demo.checked) {
    renderHistory(load('dr_demo_history', []));
    return;
  }
  try {
    const res = await fetch(apiBase() + '/api/research?limit=25');
    if (!res.ok) throw new Error();
    const items = await res.json();
    renderHistory(items);
  } catch {
    renderHistory([]);
  }
}

function renderHistory(items) {
  if (!items.length) {
    el.history.innerHTML = '<div class="empty-hist">No research runs yet</div>';
    return;
  }
  el.history.innerHTML = items.map((h) => {
    const active = state && state.research_id === h.research_id ? 'active' : '';
    const score = h.critic_score != null ? `<span class="h-score">${h.critic_score.toFixed(1)}</span>` : '';
    return `<button class="h-item ${active}" data-id="${esc(h.research_id)}">
      <span class="h-dot ${esc(h.status)}"></span>
      <span class="t">${esc(h.topic)}</span>${score}
    </button>`;
  }).join('');
}

/* ---------- Rendering ---------- */
function setStatus(kind, text) {
  el.statusPill.className = 'status-pill ' + kind;
  el.statusText.textContent = text;
  el.liveDot.className = 'live-dot' + (kind === 'running' ? ' active' : '');
}

function addLog(text, kind = '') {
  const li = document.createElement('li');
  li.className = kind;
  li.innerHTML = `${esc(text)}<time>${clock()}</time>`;
  el.log.prepend(li);
}

function renderStepper() {
  el.stepper.innerHTML = STAGES.map((s, i) => {
    const st = state.stage_states[s.id] || 'pending';
    const icon = st === 'done' ? '✓' : st === 'error' ? '!' : st === 'skipped' ? '—' : st === 'running' ? '<span class="spin"></span>' : i + 1;
    return `<li class="step ${st}"><div class="ico">${icon}</div><div><div class="t">${s.title}</div><div class="d">${s.desc}</div></div></li>`;
  }).join('');
}

function renderKPIs() {
  const discovered = state.detail?.sources_discovered ?? state.sources?.sources?.length ?? 0;
  const extracted = state.detail?.sources_extracted ?? (state.sources?.sources || []).filter((s) => s.extraction_status === 'scraped').length;
  const evCount = state.detail?.evidence_count ?? state.sources?.evidence?.length ?? 0;
  const critic = state.report?.critic_evaluation;
  const revCount = state.detail?.revision_count ?? Math.max(0, (state.report?.revision_history?.length || 1) - 1);

  el.kpiSources.textContent = `${extracted} / ${discovered}`;
  el.kpiEvidence.textContent = String(evCount);
  el.sourcesCount.textContent = String(discovered);
  el.evidenceCount.textContent = String(evCount);

  if (critic) {
    el.kpiScore.textContent = `${critic.overall_score.toFixed(1)} / 10`;
    el.scoreBadge.textContent = `${critic.overall_score.toFixed(1)}/10`;
    el.scoreBadge.className = 'badge' + (critic.overall_score < 5 ? ' low' : critic.overall_score < 7.5 ? ' mid' : '');
  } else {
    el.kpiScore.textContent = '—';
    el.scoreBadge.classList.add('hidden');
  }
  el.kpiRevisions.textContent = `${revCount} revision${revCount === 1 ? '' : 's'}`;

  if (state.evaluation) {
    const cp = Math.round((state.evaluation.research_quality?.citation_precision ?? 0) * 100);
    el.kpiCitation.textContent = `${cp}%`;
    el.kpiTokens.textContent = `${(state.evaluation.engineering?.total_tokens ?? 0).toLocaleString()} tokens`;
  } else {
    el.kpiCitation.textContent = '—';
    el.kpiTokens.textContent = '0 tokens';
  }

  const dims = state.detail?.plan?.dimensions || [];
  el.planPills.innerHTML = dims.map((d) => `<span class="plan-pill">${esc(d)}</span>`).join('');
}

function renderTabBody() {
  if (!state) return;
  if (activeTab === 'report') {
    const mdText = state.report?.report_markdown;
    if (!mdText) {
      el.tabBody.innerHTML = state.running
        ? `<div class="skeleton"><i style="width:45%"></i><i></i><i></i><i style="width:82%"></i><i style="width:65%"></i></div>`
        : `<div class="placeholder">Report will appear here once the Writer finishes.</div>`;
      return;
    }
    el.tabBody.innerHTML = `<article class="prose">${renderMarkdown(mdText)}</article>`;
    return;
  }

  if (activeTab === 'critic') {
    const c = state.report?.critic_evaluation;
    if (!c) {
      el.tabBody.innerHTML = `<div class="placeholder">Critic evaluation will appear after the draft is reviewed.</div>`;
      return;
    }
    const axes = [
      ['Factual Accuracy', c.scores.factual_accuracy],
      ['Citation Correctness', c.scores.citation_correctness],
      ['Source Reliability', c.scores.source_reliability],
      ['Evidence Coverage', c.scores.evidence_coverage],
      ['Completeness', c.scores.research_completeness],
      ['Logical Consistency', c.scores.logical_consistency],
    ];
    const listBlock = (title, arr, cls = '') =>
      arr?.length ? `<div class="data-card"><h4>${title}</h4><ul>${arr.map((x) => `<li>${esc(x)}</li>`).join('')}</ul></div>` : '';

    const revs = (state.report?.revision_history || []).map((r) =>
      `<div class="eval-row"><span>Round ${r.round_number}</span><strong>${r.overall_score.toFixed(1)}/10 · ${esc(r.verdict)}</strong></div>`
    ).join('');

    el.tabBody.innerHTML = `
      <div class="data-card">
        <div class="data-card-head">
          <strong>Overall Score: ${c.overall_score.toFixed(1)} / 10</strong>
          <span class="tag ${c.revision_needed ? 'warn' : 'ok'}">${c.revision_needed ? 'Revision Requested' : 'Accepted'}</span>
        </div>
        <p style="margin:6px 0 0;color:var(--muted)">${esc(c.verdict)}</p>
      </div>
      <div class="score-grid">
        ${axes.map(([label, val]) => `
          <div class="score-bar-card">
            <div class="score-bar-top"><span>${label}</span><strong>${val.toFixed(1)}/10</strong></div>
            <div class="bar-track"><div class="bar-fill" style="width:${Math.min(100, val * 10)}%"></div></div>
          </div>`).join('')}
      </div>
      <div class="card-list">
        ${listBlock('Strengths', c.strengths)}
        ${listBlock('Identified Issues', c.identified_issues)}
        ${listBlock('Unsupported Claims', c.unsupported_claims)}
        ${listBlock('Recommended Corrections', c.recommended_corrections)}
        ${revs ? `<div class="data-card"><h4>Revision History</h4>${revs}</div>` : ''}
      </div>`;
    return;
  }

  if (activeTab === 'sources') {
    const srcs = state.sources?.sources || [];
    if (!srcs.length) {
      el.tabBody.innerHTML = `<div class="placeholder">Discovered and verified sources will appear here.</div>`;
      return;
    }
    const filtered = sourceFilter === 'all' ? srcs : srcs.filter((s) => s.extraction_status === sourceFilter);
    el.tabBody.innerHTML = `
      <div class="cards-toolbar">
        ${['all', 'scraped', 'selected', 'failed', 'skipped'].map((f) =>
          `<button class="filter-btn ${sourceFilter === f ? 'active' : ''}" data-sfilter="${f}">${f}</button>`).join('')}
      </div>
      <div class="card-list">
        ${filtered.map((s) => {
          const v = s.verification || {};
          const stCls = s.extraction_status === 'scraped' ? 'ok' : s.extraction_status === 'failed' ? 'err' : '';
          return `<div class="data-card">
            <div class="data-card-head">
              <a class="data-card-title" href="${esc(s.url)}" target="_blank" rel="noopener noreferrer">${esc(s.title)}</a>
              <span class="tag ${stCls}">${esc(s.extraction_status)}</span>
            </div>
            <div class="tag-row">
              <span class="tag accent">${esc(v.category || 'unknown')}</span>
              <span class="tag">${esc(s.domain)}</span>
              ${s.publication_date ? `<span class="tag">${esc(s.publication_date)}</span>` : ''}
              <span class="tag">Quality: ${((v.quality_score || 0) * 100).toFixed(0)}%</span>
              <span class="tag">Credibility: ${((v.credibility_score || 0) * 100).toFixed(0)}%</span>
            </div>
            <p style="margin:0;font-size:13px;color:var(--muted)">${esc(s.snippet)}</p>
            ${v.selection_reason ? `<div style="margin-top:6px;font-size:11.5px;color:var(--muted)">Selection: ${esc(v.selection_reason)}</div>` : ''}
          </div>`;
        }).join('')}
      </div>`;
    return;
  }

  if (activeTab === 'evidence') {
    const items = state.sources?.evidence || [];
    if (!items.length) {
      el.tabBody.innerHTML = `<div class="placeholder">Structured evidence claims will appear here once extracted.</div>`;
      return;
    }
    el.tabBody.innerHTML = `<div class="card-list">
      ${items.map((e) => `<div class="data-card">
        <div class="tag-row">
          <span class="tag accent">${esc(e.evidence_id)}</span>
          <span class="tag">${esc(e.category)}</span>
          <span class="tag ok">Confidence ${Math.round((e.confidence || 0) * 100)}%</span>
          <span class="tag">${esc(e.source_id)}</span>
        </div>
        <strong style="display:block;margin-bottom:6px">${esc(e.claim)}</strong>
        <blockquote style="margin:0 0 8px;padding:6px 12px;border-left:3px solid var(--accent);background:var(--surface-3);border-radius:0 8px 8px 0;font-size:13px;color:var(--muted)">“${esc(e.supporting_passage)}”</blockquote>
        <a href="${esc(e.source_url)}" target="_blank" rel="noopener noreferrer" style="font-size:12px;color:var(--accent-2)">${esc(e.source_title)}</a>
      </div>`).join('')}
    </div>`;
    return;
  }

  if (activeTab === 'evaluation') {
    const ev = state.evaluation;
    if (!ev) {
      el.tabBody.innerHTML = `<div class="placeholder">Evaluation metrics will appear once the research job completes.</div>`;
      return;
    }
    const row = (k, v) => `<div class="eval-row"><span>${k}</span><strong>${v}</strong></div>`;
    el.tabBody.innerHTML = `<div class="eval-grid">
      <div class="eval-box">
        <h4>Retrieval Metrics</h4>
        ${row('Precision@K', (ev.retrieval.precision_at_k * 100).toFixed(1) + '%')}
        ${row('Recall@K', (ev.retrieval.recall_at_k * 100).toFixed(1) + '%')}
        ${row('Avg Source Relevance', (ev.retrieval.avg_source_relevance * 100).toFixed(1) + '%')}
        ${row('Source Diversity', (ev.retrieval.source_diversity_score * 100).toFixed(1) + '%')}
        ${row('Unique Domains', ev.retrieval.unique_domains)}
      </div>
      <div class="eval-box">
        <h4>Research Quality</h4>
        ${row('Claim Support Rate', (ev.research_quality.claim_support_rate * 100).toFixed(1) + '%')}
        ${row('Citation Precision', (ev.research_quality.citation_precision * 100).toFixed(1) + '%')}
        ${row('Citation Completeness', (ev.research_quality.citation_completeness * 100).toFixed(1) + '%')}
        ${row('Evidence Coverage', (ev.research_quality.evidence_coverage * 100).toFixed(1) + '%')}
        ${row('Dimension Coverage', (ev.research_quality.dimension_coverage_rate * 100).toFixed(1) + '%')}
      </div>
      <div class="eval-box">
        <h4>Report Quality</h4>
        ${row('Faithfulness', (ev.report_quality.faithfulness * 100).toFixed(1) + '%')}
        ${row('Answer Relevance', (ev.report_quality.answer_relevance * 100).toFixed(1) + '%')}
        ${row('Logical Consistency', (ev.report_quality.logical_consistency * 100).toFixed(1) + '%')}
        ${row('Completeness', (ev.report_quality.completeness * 100).toFixed(1) + '%')}
        ${row('Critic Score', ev.report_quality.critic_overall_score.toFixed(1) + ' / 10')}
      </div>
      <div class="eval-box">
        <h4>Engineering &amp; Cost</h4>
        ${row('Execution Time', ev.engineering.execution_time_seconds + 's')}
        ${row('Search API Calls', ev.engineering.search_api_calls)}
        ${row('LLM Calls', ev.engineering.llm_calls)}
        ${row('Total Tokens', ev.engineering.total_tokens.toLocaleString())}
        ${row('Est. Cost (USD)', '$' + ev.engineering.estimated_cost_usd.toFixed(5))}
      </div>
    </div>`;
  }
}

/* ---------- Citation Inspector Drawer ---------- */
function openCitation(num) {
  const refs = state?.report?.references || [];
  const ref = refs.find((r) => r.citation_number === num);
  if (!ref) return toast(`Reference [${num}] not found`);

  const evItems = (state?.sources?.evidence || []).filter((e) => e.source_id === ref.source_id);
  el.drawerTitle.textContent = `Citation [${num}]`;
  el.drawerBody.innerHTML = `
    <div class="data-card">
      <strong style="display:block;margin-bottom:6px">${esc(ref.title)}</strong>
      <div class="tag-row">
        ${ref.publisher ? `<span class="tag accent">${esc(ref.publisher)}</span>` : ''}
        ${ref.publication_date ? `<span class="tag">${esc(ref.publication_date)}</span>` : ''}
      </div>
      <a href="${esc(ref.url)}" target="_blank" rel="noopener noreferrer" style="font-size:12.5px;color:var(--accent-2);word-break:break-all">${esc(ref.url)}</a>
    </div>
    <div class="eyebrow">Supporting Evidence (${evItems.length})</div>
    ${evItems.map((e) => `<div class="data-card">
      <div class="tag-row"><span class="tag accent">${esc(e.evidence_id)}</span><span class="tag">${esc(e.category)}</span></div>
      <strong style="display:block;margin-bottom:4px;font-size:13.5px">${esc(e.claim)}</strong>
      <p style="margin:0;font-size:12.5px;color:var(--muted)">“${esc(e.supporting_passage)}”</p>
    </div>`).join('') || '<div class="empty-hist">No evidence passages linked.</div>'}
  `;
  el.drawer.classList.remove('hidden');
  el.backdrop.classList.remove('hidden');
}

function closeDrawer() {
  el.drawer.classList.add('hidden');
  el.backdrop.classList.add('hidden');
}
$('#closeDrawerBtn').onclick = closeDrawer;
el.backdrop.onclick = closeDrawer;

/* ---------- Pipeline Execution (Live FastAPI + SSE) ---------- */
function startTimer() {
  const t0 = Date.now();
  clearInterval(timerId);
  timerId = setInterval(() => {
    const s = Math.floor((Date.now() - t0) / 1000);
    el.timer.textContent = String(Math.floor(s / 60)).padStart(2, '0') + ':' + String(s % 60).padStart(2, '0');
  }, 500);
}

function stopActiveConnections() {
  if (eventSource) { eventSource.close(); eventSource = null; }
  if (demoAbort) { demoAbort.abort(); demoAbort = null; }
  clearInterval(timerId);
}

async function fetchJobArtifacts(rid) {
  const base = apiBase();
  const [detailRes, reportRes, sourcesRes] = await Promise.all([
    fetch(`${base}/api/research/${rid}`),
    fetch(`${base}/api/research/${rid}/report`),
    fetch(`${base}/api/research/${rid}/sources`),
  ]);
  if (detailRes.ok) state.detail = await detailRes.json();
  if (reportRes.ok) state.report = await reportRes.json();
  if (sourcesRes.ok) state.sources = await sourcesRes.json();
  const evalRes = await fetch(`${base}/api/research/${rid}/evaluation`);
  if (evalRes.ok) state.evaluation = await evalRes.json();
  if (state.detail?.stage_states) state.stage_states = state.detail.stage_states;
  renderStepper();
  renderKPIs();
  renderTabBody();
}

async function startResearch(topic) {
  topic = topic.trim();
  if (!topic) return;
  stopActiveConnections();

  state = {
    research_id: null,
    topic,
    running: true,
    stage_states: Object.fromEntries(STAGES.map((s) => [s.id, 'pending'])),
    detail: null, report: null, sources: null, evaluation: null,
  };

  el.hero.classList.add('hidden');
  el.work.classList.remove('hidden');
  el.log.innerHTML = '';
  el.topicTitle.textContent = topic;
  el.crumb.textContent = topic;
  el.stopBtn.classList.remove('hidden');
  activeTab = 'report';
  el.tabs.querySelectorAll('.tab').forEach((b) => b.classList.toggle('active', b.dataset.tab === 'report'));
  renderStepper();
  renderKPIs();
  renderTabBody();
  setStatus('running', 'Starting');
  startTimer();
  el.sidebar.classList.remove('open');

  if (el.demo.checked) {
    await runDemoPipeline(topic);
    return;
  }

  try {
    addLog('Submitting research job to FastAPI…', 'run');
    const res = await fetch(apiBase() + '/api/research', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        topic,
        max_sources: Number(el.maxSources.value),
        max_revisions: Number(el.maxRevisions.value),
      }),
    });
    if (!res.ok) throw new Error(`API returned ${res.status}`);
    const created = await res.json();
    state.research_id = created.research_id;
    addLog(`Job ${created.research_id} queued`, 'ok');
    loadHistory();

    eventSource = new EventSource(apiBase() + created.stream_url);
    const onEvent = async (e) => {
      const ev = JSON.parse(e.data);
      if (ev.type === 'stage') {
        state.stage_states[ev.stage] = ev.status;
        renderStepper();
        addLog(`${ev.stage}: ${ev.message || ev.status}`, ev.status === 'done' ? 'ok' : ev.status === 'error' ? 'err' : 'run');
        if (ev.status === 'running') setStatus('running', `${ev.stage} working`);
        if (ev.status === 'done') await fetchJobArtifacts(state.research_id);
      } else if (ev.type === 'done') {
        state.running = false;
        stopActiveConnections();
        el.stopBtn.classList.add('hidden');
        await fetchJobArtifacts(state.research_id);
        setStatus('done', 'Complete');
        addLog('Research pipeline completed', 'ok');
        loadHistory();
      } else if (ev.type === 'error') {
        state.running = false;
        stopActiveConnections();
        el.stopBtn.classList.add('hidden');
        setStatus('error', ev.status === 'cancelled' ? 'Cancelled' : 'Failed');
        addLog(ev.message || 'Pipeline error', 'err');
        loadHistory();
      }
    };
    eventSource.addEventListener('stage', onEvent);
    eventSource.addEventListener('done', onEvent);
    eventSource.addEventListener('error', (e) => {
      if (e.data) onEvent(e);
    });
  } catch (err) {
    state.running = false;
    stopActiveConnections();
    el.stopBtn.classList.add('hidden');
    setStatus('error', 'Failed');
    addLog(err.message, 'err');
    toast(err.message);
  }
}

/* ---------- Demo Pipeline ---------- */
const sleep = (ms, sig) => new Promise((res, rej) => {
  const t = setTimeout(res, ms);
  sig.addEventListener('abort', () => { clearTimeout(t); rej(new DOMException('Aborted', 'AbortError')); }, { once: true });
});

async function runDemoPipeline(topic) {
  demoAbort = new AbortController();
  const sig = demoAbort.signal;
  state.research_id = 'demo-' + Date.now();
  try {
    const step = async (id, ms, msg, fn) => {
      state.stage_states[id] = 'running';
      renderStepper();
      setStatus('running', `${id} working`);
      addLog(`${id}: ${msg}`, 'run');
      await sleep(ms, sig);
      if (fn) fn();
      state.stage_states[id] = 'done';
      renderStepper();
      renderKPIs();
      renderTabBody();
      addLog(`${id}: complete`, 'ok');
    };

    await step('planner', 900, 'Decomposing topic into 4 dimensions', () => {
      state.detail = { plan: { dimensions: ['Technology & Performance', 'Economics & Cost', 'Adoption & Policy', 'Risks & Limitations'] }, sources_discovered: 0, sources_extracted: 0, evidence_count: 0, revision_count: 0 };
    });
    await step('search', 1000, 'Discovering & deduplicating candidate URLs', () => {
      state.detail.sources_discovered = 12;
    });
    await step('verification', 900, 'Scoring credibility & selecting top authoritative sources', () => {
      state.sources = {
        sources: [
          { source_id: 'S1', title: `Official Analysis: ${topic}`, url: 'https://energy.gov/example-report', domain: 'energy.gov', publication_date: '2026-02-10', snippet: 'Primary institutional data and benchmark measurements.', extraction_status: 'selected', verification: { category: 'government', quality_score: 0.93, credibility_score: 0.96, selection_reason: 'category=government; primary_source' } },
          { source_id: 'S2', title: `Peer-Reviewed Study on ${topic}`, url: 'https://nature.com/articles/demo-2026', domain: 'nature.com', publication_date: '2026-01-18', snippet: 'Empirical findings and comparative benchmarks.', extraction_status: 'selected', verification: { category: 'academic', quality_score: 0.91, credibility_score: 0.94, selection_reason: 'category=academic; primary_source' } },
        ],
        evidence: [],
      };
    });
    await step('reader', 1100, 'Scraping selected sources concurrently', () => {
      state.sources.sources.forEach((s) => { s.extraction_status = 'scraped'; });
      state.detail.sources_extracted = 2;
    });
    await step('evidence', 1000, 'Extracting structured evidence claims', () => {
      state.sources.evidence = [
        { evidence_id: 'E1', claim: `Primary institutional benchmarks show measurable gains in ${topic}.`, supporting_passage: 'Measured laboratory and field performance improved significantly over baseline.', source_id: 'S1', source_url: 'https://energy.gov/example-report', source_title: `Official Analysis: ${topic}`, category: 'finding', confidence: 0.91 },
        { evidence_id: 'E2', claim: 'Scaling manufacturing remains the primary cost bottleneck.', supporting_passage: 'Capital expenditure and yield constraints slow near-term mass adoption.', source_id: 'S2', source_url: 'https://nature.com/articles/demo-2026', source_title: `Peer-Reviewed Study on ${topic}`, category: 'limitation', confidence: 0.88 },
      ];
      state.detail.evidence_count = 2;
    });
    await step('writer', 1200, 'Synthesizing cited Markdown report', () => {
      state.report = {
        report_markdown: `# ${topic}\n\n## Executive Summary\n\nMulti-source analysis indicates strong technical progress alongside persistent manufacturing bottlenecks [1], [2].\n\n## Key Findings\n\n- **Measured Performance Gains:** Institutional benchmarks confirm meaningful improvements over legacy baselines [1].\n- **Scaling Constraints:** Peer-reviewed studies highlight yield and capital cost hurdles before mass commercialization [2].\n\n## Conclusion\n\nNear-term deployment will focus on high-value segments while manufacturing matures [1], [2].\n\n## References\n\n- [1] **Official Analysis: ${topic}** — https://energy.gov/example-report\n- [2] **Peer-Reviewed Study on ${topic}** — https://nature.com/articles/demo-2026`,
        references: [
          { citation_number: 1, source_id: 'S1', title: `Official Analysis: ${topic}`, url: 'https://energy.gov/example-report', publisher: 'energy.gov', publication_date: '2026-02-10' },
          { citation_number: 2, source_id: 'S2', title: `Peer-Reviewed Study on ${topic}`, url: 'https://nature.com/articles/demo-2026', publisher: 'nature.com', publication_date: '2026-01-18' },
        ],
        critic_evaluation: null,
        revision_history: [],
      };
    });
    await step('critic', 900, 'Scoring accuracy, citations & completeness', () => {
      state.report.critic_evaluation = {
        overall_score: 8.8,
        scores: { factual_accuracy: 9.0, citation_correctness: 9.5, source_reliability: 9.2, evidence_coverage: 8.4, research_completeness: 8.5, logical_consistency: 9.0 },
        strengths: ['Every factual claim is backed by [1] or [2].', 'Clear separation of gains vs limitations.'],
        identified_issues: [],
        unsupported_claims: [],
        recommended_corrections: [],
        revision_needed: false,
        verdict: 'Accepted on first pass (Demo).',
      };
      state.report.revision_history = [{ round_number: 0, overall_score: 8.8, revision_needed: false, verdict: 'Accepted on first pass (Demo).' }];
    });
    state.stage_states.revision = 'skipped';
    state.evaluation = {
      retrieval: { precision_at_k: 1.0, recall_at_k: 1.0, avg_source_relevance: 0.92, source_diversity_score: 1.0, unique_domains: 2 },
      research_quality: { claim_support_rate: 1.0, citation_precision: 1.0, citation_completeness: 1.0, evidence_coverage: 0.9, dimension_coverage_rate: 1.0 },
      report_quality: { faithfulness: 0.9, answer_relevance: 0.92, logical_consistency: 0.9, completeness: 0.85, critic_overall_score: 8.8 },
      engineering: { execution_time_seconds: 7.0, search_api_calls: 4, llm_calls: 6, total_tokens: 4200, estimated_cost_usd: 0.00084 },
    };
    state.running = false;
    stopActiveConnections();
    el.stopBtn.classList.add('hidden');
    renderStepper();
    renderKPIs();
    renderTabBody();
    setStatus('done', 'Complete (Demo)');
    const hist = [{ research_id: state.research_id, topic, status: 'completed', critic_score: 8.8 }, ...load('dr_demo_history', [])].slice(0, 20);
    save('dr_demo_history', hist);
    renderHistory(hist);
  } catch (e) {
    if (e.name === 'AbortError') {
      setStatus('error', 'Cancelled');
      addLog('Demo cancelled by user', 'err');
    }
  }
}

/* ---------- Wiring ---------- */
el.heroForm.onsubmit = (e) => { e.preventDefault(); startResearch(el.heroInput.value); el.heroInput.value = ''; };
el.heroInput.onkeydown = (e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); el.heroForm.requestSubmit(); } };
$('#chips').onclick = (e) => { const c = e.target.closest('.chip'); if (c) startResearch(c.textContent); };

el.tabs.onclick = (e) => {
  const b = e.target.closest('.tab');
  if (!b) return;
  activeTab = b.dataset.tab;
  el.tabs.querySelectorAll('.tab').forEach((x) => x.classList.toggle('active', x.dataset.tab === activeTab));
  renderTabBody();
};

el.tabBody.onclick = (e) => {
  const cite = e.target.closest('[data-cite]');
  if (cite) { openCitation(Number(cite.dataset.cite)); return; }
  const sf = e.target.closest('[data-sfilter]');
  if (sf) { sourceFilter = sf.dataset.sfilter; renderTabBody(); }
};

el.stopBtn.onclick = async () => {
  if (el.demo.checked && demoAbort) { demoAbort.abort(); return; }
  if (state?.research_id) {
    await fetch(`${apiBase()}/api/research/${state.research_id}/cancel`, { method: 'POST' });
    addLog('Cancellation requested…', 'err');
  }
};

$('#newBtn').onclick = () => {
  stopActiveConnections();
  state = null;
  el.work.classList.add('hidden');
  el.hero.classList.remove('hidden');
  el.crumb.textContent = 'New research';
  setStatus('', 'Idle');
  el.sidebar.classList.remove('open');
  el.heroInput.focus();
};

$('#refreshHistoryBtn').onclick = loadHistory;

$('#copyBtn').onclick = async () => {
  const md = state?.report?.report_markdown;
  if (!md) return toast('Report not ready yet');
  await navigator.clipboard.writeText(md);
  toast('Markdown copied to clipboard');
};

$('#dlBtn').onclick = () => {
  const md = state?.report?.report_markdown;
  if (!md) return toast('Report not ready yet');
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([md], { type: 'text/markdown' }));
  a.download = state.topic.slice(0, 50).replace(/[^\w]+/g, '-').toLowerCase() + '.md';
  a.click();
  URL.revokeObjectURL(a.href);
};

$('#printBtn').onclick = () => {
  if (!state?.report?.report_markdown) return toast('Report not ready yet');
  activeTab = 'report';
  el.tabs.querySelectorAll('.tab').forEach((x) => x.classList.toggle('active', x.dataset.tab === 'report'));
  renderTabBody();
  window.print();
};

el.history.onclick = async (e) => {
  const item = e.target.closest('.h-item');
  if (!item || el.demo.checked) return;
  const rid = item.dataset.id;
  stopActiveConnections();
  state = {
    research_id: rid, topic: item.querySelector('.t').textContent, running: false,
    stage_states: Object.fromEntries(STAGES.map((s) => [s.id, 'pending'])),
    detail: null, report: null, sources: null, evaluation: null,
  };
  el.hero.classList.add('hidden');
  el.work.classList.remove('hidden');
  el.stopBtn.classList.add('hidden');
  el.log.innerHTML = '';
  el.topicTitle.textContent = state.topic;
  el.crumb.textContent = state.topic;
  el.timer.textContent = '--:--';
  await fetchJobArtifacts(rid);
  setStatus(state.detail?.status === 'completed' ? 'done' : 'error', state.detail?.status || 'Loaded');
  addLog(`Loaded saved job ${rid}`, 'ok');
  el.sidebar.classList.remove('open');
  loadHistory();
};

checkHealth();
loadHistory();
