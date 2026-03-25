/* ════════════════════════════════════════════
   Talend Copilot AI — app.js v3.0
   Features:
     - Mode selector (fast / smart / pro)
     - Separate rule-engine and AI result panels
     - Robust render — never crashes on bad data
     - Collapsible raw output
     - Structured rule cards
════════════════════════════════════════════ */

// ── State ────────────────────────────────────
let currentMode = 'pro';

const MODE_META = {
    fast:  { label: '⚡ Fast Mode',  desc: '⚡ Fast Mode — Rule engine only. Instant results, no AI call.',           badge: 'Fast'  },
    smart: { label: '🧠 Smart Mode', desc: '🧠 Smart Mode — Rule engine + Local LLM. Slower but private.',             badge: 'Smart' },
    pro:   { label: '☁️ Pro Mode',   desc: '☁️ Pro Mode — Rule engine + Cloud LLM. Fast, accurate, recommended.',     badge: 'Pro'   },
};

// ── Mode selector ────────────────────────────
function setMode(mode) {
    currentMode = mode;
    document.querySelectorAll('.mode-btn').forEach(b => b.classList.remove('active'));
    document.getElementById(`mode-${mode}`).classList.add('active');
    document.getElementById('mode-desc').textContent = MODE_META[mode].desc;
}

// ── Tab navigation ────────────────────────────
function switchTab(tab) {
    document.querySelectorAll('.tab-section').forEach(s => s.classList.remove('active'));
    document.querySelectorAll('.nav-tab').forEach(b => b.classList.remove('active'));
    document.getElementById(`section-${tab}`).classList.add('active');
    document.getElementById(`tab-${tab}`).classList.add('active');
    document.getElementById(`tab-${tab}`).classList.add('active');
    
    // Auto-load data for history tab
    if (tab === 'history') loadHistory();
}

// ── Toast ─────────────────────────────────────
function showToast(msg, duration = 2800) {
    const t = document.getElementById('toast');
    t.textContent = msg;
    t.classList.add('show');
    setTimeout(() => t.classList.remove('show'), duration);
}

// ── Clear ─────────────────────────────────────
function clearLog() {
    document.getElementById('log').value = '';
    updateCharCount('');
    const p = document.getElementById('log-preview');
    p.innerHTML = '';
    p.classList.remove('visible');
}

// ── Char counter ──────────────────────────────
function updateCharCount(val) {
    const n = val.length;
    const el = document.getElementById('char-count');
    el.textContent = `${n.toLocaleString()} chars`;
    el.style.color = '#64748b'; // Neutral color always
}

// ── Log highlight preview ─────────────────────
function highlightLogPreview() {
    const text = document.getElementById('log').value;
    updateCharCount(text);

    const preview = document.getElementById('log-preview');
    if (!text.trim()) {
        preview.innerHTML = '';
        preview.classList.remove('visible');
        return;
    }

    const relevant = text.split('\n')
        .filter(l => /error|exception|failed|warn|caused by|hdfs:|jdbc:/i.test(l))
        .slice(0, 30);

    if (!relevant.length) return;

    preview.innerHTML = relevant.map(highlightLine).join('\n');
    preview.classList.add('visible');
}

function highlightLine(line) {
    line = line.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    line = line.replace(/\b(ERROR|FAILED|Exception|Failed)\b/g, '<span class="highlight-error">$1</span>');
    line = line.replace(/\b(WARN|Warning|deprecated)\b/gi,      '<span class="highlight-warn">$1</span>');
    line = line.replace(/(hdfs:\/\/[^\s<"']+)/g,                '<span class="highlight-path">$1</span>');
    line = line.replace(/\b(t[A-Z][a-zA-Z]+(?:_\d+)?)\b/g,     '<span class="highlight-comp">$1</span>');
    return line;
}

// ── File upload ───────────────────────────────
async function handleFileUpload(event) {
    const file = event.target.files[0];
    if (!file) return;

    if (!file.name.match(/\.(log|txt)$/i)) {
        showToast('❌ Only .log and .txt files are accepted');
        return;
    }

    showToast(`📁 Uploading ${file.name}…`);
    const fd = new FormData();
    fd.append('file', file);

    try {
        const res = await fetch('/upload-log', { method: 'POST', body: fd });
        if (!res.ok) {
            const err = await res.json().catch(() => ({}));
            throw new Error(err.detail || `HTTP ${res.status}`);
        }
        const data = await res.json();
        document.getElementById('log').value = data.content;
        highlightLogPreview();
        showToast(`✅ Loaded ${file.name} (${data.content.length.toLocaleString()} chars)`);
    } catch (e) {
        showToast('❌ Upload failed: ' + e.message);
    }
    event.target.value = '';
}

// ── Analyze ───────────────────────────────────
async function analyze() {
    const log = document.getElementById('log').value;
    if (!log.trim()) {
        showToast('⚠️ Please paste or upload a log first.');
        return;
    }

    setLoading(true);
    resetPanels();

    try {
        const res = await fetch('/analyze', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ log, mode: currentMode }),
        });

        if (!res.ok) {
            const err = await res.json().catch(() => ({}));
            throw new Error(err.detail || `HTTP ${res.status}`);
        }

        const data = await res.json();
        renderResult(data.result || {});

    } catch (e) {
        showToast('❌ Error: ' + e.message, 4000);
        console.error('FETCH ERROR:', e);
        // Show fallback notice even on network error
        document.getElementById('ai-fallback-notice').style.display = 'flex';
    } finally {
        setLoading(false);
    }
}

