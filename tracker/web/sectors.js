// Sectors: one chart per sector or strategy index (NSE's own index values; an equal-weight basket where NSE has no
// index), three to a row, so the ones turning up stand out from the ones still falling — a hint for rotation.
// Which index stands for which sector: tracker/sectors.yaml.
import { html, useState, useEffect, useRef, useMemo } from 'https://unpkg.com/htm@3.1.1/preact/standalone.module.js';
import { useApi, fmt, Empty } from './ui.js';

const WINDOWS = [['m1', '1M', 21], ['m3', '3M', 63], ['m6', '6M', 126], ['y1', '1Y', 250]];
const TRENDS = {
  Uptrend: { cls: 'add', g: '▲', rank: 0, tip: 'over a rising 50-day average, with the 20-day above it' },
  'Turning up': { cls: 'run', g: '↗', rank: 1, tip: 'back over the 50-day average, which has not turned up yet (or the 20-day is still under it)' },
  'Turning down': { cls: 'trim', g: '↘', rank: 2, tip: 'under the 50-day average, which is still rising' },
  Downtrend: { cls: 'exit', g: '▼', rank: 3, tip: 'under a falling 50-day average, with the 20-day below it' },
  'Too new': { cls: 'hold', g: '·', rank: 4, tip: 'fewer than 60 sessions of history in the files so far' },
};
const SORTS = [['trend', 'Trend'], ['m1', '1M'], ['m3', '3M'], ['theme', 'Theme']];

function TrendTag({ t }) {
  const x = TRENDS[t] || TRENDS['Too new'];
  return html`<span class=${'zv sm ' + x.cls} title=${x.tip}>${x.g} ${t}</span>`;
}

const num = v => v == null ? '—' : v >= 1000 ? Math.round(v).toLocaleString('en-IN') : v.toFixed(v >= 100 ? 1 : 2);

function useWidth(ref, fallback) {
  const [w, setW] = useState(fallback);
  useEffect(() => {
    if (!ref.current) return;
    const ro = new ResizeObserver(([e]) => setW(Math.max(200, Math.round(e.contentRect.width))));
    ro.observe(ref.current);
    return () => ro.disconnect();
  }, []);
  return w;
}

