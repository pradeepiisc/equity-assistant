// Today → Breakouts (breakouts.py): the first days of a move in a stock you follow but hardly own (not held, or under
// 0.5% of the portfolio) — which day of the move it is, what the back-test says for that day, and, during the session,
// the stocks breaking out at the latest 5-minute reading. Decision support, not an order.
import { html, useState } from 'https://unpkg.com/htm@3.1.1/preact/standalone.module.js';
import { useApi, fmt, Delta } from './ui.js';

const STAGE = {
  breakout: ['add', 'Breakout'], pullback: ['add', 'Pullback · holding'], holding: ['run', 'Holding'],
  extended: ['wait', 'Extended'], weak: ['hold', 'Weak'], failed: ['exit', 'Failed'],
};
const ev = (g, e = 'close', k = '20') => g && g[e] && g[e][k] && g[e][k].n ? g[e][k] : null;
const evTxt = s => s ? `${fmt.pct(s.mean_pct)} avg, median ${fmt.pct(s.median_pct)}, ${s.won_pct}% won (n=${s.n})` : 'not back-tested yet';

function Who({ r }) {
  if (r.who === 'held') return html`<span class="badge" title="share of your portfolio">held ${r.weight_pct.toFixed(2)}%</span>`;
  if (r.who === 'exited') return html`<span class="badge" title=${r.exited_on ? `exited on ${r.exited_on}` : 'sold earlier'}>exited</span>`;
  return html`<span class="badge">${r.who || 'new'}</span>`;
}

function Row({ r, live }) {
  const [cls, label] = STAGE[r.stage] || ['hold', r.stage];
  const lv = live && live.moves ? live.moves[r.sym] : null;
  return html`<tr class=${r.stage === 'failed' ? 'bo-off' : ''}>
    <td>${r.sid ? html`<a class="sym" href="#/stock/${encodeURIComponent(r.sid)}">${r.sym}</a>` : html`<span class="sym">${r.sym}</span>`}
      ${' '}<${Who} r=${r} />
      <div class="tiny muted" title=${r.level_since ? `last higher high ${r.level_since}` : ''}>${r.level} · ${fmt.date(r.d0)} +${r.d0_move_pct}% on ${Math.round(r.vol_x)}× value
        ${r.ignitions_10d > 1 ? html` · ${r.ignitions_10d} surges in 10 sessions` : null}</div></td>
    <td><span class=${`zv sm ${cls}`}>${label}</span><div class="tiny muted">day ${r.day_n}</div></td>
    <td class="n"><b class="num">${fmt.price(r.close)}</b><div><${Delta} v=${r.chg_pct} /></div>
      ${lv != null ? html`<div class="tiny" title="at the latest 5-minute reading">live <${Delta} v=${lv} /></div>` : null}</td>
  </tr>
  <tr class="bo-plan"><td colspan="3" class="tiny ${r.stage === 'failed' ? 'muted' : 'ink2'}">${r.plan}
    ${r.value ? html` <span class="muted">· memo base ${r.value.fy} ${fmt.price(r.value.price)} (${fmt.pct(r.value.upside_pct, 0)})</span>` : null}</td></tr>`;
}

function Table({ rows, live }) {
  return html`<table class="t small bo"><tbody>${rows.map(r => html`<${Row} r=${r} live=${live} />`)}</tbody></table>`;
}

