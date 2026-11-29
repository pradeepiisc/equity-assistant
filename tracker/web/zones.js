// Price zones: every held and watched stock near its bear / base / bull case, what the price is doing today, and the
// back-tested hold / add / exit verdict (the rule, then gpt-4.1). Readings every 15 minutes in market hours.
// Decision support, not an order.
import { html, useState, useEffect, useMemo } from 'https://unpkg.com/htm@3.1.1/preact/standalone.module.js';
import { api, post, useApi, fmt, Empty, toast, Markdown } from './ui.js';

const CLS = { 'Add more': 'add', Buy: 'add', Hold: 'hold', Watch: 'hold', 'Wait for the close': 'wait', Reduce: 'trim',
  Exit: 'exit', 'Sell the rest': 'exit', 'Book profits': 'book', 'Let it run': 'run', Avoid: 'avoid' };
const GLYPH = { add: '▲', hold: '●', wait: '◷', trim: '▼', exit: '✕', book: '◆', run: '➚', avoid: '○' };
const ZONE = { bear: 'Bear zone', base: 'Base zone', bull: 'Bull zone', below_bear: 'Below bear', above_bull: 'Above bull' };
const ZONE_CLS = { bear: 'bear', below_bear: 'bear', base: 'base', bull: 'bull', above_bull: 'bull' };
const SCOPES = [['active', 'Near a level or deciding'], ['held', 'Held'], ['watch', 'Watchlist'], ['all', 'All']];
// most urgent first: exits and adds, then the downside, then booking, then the rest
const RANK = { exit: 0, trim: 1, add: 2, wait: 3, book: 4, run: 5, hold: 6, avoid: 7 };

export function Verdict({ v, ai, small }) {
  if (!v) return html`<span class="muted">—</span>`;
  const c = CLS[v] || 'hold';
  return html`<span class="zv ${c} ${small ? 'sm' : ''}" title=${ai ? 'gpt-4.1 on the back-tested rule' : 'the back-tested rule'}>
    ${GLYPH[c]} ${v}</span>`;
}

const pct = v => v == null ? '—' : fmt.pct(v);

// low ─────●──── high, the price's place in today's range
function Range({ r }) {
  if (r.low == null || r.high == null) return html`<span class="muted">—</span>`;
  const w = 86, x = r.clv == null ? null : 3 + r.clv * (w - 6);
  return html`<span class="zrange" title=${`low ${fmt.price(r.low)} (${pct(r.low_pct)}) · high ${fmt.price(r.high)}`}>
    <svg width=${w} height="12" aria-hidden="true"><line x1="3" x2=${w - 3} y1="6" y2="6" class="track" />
      ${x != null ? html`<circle cx=${x} cy="6" r="3.5" class=${r.clv >= 0.5 ? 'hi' : r.clv < 0.3 ? 'lo' : 'mid'} />` : null}</svg>
    <span class="tiny muted">${r.clv == null ? 'range n/a' : `at ${Math.round(r.clv * 100)}%`}</span></span>`;
}

function Ladder({ r }) {
  const lv = r.levels;
  if (!lv) return html`<span class="tiny muted">no estimate</span>`;
  const z = ZONE_CLS[r.zone];
  return html`<span class="zladder">${['bear', 'base', 'bull'].map(k => html`<span class=${'zl ' + k + (z === k ? ' on' : '')}
      title=${`${k} case ${fmt.price(lv[k])} — ${pct(r.dist[k])} from the price`}>
      <b>${k}</b> ${fmt.inr(lv[k])} <span class="tiny">${pct(r.dist[k])}</span></span>`)}</span>`;
}

