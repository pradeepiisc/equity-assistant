// Tomorrow: after the close, one ordered list of the held, watched and exited stocks whose price did something worth
// acting on in the next session — exits first, then back-tested buys and adds, the news to read before the open, the
// early turns to watch, and the held stocks at a deciding level. Each row opens into the chart and the company's
// financials & estimates (the same panel as Companies). Decision support, not an order.
import { html, useState, useEffect } from 'https://unpkg.com/htm@3.1.1/preact/standalone.module.js';
import { useApi, fmt, Delta, Empty } from './ui.js';
import { CompanyDetail } from './companies.js';
import { ChartBlock } from './stock.js';

const ACT_CLS = { Exit: 'exit', Trim: 'trim', Add: 'add', 'Add small': 'add', 'Buy back': 'add', 'Start a position': 'add',
  'Small tranche': 'add', Read: 'book', Watch: 'wait', 'Watch to buy back': 'wait', Hold: 'hold' };
const BUCKET_GLYPH = { exit: '✕', buy: '▲', news: '✉', early: '◷', caution: '●' };
const LINES = [['sma40', 'SMA40'], ['sma50', 'SMA50'], ['ema50', 'EMA50'], ['sma100', 'SMA100'], ['sma200', 'SMA200'], ['ema200', 'EMA200']];
const SHOW = 8;

function Lines({ r }) {
  return html`<span class="tm-lines">${LINES.map(([k, l]) => {
    const v = r.lines[k], d = r.dist[k];
    if (v == null) return html`<span class="tm-l na" title="not enough history">${l} n/a</span>`;
    return html`<span class=${'tm-l ' + (d >= 0 ? 'over' : 'under')} title=${`${l} ${fmt.price(v)}${k.startsWith('ema') ? ' — Screener\'s DMA line' : ''}`}>
      ${d >= 0 ? '▲' : '▼'}${l} <span class="tiny">${d >= 0 ? '+' : ''}${d.toFixed(1)}%</span></span>`;
  })}</span>`;
}

function Who({ r }) {
  return html`${r.held ? html`<span class="badge" title=${(r.accounts || []).map(a => `${a.account}: ${a.quantity} @ ${fmt.price(a.avg_price)}`).join('\n')}>
      held ${(r.accounts || []).map(a => a.account).join(' · ')}</span>`
    : r.exited_on ? html`<span class="badge" title="exited on ${r.exited_on}">exited ${fmt.date(r.exited_on)}</span>`
    : html`<span class="badge">watch</span>`}${r.sme ? html` <span class="badge">SME</span>` : ''}`;
}

function Row({ r, open, onToggle, version }) {
  const ev = r.why.filter(w => w.startsWith('back-test')), rest = r.why.filter(w => !w.startsWith('back-test'));
  return html`
    <tr class="click" onClick=${onToggle} aria-expanded=${open}>
      <td class="n muted">${r.rank}</td>
      <td><a class="sym" href="#/stock/${encodeURIComponent(r.sid)}" onClick=${e => e.stopPropagation()}>${r.sym}</a> <${Who} r=${r} />
        <span class="cname" title=${r.name}>${r.name}</span>
        <div class="only-narrow small" style="margin-top:4px"><b class="num">${fmt.price(r.close)}</b> <${Delta} v=${r.chg_pct} />
          <span class=${'zv sm ' + (ACT_CLS[r.action] || 'hold')}>${r.action}</span></div></td>
      <td class="hide-narrow"><span class=${'zv ' + (ACT_CLS[r.action] || 'hold')}>${r.action}</span></td>
      <td class="n hide-narrow"><b class="num">${fmt.price(r.close)}</b><div><${Delta} v=${r.chg_pct} /></div>
        ${r.vol_x != null ? html`<div class="tiny muted" title="volume against its 50-session median">vol ${r.vol_x}×</div>` : null}
        ${r.clv != null ? html`<div class="tiny muted" title="where the close sat in the day's low–high range">close at ${Math.round(r.clv * 100)}%</div>` : null}</td>
      <td class="small tm-whycell"><ul class="tm-why">${rest.map(w => html`<li>${w}</li>`)}</ul>
        ${r.next.map(n => html`<div class="tm-next">→ ${n}</div>`)}
        ${ev.map(w => html`<div class="tiny muted">${w}</div>`)}
        <div style="margin-top:4px"><${Lines} r=${r} /></div></td>
      <td class="muted">${open ? '▴' : '▾'}</td></tr>
    ${open ? html`<tr class="expand"><td colspan="6"><${Expanded} r=${r} version=${version} /></td></tr>` : null}`;
}

function Expanded({ r, version }) {
  const chart = useApi(`/stock/${encodeURIComponent(r.sid)}/chart?days=400`, [r.sid]);
  const scr = r.exch === 'NSE' ? r.sym : (r.sid || '');
  return html`<div class="tm-expand">
    ${r.news.length ? html`<div class="tm-news">${r.news.map(n => html`<div class="small">
      <b>${n.kind.replace('_', ' ')}</b> · ${n.filed_at.slice(0, 10)} ${n.filed_at.slice(11, 16)}${n.fresh ? html` <span class="zchip">not yet traded on</span>` : ''}
      — ${n.title}${n.url ? html` <a href=${n.url} target="_blank" rel="noopener">filing ↗</a>` : ''}
      ${n.summary ? html`<div class="tiny muted">${n.summary}</div>` : null}</div>`)}</div>` : null}
    ${r.trendline ? html`<div class="tiny muted" style="margin-bottom:6px">${`Falling trendline (lower highs): ${fmt.price(r.trendline.from.high)} on ${fmt.date(r.trendline.from.d)} → ${fmt.price(r.trendline.to.high)} on ${fmt.date(r.trendline.to.d)}, ${fmt.price(r.trendline.today)} today. A close over it ends the run of lower highs.`}</div>` : null}
    <div class="card" style="margin-bottom:10px"><${ChartBlock} chart=${chart.data} /></div>
    <${CompanyDetail} sid=${r.sid} version=${version} />
    <div class="small row" style="margin-top:8px;gap:14px"><a href="#/stock/${encodeURIComponent(r.sid)}">Open ${r.sym} →</a>
      <a href="#/stock/${encodeURIComponent(r.sid)}?tab=timeline">Timeline</a>
      <a href="#/stock/${encodeURIComponent(r.sid)}?tab=outlook">Concall & outlook</a>
      ${scr ? html`<a href=${`https://www.screener.in/company/${encodeURIComponent(scr)}/`} target="_blank" rel="noopener">Screener ↗</a>` : null}</div>
  </div>`;
}