function Chart({ it, n, mode, bench }) {
  const box = useRef(), wrap = useRef();
  const [hover, setHover] = useState(null);
  const W = useWidth(wrap, 360), H = 160, padL = 4, padR = 46, padT = 10, padB = 20;
  const view = useMemo(() => {
    const k = Math.max(0, it.d.length - n - 1);
    const d = it.d.slice(k);
    let v, s50 = null;
    if (mode === 'rel') {
      const bm = bench ? Object.fromEntries(bench.d.map((x, i) => [x, bench.c[i]])) : {};
      const r = it.c.slice(k).map((c, i) => bm[d[i]] ? c / bm[d[i]] : null);
      const r0 = r.find(x => x != null);
      v = r.map(x => x == null || !r0 ? null : x / r0 * 100);
    } else {
      v = it.c.slice(k);
      s50 = it.sma50.slice(k);
    }
    const all = [...v, ...(s50 || [])].filter(x => x != null);
    if (mode === 'rel') all.push(100);
    let lo = Math.min(...all), hi = Math.max(...all);
    const pad = (hi - lo) * 0.06 || 1;
    lo -= pad; hi += pad;
    return { d, v, s50, lo, hi };
  }, [it, n, mode, bench]);
  const { d, v, s50, lo, hi } = view;
  if (d.length < 2) return html`<div class="muted small sc-empty" ref=${wrap}>Not enough history yet.</div>`;
  const x = i => padL + i / (d.length - 1) * (W - padL - padR);
  const y = val => padT + (hi - val) / (hi - lo) * (H - padT - padB);
  const path = arr => arr.map((val, i) => val == null ? null : [x(i), y(val)])
    .reduce((acc, p) => { if (!p) { acc.gap = true; return acc; } acc.s += `${acc.s && !acc.gap ? 'L' : 'M'}${p[0].toFixed(1)},${p[1].toFixed(1)}`; acc.gap = false; return acc; }, { s: '', gap: false }).s;
  const ticks = [lo + (hi - lo) * 0.1, (lo + hi) / 2, hi - (hi - lo) * 0.1];
  const onMove = e => {
    const r = box.current.getBoundingClientRect();
    const px = (e.clientX - r.left) / r.width * W;
    const i = Math.round((px - padL) / (W - padL - padR) * (d.length - 1));
    setHover(i >= 0 && i < d.length ? i : null);
  };
  const first = v.find(val => val != null);
  const h = hover != null && v[hover] != null ? hover : null;
  return html`<div class="sc-chart" ref=${wrap}>
    <svg ref=${box} class="mini sc-svg" viewBox="0 0 ${W} ${H}" width=${W} height=${H} role="img"
      aria-label=${`${it.label}: ${mode === 'rel' ? 'against the benchmark' : 'index level'} over ${d.length} sessions`}
      onPointerMove=${onMove} onPointerLeave=${() => setHover(null)}>
      ${ticks.map(t => html`<g><line class="grid" x1=${padL} x2=${W - padR} y1=${y(t)} y2=${y(t)} />
        <text x=${W - padR + 4} y=${y(t) + 3}>${num(t)}</text></g>`)}
      ${mode === 'rel' ? html`<line class="base" x1=${padL} x2=${W - padR} y1=${y(100)} y2=${y(100)} stroke-dasharray="3 3" />` : null}
      ${s50 ? html`<path class="sc-sma" d=${path(s50)} />` : null}
      <path class="sc-line" d=${path(v)} />
      <text x=${padL} y=${H - 5} text-anchor="start">${fmt.date(d[0], true)}</text>
      <text x=${W - padR} y=${H - 5} text-anchor="end">${fmt.date(d[d.length - 1], true)}</text>
      ${h != null ? html`<g><line class="base" x1=${x(h)} x2=${x(h)} y1=${padT} y2=${H - padB} />
        <circle class="dot" cx=${x(h)} cy=${y(v[h])} r="4" /></g>` : null}
    </svg>
    ${h != null ? html`<div class="tip sc-tip" style=${`display:block;top:4px;${x(h) / W > 0.5 ? 'left:4px' : 'right:4px'}`}>
      <div class="t-date">${fmt.date(d[h], true)}</div>
      <div class="t-row"><b>${mode === 'rel' ? v[h].toFixed(1) : num(v[h])}</b><span><i class="sc-key"></i>${mode === 'rel' ? 'vs benchmark (start = 100)' : 'Index'}</span></div>
      ${s50 && s50[h] != null ? html`<div class="t-row"><b>${num(s50[h])}</b><span><i class="sc-key sma"></i>50-day avg</span></div>` : null}
      <div class="t-row"><b>${fmt.pct((v[h] / first - 1) * 100)}</b><span>since ${fmt.date(d[0])}</span></div>
    </div>` : null}
  </div>`;
}

