// Today → Market breadth: how the holdings as a group are trading, and whether to add money or hold cash (breadth.py).
import { html, useState, useRef, useEffect } from 'https://unpkg.com/htm@3.1.1/preact/standalone.module.js';
import { useApi, fmt } from './ui.js';

const REG = { 1: ['up', 'Deploy'], 0: ['mid', 'Hold'], '-1': ['dn', 'Hold cash'] };
const RANGES = [['3M', 63], ['6M', 126], ['1Y', 250]];
const pct0 = v => v == null ? '—' : `${Math.round(v * 100)}%`;

function advice(m) {
  const lo = Math.round(m.rule.lo * 100), hi = Math.round(m.rule.hi * 100);
  return {
    1: `Most holdings are in uptrends (≥${hi}% above their DMA50) — a good time to put fresh money to work.`,
    0: `Mixed: ${lo}–${hi}% of holdings above their DMA50 — add only to the strongest names and keep some cash.`,
    '-1': `Most holdings are below their DMA50 (≤${lo}%) — keep fresh money in cash; add a tranche only on washout days.`,
  }[m.regime];
}

function distance(m, a50) {
  if (a50 == null) return '';
  const pts = v => `${Math.abs(Math.round(v * 100))} pts`, side = (v, t) => `${pts(v - t)} ${v >= t ? 'above' : 'below'} the ${Math.round(t * 100)}% line`;
  if (m.regime === 1) return side(a50, m.rule.hi);
  if (m.regime === -1) return side(a50, m.rule.lo);
  return `${pts(m.rule.hi - a50)} to Deploy · ${pts(a50 - m.rule.lo)} to Hold cash`;
}

// Whole market (ff_mood.py): FF's Market Mood next to our own rebuild from the NSE panel. Observations only.
const UNIV = { main_mc500: 'NSE main-board stocks ≥ ₹500 cr', eq_mc500: 'NSE EQ stocks ≥ ₹500 cr',
               all_mc500: 'NSE stocks ≥ ₹500 cr (with SME)', n500: 'Nifty 500 stocks' };
const p1 = v => v == null ? '—' : `${(+v).toFixed(1)}%`;
const moodCls = l => !l ? 'mid' : l.startsWith('Bull') ? 'up' : l.startsWith('Bear') ? 'dn' : 'mid';
const bandCls = b => !b ? 'mid' : b.includes('Strong') ? 'up' : 'dn';

function WholeMarket({ mk }) {
  if (!mk || !mk.ours) return null;
  const o = mk.ours, f = mk.ff, r = mk.rule || {}, ck = mk.check;
  const ruleTxt = r.kind === 'below'
    ? `FF's gauge: ≥${r.hi}% of stocks below their 200-day average reads "Bull", under ${r.lo}% "Bear", in between "Dull" (read from FF's page; FF has stated one label so far)`
    : `FF's gauge on the % above the 200-day average: ≥${r.hi}% "Bull", under ${r.lo}% "Bear"`;
  const gap = v => v == null ? '' : ` · ${v >= 0 ? '+' : '−'}${Math.abs(v).toFixed(1)} pt vs FF`;
  return html`<div class="wm">
    <div class="row" style="gap:8px;align-items:baseline"><b class="small">Whole market</b>
      <span class="tiny muted">${(+mk.n).toLocaleString("en-IN")} ${UNIV[mk.universe] || mk.universe} · ${fmt.date(mk.d)}</span></div>
    <div class="wm-grid">
      ${f ? html`<div class="wm-cell"><span class="tiny muted">FF's mood</span>
        <div><span class="reg ${moodCls(f.label)}">${f.label || '—'}</span> <b>${p1(f.score)}</b> <span class="tiny muted">below DMA200</span></div>
        ${f.label_d && f.label_d !== f.d ? html`<span class="tiny muted">label as of ${fmt.date(f.label_d)}</span>` : null}</div>` : null}
      <div class="wm-cell"><span class="tiny muted">Our rebuild</span>
        <div><span class="reg ${moodCls(o.label)}">${o.label || '—'}</span> <b>${p1(o.score)}</b> <span class="tiny muted">below DMA200${gap(mk.gap)}</span></div></div>
      <div class="wm-cell"><span class="tiny muted">Momentum: stocks with RSI(14) above 50</span>
        <div><span class="reg ${bandCls(o.band)}">${o.band || '—'}</span> <b>${p1(o.momentum)}</b>
          ${f && f.momentum != null ? html` <span class="tiny muted">FF ${p1(f.momentum)} · ${f.band_label || f.band}</span>` : null}</div></div>
    </div>
    <div class="tiny muted">${[`${p1(o.above50)} above their 50-day and ${p1(o.above200)} above their 200-day average.`, `${ruleTxt}.`,
      ck ? `Our rebuild against FF on the held-out days (${fmt.date(ck.date)}): mood ${(+ck.score_mae).toFixed(1)} pt off, ${Math.round(ck.score_within2)}% of days within 2 pt; momentum ${(+ck.momentum_mae).toFixed(1)} pt off.` : '',
      'FF values are shown for observation, never as alert levels.'].filter(Boolean).join(' ')}</div>
  </div>`;
}

