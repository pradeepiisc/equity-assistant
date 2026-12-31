// #/ff — every stock in Financially Free's Master Tracker, in FF's two views (tracker/ff_master.table, /api/t/ff):
//   Tracker view   — FF's status, stars, last four quarter calls (beat / neutral / missed), key trigger;
//   Valuation view — FF's base / bull / bear targets, the CAGR to each from the latest close, V-score.
// Both show FF's quality grade next to ours (tracker/quality.py) and, below, how our rule scores against FF each week.
// Labels are FF's own; FF's prices are valuation information only and never alert levels.
import { html, useState, useMemo } from 'https://unpkg.com/htm@3.1.1/preact/standalone.module.js';
import { useApi, Empty, sortRows } from './ui.js';

const GRADE = { good: 'up', moderate: 'mid', poor: 'dn' };
const VERDICT = { beat: ['up', 'B', 'Beat'], neutral: ['mid', 'N', 'Neutral'], missed: ['dn', 'M', 'Missed'] };
const RANK = { good: 3, moderate: 2, poor: 1 };
const pct = v => v == null ? '—' : `${v > 0 ? '+' : ''}${v.toFixed(1)}%`;
const pct0 = v => v == null ? '—' : `${Math.round(v * 100)}%`;
const rs = v => v == null ? '—' : '₹' + Number(v).toLocaleString('en-IN', { maximumFractionDigits: v >= 100 ? 0 : 2 });
const day = s => s ? new Date(s).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' }) : '—';
const cap = s => s ? s[0].toUpperCase() + s.slice(1) : '—';

function Grade({ g, title }) {
  return g ? html`<span class=${'reg ' + (GRADE[g] || 'mid')} title=${title || ''}>${cap(g)}</span>` : html`<span class="muted">—</span>`;
}

function Company({ r }) {
  const name = html`<span>${r.company || r.ff_symbol}</span>`;
  return html`<div>
    ${r.sid ? html`<a href=${`#/stock/${encodeURIComponent(r.sid)}?tab=quality`}>${name}</a>` : name}
    <div class="muted small">${r.ff_symbol}${r.held ? ' · held' : r.followed ? ' · followed' : ''}${r.industry ? ' · ' + r.industry : ''}</div>
  </div>`;
}

function Quarters({ qs }) {
  if (!qs || !qs.length) return html`<span class="muted">—</span>`;
  return html`<span class="row" style="gap:3px">${qs.map(([q, v]) => {
    const [cls, short, long] = VERDICT[v] || ['mid', '·', 'no call'];
    return html`<span class=${'reg ' + cls} title=${`${q}: ${long}`} style="min-width:20px;text-align:center">${short}</span>`;
  })}</span>`;
}

const TRACKER_COLS = [['company', 'Company'], ['status', 'Status'], ['priority', 'Stars', 1], ['beats4', 'Last 4 quarters', 1],
  ['ff_rank', 'FF quality'], ['our_rank', 'Our grade'], ['key_triggers', 'Key trigger']];
const VALUATION_COLS = [['company', 'Company'], ['price', 'Close', 1], ['base_price', 'Base target', 1], ['base_cagr', 'Base CAGR', 1],
  ['bull_cagr', 'Bull CAGR', 1], ['bear_cagr', 'Bear CAGR', 1], ['vscore', 'V-score', 1], ['ff_rank', 'FF quality'], ['our_rank', 'Our grade']];

