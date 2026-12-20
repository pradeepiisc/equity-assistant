// Evening brief (tracker/agent): both designs side by side, your ratings and lessons, video links, the market tool;
// the L1–L4 observation card for the company page; a small card for Today.
import { html, useState } from 'https://unpkg.com/htm@3.1.1/preact/standalone.module.js';
import { api, post, useApi, fmt, Empty, toast, go } from './ui.js';

const LEVELS = [['L1', 'What happened'], ['L2', 'What it can mean'], ['L3', 'By when'], ['L4', 'What the price pays'], ['watch', 'Watch']];
const RATE = [['useful', 'Useful'], ['not_useful', 'Not useful'], ['wrong', 'Wrong'], ['missed', 'Missed something']];
const DESIGN = { A: 'Design A · pipeline', B: 'Design B · tool agent', 'A-local': 'Design A · local model (shadow)',
                 'B-local': 'Design B · local model (shadow)' };

function Rate({ briefId, sid, fb, onDone }) {
  const [note, setNote] = useState('');
  const [open, setOpen] = useState(false);
  async function send(rating) {
    if ((rating === 'wrong' || rating === 'missed') && !note && !open) { setOpen(true); return; }
    try {
      await post('/agent/feedback', { brief_id: briefId, sid, rating, note });
      toast('Thanks — the agent reads this from tomorrow');
      setOpen(false); setNote(''); onDone && onDone();
    } catch (e) { toast(`Not saved: ${e.message}`); }
  }
  return html`<div class="rate">
    ${RATE.map(([k, l]) => html`<button class=${'chip' + (fb && fb.rating === k ? ' on' : '')} onClick=${() => send(k)}>${l}</button>`)}
    ${fb && fb.note ? html`<span class="tiny muted">“${fb.note}”</span>` : null}
    ${open ? html`<div class="row" style="margin-top:6px;width:100%">
      <input class="input" style="flex:1" placeholder="What was wrong / missed? (becomes a lesson)" value=${note} onInput=${e => setNote(e.target.value)} />
      <button class="btn" onClick=${() => send(note ? 'wrong' : 'not_useful')}>Save</button></div>` : null}
  </div>`;
}