export function MarketCard({ version }) {
  const { data: m, loading } = useApi('/market', [version]);
  const [range, setRange] = useState(126);
  const [compare, setCompare] = useState(false);
  const [whole, setWhole] = useState(false);
  const [acct, setAcct] = useState('ZV3899');
  if (!m || !m.rows) return html`<div class="card"><h2>Market breadth</h2><div class="muted small">${loading ? 'Loading…' : 'No price history yet.'}</div></div>`;
  const last = m.rows[m.rows.length - 1];
  const [cls, label] = REG[m.regime] || ['mid', '—'];
  const lv = m.live;
  const ORDER = ['ZV3899', 'WN5759', 'CQN676'], rank = a => (ORDER.indexOf(a) + 1) || 99;
  const names = Object.keys(m.accounts || {}).filter(a => a !== 'ALL').sort((a, b) => rank(a) - rank(b) || a.localeCompare(b));
  const pick = (m.accounts || {})[acct] ? acct : (names[0] || 'ALL');
  const raw = (m.accounts || {})[pick];
  const A = raw ? { name: pick === 'ALL' ? 'All accounts' : pick, title: pick === 'ALL' ? 'Your money, all accounts' : `Your money, ${pick}`,
                    p: raw.p.slice(-range), e: raw.e.slice(-range), ch: raw.ch.slice(-range) } : null;
  const fz = raw && raw.frozen[String(range)];
  const bt = m.backtest || {}, btp = (raw && raw.backtest) || {};
  const hasM = m.rows.some(r => r.m50 != null);
  return html`<div class="card">
    <${WholeMarket} mk=${m.market} />
    <div class="row" style="margin-bottom:8px">
      <h2 style="margin:0" class="card-title">Market breadth <span class="muted">your ${m.stocks} holdings</span></h2>
      <div class="spacer"></div>
      <div class="seg">${RANGES.map(([l, n]) => html`<button class=${range === n ? 'on' : ''} onClick=${() => setRange(n)}>${l}</button>`)}</div>
    </div>
    <div class="row" style="gap:8px;margin-bottom:4px"><span class="reg ${cls}">${label}</span>
      <span class="small ink2">since ${fmt.date(m.since)} · ${m.sessions} sessions</span></div>
    <div class="small">${advice(m)}</div>
    <div class="small ink2" style="margin-top:6px">${fmt.date(last.d)}: <b class="up">${last.g} green</b> · <b class="down">${last.r} red</b> · ${pct0(last.a50)} above DMA50 <span class="muted">(${distance(m, last.a50)})</span>
      ${last.w ? html` · <b class="down">washout day</b>` : null}</div>
    ${lv ? html`<div class="small ink2">Live ${fmt.time(lv.ts)}: <b class="up">${lv.g} green</b> · <b class="down">${lv.r} red</b> of ${lv.n}${lv.washout ? html` · <b class="down">washout so far</b>` : null}</div>` : null}
    ${names.length ? html`<div class="row" style="margin-top:10px;gap:8px"><span class="tiny muted">Account</span>
      <div class="seg seg-sm" role="tablist">${[...names, 'ALL'].map(a => html`<button role="tab" aria-selected=${pick === a}
        class=${pick === a ? 'on' : ''} onClick=${() => setAcct(a)}>${a === 'ALL' ? 'All' : a}</button>`)}</div></div>` : null}
    <${BreadthChart} rows=${m.rows.slice(-range)} rule=${m.rule} A=${A} frozen=${fz} compare=${compare} whole=${whole && hasM} />
    <div class="chart-legend" style="margin:4px 0 0">
      <span class="lk"><i class="k bline"></i>${A ? A.name : 'Your money'}</span><span class="lk"><i class="k eline"></i>Same stocks, equal wt</span>
      ${compare ? html`<span class="lk"><i class="k fline"></i>Stopped trading</span><span class="lk"><i class="k sline"></i>Smallcap 250</span>` : null}
      <span class="spacer"></span>
      <label class="lk" title="Add: the portfolio as it stood at the start of the range, never traded; and the Nifty Smallcap 250">
        <input type="checkbox" checked=${compare} onChange=${e => setCompare(e.target.checked)} />compare</label>
      ${hasM ? html`<label class="lk" title="Middle panel: the whole market's share of stocks above their 50- and 200-day average, next to your holdings'">
        <input type="checkbox" checked=${whole} onChange=${e => setWhole(e.target.checked)} />whole market</label>` : null}
    </div>
    ${whole && hasM ? html`<div class="chart-legend" style="margin:2px 0 0"><span class="lk"><i class="k aline"></i>Holdings above DMA50</span>
      <span class="lk"><i class="k mline"></i>Market above DMA50</span><span class="lk"><i class="k mline2"></i>Market above DMA200</span></div>` : null}
    <div class="chart-legend" style="margin:2px 0 0">
      <span class="lk"><i class="sw up"></i>Deploy</span><span class="lk"><i class="sw mid"></i>Hold</span>
      <span class="lk"><i class="sw dn"></i>Hold cash</span><span class="lk"><span class="wo"></span>washout (≥${Math.round(m.rule.washout_red * 100)}% red)</span>
      <span class="spacer"></span><${HowToRead} rule=${m.rule} />
    </div>
    <${Verdict} rows=${m.rows.slice(-range)} A=${A} frozen=${fz} />
    ${bt.regimes ? html`<details style="margin-top:8px"><summary class="small">Back-test · ${fmt.date(bt.from, true)} – ${fmt.date(bt.to, true)}</summary>
      <table class="t small" style="margin-top:6px"><thead><tr><th>From a close in</th><th class="n">Days</th><th class="n">Next 5</th><th class="n">Next 20</th><th class="n" title=${`your real portfolio: ${A ? A.name : ''}`}>Yours, 20</th></tr></thead>
        <tbody>${[...Object.keys(bt.regimes).map(k => [k, bt.regimes[k], btp.regimes && btp.regimes[k]]),
                  ['Washout days', bt.washout, btp.washout], ['Any day', bt.any, btp.any]].map(([k, s, sp]) => html`<tr>
          <td>${k}</td><td class="n">${s.days}</td><td class="n">${fmt.pct(s.fw5, 2)}</td><td class="n">${fmt.pct(s.fw20, 1)}</td>
          <td class="n">${sp ? fmt.pct(sp.fw20, 1) : '—'}</td></tr>`)}</tbody></table>
      <div class="small" style="margin-top:6px">Investing 100 / 50 / 0% in Deploy / Hold / Hold cash (${bt.book.exposure}% invested on average):
        average stock <b>${fmt.pct(bt.book.ret)}</b>, worst drawdown ${fmt.pct(bt.book.mdd)} — fully invested ${fmt.pct(bt.invested.ret)}, ${fmt.pct(bt.invested.mdd)}.
        ${btp.book ? html`${A ? A.name : 'Your portfolio'} <b>${fmt.pct(btp.book.ret)}</b>, ${fmt.pct(btp.book.mdd)} — as you actually were ${fmt.pct(btp.invested.ret)}, ${fmt.pct(btp.invested.mdd)}.` : null}
        Regions last ${bt.avg_run} sessions on average.</div>
      <div class="tiny muted" style="margin-top:4px">The first columns use today's holdings, equal weight — stocks that rose, so the
        levels are flattered; compare the rows, not the totals. "Yours" is what you really held each day.</div>
    </details>` : null}
  </div>`;
}