export function BreakoutCard({ version }) {
  const { data: b, loading } = useApi('/breakouts', [version]);
  const [showOff, setShowOff] = useState(false);
  if (!b || !b.rows) return html`<div class="card"><h2>Breakouts</h2><div class="muted small">${loading ? 'Loading…' : 'No prices yet.'}</div></div>`;
  const g = (b.evidence || {}).groups || {};
  const on = b.rows.filter(r => r.stage !== 'failed'), off = b.rows.filter(r => r.stage === 'failed');
  const spikes = (b.spikes || []).filter(r => !['failed', 'weak'].includes(r.stage));
  const lv = b.live;
  const rec = b.record || {};
  return html`<div class="card">
    <h2>Breakouts <span class="muted">stocks you follow, not held or under ${b.rule.weight_cap_pct}%</span></h2>
    ${lv ? html`<div class="bo-live">
      <div class="small"><b>Live ${lv.hhmm}</b> · breaking out now (+${b.rule.move_pct}%, ${b.rule.vol_x}× volume pace, over the 120-day high)</div>
      ${lv.rows.length ? lv.rows.map(r => html`<div class="small" style="margin-top:3px">
          <a class="sym" href="#/stock/${encodeURIComponent(r.sid)}">${r.sym}</a> <${Who} r=${r} />
          ${' '}<b class="up">+${r.move_pct}%</b> at ${fmt.price(r.ltp)} · ${Math.round(r.pace)}× pace · over ${r.high52 ? '52-week' : '120-day'} high ${fmt.price(r.hi)}</div>`)
        : html`<div class="tiny muted">None among your stocks yet.</div>`}
      ${lv.wide && lv.wide.length ? html`<div class="tiny muted" style="margin-top:3px">Not followed: ${lv.wide.map(r => `${r.sym} +${r.move_pct}%`).join(' · ')}</div>` : null}
      <div class="tiny muted" style="margin-top:3px">The back-test bought at the breakout close (better than the next open). Not a day trade.</div>
    </div>` : null}
    <div class="small ink2" style="margin:2px 0 6px">After the close of ${fmt.date(b.as_of)} — the latest surge in the last ${b.rule.show_for} sessions, by stage.</div>
    ${on.length ? html`<${Table} rows=${on} live=${lv} />` : html`<div class="muted small">No breakout in your stocks in the last ${b.rule.show_for} sessions.</div>`}
    ${off.length ? html`<div class="tiny" style="margin-top:4px"><a href="javascript:void 0" onClick=${() => setShowOff(!showOff)}>${showOff ? 'Hide' : 'Show'} ${off.length} failed</a></div>
      ${showOff ? html`<${Table} rows=${off} live=${lv} />` : null}` : null}
    ${spikes.length ? html`<details style="margin-top:8px"><summary class="small">${spikes.length} spike${spikes.length > 1 ? 's' : ''} from lower down (no breakout yet)</summary>
      <div class="tiny muted" style="margin:4px 0">A +5% surge on 5× value still under the 120-day high. In your stocks: ${evTxt(ev(g.followed_spike))} after 20 sessions — no edge until it breaks out.</div>
      <${Table} rows=${spikes} live=${lv} /></details>` : null}
    ${b.wide && b.wide.length ? html`<details style="margin-top:6px"><summary class="small">${b.wide_n} breakout${b.wide_n > 1 ? 's' : ''} in stocks you don't follow</summary>
      <div class="tiny muted" style="margin:4px 0">Back-test: ${evTxt(ev(g.not_followed))} — the pattern alone loses; read the business first.</div>
      <div class="small">${b.wide.map(r => html`<div><span class="sym">${r.sym}</span> <span class="tiny muted">${r.stage === 'pullback' ? 'pullback · ' : ''}${r.level} · +${r.d0_move_pct}% on ${Math.round(r.vol_x)}× · ${fmt.price(r.close)}</span></div>`)}</div></details>` : null}
    <details style="margin-top:8px"><summary class="small">Back-test${b.evidence ? ` · ${fmt.date(b.evidence.from, true)} – ${fmt.date(b.evidence.to, true)}` : ''}</summary>
      ${b.evidence ? html`<table class="t small" style="margin-top:6px"><thead><tr><th>20 sessions later</th><th class="n">From close</th><th class="n">Pullback</th><th class="n">Next open</th></tr></thead>
        <tbody>${[['Your stocks, breakout', g.followed], ['  recovery (under 52w high)', g.followed_recovery], ['  52-week high', g.followed_high52],
                  ['Your stocks, spike', g.followed_spike], ['Not followed, breakout', g.not_followed]].filter(([, x]) => x).map(([l, x]) => html`<tr>
          <td>${l}</td>${['close', 'pullback', 'next_open'].map(e => { const s = ev(x, e); return html`<td class="n" title=${s ? `median ${fmt.pct(s.median_pct)}, ${s.won_pct}% won, n=${s.n}` : ''}>${s ? fmt.pct(s.mean_pct) : '—'}</td>`; })}</tr>`)}</tbody></table>
        <div class="tiny muted" style="margin-top:6px">After ${b.evidence.cost_pct}% costs; average return (hover for median / won). The day after a breakout as a day trade: ${evTxt((g.followed || {}).day_after && g.followed.day_after.open_to_close)}.
          By year (your stocks, from close): ${Object.entries((g.followed || {}).by_year_close_20 || {}).map(([y, s]) => `${y} ${fmt.pct(s.mean_pct)}`).join(' · ')} — 2025's weak market lost; check the breadth card.
          "Your stocks" is today's list, so the level is flattered.</div>` : html`<div class="tiny muted">Run <code>python -m tracker breakouts --backtest</code>.</div>`}
      ${rec.n ? html`<div class="tiny muted" style="margin-top:4px">Recent record: ${rec.n} breakouts in your stocks over the last ${rec.sessions} sessions, ${rec.k} sessions later ${fmt.pct(rec.mean_pct)} avg, median ${fmt.pct(rec.median_pct)}, ${rec.won_pct}% won.</div>` : null}
    </details>
  </div>`;
}