function StockBlock({ s, briefId, fb, reload }) {
  return html`<div class="bstock">
    <div class="row wrap" style="gap:6px">
      <a class="sym" href=${`#/stock/${encodeURIComponent(s.sid)}?tab=obs`}>${s.sid}</a>
      <span class="cname">${s.name || ''}</span>
      ${s.held ? html`<span class="badge">held ${s.weight != null ? s.weight.toFixed(2) + '%' : ''}</span>` : html`<span class="badge">watch</span>`}
    </div>
    ${s.why_now ? html`<div class="small ink2" style="margin:3px 0 6px"><i>${s.why_now}</i></div>` : null}
    ${LEVELS.map(([k, label]) => (s[k] || []).length ? html`<div class="lvrow"><span class=${'lv lv-' + k} title=${label}>${k === 'watch' ? 'W' : k}</span>
      <ul class="clean small">${s[k].map(x => html`<li>${x}</li>`)}</ul></div>` : null)}
    ${(s.signals || []).length ? html`<div class="tiny muted" style="margin-top:4px" title="tags scored against the price 5 / 10 / 20 sessions later — measurement, not advice">
      ${s.signals.map(g => html`<span class=${'sig ' + (g.lean === '+' ? 'up' : g.lean === '-' ? 'down' : '')}>${g.lean === '+' ? '▲' : g.lean === '-' ? '▼' : '•'} ${g.kind.replace(/_/g, ' ')}</span> `)}</div>` : null}
    <${Rate} briefId=${briefId} sid=${s.sid} fb=${fb} onDone=${reload} />
  </div>`;
}

function BriefColumn({ v, b, reload }) {
  if (!b) return html`<div class="card"><h2>${DESIGN[v] || v}</h2><div class="muted small">No brief from this design for the day.</div></div>`;
  const br = b.brief;
  return html`<div class="card">
    <h2>${DESIGN[v] || v} <span class="muted">${br.stocks.length} companies · ${b.kept} lines kept, ${b.dropped} dropped by the number check · ₹${b.cost_inr} · ${Math.round(b.secs)}s</span></h2>
    ${br.headline ? html`<div style="font-weight:600;margin-bottom:8px">${br.headline}</div>` : null}
    ${(br.market || []).length ? html`<div class="bsec"><div class="zh">Market</div><ul class="clean small">${br.market.map(x => html`<li>${x}</li>`)}</ul></div>` : null}
    ${br.stocks.map(s => html`<${StockBlock} s=${s} briefId=${b.id} fb=${b.feedback[s.sid]} reload=${reload} />`)}
    ${(br.left_out || []).length ? html`<div class="bsec"><div class="zh">Left out — why the other design's picks don't matter tonight</div>
      <ul class="clean small">${br.left_out.map(x => html`<li><a class="sym" href=${`#/stock/${encodeURIComponent(x.sid)}?tab=obs`}>${x.sid}</a> ${x.why}</li>`)}</ul></div>` : null}
    ${(br.external || []).length ? html`<div class="bsec"><div class="zh">Videos and investors</div><ul class="clean small">${br.external.map(x => html`<li>${x}</li>`)}</ul></div>` : null}
    ${(br.questions || []).length ? html`<div class="bsec"><div class="zh">Questions for you</div><ul class="clean small">${br.questions.map(x => html`<li>${x}</li>`)}</ul></div>` : null}
    <div class="bsec"><div class="zh">The brief as a whole</div><${Rate} briefId=${b.id} sid=${null} fb=${b.feedback._} onDone=${reload} /></div>
  </div>`;
}

function Scorecard({ sc }) {
  if (!sc || !Object.keys(sc.variants || {}).length) return null;
  const cols = [['sessions', 'Sessions'], ['useful_pct', 'Useful %'], ['wrong_pct', 'Wrong %'], ['missed', 'Missed'], ['dropped_pct', 'Dropped %'],
                ['coverage_pct', 'Big moves seen first %'], ['cost_inr_avg', '₹ / brief'], ['minutes_avg', 'Min / brief'],
                ['judge_local', 'Judge: local'], ['judge_cloud', 'Judge: cloud twin'], ['local_wins', 'Local won']];
  return html`<div class="card"><h2>Forward test <span class="muted">${sc.sessions} of ${sc.milestones.join(' / ')} sessions — then we keep one design</span></h2>
    <table class="t small"><thead><tr><th></th>${cols.map(([, l]) => html`<th class="n">${l}</th>`)}</tr></thead>
    <tbody>${Object.entries(sc.variants).map(([v, x]) => html`<tr><td>${DESIGN[v] || v}</td>${cols.map(([k]) => html`<td class="n">${x[k] == null ? '—' : x[k]}</td>`)}</tr>`)}</tbody></table>
    <div class="tiny muted" style="margin-top:6px">Big moves seen first: of the held / watched stocks that moved 10%+ over the next 5 sessions, the share the brief had written about that evening. Dropped: lines with a figure no tool returned, or that told you to trade. Judge: a blind gpt-5.2 score (1–5) of each local-model brief and its cloud twin, nightly.</div></div>`;
}

function Lessons() {
  const m = useApi('/agent/memory');
  const [text, setText] = useState('');
  const [sid, setSid] = useState('');
  async function add(e) {
    e.preventDefault();
    if (!text.trim()) return;
    await post('/agent/memory', { text, sid: sid.trim().toUpperCase() || null });
    setText(''); setSid(''); m.reload(); toast('Lesson saved — both designs read it from the next brief');
  }
  async function forget(id) { await post(`/agent/memory/${id}/forget`); m.reload(); }
  const rows = m.data ? m.data.rows : [];
  return html`<form class="card" onSubmit=${add}><h2>Teach the agent <span class="muted">your lessons go into every prompt</span></h2>
    <textarea class="input" style="min-height:60px" placeholder="e.g. For SMEs, start from cash flow and receivables. Ignore ESOP allotments. Tell me when a promoter buys in the market."
      value=${text} onInput=${e => setText(e.target.value)}></textarea>
    <div class="row" style="margin-top:6px"><input class="input" style="width:140px" placeholder="Stock (optional)" value=${sid} onInput=${e => setSid(e.target.value)} />
      <button class="btn primary">Save lesson</button></div>
    ${rows.length ? html`<ul class="clean small" style="margin-top:10px">${rows.slice(0, 30).map(r => html`<li>
      <span class="badge">${r.source}</span>${r.scope !== 'general' ? html` <span class="sym">${r.scope}</span>` : ''} ${r.text}
      <a class="tiny" href="javascript:void 0" onClick=${() => forget(r.id)}>forget</a></li>`)}</ul>` : null}
  </form>`;
}

function Videos() {
  const v = useApi('/agent/videos');
  const [url, setUrl] = useState('');
  async function add(e) {
    e.preventDefault();
    try { const r = await post('/agent/video', { url }); toast(`${r.added.length} video(s) queued — notes appear when done`); setUrl(''); v.reload(); }
    catch (err) { toast(err.message); }
  }
  const d = v.data;
  return html`<form class="card" onSubmit=${add}><h2>Videos <span class="muted">Financially Free and Weekend Investing are picked up on their own, 21:00–23:30</span></h2>
    <div class="row"><input class="input" style="flex:1" placeholder="Paste any YouTube link" value=${url} onInput=${e => setUrl(e.target.value)} />
      <button class="btn">Process</button></div>
    ${d ? html`<div class="tiny muted" style="margin:6px 0">${d.running ? 'Processing now…' : 'Idle'} · ${d.pending.length} waiting</div>
      <table class="t small"><tbody>${d.recent.map(r => html`<tr><td class="nowrap">${r.date || ''}</td><td>${r.channel || ''}</td>
        <td><a href=${r.url} target="_blank" rel="noopener">${(r.title || r.id).slice(0, 70)}</a></td><td>${r.status}${r.error ? html` <span class="tiny muted" title=${r.error}>ⓘ</span>` : ''}</td></tr>`)}</tbody></table>
      ${(d.insights || []).length ? html`<div class="zh" style="margin-top:8px">Recent insights</div>${d.insights.slice(0, 6).map(i => html`<details class="small" style="margin-bottom:6px" open=${i === d.insights[0]}>
        <summary><b>${i.channel}</b> · ${i.d} · <a href=${i.url} target="_blank" rel="noopener">${i.title}</a></summary>
        <ul class="clean tiny">${i.tldr.map(t => html`<li>${t}</li>`)}</ul>
        ${(i.for_you || []).length ? html`<div class="tiny" style="margin-top:4px"><b>About companies you follow</b><ul class="clean">${i.for_you.map(t => html`<li>${t.replace(/^\$/, '')}</li>`)}</ul></div>` : null}
        ${(i.method || []).length ? html`<div class="tiny" style="margin-top:4px"><b>Method</b><ul class="clean">${i.method.map(m => html`<li><i>${m.title}</i>: ${m.points.join(' / ')}</li>`)}</ul></div>` : null}
        ${i.held_back ? html`<div class="tiny muted">${i.held_back} lines about companies you don't follow were held back</div>` : null}</details>`)}` : null}` : null}
  </form>`;
}

function Market() {
  const { data: m } = useApi('/agent/market');
  if (!m) return null;
  return html`<div class="card"><h2>Market tool <span class="muted">${m.fetched_at ? 'fetched ' + fmt.ago(m.fetched_at) : ''}</span></h2>
    <table class="t small"><thead><tr><th></th><th class="n">Level</th><th class="n">1w</th><th class="n">1m</th><th class="n">3m</th><th class="n">1y range</th></tr></thead>
    <tbody>${(m.global || []).map(g => html`<tr title=${'A rise: ' + g.rise_means}><td>${g.name}</td><td class="n">${g.unit === '$' || g.unit === '₹' ? g.unit : ''}${g.value}${g.unit === '%' ? '%' : ''}</td>
      <td class="n">${fmt.pct(g.w1)}</td><td class="n">${fmt.pct(g.m1)}</td><td class="n">${fmt.pct(g.m3)}</td><td class="n">${g.range_pos != null ? g.range_pos + '%' : '—'}</td></tr>`)}</tbody></table>
    ${m.flows ? html`<div class="small" style="margin-top:6px">${Object.entries(m.flows).map(([k, f]) => html`<span style="margin-right:12px">${k.replace('_net', '')} ${fmt.inr(f.day)} Cr (${f.d})</span>`)}</div>` : null}
    ${m.breadth ? html`<div class="small">Holdings' breadth: <b>${m.breadth.regime}</b> since ${m.breadth.since} · ${m.breadth.above_dma50_pct}% above DMA50</div>` : null}
    ${(m.investor_news || []).length ? html`<div class="zh" style="margin-top:8px">Tracked investors in the news</div>
      <ul class="clean small">${m.investor_news.slice(0, 8).map(n => html`<li>${n.sid ? html`<a class="sym" href=${`#/stock/${encodeURIComponent(n.sid)}`}>${n.sid}</a> ` : html`<span class="badge">discovery</span> `}
        <a href=${n.url} target="_blank" rel="noopener">${n.title}</a> <span class="tiny muted">${n.d}</span></li>`)}</ul>` : null}
  </div>`;
}

function Learning({ version }) {
  const { data: l } = useApi('/agent/learning', [version]);
  if (!l) return null;
  const k = (l.signals && l.signals.kinds) || [];
  return html`<div class="card"><h2>What the agent is learning <span class="muted">from the price, from you, from the judge</span></h2>
    <div class="zh">Signal tags vs the price, 10 sessions later</div>
    ${k.length ? html`<table class="t small"><thead><tr><th>Observation</th><th>Lean</th><th class="n">n</th><th class="n">Median vs your stocks</th><th class="n">Lean right</th></tr></thead>
      <tbody>${k.slice(0, 15).map(x => html`<tr><td>${x.kind.replace(/_/g, ' ')}</td><td>${x.lean}</td><td class="n">${x.n}</td>
        <td class="n">${fmt.pct(x.median_excess)}</td><td class="n">${x.hit_pct == null ? '—' : x.hit_pct + '%'}</td></tr>`)}</tbody></table>`
      : html`<div class="small muted">Starts 10 sessions after the first tagged brief. Small samples until about 44 sessions.</div>`}
    <div class="zh" style="margin-top:10px">Post-mortems of big movers (every 10 sessions)</div>
    ${(l.postmortems || []).length ? html`<table class="t small"><tbody>${l.postmortems.slice(0, 12).map(p => html`<tr>
      <td><a class="sym" href=${`#/stock/${encodeURIComponent(p.sid)}?tab=obs`}>${p.sid}</a></td><td class=${p.move >= 0 ? 'up' : 'down'}>${fmt.pct(p.move)}</td>
      <td><span class="badge">${p.verdict}</span></td><td>${p.what_moved || ''}${p.lesson ? html`<div class="tiny muted">lesson: ${p.lesson}</div>` : null}</td></tr>`)}</tbody></table>`
      : html`<div class="small muted">None yet.</div>`}
    ${(l.data_gaps || []).length ? html`<div class="zh" style="margin-top:10px">Data gaps found</div><ul class="clean small">${l.data_gaps.map(g => html`<li><span class="sym">${g.sid}</span> ${g.gap}</li>`)}</ul>` : null}
    ${Object.keys(l.sources || {}).length ? html`<div class="zh" style="margin-top:10px">Alert sources you rated (useful / noise)</div>
      <div class="small">${Object.entries(l.sources).map(([k2, v]) => html`<span style="margin-right:10px">${k2.replace(/_/g, ' ')} ${v.useful}/${v.noise}</span>`)}</div>` : null}
    ${(l.judgements || []).length ? html`<div class="zh" style="margin-top:10px">Local model vs cloud (blind judge)</div><ul class="clean small">${l.judgements.slice(0, 6).map(j => html`<li>${j.d} · ${j.pair}: <b>${j.winner}</b> — ${j.reason}</li>`)}</ul>` : null}
  </div>`;
}

export function BriefPage({ params, version }) {
  const [d, setD] = useState(params.d || '');
  const [view, setView] = useState('both');
  const local = view === 'local';
  const b = useApi(`/agent/brief?shadow=${local ? 1 : 0}${d ? '&d=' + d : ''}`, [d, version, local]);
  const st = useApi('/agent/status', [version]);
  async function runNow() {
    const r = await post('/agent/run');
    toast(r.started ? 'Evening run started — videos, investors, market, observations, both briefs (a few minutes)' : 'Already running');
  }
  const data = b.data;
  const vs = data ? Object.keys(data.variants) : [];
  const show = view === 'both' ? ['A', 'B'].filter(v => vs.includes(v))
    : local ? ['A-local', 'B-local'].filter(v => vs.includes(v)) : [view];
  return html`
    <div class="page-head"><h1>Evening brief</h1><span class="muted">observations in four levels — what happened, what it can mean, by when, what the price pays. Not orders.</span>
      <div class="spacer"></div>
      ${data && data.days.length ? html`<select class="input" style="width:140px" value=${data.d} onChange=${e => setD(e.target.value)}>
        ${data.days.map(x => html`<option value=${x}>${x}</option>`)}</select>` : null}
      <div class="seg">${[['both', 'Side by side'], ['A', 'A'], ['B', 'B'], ['local', 'Local model']].map(([k, l]) => html`<button class=${view === k ? 'on' : ''} onClick=${() => setView(k)}>${l}</button>`)}</div>
      <button class="btn" onClick=${runNow} disabled=${st.data && st.data.running}>${st.data && st.data.running ? 'Running…' : 'Run now'}</button></div>
    ${!data ? html`<div class="muted">Loading…</div>` : !vs.length ? html`<${Empty}>No brief yet. It is written each evening from 21:00 once the session's prices and the day's videos are in — or press Run now.<//>` : html`
      <div class="grid" style=${`grid-template-columns:repeat(${show.length}, minmax(0,1fr))`}>${show.map(v => html`<${BriefColumn} v=${v} b=${data.variants[v]} reload=${b.reload} />`)}</div>`}
    <div class="grid g-main-side" style="margin-top:16px">
      <div class="stack"><${Scorecard} sc=${data && data.scorecard} /><${Learning} version=${version} /><${Market} /></div>
      <div class="stack"><${Lessons} /><${Videos} /></div>
    </div>`;
}

export function BriefCard({ version }) {
  const { data } = useApi('/agent/brief', [version]);
  if (!data || !Object.keys(data.variants).length) return null;
  const b = data.variants.A || Object.values(data.variants)[0];
  return html`<div class="card click" onClick=${() => go('brief')}>
    <h2>Evening brief <span class="muted">${data.d} · ${b.brief.stocks.length} companies</span></h2>
    <div class="small" style="font-weight:600">${b.brief.headline}</div>
    <div class="tiny muted" style="margin-top:4px">${b.brief.stocks.slice(0, 8).map(s => s.sid).join(' · ')}</div>
  </div>`;
}

// ── the observation card (company page tab) ──────────────────────────────
function Consultant({ sid }) {
  const [c, setC] = useState(null);
  const [busy, setBusy] = useState(false);
  async function ask() {
    setBusy(true);
    try { setC(await api(`/agent/philosophy/${encodeURIComponent(sid)}`)); } catch (e) { toast(e.message); }
    setBusy(false);
  }
  if (!c) return html`<div class="bsec"><div class="zh">Your philosophy</div>
    <button class="btn" onClick=${ask} disabled=${busy}>${busy ? 'Consulting…' : 'Ask the philosophy consultant'}</button>
    <span class="tiny muted"> your own principles from the videos and webinars you follow (cached; about ₹1 when the facts changed)</span></div>`;
  return html`<div class="bsec"><div class="zh">Your philosophy · judged on ${(c.principles || []).length} of your ${c.n_principles} principles</div>
    <div class="small">${c.summary}</div>
    <div class="tiny muted">${Object.entries(c.fit || {}).map(([k, v]) => `${k}: ${v.met} met · ${v.broken} broken · ${v.unknown} unknown`).join('  |  ')}</div>
    <ul class="clean small">${(Array.isArray(c.principles) ? c.principles : []).map(p => html`<li><span class=${p.verdict === 'met' ? 'up' : p.verdict === 'broken' ? 'down' : 'muted'}>${p.verdict}</span>
      <span class="badge">${p.lens}</span> ${p.principle} <div class="tiny muted">${p.evidence} — from: ${p.source}</div></li>`)}</ul></div>`;
}

const n = (v, d = 1) => v == null ? '—' : Number(v).toFixed(d);

function Sec({ title, children }) {
  return html`<div class="bsec"><div class="zh">${title}</div>${children}</div>`;
}

export function ObservationTab({ sid, version }) {
  const { data: c, error, loading } = useApi(`/agent/observe/${encodeURIComponent(sid)}`, [sid, version]);
  if (error) return html`<div class="card err">${error.message}</div>`;
  if (!c) return html`<div class="card muted">${loading ? 'Loading…' : ''}</div>`;
  const L1 = c.L1 || {}, p = L1.price || {}, pos = L1.position, r = L1.results, o = L1.orders, v = c.L4 || {};
  return html`<div class="grid g-main-side">
    <div class="card">
      <h2>Observations <span class="muted">as of ${c.d} · facts → what they can mean → by when → what the price pays</span></h2>
      ${(c.changes || []).length ? html`<${Sec} title="Changed since the last session">${c.changes.map(x => html`<div class="lvrow"><span class=${'lv lv-' + x.level}>${x.level}</span><span class="small">${x.text}</span></div>`)}<//>` : null}
      <${Sec} title="L1 · What happened">
        <div class="small">Price ${fmt.price(p.close)} (${fmt.pct(p.chg_pct)}) · 1w ${fmt.pct(p.ret_1w)} · 1m ${fmt.pct(p.ret_1m)} · 3m ${fmt.pct(p.ret_3m)} · vs DMA50 ${fmt.pct(p.vs_dma50)} · vs DMA200 ${fmt.pct(p.vs_dma200)} · from 52w high ${fmt.pct(p.from_high)} · volume ${p.vol_x ?? '—'}× · ${p.phase || ''}</div>
        ${p.zone ? html`<div class="small">Zone: ${p.zone.zone || '—'} ${p.zone.verdict ? '· zones call ' + p.zone.verdict : ''}</div>` : null}
        ${p.tomorrow ? html`<div class="small">Tomorrow list: <b>${p.tomorrow.title}</b> — ${(p.tomorrow.why || [])[0] || ''}</div>` : null}
        ${pos ? html`<div class="small">Your position: ${pos.qty != null ? fmt.compact(pos.value) + ' · ' + n(pos.weight, 2) + '% · ' + n(pos.qty, 0) + ' sh @ ' + fmt.price(pos.avg) + ' · ' + fmt.pct(pos.pnl_pct) : 'none now'}
          ${pos.trades_90d ? html` · last 90 days: bought on ${pos.trades_90d.buy_days} days (${fmt.compact(pos.trades_90d.bought)}), sold on ${pos.trades_90d.sell_days} (${fmt.compact(pos.trades_90d.sold)})` : ''}</div>` : null}
        ${r ? html`<div class="small">Results ${r.period}: revenue ₹${n(r.sales)} Cr (${fmt.pct(r.sales_yoy)} YoY) · OPM ${n(r.opm)}% · PAT ₹${n(r.pat)} Cr (${fmt.pct(r.pat_yoy)} YoY)${r.verdict ? ' · vs commitments: ' + r.verdict : ''}</div>` : html`<div class="small muted">No results on record.</div>`}
        ${o ? html`<div class="small">Orders: ${o.book_cr ? `book ₹${n(o.book_cr, 0)} Cr (${o.book_as_of}, ${n(o.book_x_revenue, 2)}× revenue)` : 'no book disclosed'}${o.won_90d_n ? ` · won ${o.won_90d_n} orders worth ₹${n(o.won_90d_cr, 0)} Cr in 90 days (${n(o.won_90d_pct_rev)}% of revenue)` : ''}</div>` : null}
        ${(L1.capacity || []).length ? html`<div class="small">Capacity being built:<ul class="clean">${L1.capacity.map(x => html`<li>${x.what}${x.capex_cr ? ` · ₹${n(x.capex_cr, 0)} Cr` : ''}${x.capacity ? ' · ' + x.capacity : ''}${x.timeline ? ' · ' + x.timeline : ''} <span class="tiny muted">${x.filed}</span></li>`)}</ul></div>` : null}
        ${(L1.guidance || []).length ? html`<div class="small">Guidance:<ul class="clean">${L1.guidance.map(g => html`<li>${g.text}${g.segment ? ' (segment)' : ''} <span class="tiny muted">${g.stated_on}</span></li>`)}</ul></div>` : null}
        ${L1.commitments ? html`<div class="small">Commitments (12 months): ${Object.entries(L1.commitments.counts).map(([k, x]) => `${x} ${k}`).join(' · ')}</div>` : null}
        ${(L1.developments || []).length ? html`<div class="small">Insider / investor / capital:<ul class="clean">${L1.developments.map(x => html`<li class=${x.direction > 0 ? 'up' : x.direction < 0 ? 'down' : ''}>${x.d} · ${x.text}</li>`)}</ul></div>` : null}
        ${(L1.filings || []).length ? html`<div class="small">Filings (7 days):<ul class="clean">${L1.filings.map(x => html`<li>${x.ts.slice(0, 10)} · ${x.url ? html`<a href=${x.url} target="_blank" rel="noopener">${x.title}</a>` : x.title}</li>`)}</ul></div>` : null}
        ${(L1.notes || []).length ? html`<div class="small">Your notes and videos:<ul class="clean">${L1.notes.map(x => html`<li>${x.d} · ${x.channel || 'note'} · <b>${x.stance}</b> — ${x.text}</li>`)}</ul></div>` : null}
      <//>
      ${c.story ? html`<${Sec} title=${'Story check: ' + (c.story.state || '—')}><div class="small">${c.story.one_line || ''}</div><ul class="clean small">${(c.story.reasons || []).map(x => html`<li>${x}</li>`)}</ul><//>` : null}
      <${Sec} title="L2 · What it can mean in numbers">${(c.L2 || []).length ? html`<ul class="clean small">${c.L2.map(x => html`<li>${x.kind === 'capacity_revenue' ? `${x.about}: up to ₹${n(x.value_cr, 0)} Cr of revenue a year (${x.pct_of_ttm}% of TTM)` :
          x.kind === 'order_cover' ? `Order book covers ${x.value_x}× a year's revenue` :
          x.kind === 'guided_revenue' ? `Guided ${x.period}: ₹${n(x.low_cr, 0)}–${n(x.high_cr, 0)} Cr` :
          x.kind === 'estimate' ? `Estimate ${x.fy}: revenue ₹${n(x.sales, 0)} Cr (${fmt.pct(x.sales_yoy)}), EPS ${x.eps}` : x.kind}
          <div class="tiny muted">${x.basis}</div></li>`)}</ul>` : html`<div class="small muted">Nothing to derive from the facts on record.</div>`}<//>
      <${Sec} title="L3 · By when">${(c.L3 || []).length ? html`<ul class="clean small">${c.L3.map(x => html`<li>${x.kind === 'capacity' ? html`${x.about}: ${x.status === 'done' ? 'done' : `due ${x.due || '?'}`}${x.revenue_from ? ` → revenue from ${x.revenue_from}, full run-rate ~${x.full_run_rate}` : ''}${x.overdue ? html` <b class="down">overdue</b>` : ''}${x.past ? ' (long past — likely done)' : ''}` :
          x.kind === 'guidance' ? `Guidance for ${x.period}: ${x.text || x.metric}` :
          x.kind === 'commitment' ? `Open commitment (${x.said_in}): ${x.text}${x.due ? ' — due ' + x.due : ''}` :
          x.kind === 'board_meeting' ? `${x.text} — ${x.when}` : JSON.stringify(x)}</li>`)}</ul>` : html`<div class="small muted">No dated plans on record.</div>`}<//>
      <${Sec} title="L4 · What the price already pays">${v.bear ? html`<div class="small">${fmt.price(v.close)} · trailing P/E ${n(v.pe_trailing)}${v.pe_fwd1 ? ` · ${v.pe_fwd1.fy} P/E ${n(v.pe_fwd1.pe)}` : ''}${v.pe_fwd2 ? ` · ${v.pe_fwd2.fy} P/E ${n(v.pe_fwd2.pe)}` : ''}</div>
        <div class="small">${v.fy}: bear ${fmt.price(v.bear.price)} (${fmt.pct(v.bear.upside_pct)}) · base ${fmt.price(v.base.price)} (${fmt.pct(v.base.upside_pct)}) · bull ${fmt.price(v.bull.price)} (${fmt.pct(v.bull.upside_pct)}) <span class="tiny muted">${v.source}${v.memo_at ? ' · memo ' + v.memo_at : ''}</span></div>
        ${v.eps_revision ? html`<div class="small">EPS ${v.eps_revision.fy}: ${v.eps_revision.eps_then} → ${v.eps_revision.eps_now} (${fmt.pct(v.eps_revision.rev * 100)}) between memos</div>` : null}` : html`<div class="small muted">No estimate to value.</div>`}<//>
      <${Consultant} sid=${sid} />
      ${(c.gaps || []).length ? html`<div class="tiny muted">Data gaps: ${c.gaps.join(' · ')}</div>` : null}
    </div>
    <div class="card"><h2>What changed, session by session</h2>
      ${(c.history || []).length ? html`<table class="t small"><tbody>${c.history.map(h => html`<tr><td class="nowrap">${h.d}</td><td><span class=${'lv lv-' + h.level}>${h.level}</span></td><td>${h.text}</td></tr>`)}</tbody></table>`
        : html`<div class="small muted">The history starts with the first evening run (19 Dec 2026).</div>`}
    </div>
  </div>`;
}