function Card({ it, win, mode, bench, benchName }) {
  const [, label, n] = WINDOWS.find(w => w[0] === win);
  if (it.missing) {
    return html`<div class="card sc-card"><div class="sc-head"><b>${it.label}</b></div>
      <div class="muted small sc-empty">${it.source === 'basket' ? 'None of the basket\'s stocks are in the price files.'
        : `NSE's index file has no "${it.index}" yet.`}</div></div>`;
  }
  const k = Math.max(0, it.d.length - n - 1);
  let chg = (it.c[it.c.length - 1] / it.c[k] - 1) * 100;
  if (mode === 'rel' && bench) {      // the line's own change: index ÷ benchmark, first to last day it has both
    const bm = Object.fromEntries(bench.d.map((x, i) => [x, bench.c[i]]));
    const both = it.d.map((x, i) => [i, bm[x]]).slice(k).filter(([, b]) => b);
    if (both.length > 1) {
      const [i0, b0] = both[0], [i1, b1] = both[both.length - 1];
      chg = ((it.c[i1] / b1) / (it.c[i0] / b0) - 1) * 100;
    }
  }
  const short = it.d.length - 1 < n;
  const missingMembers = it.members ? it.members.filter(m => !(it.found || []).includes(m)) : [];
  return html`<div class="card sc-card">
    <div class="sc-head"><b class="sc-title" title=${it.label}>${it.label}</b><${TrendTag} t=${it.trend} /></div>
    <div class="sc-meta tiny muted">
      ${it.source === 'basket'
        ? html`<span title=${`Equal-weight basket: ${it.members.join(', ')}${missingMembers.length ? `\nNot in the price files: ${missingMembers.join(', ')}` : ''}`}>
            Basket of ${(it.found || []).length} · ${(it.found || []).slice(0, 5).join(', ')}${(it.found || []).length > 5 ? '…' : ''}</span>`
        : html`<span>${it.index}</span>`}
      ${it.pe ? html` · P/E ${it.pe.toFixed(1)}` : null}${it.pb ? html` · P/B ${it.pb.toFixed(1)}` : null}
    </div>
    <div class="sc-big"><span class=${'num ' + (chg >= 0 ? 'pos' : 'neg')}>${fmt.pct(chg)}</span>
      <span class="tiny muted">${short ? `since ${fmt.date(it.first)}` : label}${mode === 'rel' ? ' against ' + benchName : ''}</span>
      <span class="spacer"></span><span class="tiny muted" title="from the 52-week (or available) high">${fmt.pct(it.from_high)} from high</span></div>
    <${Chart} it=${it} n=${n} mode=${mode} bench=${bench} />
    <div class="sc-rets tiny">
      ${[['w1', '1W'], ['m1', '1M'], ['m3', '3M'], ['m6', '6M']].map(([k2, l]) => html`<span><span class="muted">${l} </span><span class=${it.ret[k2] == null ? 'muted' : it.ret[k2] >= 0 ? 'pos' : 'neg'}>${fmt.pct(it.ret[k2])}</span></span>`)}
      ${it.rs.m1 != null ? html`<span title=${`1-month return minus ${benchName}'s (percentage points); 3M: ${it.rs.m3 != null ? it.rs.m3.toFixed(1) : '—'}`}>
        <span class="muted">vs ${benchName} 1M </span><span class=${it.rs.m1 >= 0 ? 'pos' : 'neg'}>${it.rs.m1 >= 0 ? '+' : '−'}${Math.abs(it.rs.m1).toFixed(1)} pts</span></span>` : null}
    </div>
  </div>`;
}

function sortItems(items, sort) {
  const ok = items.filter(i => !i.missing), miss = items.filter(i => i.missing);
  const key = {
    trend: i => [(TRENDS[i.trend] || TRENDS['Too new']).rank, -(i.rs.m1 ?? i.ret.m1 ?? -999)],
    m1: i => [-(i.ret.m1 ?? -999)],
    m3: i => [-(i.ret.m3 ?? -999)],
  }[sort];
  if (key) ok.sort((a, b) => { const ka = key(a), kb = key(b); for (let j = 0; j < ka.length; j++) if (ka[j] !== kb[j]) return ka[j] - kb[j]; return 0; });
  return [...ok, ...miss];
}