// ── Render result ─────────────────────────────
function renderResult(result) {

    // ── Layer 1: Rule hints ──────────────────
    const hints = result.rule_hints || [];
    const ruleSection = document.getElementById('rule-section');
    const ruleCards   = document.getElementById('rule-cards');

    if (hints.length > 0) {
        ruleCards.innerHTML = hints.map(h => {
            // Legacy format fallback
            if (typeof h === 'string') {
                return `<div class="rule-card"><div class="rule-card-icon">⚠️</div><div class="rule-card-body"><div class="rule-card-detail">${escHtml(h)}</div></div></div>`;
            }
            
            // New rich format: title, detail, commands[], steps[]
            let rawCmds = '';
            if (h.commands && h.commands.length > 0) {
                rawCmds = `<div class="rule-card-commands">${h.commands.map(c => `<code>${escHtml(c)}</code>`).join('')}</div>`;
            }
            
            let rawSteps = '';
            if (h.steps && h.steps.length > 0) {
                rawSteps = `<ul class="rule-card-steps">${h.steps.map(s => `<li>${escHtml(s)}</li>`).join('')}</ul>`;
            }

            return `<div class="rule-card">
                <div class="rule-card-icon">${h.icon || '⚠️'}</div>
                <div class="rule-card-body">
                    <div class="rule-card-title">${escHtml(h.title || '')}</div>
                    <div class="rule-card-detail">${escHtml(h.detail || '')}</div>
                    ${rawCmds}
                    ${rawSteps}
                </div>
            </div>`;
        }).join('');
        ruleSection.style.display = 'block';
    }

    // ── Layer 2: AI result ───────────────────
    const aiSection = document.getElementById('ai-section');
    const isAiFailed = (
        result.error_summary?.includes('AI could not be parsed') ||
        result.error_summary?.includes('AI Timeout') ||
        result.error_summary?.includes('AI Unavailable') ||
        result.error_summary?.includes('Fast Mode')
    );

    if (isAiFailed && currentMode !== 'fast') {
        document.getElementById('ai-fallback-notice').style.display = 'flex';
    }

    // Always render AI section (even for fallback data, it's still useful)
    renderAiCards(result);
    aiSection.style.display = 'block';

    // Mode badge
    const modeMeta = MODE_META[result.ai_mode || currentMode] || MODE_META.pro;
    const badge = document.getElementById('ai-mode-badge');
    badge.textContent = modeMeta.badge;

    // Scroll to results
    document.getElementById('rule-section').scrollIntoView
        ? ruleSection.scrollIntoView({ behavior: 'smooth', block: 'start' })
        : aiSection.scrollIntoView({ behavior: 'smooth', block: 'start' });

    showToast('✅ Analysis complete!');
}

