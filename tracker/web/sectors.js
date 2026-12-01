// Sectors: one chart per sector or strategy index (NSE's own index values; an equal-weight basket where NSE has no
// index), three to a row, with the share of the portfolio in each. A card's title opens its detail: how the index
// is built, what it holds, and the held companies it counts. Which index stands for which sector:
// tracker/sectors.yaml. No signals here — the charts are for reading.
import { html, useState, useEffect, useRef, useMemo } from 'https://unpkg.com/htm@3.1.1/preact/standalone.module.js';
import { useApi, post, fmt, Empty, toast } from './ui.js';

const WINDOWS = [['m1', '1M', 21], ['m3', '3M', 63], ['m6', '6M', 126], ['y1', '1Y', 250]];
const BENCHES = [['Nifty 500', 'Nifty 500'], ['NIFTY Midcap 100', 'Midcap 100'], ['Nifty Smallcap 250', 'Smallcap 250']];
const SORTS = [['theme', 'Theme'], ['m1', '1M'], ['m3', '3M'], ['alloc', 'Allocated']];
const benchLabel = b => (BENCHES.find(x => x[0] === b) || [b, b])[1];

const num = v => v == null ? '—' : v >= 1000 ? Math.round(v).toLocaleString('en-IN') : v.toFixed(v >= 100 ? 1 : 2);
const pctCls = v => v == null ? 'muted' : v >= 0 ? 'pos' : 'neg';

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

const bmapOf = b => b ? Object.fromEntries(b.d.map((x, i) => [x, b.c[i]])) : {};