export function SectorsPage({ params, version }) {
  const [tab, setTab] = useState(params.tab || 'sectors');
  const [win, setWin] = useState(params.win || 'm3');
  const [sort, setSort] = useState(params.sort || 'trend');
  const [mode, setMode] = useState(params.mode || 'price');
  const [only, setOnly] = useState(null);
  const { data, loading, error } = useApi('/sectors', [version]);
  useEffect(() => {
    const p = new URLSearchParams(Object.entries({ tab: tab === 'sectors' ? '' : tab, win: win === 'm3' ? '' : win,
      sort: sort === 'trend' ? '' : sort, mode: mode === 'price' ? '' : mode }).filter(([, v]) => v)).toString();
    history.replaceState(null, '', `#/sectors${p ? '?' + p : ''}`);
  }, [tab, win, sort, mode]);
  if (error) return html`<div class="card"><p class="err">${error.message}</p></div>`;
  if (!data) return html`<div class="muted">${loading ? 'Reading the index files…' : ''}</div>`;
  const group = data.groups.find(g => g.key === tab) || data.groups[0];
  const counts = {};
  for (const i of group.items) if (!i.missing) (counts[i.trend] = counts[i.trend] || []).push(i.label);
  let items = sortItems(group.items, sort);
  if (only) items = items.filter(i => i.trend === only);
  const themes = sort === 'theme' ? [...new Set(items.map(i => i.theme))] : [null];
  return html`
    <div class="page-head"><h1>Sectors & strategies</h1>
      <span class="muted small">NSE index closes to ${fmt.date(data.asof, true)}${loading ? ' · refreshing…' : ''}</span></div>
    <div class="filters">
      <div class="seg">${data.groups.map(g => html`<button class=${tab === g.key ? 'on' : ''} onClick=${() => { setTab(g.key); setOnly(null); }}>
        ${g.title} <span class="muted">${g.items.length}</span></button>`)}</div>
      <div class="seg" title="chart window">${WINDOWS.map(([k, l]) => html`<button class=${win === k ? 'on' : ''} onClick=${() => setWin(k)}>${l}</button>`)}</div>
      <div class="seg" title="the line: the index itself, or the index divided by the benchmark (rising = beating it)">
        ${[['price', 'Index'], ['rel', `vs ${data.benchmark || 'benchmark'}`]].map(([k, l]) => html`<button class=${mode === k ? 'on' : ''} onClick=${() => setMode(k)}>${l}</button>`)}</div>
      <label class="small">Sort <span class="seg">${SORTS.map(([k, l]) => html`<button class=${sort === k ? 'on' : ''} onClick=${() => setSort(k)}>${l}</button>`)}</span></label>
    </div>
    <div class="filters small">
      ${Object.keys(TRENDS).filter(t => counts[t]).map(t => html`<button class=${'chip' + (only === t ? ' on' : '')}
        title=${counts[t].join(', ')} onClick=${() => setOnly(only === t ? null : t)}>${TRENDS[t].g} ${t} ${counts[t].length}</button>`)}
      ${counts['Turning up'] ? html`<span class="tiny muted">Turning up: ${counts['Turning up'].join(', ')}</span>` : null}
    </div>
    <div class="chart-legend tiny" style="margin-bottom:8px">
      <span class="lk"><i style="background:var(--s1)"></i>${mode === 'rel' ? `Index ÷ ${data.benchmark}, start = 100` : 'Index'}</span>
      ${mode === 'price' ? html`<span class="lk"><i style="background:var(--s2)"></i>50-day average</span>` : null}
    </div>
    ${items.length ? themes.map(th => html`
      ${th ? html`<h2 class="sc-theme">${th}</h2>` : null}
      <div class="sc-grid">${items.filter(i => th == null || i.theme === th).map(it => html`<${Card} key=${it.label} it=${it} win=${win}
        mode=${mode} bench=${data.bench} benchName=${data.benchmark} />`)}</div>`)
      : html`<div class="card"><${Empty}>Nothing in this group.<//></div>`}
    <p class="tiny muted" style="margin-top:14px">Index values are NSE's own (ind_close_all, one file a day, ${data.files} days cached).
      Baskets (CDMO, fisheries, batteries, electronics) are equal-weight averages of the listed stocks' daily moves, since NSE
      has no index for them; edit tracker/sectors.yaml to change any mapping. Trend: ▲ over a rising 50-day average with the 20-day
      above it; ↗ back over the 50-day line before it turns up; ↘ under a still-rising 50-day line; ▼ under a falling one.
      Sort by trend puts uptrends first, then by the 1-month lead over ${data.benchmark}. Research, not advice.</p>`;
}