function renderAiCards(result) {
    // Severity
    const sev = safeStr(result.severity, 'UNKNOWN').toUpperCase();
    const sevEl = document.getElementById('severity-badge');
    sevEl.textContent = `${severityIcon(sev)} ${sev}`;
    sevEl.className = `severity-badge sev-${sev}`;

    // Confidence
    const conf = safeStr(result.confidence, 'UNKNOWN').toUpperCase();
    const confEl = document.getElementById('confidence-badge');
    if (result.confidence && conf !== 'UNKNOWN') {
        confEl.textContent = `⚖️ Conf: ${conf}`;
        confEl.className = `severity-badge conf-${conf}`;
        confEl.style.display = 'inline-block';
    } else {
        confEl.style.display = 'none';
    }

    // Text fields
    setText('summary',  result.error_summary  || 'No summary available');
    
    // Error Type Badge
    const errTypeEl = document.getElementById('error-type-badge');
    if (result.error_type && result.error_type !== 'UNKNOWN') {
        errTypeEl.textContent = String(result.error_type).replace(/_/g, ' ');
        errTypeEl.style.display = 'inline-block';
    } else {
        errTypeEl.style.display = 'none';
    }

    setText('cause',    result.root_cause      || 'No root cause identified');
    setText('affected', result.affected_component || 'Unknown');

    // Fix list
    const fixEl = document.getElementById('fix');
    fixEl.innerHTML = '';
    const fixes = Array.isArray(result.suggested_fix) ? result.suggested_fix : [];
    if (fixes.length === 0) fixes.push('No suggestions. Check Quick Diagnostics above.');
    fixes.forEach(step => {
        const li = document.createElement('li');
        li.textContent = safeStr(step);
        fixEl.appendChild(li);
    });

    // Context tags
    const ctx = result.extracted_context || {};
    const tags = buildContextTags(ctx);
    const ctxCard = document.getElementById('context-card');
    const tagsEl  = document.getElementById('context-tags');
    if (tags.length > 0) {
        tagsEl.innerHTML = tags.map(t => `<span class="tag">${escHtml(t)}</span>`).join('');
        ctxCard.style.display = 'block';
    }

    // Evidence List (Extracts from log)
    const evidenceItems = Array.isArray(result.evidence) ? result.evidence : [];
    const evidenceCard = document.getElementById('evidence-card');
    const evidenceEl   = document.getElementById('evidence-list');
    if (evidenceItems.length > 0) {
        evidenceEl.innerHTML = evidenceItems.map(item => `<li><code>${escHtml(item)}</code></li>`).join('');
        evidenceCard.style.display = 'block';
    } else {
        evidenceCard.style.display = 'none';
    }

    // Similar Cases (History Learning)
    const similarCases = Array.isArray(result.similar_cases) ? result.similar_cases : [];
    const historyCard = document.getElementById('history-card');
    const historyEl   = document.getElementById('history-list');
    if (similarCases.length > 0) {
        historyEl.innerHTML = similarCases.map(c => `
            <div class="history-item">
                <div class="history-header">
                    <strong>Similarity: ${(c.similarity_score * 100).toFixed(0)}%</strong> • ${escHtml(c.timestamp.split('T')[0])}
                </div>
                <div class="history-summary">${escHtml(c.error_summary)}</div>
                <div class="history-cause">${escHtml(c.root_cause)}</div>
            </div>
        `).join('');
        historyCard.style.display = 'block';
    } else {
        historyCard.style.display = 'none';
    }

    // Next Action List (Shell commands)
    const nextActions = Array.isArray(result.next_action) ? result.next_action : [];
    const nextCard = document.getElementById('next-action-card');
    const nextEl   = document.getElementById('next-action-list');
    if (nextActions.length > 0) {
        nextEl.innerHTML = nextActions.map(cmd => `<code>${escHtml(cmd)}</code>`).join('');
        nextCard.style.display = 'block';
    } else {
        nextCard.style.display = 'none';
    }

    // Raw output (collapsible)
    const rawCard = document.getElementById('raw-card');
    if (result.raw_output) {
        document.getElementById('raw-output').textContent = result.raw_output;
        rawCard.style.display = 'block';
    }
}

function buildContextTags(ctx) {
    const tags = [];
    (ctx.talend_components || []).forEach(c => tags.push(`🔧 ${c}`));
    (ctx.error_types       || []).forEach(e => tags.push(`❌ ${e}`));
    (ctx.hdfs_paths        || []).forEach(p => tags.push(`📂 ${p}`));
    (ctx.oracle_errors     || []).forEach(o => tags.push(`🗄 ${o}`));
    (ctx.jdbc_connections  || []).forEach(j => tags.push(`🔗 ${String(j).substring(0, 40)}…`));
    if (ctx.caused_by) tags.push(`⚡ ${String(ctx.caused_by).substring(0, 55)}`);
    return tags;
}

function severityIcon(sev) {
    return { HIGH: '🔴', MEDIUM: '🟡', LOW: '🟢', UNKNOWN: '⚪' }[sev] || '⚪';
}

// ── Toggle raw output ─────────────────────────
function toggleRaw() {
    const pre = document.getElementById('raw-output');
    const btn = document.getElementById('raw-toggle-btn');
    const visible = pre.style.display !== 'none';
    pre.style.display = visible ? 'none' : 'block';
    btn.textContent = (visible ? '▶' : '▼') + ' ' + (visible ? 'Show' : 'Hide') + ' Raw AI Output';
}

// ── Copy ──────────────────────────────────────
function copyResult() {
    const summary  = document.getElementById('summary')?.textContent  || '';
    const cause    = document.getElementById('cause')?.textContent    || '';
    const affected = document.getElementById('affected')?.textContent || '';
    const fixes    = [...document.querySelectorAll('#fix li')].map((li, i) => `${i+1}. ${li.textContent}`).join('\n');
    const text = `=== Talend Copilot AI Analysis ===\n\nSummary: ${summary}\nComponent: ${affected}\n\nRoot Cause:\n${cause}\n\nFix:\n${fixes}`;

    navigator.clipboard.writeText(text)
        .then(() => showToast('📋 Copied!'))
        .catch(() => showToast('❌ Copy failed'));
}