function HowToRead({ rule }) {
  const [open, setOpen] = useState(false);
  const box = useRef();
  useEffect(() => {
    if (!open) return;
    const away = e => box.current && !box.current.contains(e.target) && setOpen(false);
    const esc = e => e.key === 'Escape' && setOpen(false);
    document.addEventListener('mousedown', away);
    document.addEventListener('keydown', esc);
    return () => { document.removeEventListener('mousedown', away); document.removeEventListener('keydown', esc); };
  }, [open]);
  const hi = Math.round(rule.hi * 100), lo = Math.round(rule.lo * 100), n = rule.confirm, wo = Math.round(rule.washout_red * 100);
  return html`<span class="info-wrap" ref=${box}>
    <button class="info-btn" aria-label="How to read this chart" aria-expanded=${open} title="How to read this chart"
      onClick=${() => setOpen(o => !o)}>i</button>
    ${open ? html`<div class="info-pop" role="dialog" aria-label="How to read this chart">
      <div class="row" style="margin-bottom:6px"><b>How to read this chart</b><span class="spacer"></span>
        <button class="info-x" aria-label="Close" onClick=${() => setOpen(false)}>×</button></div>
      <p><b>White line</b> — your money in the account picked (ZV3899 / WN5759 / CQN676 / All): what you really held each day (from your tradebooks and the daily Kite
        save), after estimated charges. Money you add or take out is not counted as growth or loss.
        <b>Grey line</b> — the same stocks you held that day, equal weight. The % at a line's end is the change since the
        range's start. White above grey: your position sizes are helping; below: they cost you.
        <b>compare</b> adds <i>stopped trading</i> — the portfolio as it stood at the range's start, never traded (white above
        it: your exits and entries are adding value) — and the <i>Nifty Smallcap 250</i>.</p>
      <p><span class="wo"></span> <b>Red circles</b> — washout days: ≥${wo}% of holdings closed red. In the back-test the next
        20 sessions were unusually strong — a chance to add a tranche, even in Hold cash.</p>
      <p><b>Blue line</b> — % of holdings above their own 50-day average (DMA50), i.e. roughly in an uptrend.
        The dashed lines at ${hi}% and ${lo}% are the decision lines.</p>
      <p><b>Shading</b> — <i class="sw up"></i> <b>Deploy</b> once the blue line has been at or above ${hi}% for ${n} sessions in a row:
        the shade starts on the ${n === 2 ? 'second' : `${n}th`} session, not on the day it crosses. <i class="sw dn"></i> <b>Hold cash</b> the same way at or below ${lo}%. No shade = <b>Hold</b> (in between).
        A region ends the same way — ${n} sessions back across its line (green ends after ${n} days under ${hi}%, into Hold).
        A single day across a line changes nothing.</p>
      <p><b>Bars</b> — each day's green count minus red count, as a share of holdings: how the day went.</p>
      <p class="muted">The shading confirms a trend that is already under way; it does not predict. Watch the blue line nearing
        a line, and the white line rising while the blue one falls — a rally carried by fewer and fewer stocks.</p>
    </div>` : null}
  </span>`;
}