// The line: the index (with its 50-day average) or the index ÷ the benchmark, 100 at the window's start.
function Chart({ it, n, mode, bench, height = 160 }) {
  const box = useRef(), wrap = useRef();
  const [hover, setHover] = useState(null);
  const W = useWidth(wrap, 360), H = height, padL = 4, padR = 46, padT = 10, padB = 20;
  const view = useMemo(() => {
    const k = Math.max(0, it.d.length - n - 1);
    const d = it.d.slice(k);
    let v, s50 = null;
    if (mode === 'rel') {
      const bm = bmapOf(bench);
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
    return { d, v, s50, lo: lo - pad, hi: hi + pad };
  }, [it, n, mode, bench]);
  const { d, v, s50, lo, hi } = view;
  if (d.length < 2 || !v.some(x => x != null)) return html`<div class="muted small sc-empty" ref=${wrap}>Not enough history yet.</div>`;
  const x = i => padL + i / (d.length - 1) * (W - padL - padR);
  const y = val => padT + (hi - val) / (hi - lo) * (H - padT - padB);
  const path = arr => {
    let s = '', gap = true;
    arr.forEach((val, i) => {
      if (val == null) { gap = true; return; }
      s += `${gap ? 'M' : 'L'}${x(i).toFixed(1)},${y(val).toFixed(1)}`;
      gap = false;
    });
    return s;
  };
  const ticks = [lo + (hi - lo) * 0.1, (lo + hi) / 2, hi - (hi - lo) * 0.1];
  const onMove = e => {
    const r = box.current.getBoundingClientRect();
    const i = Math.round(((e.clientX - r.left) / r.width * W - padL) / (W - padL - padR) * (d.length - 1));
    setHover(i >= 0 && i < d.length ? i : null);
  };
  const first = v.find(val => val != null);
  const h = hover != null && v[hover] != null ? hover : null;
  return html`<div class="sc-chart" ref=${wrap}>
    <svg ref=${box} class="mini sc-svg" viewBox="0 0 ${W} ${H}" width=${W} height=${H} role="img"
      aria-label=${`${it.label}: ${mode === 'rel' ? 'against ' + benchLabel(bench && bench.name) : 'index level'} over ${d.length} sessions`}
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
      <div class="t-row"><b>${mode === 'rel' ? v[h].toFixed(1) : num(v[h])}</b><span><i class="sc-key"></i>${mode === 'rel' ? 'index ÷ benchmark' : 'Index'}</span></div>
      ${s50 && s50[h] != null ? html`<div class="t-row"><b>${num(s50[h])}</b><span><i class="sc-key sma"></i>50-day avg</span></div>` : null}
      <div class="t-row"><b>${fmt.pct((v[h] / first - 1) * 100)}</b><span>since ${fmt.date(d[0])}</span></div>
    </div>` : null}
  </div>`;
}

// Change over the window: of the index, or of index ÷ benchmark.
function windowChange(it, n, mode, bench) {
  const k = Math.max(0, it.d.length - n - 1);
  if (mode !== 'rel') return (it.c[it.c.length - 1] / it.c[k] - 1) * 100;
  const bm = bmapOf(bench);
  const both = it.d.map((x, i) => [i, bm[x]]).slice(k).filter(([, b]) => b);
  if (both.length < 2) return null;
  const [i0, b0] = both[0], [i1, b1] = both[both.length - 1];
  return ((it.c[i1] / b1) / (it.c[i0] / b0) - 1) * 100;
}

// Return minus the benchmark's over the last n sessions, in percentage points.
function lead(it, n, bench) {
  if (!bench || it.d.length <= n) return null;
  const bm = bmapOf(bench), d1 = it.d[it.d.length - 1], d0 = it.d[it.d.length - 1 - n];
  if (!bm[d1] || !bm[d0]) return null;
  return ((it.c[it.c.length - 1] / it.c[it.c.length - 1 - n]) - (bm[d1] / bm[d0])) * 100;
}

function Alloc({ a, big }) {
  if (!a) return html`<span class="sc-alloc na" title="NSE publishes no constituent list for this index, so holdings can't be matched">Allocated: —</span>`;
  return html`<span class=${'sc-alloc' + (a.pct ? '' : ' zero') + (big ? ' big' : '')}
    title=${`${fmt.compact(a.value)} in ${a.n} held compan${a.n === 1 ? 'y' : 'ies'}`}>Allocated: <b>${a.pct == null ? '—' : a.pct.toFixed(1) + '%'}</b></span>`;
}

const Pts = ({ v }) => v == null ? html`<span class="muted">—</span>`
  : html`<span class=${pctCls(v)}>${v >= 0 ? '+' : '−'}${Math.abs(v).toFixed(1)} pts</span>`;

function Card({ it, win, mode, bench }) {
  const [, label, n] = WINDOWS.find(w => w[0] === win);
  const href = `#/sectors/${it.slug}`;
  const head = html`<div class="sc-head"><a class="sc-title" href=${href} title=${`${it.label} — what it holds, how it is measured, your holdings`}>${it.label}</a>
    <${Alloc} a=${it.alloc} /></div>`;
  if (it.missing) {
    return html`<div class="card sc-card">${head}<div class="muted small sc-empty">${it.source === 'basket' ? 'None of the basket\'s stocks are in the price files.'
      : `NSE's index file has no "${it.index}" yet.`}</div></div>`;
  }
  const chg = windowChange(it, n, mode, bench);
  const short = it.d.length - 1 < n;
  return html`<div class="card sc-card">
    ${head}
    <div class="sc-meta tiny muted">${it.source === 'basket' ? `Basket of ${it.n_members} stocks (not an NSE index)` : it.index}
      ${it.n_members && it.source !== 'basket' ? ` · ${it.n_members} stocks` : ''}${it.pe ? ` · P/E ${it.pe.toFixed(1)}` : ''}${it.pb ? ` · P/B ${it.pb.toFixed(1)}` : ''}</div>
    <div class="sc-big"><span class=${'num ' + pctCls(chg)}>${fmt.pct(chg)}</span>
      <span class="tiny muted">${short ? `since ${fmt.date(it.first)}` : label}${mode === 'rel' ? ' against ' + benchLabel(bench && bench.name) : ''}</span>
      <span class="spacer"></span><span class="tiny muted" title="from the highest close in the last year (or since the index starts)">${fmt.pct(it.from_high)} from high</span></div>
    <${Chart} it=${it} n=${n} mode=${mode} bench=${bench} />
    <div class="sc-rets tiny">
      ${[['w1', '1W'], ['m1', '1M'], ['m3', '3M'], ['m6', '6M']].map(([k, l]) => html`<span><span class="muted">${l} </span><span class=${pctCls(it.ret[k])}>${fmt.pct(it.ret[k])}</span></span>`)}
      <span title=${`1-month return minus ${benchLabel(bench && bench.name)}'s`}><span class="muted">vs ${benchLabel(bench && bench.name)} 1M </span><${Pts} v=${lead(it, 21, bench)} /></span>
    </div>
  </div>`;
}

function sortItems(items, sort) {
  if (sort === 'theme') return items;
  const val = {
    m1: i => i.ret ? i.ret.m1 : null,
    m3: i => i.ret ? i.ret.m3 : null,
    alloc: i => i.alloc ? i.alloc.pct : null,
  }[sort];
  return [...items].sort((a, b) => (val(b) ?? -1e9) - (val(a) ?? -1e9));
}

function Controls({ win, setWin, mode, setMode, extra }) {
  return html`<div class="filters">
    ${extra}
    <div class="seg" title="chart window">${WINDOWS.map(([k, l]) => html`<button class=${win === k ? 'on' : ''} onClick=${() => setWin(k)}>${l}</button>`)}</div>
    <div class="seg" title="the line: the index itself, or the index divided by a benchmark (rising = beating it)">
      <button class=${mode === 'price' ? 'on' : ''} onClick=${() => setMode('price')}>Index</button>
      ${BENCHES.map(([k, l]) => html`<button class=${mode === k ? 'on' : ''} onClick=${() => setMode(k)}>vs ${l}</button>`)}</div>
  </div>`;
}

const benchOf = (benches, mode) => {
  const name = mode === 'price' ? 'Nifty 500' : mode;
  return benches && benches[name] ? { ...benches[name], name } : null;
};

// Companies found since the first tagging (new holdings, new watchlist stocks): the suggested card waits for you.
function Pending({ rows, labels, onDone }) {
  const [busy, setBusy] = useState(null);
  if (!rows || !rows.length) return null;
  async function act(r, sector) {
    setBusy(r.isin);
    try {
      if (sector && sector !== r.sector) { await post('/sectors/tag', { isin: r.isin, sector }); toast(`${r.sym} → ${sector}`); }
      else { await post('/sectors/confirm', { isin: r.isin }); toast(`${r.sym}: kept in ${r.sector}`); }
      onDone();
    } catch (err) { toast(err.message); }
    setBusy(null);
  }
  return html`<div class="card sc-pending" style="margin-bottom:14px;padding:0">
    <div class="tm-bhead"><h2>New companies — confirm their sector card <span class="muted">${rows.length}</span></h2>
      <div class="tiny muted">Found since the last check (new holdings or watchlist stocks). Keep the suggestion or pick another card;
        either way it is asked only once.</div></div>
    <div class="tablewrap"><table class="t"><tbody>${rows.map(r => html`<tr>
      <td>${r.sid ? html`<a class="sym" href=${'#/stock/' + encodeURIComponent(r.sid)}>${r.sym}</a>` : r.sym}
        <span class="badge">${r.held ? 'held' : 'watchlist'}</span><div class="tiny muted">${r.name}</div></td>
      <td class="n num small">${r.held ? fmt.compact(r.value) : ''}</td>
      <td><select class="input sc-sel" disabled=${busy === r.isin} value=${r.sector} onChange=${e => act(r, e.target.value)}>
          ${labels.map(l => html`<option value=${l}>${l}</option>`)}</select>
        <div class="tiny muted">${r.source === 'index' ? 'index member' : 'gpt-4.1'}${r.why ? ': ' + r.why : ''}</div></td>
      <td><button class="btn" disabled=${busy === r.isin} onClick=${() => act(r, null)}>Keep ${r.sector}</button></td></tr>`)}</tbody></table></div>
  </div>`;
}

export function SectorsPage({ arg, params, version }) {
  if (arg) return html`<${SectorDetail} key=${arg} slug=${arg} params=${params} version=${version} />`;
  return html`<${SectorGrid} params=${params} version=${version} />`;
}

function SectorGrid({ params, version }) {
  const [tab, setTab] = useState(params.tab || 'sectors');
  const [win, setWin] = useState(params.win || 'm3');
  const [sort, setSort] = useState(params.sort || 'theme');
  const [mode, setMode] = useState(params.mode || 'price');
  const { data, loading, error, reload } = useApi('/sectors', [version]);
  useEffect(() => {
    const p = new URLSearchParams(Object.entries({ tab: tab === 'sectors' ? '' : tab, win: win === 'm3' ? '' : win,
      sort: sort === 'theme' ? '' : sort, mode: mode === 'price' ? '' : mode }).filter(([, v]) => v)).toString();
    history.replaceState(null, '', `#/sectors${p ? '?' + p : ''}`);
  }, [tab, win, sort, mode]);
  if (error) return html`<div class="card"><p class="err">${error.message}</p></div>`;
  if (!data) return html`<div class="muted">${loading ? 'Reading the index files…' : ''}</div>`;
  const group = data.groups.find(g => g.key === tab) || data.groups[0];
  const items = sortItems(group.items, sort);
  const themes = sort === 'theme' ? [...new Set(items.map(i => i.theme))] : [null];
  const bench = benchOf(data.benches, mode);
  const pf = data.portfolio;
  const rel = mode !== 'price' ? mode : null;
  return html`
    <div class="page-head"><h1>Sectors & strategies</h1>
      <span class="muted small">NSE index closes to ${fmt.date(data.asof, true)}${loading ? ' · refreshing…' : ''}</span></div>
    <${Pending} rows=${data.pending} labels=${data.labels} onDone=${reload} />
    <${Controls} win=${win} setWin=${setWin} mode=${mode} setMode=${setMode} extra=${html`
      <div class="seg">${data.groups.map(g => html`<button class=${tab === g.key ? 'on' : ''} onClick=${() => setTab(g.key)}>
        ${g.title} <span class="muted">${g.items.length}</span></button>`)}</div>`} />
    <div class="filters small">
      <label class="small">Sort <span class="seg">${SORTS.map(([k, l]) => html`<button class=${sort === k ? 'on' : ''} onClick=${() => setSort(k)}>${l}</button>`)}</span></label>
      <span class="muted">Portfolio ${fmt.compact(pf.total)} in ${pf.n} companies (holdings of ${fmt.date(pf.as_of)}, all accounts)
        · <a href="#/sectors/other">Other ${pf.other_pct != null ? pf.other_pct.toFixed(1) : '—'}%</a>
        ${pf.untagged ? html` · ${pf.untagged} not tagged yet (${pf.untagged_pct.toFixed(1)}%) — tagging in the background` : ''}</span>
    </div>
    <div class="chart-legend tiny" style="margin-bottom:8px">
      <span class="lk"><i style="background:var(--s1)"></i>${rel ? `Index ÷ ${benchLabel(rel)}, window start = 100` : 'Index'}</span>
      ${!rel ? html`<span class="lk"><i style="background:var(--s2)"></i>50-day average</span>` : null}
    </div>
    ${items.length ? themes.map(th => html`
      ${th ? html`<h2 class="sc-theme">${th}</h2>` : null}
      <div class="sc-grid">${items.filter(i => th == null || i.theme === th).map(it => html`<${Card} key=${it.label} it=${it} win=${win}
        mode=${rel ? 'rel' : 'price'} bench=${bench} />`)}</div>`)
      : html`<div class="card"><${Empty}>Nothing in this group.<//></div>`}
    <p class="tiny muted" style="margin-top:14px">Index values are NSE's own (one file a day, ${data.files} days cached); constituents
      from niftyindices.com. Baskets (CDMO, fisheries, batteries, electronics, textiles, jewellery, cables, railways …) are equal-weight averages of the listed
      stocks' daily moves, since NSE has no index for them. Allocated = the latest holdings' value (all accounts) in the card ÷ the
      whole portfolio: a sector card counts the companies tagged to it and to its sub-sectors (each company once); a theme or
      strategy card counts the held companies that are in the index. Open a card for its stocks. Mappings: tracker/sectors.yaml.</p>`;
}

// ── detail ────────────────────────────────────────────────────────────────

function Accounts({ a }) {
  return html`<span title=${a.map(x => `${x.account}: ${x.qty} @ ${fmt.price(x.avg)} · now ${fmt.price(x.ltp)} = ${fmt.compact(x.value)}`).join('\n')}>
    ${a.map(x => x.account).join(' · ')}</span>`;
}

function TagCell({ r, labels, onMoved }) {
  const [busy, setBusy] = useState(false);
  const src = r.source === 'index' ? 'index member' : r.source === 'manual' ? 'set by hand' : r.source === 'ai' ? 'gpt-4.1' : 'not tagged';
  async function move(e) {
    const sector = e.target.value;
    setBusy(true);
    try { await post('/sectors/tag', { isin: r.isin, sector }); toast(`${r.sym} → ${sector}`); onMoved(); }
    catch (err) { toast(err.message); }
    setBusy(false);
  }
  return html`<div class="tiny"><select class="input sc-sel" disabled=${busy} value=${r.sector || ''} onChange=${move} title="move to another sector card">
      ${!r.sector ? html`<option value="">—</option>` : null}
      ${labels.map(l => html`<option value=${l}>${l}</option>`)}</select>
    <div class="muted" title=${r.why || ''}>${src}${r.why && r.source !== 'manual' ? ': ' + r.why : ''}</div></div>`;
}

function SectorDetail({ slug, params, version }) {
  const [win, setWin] = useState(params.win || 'm6');
  const [mode, setMode] = useState(params.mode || 'price');
  const [tick, setTick] = useState(0);
  const { data, error } = useApi(`/sectors/${encodeURIComponent(slug)}`, [version, tick]);
  if (error) return html`<div class="card"><p class="err">${error.message}</p><a href="#/sectors">← Sectors & strategies</a></div>`;
  if (!data) return html`<div class="muted">Reading the index and its constituents…</div>`;
  const [, label, n] = WINDOWS.find(w => w[0] === win);
  const rel = mode !== 'price' ? mode : null;
  const bench = benchOf(data.benches, mode);
  const total = data.alloc ? data.alloc.value : 0;
  const counts = data.counts_by === 'tag'
    ? html`Allocated counts the held companies tagged to <b>${data.label}</b>${data.children && data.children.length ? html` and to its sub-sectors
        (${data.children.map((c, i) => html`${i ? ', ' : ''}<a href=${'#/sectors/' + c.slug}>${c.label}</a>`)})` : ''} — each company is tagged to one card.`
    : html`Allocated counts the held companies that are constituents of this index.`;
  const chg = data.missing ? null : windowChange(data, n, rel ? 'rel' : 'price', bench);
  return html`
    <div class="small" style="margin-bottom:8px"><a href="#/sectors">← Sectors & strategies</a></div>
    <div class="page-head"><h1>${data.label}</h1>
      <span class="muted small">${data.source === 'basket' ? 'equal-weight basket (not an NSE index)' : data.index || ''}
        ${data.pe ? ` · P/E ${data.pe.toFixed(1)}` : ''}${data.pb ? ` · P/B ${data.pb.toFixed(1)}` : ''}</span>
      <span class="spacer"></span><${Alloc} a=${data.alloc} big />
      ${data.alloc ? html`<span class="muted small">${fmt.compact(data.alloc.value)} of ${fmt.compact(data.portfolio_total)}</span>` : null}</div>
    ${!data.missing ? html`<div class="card" style="margin-bottom:14px">
      <${Controls} win=${win} setWin=${setWin} mode=${mode} setMode=${setMode} />
      <div class="sc-big"><span class=${'num ' + pctCls(chg)}>${fmt.pct(chg)}</span>
        <span class="tiny muted">${data.d.length - 1 < n ? `since ${fmt.date(data.first)}` : label}${rel ? ' against ' + benchLabel(rel) : ''}</span>
        <span class="spacer"></span><span class="tiny muted">${fmt.pct(data.from_high)} from high</span></div>
      <${Chart} it=${data} n=${n} mode=${rel ? 'rel' : 'price'} bench=${bench} height=${260} />
      <div class="sc-rets small">
        ${[['w1', '1W'], ['m1', '1M'], ['m3', '3M'], ['m6', '6M'], ['y1', '1Y']].map(([k, l]) => html`<span><span class="muted">${l} </span><span class=${pctCls(data.ret[k])}>${fmt.pct(data.ret[k])}</span></span>`)}
        ${BENCHES.map(([k, l]) => html`<span><span class="muted">vs ${l} 1M </span><${Pts} v=${lead(data, 21, benchOf(data.benches, k))} /></span>`)}
      </div></div>` : null}

    <div class="card" style="margin-bottom:14px">
      <h2>How it is measured</h2>
      <p class="small" style="margin:0 0 8px">${data.method}</p>
      ${data.members.length ? html`<p class="small muted" style="margin:0 0 8px">${data.members.length} constituents now${data.list_url
        ? html` (<a href=${data.list_url} target="_blank" rel="noopener">NSE's list ↗</a>)` : ''}. Full rules: the index's methodology document on${' '}
        <a href="https://www.niftyindices.com/" target="_blank" rel="noopener">niftyindices.com ↗</a>.</p>` : data.role !== 'other'
        ? html`<p class="small muted" style="margin:0 0 8px">NSE publishes no constituent list for this index under a known name, so its stocks can't be listed here.</p>` : null}
      ${data.industries && data.industries.length > 1 ? html`<div class="filters small" style="margin:0">
        <span class="muted">NSE industries:</span>${data.industries.map(([k, c]) => html`<span class="chip">${k} ${c}</span>`)}</div>` : null}
      <p class="small muted" style="margin:8px 0 0">${counts}</p>
    </div>

    <div class="card" style="margin-bottom:14px;padding:0">
      <div class="tm-bhead"><h2>Your holdings here <span class="muted">${data.held.length} · ${fmt.compact(total)}</span></h2>
        <div class="tiny muted">Value = quantity × last price in the latest Kite holdings (${fmt.date(data.as_of)}), all accounts together.
          Move a company with its sector box; that tag is kept.</div></div>
      ${data.held.length ? html`<div class="tablewrap"><table class="t">
        <thead><tr><th>Stock</th><th>Accounts</th><th class="n">Value</th><th class="n">Of portfolio</th><th class="n">Of this card</th>
          <th class="n">1M</th><th class="n">3M</th><th>Sector tag</th></tr></thead>
        <tbody>${data.held.map(r => html`<tr>
          <td>${r.sid ? html`<a class="sym" href=${'#/stock/' + encodeURIComponent(r.sid)}>${r.sym}</a>` : r.sym}
            <div class="tiny muted">${r.name}</div></td>
          <td class="small"><${Accounts} a=${r.accounts} /></td>
          <td class="n num">${fmt.compact(r.value)}</td>
          <td class="n num">${r.pct.toFixed(2)}%</td>
          <td class="n num">${total ? (r.value / total * 100).toFixed(1) + '%' : '—'}</td>
          <td class=${'n num ' + pctCls(r.m1)}>${fmt.pct(r.m1)}</td>
          <td class=${'n num ' + pctCls(r.m3)}>${fmt.pct(r.m3)}</td>
          <td><${TagCell} r=${r} labels=${data.labels} onMoved=${() => setTick(t => t + 1)} /></td></tr>`)}</tbody></table></div>`
        : html`<div style="padding:12px 16px"><${Empty}>Nothing held here.<//></div>`}
    </div>

    ${data.watching && data.watching.length ? html`<div class="card" style="margin-bottom:14px;padding:0">
      <div class="tm-bhead"><h2>On your watchlist here <span class="muted">${data.watching.length}</span></h2>
        <div class="tiny muted">Watched or exited companies ${data.counts_by === 'tag' ? 'tagged to this card' : 'in this index'} — not counted in Allocated.</div></div>
      <div class="tablewrap"><table class="t">
        <thead><tr><th>Stock</th><th class="n">1M</th><th class="n">3M</th><th>Sector tag</th></tr></thead>
        <tbody>${data.watching.map(r => html`<tr>
          <td>${r.sid ? html`<a class="sym" href=${'#/stock/' + encodeURIComponent(r.sid)}>${r.sym}</a>` : r.sym}
            <div class="tiny muted">${r.name}</div></td>
          <td class=${'n num ' + pctCls(r.m1)}>${fmt.pct(r.m1)}</td>
          <td class=${'n num ' + pctCls(r.m3)}>${fmt.pct(r.m3)}</td>
          <td><${TagCell} r=${r} labels=${data.labels} onMoved=${() => setTick(t => t + 1)} /></td></tr>`)}</tbody></table></div></div>` : null}

    ${data.members.length ? html`<div class="card" style="padding:0">
      <div class="tm-bhead"><h2>Constituents <span class="muted">${data.members.length}</span></h2>
        <div class="tiny muted">Held ones first, then by 3-month return (NSE bhavcopy, split-adjusted).</div></div>
      <div class="tablewrap"><table class="t">
        <thead><tr><th>Stock</th><th>NSE industry</th><th class="n">1M</th><th class="n">3M</th><th class="n">You hold</th><th class="n">Of portfolio</th></tr></thead>
        <tbody>${data.members.map(m => html`<tr>
          <td><b>${m.symbol}</b><div class="tiny muted">${m.name}</div></td>
          <td class="small">${m.industry || '—'}</td>
          <td class=${'n num ' + pctCls(m.m1)}>${fmt.pct(m.m1)}</td>
          <td class=${'n num ' + pctCls(m.m3)}>${fmt.pct(m.m3)}</td>
          <td class="n num">${m.value ? fmt.compact(m.value) : html`<span class="muted">—</span>`}
            ${m.value && m.tag && m.tag !== data.label ? html`<div class="tiny muted">tagged ${m.tag}</div>` : null}</td>
          <td class="n num">${m.value ? m.pct.toFixed(2) + '%' : ''}</td></tr>`)}</tbody></table></div></div>` : null}`;
}