// bear ┃ base ┃ bull on a log scale with the price as a dot, and the nearest level in words
function LevelBar({ r }) {
  const lv = r.levels;
  if (!lv) return html`<span class="tiny muted">no estimate</span>`;
  const W = 116, lo = Math.min(lv.bear, r.price) * 0.94, hi = Math.max(lv.bull, r.price) * 1.04;
  const x = v => 4 + (Math.log(v) - Math.log(lo)) / (Math.log(hi) - Math.log(lo)) * (W - 8);
  const k = r.nearest || 'base';
  return html`<span class="zlbar" title=${`bear ${fmt.price(lv.bear)} · base ${fmt.price(lv.base)} · bull ${fmt.price(lv.bull)}`}>
    <svg width=${W} height="14" aria-hidden="true"><line x1="4" x2=${W - 4} y1="7" y2="7" class="track" />
      ${['bear', 'base', 'bull'].map(n => html`<line x1=${x(lv[n])} x2=${x(lv[n])} y1="2" y2="12" class=${'tick ' + n} />`)}
      <circle cx=${x(r.price)} cy="7" r="3.5" class="px" /></svg>
    <span class=${'tiny zl ' + k + (r.zone ? ' on' : '')}><b>${k}</b> ${fmt.inr(lv[k])} ${pct(r.dist[k])}</span></span>`;
}

function Flags({ r }) {
  const f = [...(r.flags || [])];
  if (r.results_recent) f.push('Results this week');
  if (!f.length && !r.zone) return html`<span class="muted">—</span>`;
  return html`<span class="zflags">${r.zone ? html`<span class="zchip ${ZONE_CLS[r.zone]}">${ZONE[r.zone]}</span>` : null}
    ${f.map(x => html`<span class="zchip">${x}</span>`)}</span>`;
}

function Spark({ sid, version }) {
  const { data } = useApi(`/zones/${encodeURIComponent(sid)}/path`, [sid, version]);
  const pts = (data && data.points) || [];
  if (pts.length < 2) return html`<span class="tiny muted">${pts.length ? 'one reading so far' : ''}</span>`;
  const w = 220, h = 44, ps = pts.map(p => p.p), lo = Math.min(...ps), hi = Math.max(...ps), sp = hi - lo || 1;
  const xy = pts.map((p, i) => `${(i / (pts.length - 1)) * (w - 4) + 2},${h - 3 - ((p.p - lo) / sp) * (h - 8)}`).join(' ');
  return html`<div class="zspark"><svg width=${w} height=${h} role="img" aria-label="today's 15-minute readings">
      <polyline points=${xy} fill="none" class="line" /></svg>
    <div class="tiny muted">${pts[0].t} ${fmt.price(pts[0].p)} → ${pts[pts.length - 1].t} ${fmt.price(pts[pts.length - 1].p)} · ${pts.length} readings</div></div>`;
}