// Three panels on one time axis: the basket with regime bands, % above DMA50 with the two thresholds, green − red.
// Each line as % change since its first value in the range.
const rel = vals => { const i0 = vals.findIndex(v => v != null); return vals.map(v => v == null || i0 < 0 ? null : (v / vals[i0] - 1) * 100); };

function topSeries(rows, A, frozen, compare) {
  if (!A || A.p.every(v => v == null)) return [{ cls: 'bline', label: "Today's holdings, equal weight", vals: rel(rows.map(r => r.b)) }];
  const out = [{ cls: 'bline', label: A.name, vals: rel(A.p) },
               { cls: 'eline', label: 'Same stocks, equal weight', vals: rel(A.e) }];
  if (compare && frozen) out.push({ cls: 'fline', label: "If you'd stopped trading", vals: rel(frozen) });
  if (compare) out.push({ cls: 'sline', label: 'Smallcap 250', vals: rel(rows.map(r => r.sc)) });
  return out;
}

function Verdict({ rows, A, frozen }) {
  if (!A) return null;
  const i0 = A.p.findIndex(v => v != null);
  if (i0 < 0) return null;
  const last = arr => { const v = arr.filter(x => x != null); return v.length ? v[v.length - 1] : null; };
  const chg = vals => { const r = rel(vals); return last(r); };
  const you = chg(A.p), same = chg(A.e), stop = frozen ? chg(frozen) : null, sc = chg(rows.slice(i0).map(r => r.sc));
  const ch = A.ch.slice(i0 + 1).reduce((a, v) => a + (v || 0), 0);
  const pts = d => `${d > 0 ? '+' : d < 0 ? '−' : ''}${Math.abs(d).toFixed(1)} pts`;
  const gap = (a, b) => a == null || b == null ? null : a - b;
  const stat = (label, x, cls = '') => x == null ? null : html`<div class="pf-stat ${cls}"><span>${label}</span>
    <b class=${x >= 0 ? 'up' : 'down'}>${fmt.pct(x)}</b></div>`;
  const effect = (label, d, title) => d == null ? null : html`<span title=${title}>${label} <b class=${Math.abs(d) < 0.5 ? '' : d > 0 ? 'up' : 'down'}>${pts(d)}</b></span>`;
  return html`<div class="pf-verdict">
    <div class="tiny muted">Since ${fmt.date(rows[i0].d)}</div>
    <div class="pf-stats">${stat(A.name, you, 'you')}${stat('Same stocks, equal wt', same)}${stat('Stopped trading', stop)}${stat('Smallcap 250', sc)}</div>
    <div class="small ink2 pf-effects">
      ${effect('Sizing', gap(you, same), 'you minus the same stocks equal-weight: what your position sizes added')}
      ${effect('Trading', gap(you, stop), "you minus the portfolio as it stood at the start, never traded: what your exits and entries added, after charges")}
      ${effect('vs Smallcap 250', gap(you, sc), 'you minus the index')}
      <span>charges ${fmt.compact(ch)}</span></div>
  </div>`;
}