// ── History ───────────────────────────────────
let historySearchTimer = null;
function handleHistorySearch(event) {
    clearTimeout(historySearchTimer);
    historySearchTimer = setTimeout(() => {
        loadHistory(event.target.value);
    }, 300);
}

async function loadHistory(query = '') {
    const listEl = document.getElementById('full-history-list');
    listEl.innerHTML = '<p class="empty-state">Loading…</p>';

    try {
        const url = query ? `/history?q=${encodeURIComponent(query)}` : '/history';
        const res = await fetch(url);
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const data = await res.json();
        const items = data.history || [];

        if (!items.length) {
            listEl.innerHTML = '<p class="empty-state">No analyses found.</p>';
            return;
        }

        listEl.innerHTML = items.map((item, idx) => `
            <div class="history-item" onclick="toggleHistoryDetail(${idx})">
                <div class="history-item-meta" style="display:flex; justify-content:space-between; width:100%; align-items:flex-start;">
                    <div style="display:flex; flex-direction:column; gap:6px; flex:1;">
                        <span style="font-weight:600; color:var(--text-main); font-size:15px;">${escHtml(safeStr(item.job_name, 'Unknown Job'))}</span>
                        <span class="history-item-summary">${escHtml(safeStr(item.error_summary, 'No summary'))}</span>
                    </div>
                    <div style="display:flex; flex-direction:column; align-items:flex-end; gap:6px;">
                        <span class="severity-badge sev-${safeStr(item.severity, 'UNKNOWN').toUpperCase()}" style="font-size:11px;">${severityIcon(safeStr(item.severity, 'UNKNOWN').toUpperCase())} ${safeStr(item.severity, 'UNKNOWN').toUpperCase()}</span>
                        <span class="history-item-time">${formatDate(item.created_at || item.timestamp)}</span>
                    </div>
                </div>
                <div class="history-detail" id="hist-detail-${idx}">
                    <p class="history-cause" style="margin-top:12px;"><strong>Root Cause:</strong> ${escHtml(safeStr(item.root_cause, '—'))}</p>
                    <p class="history-cause"><strong>Affected Component:</strong> ${escHtml(safeStr(item.affected_component, '—'))}</p>
                    <ol class="history-fixes">
                        ${(item.suggested_fix || []).map(f => `<li>${escHtml(safeStr(f))}</li>`).join('')}
                    </ol>
                    <div style="margin-top:12px; padding:12px; background:var(--bg-main); border-radius:6px; border:1px solid var(--border-color); font-family:var(--font-mono); font-size:12px; white-space:pre-wrap; color:var(--text-muted); overflow-x:auto;">${escHtml(item.log_snippet || '')}</div>
                </div>
            </div>
        `).join('');

    } catch (e) {
        listEl.innerHTML = `<p class="empty-state" style="color:#ef4444;">❌ Failed: ${escHtml(e.message)}</p>`;
    }
}

function toggleHistoryDetail(idx) {
    document.getElementById(`hist-detail-${idx}`)?.classList.toggle('open');
}

// ── Helpers ───────────────────────────────────
function setLoading(on) {
    document.getElementById('loading-bar').style.display = on ? 'block' : 'none';
    const btn = document.getElementById('analyze-btn');
    btn.disabled = on;
    document.getElementById('btn-label').textContent = on ? '⏳ Analyzing…' : '⚡ Analyze Log';
}

function resetPanels() {
    document.getElementById('rule-section').style.display          = 'none';
    document.getElementById('ai-section').style.display            = 'none';
    document.getElementById('ai-fallback-notice').style.display    = 'none';
    document.getElementById('raw-card').style.display              = 'none';
    document.getElementById('context-card').style.display          = 'none';
    document.getElementById('evidence-card').style.display         = 'none';
    document.getElementById('history-card').style.display         = 'none';
    document.getElementById('next-action-card').style.display      = 'none';
    document.getElementById('raw-output').style.display            = 'none';
    document.getElementById('raw-toggle-btn').textContent          = '▶ Show Raw AI Output';
    document.getElementById('rule-cards').innerHTML                = '';
    document.getElementById('confidence-badge').style.display      = 'none';
}

function setText(id, val) {
    const el = document.getElementById(id);
    if (el) el.textContent = val;
}

function safeStr(val, fallback = '') {
    if (val === null || val === undefined) return fallback;
    return String(val);
}

function escHtml(str) {
    return String(str)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;');
}

function formatDate(iso) {
    try { return new Date(iso + 'Z').toLocaleString(); }
    catch { return iso; }
}

// ── Init ──────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
    const logEl = document.getElementById('log');
    logEl.addEventListener('input', () => {
        updateCharCount(logEl.value);
        highlightLogPreview();
    });
    // Set initial mode
    setMode('pro');
});