function Bucket({ b, open, setOpen, version }) {
  const [all, setAll] = useState(() => b.rows.slice(SHOW).some(r => r.sid === open));
  if (!b.rows.length) return null;
  const rows = all ? b.rows : b.rows.slice(0, SHOW);
  return html`<div class="card tm-bucket" id=${'b-' + b.key} style="padding:0">
    <div class="tm-bhead"><h2>${BUCKET_GLYPH[b.key]} ${b.title} <span class="muted">${b.rows.length}</span></h2>
      <div class="tiny muted">${b.blurb}</div></div>
    <div class="tablewrap"><table class="t tm-t">
      <thead><tr><th class="n">#</th><th>Stock</th><th class="hide-narrow">Action</th><th class="n hide-narrow">Close</th><th>Why, and the next level</th><th></th></tr></thead>
      <tbody>${rows.map(r => html`<${Row} key=${r.sid} r=${r} open=${open === r.sid} version=${version}
        onToggle=${() => setOpen(open === r.sid ? null : r.sid)} />`)}</tbody></table></div>
    ${b.rows.length > SHOW ? html`<div style="padding:8px 12px"><button class="btn" onClick=${() => setAll(!all)}>
      ${all ? 'Show the top ' + SHOW : `Show all ${b.rows.length}`}</button></div>` : null}
  </div>`;
}

export function TomorrowPage({ params, version }) {
  const [day, setDay] = useState(params.day || '');
  const [open, setOpen] = useState(params.open || null);
  const [who, setWho] = useState(params.who || 'all');
  const { data, loading, error } = useApi(`/tomorrow${day ? '?day=' + day : ''}`, [day, version]);
  useEffect(() => {
    const p = new URLSearchParams(Object.entries({ day, open, who: who === 'all' ? '' : who }).filter(([, v]) => v)).toString();
    history.replaceState(null, '', `#/tomorrow${p ? '?' + p : ''}`);
  }, [day, open, who]);
  if (error) return html`<div class="card"><p class="err">${error.message}</p></div>`;
  if (!data) return html`<div class="muted">${loading ? 'Building the list from today\'s closes (about 10 seconds)…' : ''}</div>`;
  const keep = r => who === 'all' || (who === 'held' ? r.held : !r.held);
  const buckets = data.buckets.map(b => ({ ...b, rows: b.rows.filter(keep) }));
  const total = buckets.reduce((a, b) => a + b.rows.length, 0);
  return html`
    <div class="row" style="margin-bottom:10px;gap:10px;flex-wrap:wrap">
      <h1 style="margin:0">Tomorrow <span class="muted small">for ${fmt.date(data.for)} · after the ${fmt.date(data.day)} close</span></h1>
      <div class="spacer"></div>
      <div class="seg">${[['all', 'All'], ['held', 'Held'], ['out', 'Exited & watchlist']].map(([k, l]) => html`<button class=${who === k ? 'on' : ''}
        onClick=${() => setWho(k)}>${l}</button>`)}</div>
      <label class="small">Replay <select value=${day || data.day} onChange=${e => { setDay(e.target.value === data.days[0] ? '' : e.target.value); setOpen(null); }}>
        ${(data.days || []).map(d => html`<option value=${d}>${fmt.date(d)}</option>`)}</select></label>
    </div>
    <div class="row small" style="margin-bottom:10px;gap:6px;flex-wrap:wrap">
      ${buckets.filter(b => b.rows.length).map(b => html`<a class="chip" href=${'#/tomorrow'} onClick=${e => { e.preventDefault();
        const el = document.getElementById('b-' + b.key); if (el) el.scrollIntoView({ behavior: 'smooth' }); }}>${BUCKET_GLYPH[b.key]} ${b.title} ${b.rows.length}</a>`)}
      <span class="muted tiny">${total} of ${data.scanned} held, watched and exited stocks · ${loading ? 'refreshing…' : `built in ${data.secs}s`}</span>
    </div>
    ${total ? buckets.map(b => html`<${Bucket} key=${b.key + day + who} b=${b} open=${open} setOpen=${setOpen} version=${version} />`)
      : html`<div class="card"><${Empty}>Nothing crossed a line or filed news on this day.<//></div>`}
    <p class="tiny muted">SMA = the tracker's simple averages (the chart's lines); EMA50 / EMA200 = Screener's "DMA 50 / 200", which are
      exponential. Order inside each group: the signal's back-tested edge (${data.stats_asof ? `back-test of ${fmt.date(data.stats_asof)}` : 'no back-test yet'},
      NSE small caps 2024–26, against the median small cap), then how fresh it is, the volume, where the day closed and the story.
      Research, not advice.</p>`;
}