export function BreadthChart({ rows, rule, A, frozen, compare, whole }) {
  const [hover, setHover] = useState(null);
  const svg = useRef();
  if (!rows.length) return null;
  const W = 400, L = 4, Rp = 36, top1 = 14, h1 = 100, top2 = top1 + h1 + 18, h2 = 84, top3 = top2 + h2 + 18, h3 = 40, H = top3 + h3 + 18;
  const n = rows.length, step = (W - L - Rp) / n;
  const x = i => L + step * (i + 0.5);
  const series = topSeries(rows, A, frozen, compare), ps = series[0].vals, es = series[1] ? series[1].vals : null;
  const all = series.flatMap(s => s.vals).filter(v => v != null);
  let lo = Math.min(...all), hi = Math.max(...all);
  const padv = (hi - lo) * 0.08 || 1; lo -= padv; hi += padv;
  const y1 = v => top1 + (hi - v) / (hi - lo) * h1;
  const y2 = v => top2 + (1 - v) * h2;
  const mid3 = top3 + h3 / 2, y3 = v => mid3 - v * h3 / 2;
  const bands = [];
  rows.forEach((r, i) => {
    const b = bands[bands.length - 1];
    if (b && b.z === r.z) b.to = i; else bands.push({ z: r.z, from: i, to: i });
  });
  const line = (vals, y) => vals.map((v, i) => v == null ? null : `${x(i)},${y(v)}`).filter(Boolean).map((p, k) => (k ? 'L' : 'M') + p).join(' ');
  const months = rows.map((r, i) => [i, r.d]).filter(([i, d]) => i === 0 || d.slice(5, 7) !== rows[i - 1].d.slice(5, 7)).slice(1);
  const every = Math.ceil(months.length / 6);
  const onMove = e => {
    const box = svg.current.getBoundingClientRect();
    const px = (e.clientX - box.left) / box.width * W;
    setHover(Math.max(0, Math.min(n - 1, Math.floor((px - L) / step))));
  };
  const hr = hover != null ? rows[hover] : null;
  const bw = Math.max(1, step * 0.7);
  return html`<div class="chart-wrap" style="margin-top:10px">
    <svg ref=${svg} class="mini breadth" viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Your money against the same stocks equal-weight, share of holdings above DMA50, green minus red"
      onMouseMove=${onMove} onMouseLeave=${() => setHover(null)}>
      ${bands.filter(b => b.z != null).map(b => html`<rect class="band ${REG[b.z][0]}" x=${L + step * b.from} width=${step * (b.to - b.from + 1)} y=${top1} height=${top2 + h2 - top1} />`)}
      <text x=${L} y=${top1 - 4}>${es ? `${A.title} · grey: the same stocks, equal weight` : series[0].label}</text>
      ${series.slice(1).reverse().map(s => html`<path class=${s.cls} d=${line(s.vals, y1)} />`)}
      <path class="bline" d=${line(ps, y1)} />
      ${rows.map((r, i) => r.w && ps[i] != null && html`<circle class="wo" cx=${x(i)} cy=${y1(ps[i])} r="2.6" />`)}
      ${(() => {
        if (ps[n - 1] == null) return null;
        const yp = y1(ps[n - 1]) + 3, yb = es && es[n - 1] != null ? y1(es[n - 1]) + 3 : null, gap = 11;
        const [a, b] = yb == null || Math.abs(yp - yb) >= gap ? [yp, yb] : yp <= yb ? [yp, yp + gap] : [yp, yp - gap];
        const lab = v => fmt.pct(v, Math.abs(v) < 10 ? 1 : 0);
        return html`<text class="val" x=${W - Rp + 3} y=${a}>${lab(ps[n - 1])}</text>
          ${b != null ? html`<text x=${W - Rp + 3} y=${b}>${lab(es[n - 1])}</text>` : null}`;
      })()}
      <text x=${L} y=${top2 - 4}>${whole ? '% above DMA50 — holdings · whole market (DMA50, DMA200 dashed)' : '% of holdings above DMA50'}</text>
      <line class="base" x1=${L} x2=${W - Rp} y1=${top2 + h2} y2=${top2 + h2} />
      ${[rule.hi, rule.lo].map(v => html`<line class="thr" x1=${L} x2=${W - Rp} y1=${y2(v)} y2=${y2(v)} />
        <text x=${W - Rp + 3} y=${y2(v) + 3}>${Math.round(v * 100)}%</text>`)}
      ${whole ? html`<path class="mline2" d=${line(rows.map(r => r.m200), y2)} /><path class="mline" d=${line(rows.map(r => r.m50), y2)} />` : null}
      <path class="aline" d=${line(rows.map(r => r.a50), y2)} />
      <text x=${L} y=${top3 - 4}>Green − red, share of holdings</text>
      <line class="base" x1=${L} x2=${W - Rp} y1=${mid3} y2=${mid3} />
      ${rows.map((r, i) => r.net == null ? null : html`<rect class=${r.net >= 0 ? 'gbar' : 'rbar'} x=${x(i) - bw / 2} width=${bw}
        y=${Math.min(mid3, y3(r.net))} height=${Math.max(0.5, Math.abs(y3(r.net) - mid3))} />`)}
      ${months.filter((_, k) => k % every === 0).map(([i, d]) => html`<text x=${x(i)} y=${H - 4} text-anchor="middle">${fmt.date(d).split(' ')[1]}</text>`)}
      ${hr ? html`<line class="cross" x1=${x(hover)} x2=${x(hover)} y1=${top1} y2=${top3 + h3} />` : null}
    </svg>
    ${hr ? html`<div class="tip" style=${`top:8px;${hover > n / 2 ? 'left:8px' : 'right:8px'}`}>
      <div class="t-date">${fmt.date(hr.d, true)} · ${hr.z != null ? REG[hr.z][1] : '—'}${hr.w ? ' · washout' : ''}</div>
      <div class="t-row"><span>Green / red</span><b><span class="up">${hr.g}</span> / <span class="down">${hr.r}</span> of ${hr.n}</b></div>
      <div class="t-row"><span>Above DMA50</span><b>${pct0(hr.a50)}</b></div>
      <div class="t-row"><span>Above DMA20</span><b>${pct0(hr.a20)}</b></div>
      ${whole && hr.m50 != null ? html`<div class="t-row"><span><i class="k mline"></i>Market above DMA50</span><b>${pct0(hr.m50)}</b></div>
        <div class="t-row"><span><i class="k mline2"></i>Market above DMA200</span><b>${pct0(hr.m200)}</b></div>` : null}
      ${series.map(s => s.vals[hover] == null ? null : html`<div class="t-row"><span><i class=${`k ${s.cls}`}></i>${s.label}</span><b>${fmt.pct(s.vals[hover])}</b></div>`)}
    </div>` : null}
  </div>`;
}