function Check({ data, rows }) {
  const both = rows.filter(r => r.quality_grade && r.our_grade);
  const agree = both.filter(r => r.quality_grade === r.our_grade).length;
  const rule = data.rule, prop = data.proposal, hist = data.history || [];
  return html`<div class="card" style="margin-top:14px">
    <h2>Our grade vs FF's <span class="muted">the rule is fitted on 75 % of FF's AI grades and scored on the other 25 %; re-checked every week</span></h2>
    <div class="row wrap" style="gap:24px;margin:6px 0 10px">
      <div><div class="muted small">Rule in use, held out</div><b>${pct0(rule && rule.test_acc)}</b> <span class="muted small">fitted ${day(rule && (rule.adopted_at || rule.fitted_at))}</span></div>
      <div><div class="muted small">This week's refit (proposal)</div><b>${pct0(prop && prop.test_acc)}</b> <span class="muted small">${prop ? day(prop.fitted_at) : ''}</span></div>
      <div><div class="muted small">Same grade on this list</div><b>${both.length ? `${agree} / ${both.length}` : '—'}</b> <span class="muted small">followed stocks we have graded</span></div>
    </div>
    ${hist.length ? html`<div class="tablewrap"><table class="t"><thead><tr><th>Check</th><th class="n">FF grades</th>
        <th class="n">Rule in use</th><th class="n">Refit</th><th class="n">Always Moderate</th></tr></thead>
      <tbody>${[...hist].reverse().slice(0, 12).map(h => html`<tr><td>${h.date}</td><td class="n">${h.stocks}</td>
        <td class="n">${pct0(h.live_test_acc)}</td><td class="n">${pct0(h.proposed_test_acc)}</td><td class="n">${pct0(h.baseline_test_acc)}</td></tr>`)}</tbody></table></div>`
      : html`<p class="muted small">The first weekly check runs on the next tick after FF's weekly pull.</p>`}
    <p class="muted small" style="margin-top:6px">A refit is only a proposal (data/tracker/quality/rule-proposed.json, report in data/tracker/evals/quality-validation-${'<date>'}.md).
      It replaces the rule only with <code>python -m tracker quality --adopt</code>.</p>
  </div>`;
}

export function FFListPage({ params, version }) {
  const [view, setView] = useState(params.view === 'valuation' ? 'valuation' : 'tracker');
  const [scope, setScope] = useState(params.scope || 'all');
  const [q, setQ] = useState('');
  const [sort, setSort] = useState({ key: 'company', dir: 'asc' });
  const { data, loading, error } = useApi('/ff', [version]);

  const all = useMemo(() => (data ? data.rows : []).map(r => ({
    ...r, ff_rank: RANK[r.quality_grade] ?? null, our_rank: RANK[r.our_grade] ?? null,
  })), [data]);
  const rows = useMemo(() => {
    const s = q.trim().toLowerCase();
    const r = all.filter(x => (scope === 'all' || (scope === 'held' ? x.held : x.followed))
      && (!s || [x.company, x.ff_symbol, x.sector, x.industry].some(v => v && v.toLowerCase().includes(s))));
    return sortRows(r, sort.key, sort.dir);
  }, [all, scope, q, sort]);

  if (error) return html`<${Empty}>Could not load FF's Master Tracker: ${String(error)}<//>`;
  if (loading && !data) return html`<${Empty}>Loading…<//>`;
  if (!all.length) return html`<${Empty}>No FF Master Tracker data yet. Put the member cookie in data/tracker/ff/cookies.txt; the tick pulls weekly.<//>`;

  const cols = view === 'tracker' ? TRACKER_COLS : VALUATION_COLS;
  const th = ([key, label, num]) => html`<th class="sortable ${num ? 'n' : ''}"
    aria-sort=${sort.key === key ? (sort.dir === 'desc' ? 'descending' : 'ascending') : 'none'}
    onClick=${() => setSort(s => ({ key, dir: s.key === key && s.dir === 'desc' ? 'asc' : 'desc' }))}>
    ${label}${sort.key === key ? (sort.dir === 'desc' ? ' ↓' : ' ↑') : ''}</th>`;
  const seg = (val, set, opts) => html`<div class="seg">${opts.map(([k, l]) =>
    html`<button class=${val === k ? 'on' : ''} onClick=${() => set(k)}>${l}</button>`)}</div>`;
  const held = all.filter(r => r.held).length, followed = all.filter(r => r.followed).length;
  const fetched = data.fetch && data.fetch.ok_at;

  return html`
    <div class="page-head"><h1>FF Master Tracker</h1>
      <span class="muted">${all.length} stocks FF tracks · ${followed} you follow, ${held} held · pulled ${day(fetched)} · FF's labels; CAGRs from the latest close</span></div>
    <div class="filters row wrap" style="gap:10px;margin-bottom:10px">
      ${seg(view, setView, [['tracker', 'Tracker view'], ['valuation', 'Valuation view']])}
      ${seg(scope, setScope, [['all', `All ${all.length}`], ['followed', `Followed ${followed}`], ['held', `Held ${held}`]])}
      <input class="input" placeholder="Search company, sector" value=${q} onInput=${e => setQ(e.target.value)} style="width:220px" />
      <span class="muted small">${rows.length} shown</span>
    </div>
    <div class="card"><div class="tablewrap"><table class="t">
      <thead><tr>${cols.map(th)}</tr></thead>
      <tbody>${rows.map(r => view === 'tracker' ? html`<tr>
          <td><${Company} r=${r} /></td>
          <td>${r.status || '—'}</td>
          <td class="n">${r.priority ? '★'.repeat(r.priority) : '—'}</td>
          <td class="n"><${Quarters} qs=${r.quarters} /></td>
          <td><${Grade} g=${r.quality_grade} title=${r.quality_summary} /></td>
          <td><${Grade} g=${r.our_grade} title=${r.our_reason} /></td>
          <td class="small" style="max-width:360px">${r.key_triggers || html`<span class="muted">—</span>`}</td></tr>`
        : html`<tr>
          <td><${Company} r=${r} /></td>
          <td class="n">${rs(r.price)}</td>
          <td class="n">${rs(r.base_price)}${r.target_year ? html` <span class="muted small">${r.target_year}</span>` : null}</td>
          <td class=${'n ' + (r.base_cagr == null ? '' : r.base_cagr >= 0 ? 'up' : 'down')}>${pct(r.base_cagr)}</td>
          <td class="n">${pct(r.bull_cagr)}</td>
          <td class="n">${pct(r.bear_cagr)}</td>
          <td class="n">${r.vscore == null ? '—' : 'V' + r.vscore}</td>
          <td><${Grade} g=${r.quality_grade} title=${r.quality_summary} /></td>
          <td><${Grade} g=${r.our_grade} title=${r.our_reason} /></td></tr>`)}</tbody>
    </table></div>
    <p class="muted small" style="margin-top:6px">${view === 'tracker'
      ? 'B / N / M = FF\'s call on each of the last four quarters: beat, neutral (met, or no guidance to judge), missed the earlier guidance. Hover a grade for its reason.'
      : 'CAGR to 31 March of the target year, as FF works it out. V-score = base CAGR in 5-point bands (V0 below 0 %). Valuation information only: these prices raise no alerts.'}</p>
    </div>
    <${Check} data=${data} rows=${all.filter(r => r.followed)} />`;
}