function Detail({ r, version }) {
  const a = r.ai, rl = r.rule;
  return html`<div class="zdetail">
    <div>
      ${a ? html`<div class="zsec"><div class="zh">AI verdict <span class="tiny muted">gpt-4.1 · ${fmt.time(a.ts)} · ${a.confidence || ''} confidence</span></div>
          <div class="row" style="gap:8px"><${Verdict} v=${a.verdict} ai /> <b>${a.headline}</b></div>
          ${(a.reasons || []).length ? html`<ul class="zlist">${a.reasons.map(x => html`<li>${x}</li>`)}</ul>` : null}
          ${a.plan ? html`<div><span class="zk">Plan</span> ${a.plan}</div>` : null}
          ${(a.risks || []).length ? html`<div><span class="zk">Would prove it wrong</span> ${a.risks.join(' · ')}</div>` : null}
          ${a.recheck ? html`<div><span class="zk">Look again</span> ${a.recheck}</div>` : null}
          ${a.agrees_with_rule === false && a.override ? html`<div class="zwarn">Differs from the rule (${rl && rl.verdict}): ${a.override}</div>` : null}
          ${a.dropped ? html`<div class="tiny muted">${a.dropped} line(s) dropped: a figure not in the tracker's data</div>` : null}</div>` : null}
      ${rl ? html`<div class="zsec"><div class="zh">The back-tested rule</div>
          <div class="row" style="gap:8px"><${Verdict} v=${rl.verdict} small /> <span>${r.situation_text ? r.situation_text + ': ' : ''}${rl.why}</span></div>
          ${rl.act ? html`<div><span class="zk">Act</span> ${rl.act}</div>` : null}
          ${(rl.evidence || []).map(x => html`<div class="zev">${x}</div>`)}</div>` : null}
    </div>
    <div>
      <div class="zsec"><div class="zh">Today</div><${Spark} sid=${r.sid} version=${version} />
        <div class="small">${fmt.price(r.price)} <span class=${r.day_pct > 0 ? 'up' : r.day_pct < 0 ? 'down' : ''}>${pct(r.day_pct)}</span>
          · low ${fmt.price(r.low)} (${pct(r.low_pct)}) · high ${fmt.price(r.high)}
          ${r.vol_pace != null ? html` · volume ${r.vol_pace}× usual pace` : null}
          ${r.market_pct != null ? html` · median ${r.sme ? 'SME' : 'small cap'} ${fmt.pct(r.market_pct)}` : null}</div></div>
      <div class="zsec"><div class="zh">Levels</div><${Ladder} r=${r} />
        ${r.levels ? html`<div class="tiny muted">set ${fmt.date(r.levels.anchor_d)} on ${r.levels.fy} EPS ₹${r.levels.eps}</div>` : null}
        <div class="small" style="margin-top:4px">${[200, 100, 50].filter(k => r.breaks[k]).map(k => html`<span class="nowrap" style="margin-right:10px">
          ${k}-day ${fmt.inr(r.breaks[k].level)} <span class=${r.breaks[k].dist >= 0 ? 'up' : 'down'}>${pct(r.breaks[k].dist)}</span>${r.breaks[k].broke ? ' · broken today' : ''}</span>`)}</div></div>
      ${r.thesis ? html`<div class="zsec"><div class="zh">The story ${r.thesis.intact ? html`<span class="up tiny">intact</span>` : html`<span class="down tiny">flags</span>`}</div>
        ${r.thesis.positives.map(x => html`<div class="small">▲ ${x}</div>`)}${r.thesis.flags.map(x => html`<div class="small down">▼ ${x}</div>`)}</div>` : null}
      ${(r.news_today || []).length ? html`<div class="zsec"><div class="zh">Since the last close</div>${r.news_today.map(x => html`<div class="small">${x}</div>`)}</div>` : null}
      <div class="small"><a href="#/stock/${encodeURIComponent(r.sid)}">Open ${r.sym} →</a></div>
    </div></div>`;
}

function Market({ d, onRun, busy }) {
  const m = d.market || {};
  const idx = [['smallcap250', 'Smallcap 250'], ['microcap250', 'Microcap 250'], ['sme_emerge', 'SME Emerge'], ['nifty50', 'Nifty 50']]
    .filter(([k]) => m[k] != null);
  const when = d.fetched_at ? `${fmt.date(d.fetched_at)} ${fmt.time(d.fetched_at)}` : 'none yet';
  return html`<div class="card zmarket">
    <div><div class="label">${d.open ? (d.phase === 'intraday' ? 'Market open' : 'Closing call') : 'Market closed'}</div>
      <div class="small">last reading ${when}${d.open && d.next_at ? html` · next ~${d.next_at.slice(11, 16)}` : ''}</div>
      <div class="tiny muted">every ${d.every_min} min · from ${d.closing_call} a fall is judged on the close</div></div>
    <div><div class="label">The market today</div>
      <div class="small zidx">${idx.map(([k, l]) => html`<span class="nowrap">${l} <span class=${m[k] > 0 ? 'up' : m[k] < 0 ? 'down' : ''}>${fmt.pct(m[k])}</span></span>`)}</div>
      <div class="tiny muted">${m.main_median_pct != null ? `median small cap ${fmt.pct(m.main_median_pct)} (${m.main_adv_pct}% up)` : ''}
        ${m.sme_median_pct != null ? ` · median SME ${fmt.pct(m.sme_median_pct)} (${m.sme_adv_pct}% up)` : ''}
        ${d.breadth != null ? ` · ${Math.round(d.breadth * 100)}% of tracked above their 200-day` : ''}</div></div>
    <div><div class="label">AI verdicts today</div><div class="small num">${d.ai_today} of ${d.ai_cap}${d.ai_waiting ? ` · ${d.ai_waiting} waiting` : ''}</div>
      <button class="btn" disabled=${busy || d.running} onClick=${onRun} title="read prices now (market hours) and re-evaluate">
        ${busy || d.running ? 'Running…' : 'Refresh now'}</button></div>
  </div>`;
}

function Evidence() {
  const { data } = useApi('/zones/evidence', []);
  const [open, setOpen] = useState(false);
  const rep = useApi(open ? '/zones/report' : null, [open]);
  if (!data || !data.lines.length) return null;
  return html`<div class="card" style="margin-top:14px">
    <div class="card-title">What the back-test says <span class="muted small">${data.universe ? `${fmt.num(data.universe)} small, micro and SME stocks` : ''}
      ${data.period ? `, ${data.period.join(' – ')}` : ''}</span></div>
    <ul class="zlist">${data.lines.map(l => html`<li class="small">${l.line}</li>`)}</ul>
    <button class="btn" onClick=${() => setOpen(!open)}>${open ? 'Hide the report' : 'Read the full report'}</button>
    ${open && rep.data ? html`<div style="margin-top:10px"><${Markdown} text=${rep.data.content} /></div>` : null}
  </div>`;
}

export function ZonesPage({ params, version }) {
  const [scope, setScope] = useState(params.scope || 'active');
  const [q, setQ] = useState(params.q || '');
  const [open, setOpen] = useState(params.open || null);
  const [busy, setBusy] = useState(false);
  const [bump, setBump] = useState(0);
  const { data, loading, error } = useApi(`/zones?scope=${scope}`, [scope, version, bump]);
  useEffect(() => {
    const p = new URLSearchParams(Object.entries({ scope: scope === 'active' ? '' : scope, q, open }).filter(([, v]) => v)).toString();
    history.replaceState(null, '', `#/zones${p ? '?' + p : ''}`);
  }, [scope, q, open]);
  // while the market is open, refetch every minute (a reading lands every 15)
  useEffect(() => {
    if (!data || !data.open) return;
    const t = setInterval(() => setBump(b => b + 1), 60000);
    return () => clearInterval(t);
  }, [data && data.open]);
  const rows = useMemo(() => {
    let r = (data ? data.rows : []).filter(x => !x.error);
    if (q) { const s = q.toLowerCase(); r = r.filter(x => `${x.sid} ${x.sym} ${x.name}`.toLowerCase().includes(s)); }
    return [...r].sort((a, b) => (b.held - a.held) || ((RANK[CLS[a.verdict]] ?? 9) - (RANK[CLS[b.verdict]] ?? 9))
      || (Math.abs(a.day_pct || 0) < Math.abs(b.day_pct || 0) ? 1 : -1));
  }, [data, q]);
  async function run() {
    setBusy(true);
    try {
      const r = await post('/zones/run');
      if (!r.started) { toast(`Already running: ${r.running || 'zones'}`); setBusy(false); return; }
      toast(data && data.open ? 'Reading prices and re-evaluating…' : 'Market closed — re-evaluating the last readings…');
      const wait = async () => {
        const d = await api(`/zones?scope=${scope}`);
        if (d.running) return setTimeout(wait, 3000);
        setBusy(false); setBump(b => b + 1); toast('Zones updated');
      };
      setTimeout(wait, 3000);
    } catch (e) { toast(`Refresh failed: ${e.message}`); setBusy(false); }
  }
  const head = html`<div class="page-head"><h1>Price zones</h1><span class="muted">near the bear, base or bull case (±${data ? data.band_pct : 5}%),
    what the price is doing, and the back-tested verdict · decision support, not an order</span></div>`;
  if (error) return html`${head}<${Empty}>Couldn't load the zones: ${error.message}<//>`;
  if (!data) return html`${head}<div class="card loading" style="height:120px"></div>`;
  return html`${head}
    <${Market} d=${data} onRun=${run} busy=${busy} />
    <div class="filters" style="margin-top:12px">
      <div class="seg">${SCOPES.map(([k, l]) => html`<button class=${scope === k ? 'on' : ''} onClick=${() => { setScope(k); setOpen(null); }}>
        ${l} <span class="muted num">${data.counts[k] ?? ''}</span></button>`)}</div>
      <input class="input" placeholder="Search stock" value=${q} onInput=${e => setQ(e.target.value)} style="width:170px" />
      ${data.day && data.day !== data.today ? html`<span class="small muted">readings of ${fmt.date(data.day, true)}</span>` : null}
    </div>
    ${!rows.length ? html`<${Empty}>${data.day ? 'Nothing near a level or deciding right now.' : 'No readings yet — the first comes in market hours (from 09:15).'}<//>` : html`
    <div class="card only-wide ${loading ? 'loading' : ''}" style="padding:0">
      <table class="t ztable"><thead><tr><th>Stock</th><th class="n">Price</th><th>Today's range</th><th class="n">Volume</th>
        <th>Bear · base · bull</th><th>Situation</th><th>Verdict</th></tr></thead>
      <tbody>${rows.map(r => html`
        <tr class="click ${open === r.sid ? 'sel' : ''}" onClick=${() => setOpen(open === r.sid ? null : r.sid)}>
          <td><b>${r.sym}</b>${r.held ? html` <span class="badge">held</span>` : ''}${r.sme ? html` <span class="badge">SME</span>` : ''}
            <div class="tiny ink2 clip">${r.name}</div></td>
          <td class="n"><div class="num">${fmt.price(r.price)}</div><div class=${'tiny ' + (r.day_pct > 0 ? 'up' : r.day_pct < 0 ? 'down' : 'muted')}>${pct(r.day_pct)}</div></td>
          <td><${Range} r=${r} /></td>
          <td class="n num">${r.vol_pace != null ? `${r.vol_pace}×` : '—'}</td>
          <td><${LevelBar} r=${r} /></td>
          <td><${Flags} r=${r} /></td>
          <td><${Verdict} v=${r.verdict} ai=${!!r.ai} /><div class="tiny ink2 zhead">${(r.ai && r.ai.headline) || (r.rule && r.rule.why) || ''}</div></td>
        </tr>
        ${open === r.sid ? html`<tr class="expand"><td colspan="7"><${Detail} r=${r} version=${version} /></td></tr>` : null}`)}
      </tbody></table></div>
    <div class="card only-narrow" style="padding:4px 12px">${rows.map(r => html`
      <div class="pcard" onClick=${() => setOpen(open === r.sid ? null : r.sid)}>
        <div class="row"><b>${r.sym}</b>${r.held ? html`<span class="badge">held</span>` : ''}<span class="spacer"></span>
          <span class="num">${fmt.price(r.price)}</span> <span class=${r.day_pct > 0 ? 'up' : 'down'}>${pct(r.day_pct)}</span></div>
        <div class="row small" style="margin-top:3px"><${Verdict} v=${r.verdict} ai=${!!r.ai} small /><span class="spacer"></span><${Flags} r=${r} /></div>
        <div class="tiny ink2" style="margin-top:2px">${(r.ai && r.ai.headline) || (r.rule && r.rule.why) || ''}</div>
        ${open === r.sid ? html`<${Detail} r=${r} version=${version} />` : null}
      </div>`)}</div>`}
    <${Evidence} />`;
}
