// Concall guidance: one block per company — Sales, Margin and Profit rows — across a four-quarter window. Each cell is
// what management guided in that quarter's call (range, the metric it was given for, the year it targets) with its
// status against the earlier word: ▲ raised, ▼ lowered, = maintained, + new. Hover or click a cell for the quote,
// the other figures of that quarter, what was then reported and the quarter's headline statements.
// Where FF's concall analysis has a figure for a cell, the cell shows FF's figure and FF's tag (FF chip); where FF has
// none, our own reading stays. A mark checks our own reading against FF: ≈ agrees, ≠ differs (ours in the popover).
import { html, useState, useEffect, useMemo, useRef } from 'https://unpkg.com/htm@3.1.1/preact/standalone.module.js';
import { useApi, fmt, Empty } from './ui.js';

const BUCKETS = [['sales', 'Sales'], ['margin', 'Margin'], ['profit', 'Profit']];
const WIN = 4;
const PAGE = 60;
const STATUS = {
  raised: ['▲', 'Raised'], lowered: ['▼', 'Lowered'], maintained: ['=', 'Maintained'], new: ['+', 'New'], changed: ['~', 'Changed'],
  superseded: ['×', 'Superseded'],
};
const SORTS = [['up', 'Upgrades first'], ['down', 'Downgrades first'], ['recent', 'Latest concall'], ['most', 'Most guidance'],
  ['name', 'Company A–Z']];
const SCOPES = [['all', 'All'], ['tracked', 'Tracked'], ['portfolio', 'Portfolio'], ['watchlist', 'Watchlist']];
const STATUS_F = [['any', 'Any'], ['raised', 'Raised'], ['lowered', 'Lowered'], ['changed', 'Raised or lowered'], ['new', 'New']];
const HEAD_RX = {
  sales: /revenue|sales|top ?line|turnover|volume|\baum\b|loan|advances|disburs/i,
  margin: /margin|\bnim\b/i,
  profit: /\bpat\b|profit|earnings|\beps\b|bottom ?line/i,
};
const LS = 'concall.shortlist';
const CHECK = {
  agree: ['≈', 'our own reading agrees with FF'], differs: ['≠', 'our own reading differs from FF'],
  missing: ['', 'we have no figure of our own here: FF only'], ours_only: ['', 'FF has no figure for this cell: our own reading'],
  ff_blank: ['', 'FF looked at this call and gave no figure: our own reading'],
  ff_held: ['FF?', "FF's figure is not used"],
};
const FF_F = [['any', 'Any'], ['differs', 'Our reading differs'], ['missing', 'Only FF has it'], ['ours', 'Only ours'],
  ['held', 'FF held back']];
const isFF = c => !!(c && c.ff && c.ff.main);
const mark = c => (c && c.check && c.check.mark) || null;

function Check({ c }) {
  const m = mark(c);
  if (m === 'ff_held') return html`<span class="cg-ff held" title=${`FF's figure ${c.check.ff_text} is not used: ${c.check.why}`}
    aria-label="FF's figure held back">FF?</span>`;
  if (m !== 'agree' && m !== 'differs') return null;
  const o = c.check.ours || {};
  const t = c.check.lead === 'ours' ? `ours shown · FF: ${c.check.ff_text} (${c.check.why}) — ${m === 'agree' ? 'agrees' : 'differs'}`
    : `${CHECK[m][1]}: ours ${o.value || ''}${o.period ? ` (${o.period})` : ''}`;
  return html`<span class=${`cg-ff ${m}`} title=${t} aria-label=${t}>${CHECK[m][0]}</span>`;
}

const setQuery = params => {
  const q = new URLSearchParams(Object.entries(params).filter(([, v]) => v != null && v !== '' && v !== false)).toString();
  history.replaceState(null, '', `#/concall${q ? '?' + q : ''}`);
};
const loadShort = () => { try { return new Set(JSON.parse(localStorage.getItem(LS) || '[]')); } catch (_) { return new Set(); } };

function Badge({ s, small }) {
  const [g, l] = STATUS[s] || ['', s];
  return html`<span class=${`cg-badge ${s}${small ? ' sm' : ''}`} title=${l}>${g} ${l}</span>`;
}

function Tags({ c }) {
  return html`${c.segment ? html`<span class="cg-tag seg" title=${`segment: ${c.segment}`}>Segment</span>` : null}
    ${c.volume ? html`<span class="cg-tag vol">Volume</span>` : null}
    ${c.derived ? html`<span class="cg-tag der" title=${`${c.derived.from} on ${c.derived.base_fy} ${c.derived.field} ₹${c.derived.base} Cr`}>derived</span>` : null}`;
}

const tagText = c => c.volume || !c.tag ? '' : c.bucket === 'margin' && /^(EBITDA|PAT|NIM|PBITDA)$/.test(c.tag) ? c.tag : `(${c.tag})`;

function visible(c, f) {
  if (!c || c.empty) return null;
  if (f.conf === 'verified' && c.conf === 'low') return null;
  if (!f.seg && c.segment) return null;
  return c;
}

function Cell({ c, onOpen, active }) {
  if (!c || c.empty) return html`<td class="cg-cell empty"><span class="muted">—</span>${c ? html` <${Check} c=${c} />` : null}</td>`;
  return html`<td class=${`cg-cell ${c.status}${active ? ' on' : ''}`} tabIndex="0"
      onMouseEnter=${e => onOpen(e.currentTarget, false)} onMouseLeave=${() => onOpen(null, false)}
      onClick=${e => onOpen(e.currentTarget, true)} onKeyDown=${e => (e.key === 'Enter' || e.key === ' ') && (e.preventDefault(), onOpen(e.currentTarget, true))}
      aria-label=${`${c.value} ${c.tag || ''} — ${(STATUS[c.status] || [, c.status])[1]}`}>
    <div class="cg-in">
      <span class="cg-left">${isFF(c) ? html`<span class="cg-ff src" title=${`FF concall analysis: ${c.ff.text}`}>FF</span>` : null}${c.n_others ? html`<span class="cg-more" title=${`${c.n_others} other figure${c.n_others > 1 ? 's' : ''} this quarter`}>+${c.n_others}</span>` : null}
        <${Tags} c=${c} /></span>
      <span class="cg-val"><b class="num">${c.value}</b>${tagText(c) ? html` <span class="cg-unit">${tagText(c)}</span>` : null}</span>
      <${Badge} s=${c.status} small /><${Check} c=${c} />
    </div></td>`;
}

function Src({ s, conf }) {
  return html`<div class="cg-src">${s.link ? html`<a href=${s.link} target="_blank" rel="noopener">${s.label}${s.page ? ` p.${s.page}` : ''} ↗</a>` : html`<span>${s.label}</span>`}
    ${s.on ? html`<span>· ${fmt.date(s.on, true)}</span>` : null}
    ${conf ? html`<span class=${`cg-conf ${conf}`} title=${conf === 'high' ? 'quote found word for word in the PDF' : conf === 'medium' ? 'close match in the PDF' : 'not checked against a PDF (note, report or a quote not found)'}>${conf}</span>` : null}</div>`;
}

function actualText(a, b) {
  if (!a) return null;
  if (b === 'sales') return a.sales_yoy != null ? `${fmt.pct(a.sales_yoy)} YoY revenue` : null;
  if (b === 'margin') return a.opm != null ? `${a.opm.toFixed(1)}% operating margin` : null;
  return a.pat_yoy != null ? `${fmt.pct(a.pat_yoy)} YoY PAT` : null;
}

function Popover({ at, onEnter, onLeave, onClose }) {
  const { r, q, b, rect, pinned } = at;
  const c = r.cells[q][b];
  const ref = useRef();
  const [pos, setPos] = useState({ left: rect.left, top: rect.bottom + 6, vis: 'hidden' });
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const w = el.offsetWidth, h = el.offsetHeight;
    let left = Math.min(Math.max(8, rect.left + rect.width / 2 - w / 2), innerWidth - w - 8);
    let top = rect.bottom + 6;
    if (top + h > innerHeight - 8) top = Math.max(8, rect.top - h - 6);
    setPos({ left, top, vis: 'visible' });
  }, [r.id, q, b, rect.top, rect.left]);
  useEffect(() => {
    if (!pinned) return;
    const off = e => ref.current && !ref.current.contains(e.target) && !e.target.closest('.cg-cell') && onClose();
    addEventListener('mousedown', off);
    return () => removeEventListener('mousedown', off);
  }, [pinned]);
  const heads = (r.heads[q] || []).filter(x => HEAD_RX[b].test(x.text)).slice(0, 3);
  const act = actualText(r.actual[q], b);
  const label = BUCKETS.find(x => x[0] === b)[1];
  return html`<div class="cg-pop" ref=${ref} role="dialog" aria-label=${`${r.name} · ${label}`}
      style=${`left:${pos.left}px;top:${pos.top}px;visibility:${pos.vis}`} onMouseEnter=${onEnter} onMouseLeave=${onLeave}>
    <div class="row"><b>${r.name} · ${label}</b><span class="spacer"></span>
      ${pinned ? html`<button class="cg-x" onClick=${onClose} aria-label="Close">✕</button>` : null}</div>
    <div class="cg-h">Guided</div>
    <div class="cg-guided">
      <span class="muted">${q}</span><b class="num">${c.value}</b><span class="ink2">${tagText(c)}</span>
      <span class="muted">${c.period || 'no period stated'}</span><span class="spacer"></span>
      <${Badge} s=${c.status} small />${c.vs ? html`<span class="tiny muted">vs ${c.vs.q}</span>` : null}
    </div>
    <div class="row wrap" style="gap:6px;margin-top:4px"><${Tags} c=${c} />${c.segment ? html`<span class="tiny muted">${c.segment}</span>` : null}</div>
    ${c.derived ? html`<div class="tiny muted" style="margin-top:4px">${c.derived.from} target against ${c.derived.base_fy} ${c.derived.field} ${fmt.cr(c.derived.base)}${c.derived.years > 1 ? ` — a ${c.derived.years}-year CAGR` : ''}</div>` : null}
    ${c.quote || c.text ? html`<div class="cg-quote">“${c.quote || c.text}”</div>` : null}
    <${Src} s=${c.src} conf=${c.conf} />
    ${c.vs ? html`<div class="cg-h">Previously</div>
      <div class="small"><span class="muted">${c.vs.q}</span> <b class="num">${c.vs.value}</b> <span class="muted">${c.vs.period || ''}</span>
        ${c.vs.rolled ? html` <span class="tiny muted">(a different target year — compared with the last quarter's figure)</span>` : null}</div>` : null}
    ${c.others && c.others.length ? html`<div class="cg-h">Other figures (${c.n_others})</div>
      ${c.others.map(o => html`<div class="cg-other">
        <div class="row wrap" style="gap:6px"><b class="num">${o.value}</b><span class="ink2 small">${tagText(o)}</span>
          <span class="tiny muted">${o.period || ''}</span><${Tags} c=${o} />${o.segment ? html`<span class="tiny muted">${o.segment}</span>` : null}
          <span class="spacer"></span><${Badge} s=${o.status} small /></div>
        ${o.quote || o.text ? html`<div class="cg-q1" title=${o.quote || o.text}>“${o.quote || o.text}”</div>` : null}
        <${Src} s=${o.src} /></div>`)}
      ${c.n_others > c.others.length ? html`<div class="tiny muted">… and ${c.n_others - c.others.length} more</div>` : null}` : null}
    ${isFF(c) ? html`<div class="tiny muted" style="margin-top:2px">FF's text: “${c.ff.text}”${c.ff.derived ? ' · derived by FF' : ''}${c.ff.basis_q ? ` · FF compared with ${c.ff.basis_q}` : ''}</div>` : null}
    ${mark(c) === 'ff_held' ? html`<div class="cg-h">FF's figure · not used</div>
      <div class="small"><span class="cg-ff held">FF?</span> <b class="num">${c.check.ff_text}</b> <span class="muted">— ${c.check.why}</span></div>`
    : c.check && c.check.lead === 'ours' ? html`<div class="cg-h">FF's concall analysis</div>
      <div class="small"><span class=${`cg-ff ${c.check.mark}`}>${CHECK[c.check.mark][0]}</span> <b class="num">${c.check.ff_text}</b>
        <span class="muted">— ${c.check.why}; our figure shown (${c.check.mark === 'agree' ? 'agrees' : 'differs'})</span></div>`
    : c.check ? html`<div class="cg-h">Our own reading · checked against FF</div>
      ${c.check.ours ? html`<div class="small"><span class=${`cg-ff ${c.check.mark}`}>${CHECK[c.check.mark][0]}</span> <b class="num">${c.check.ours.value}</b>
          <span class="muted">${[c.check.ours.period, c.check.ours.segment && `segment: ${c.check.ours.segment}`].filter(Boolean).join(' · ')}</span>
          <span class="tiny muted"> — ${CHECK[c.check.mark][1]}</span></div>
        ${c.check.src ? html`<div class="cg-src">${c.check.src.link ? html`<a href=${c.check.src.link} target="_blank" rel="noopener">${c.check.src.label}${c.check.src.page ? ` p.${c.check.src.page}` : ''} ↗</a>` : html`<span>${c.check.src.label}</span>`}${c.check.src.on ? html`<span>· ${fmt.date(c.check.src.on, true)}</span>` : null}</div>` : null}`
      : html`<div class="small muted">${CHECK[c.check.mark][1]}.</div>`}` : null}
    <div class="cg-h">Actual reported</div>
    ${act || c.delivered ? html`<div class="small">${act ? html`<div><span class="muted">${r.actual[q].label}</span> <b class="num">${act}</b></div>` : null}
      ${c.delivered ? html`<div><span class="muted">${c.delivered.fy} full year</span> <b class="num">${b === 'margin' ? `${c.delivered.actual.toFixed(1)}%` : fmt.pct(c.delivered.actual)}</b>
        ${c.delivered.metric} — <span class=${c.delivered.verdict === 'met' ? 'up' : 'down'}>${c.delivered.verdict === 'met' ? '✓ met the guidance' : '✗ below the guidance'}</span></div>` : null}</div>`
      : html`<div class="small muted">Not reported yet for this quarter.</div>`}
    <div class="cg-h">Headline statement</div>
    ${heads.length ? heads.map(h => html`<div class="cg-head"><div>${h.text}</div><div class="tiny muted">${h.src.link
        ? html`<a href=${h.src.link} target="_blank" rel="noopener">${h.src.label} ↗</a>` : h.src.label}</div></div>`)
      : html`<div class="small muted">No statement extracted for this quarter.</div>`}
  </div>`;
}

function Menu({ label, count, children }) {
  const [open, setOpen] = useState(false);
  const ref = useRef();
  useEffect(() => {
    if (!open) return;
    const off = e => ref.current && !ref.current.contains(e.target) && setOpen(false);
    addEventListener('mousedown', off);
    return () => removeEventListener('mousedown', off);
  }, [open]);
  return html`<div class="cg-menuwrap" ref=${ref}>
    <button class=${`btn${count ? ' cg-on' : ''}`} onClick=${() => setOpen(!open)} aria-expanded=${open}>${label}${count ? ` (${count})` : ''} ▾</button>
    ${open ? html`<div class="cg-menu card">${children}</div>` : null}</div>`;
}

function Seg({ opts, v, set }) {
  return html`<div class="seg">${opts.map(([k, l]) => html`<button class=${v === k ? 'on' : ''} onClick=${() => set(k)}>${l}</button>`)}</div>`;
}

export function ConcallPage({ params, version }) {
  const [ffAll, setFfAll] = useState(params.ffall === '1');
  const [ffF, setFfF] = useState(params.ff || 'any');
  const { data, loading, error } = useApi(ffAll ? '/concall?ff=all' : '/concall', [version]);
  const [mode, setMode] = useState(params.mode || 'all');
  const [q, setQ] = useState(params.q || '');
  const [end, setEnd] = useState(params.end || null);
  const [sort, setSort] = useState(params.sort || 'up');
  const [col, setCol] = useState(params.col ? { key: params.col, dir: params.dir || 'desc' } : null);
  const [scope, setScope] = useState(params.scope || 'all');
  const [status, setStatus] = useState(params.status || 'any');
  const [conf, setConf] = useState(params.conf || 'all');
  const [seg, setSeg] = useState(params.seg !== '0');
  const [rowsOn, setRowsOn] = useState(params.rows ? params.rows.split(',') : BUCKETS.map(b => b[0]));
  const [onlyShort, setOnlyShort] = useState(params.short === '1');
  const [short, setShort] = useState(loadShort);
  const [limit, setLimit] = useState(PAGE);
  const [at, setAt] = useState(null);
  const hideT = useRef();

  useEffect(() => setQuery({ mode: mode !== 'all' && mode, q, end, sort: sort !== 'up' && sort, col: col && col.key, dir: col && col.dir,
    scope: scope !== 'all' && scope, status: status !== 'any' && status, conf: conf !== 'all' && conf, seg: !seg && '0',
    rows: rowsOn.length < 3 && rowsOn.join(','), short: onlyShort && '1', ff: ffF !== 'any' && ffF, ffall: ffAll && '1' }),
  [mode, q, end, sort, col, scope, status, conf, seg, rowsOn, onlyShort, ffF, ffAll]);
  useEffect(() => setLimit(PAGE), [mode, q, end, sort, col, scope, status, conf, seg, onlyShort, ffF, ffAll]);
  useEffect(() => {
    const k = e => e.key === 'Escape' && setAt(null);
    addEventListener('keydown', k);
    const s = () => setAt(a => (a && !a.pinned ? null : a));
    addEventListener('scroll', s, true);
    return () => { removeEventListener('keydown', k); removeEventListener('scroll', s, true); };
  }, []);

  const quarters = data ? data.quarters : [];
  const endQ = end && quarters.includes(end) ? end : (data && data.latest);
  const ei = quarters.indexOf(endQ);
  const win = ei >= 0 ? quarters.slice(Math.max(0, ei - WIN + 1), ei + 1) : [];
  const f = { conf, seg };

  const toggleShort = id => {
    const s = new Set(short);
    s.has(id) ? s.delete(id) : s.add(id);
    localStorage.setItem(LS, JSON.stringify([...s]));
    setShort(s);
  };

  const { rows, totals } = useMemo(() => {
    if (!data) return { rows: [], totals: {} };
    const ql = q.trim().toLowerCase();
    const cell = (r, qq, b) => visible(r.cells[qq] && r.cells[qq][b], f);
    // the strip counts companies (and, in the tooltip, figures) before the status filter, so its chips stay put
    const totals = { cos: 0, raised: 0, lowered: 0, maintained: 0, new: 0, figs: { raised: 0, lowered: 0, maintained: 0, new: 0 },
      ff: { ff: 0, ours: 0, agree: 0, differs: 0, missing: 0, held: 0 } };
    const out = [];
    for (const r of data.rows) {
      if (ql && !`${r.name} ${r.nse || ''} ${r.bse || ''} ${r.id}`.toLowerCase().includes(ql)) continue;
      if (scope === 'portfolio' && !r.held) continue;
      if (scope === 'watchlist' && !r.watch) continue;
      if (scope === 'tracked' && !r.tracked) continue;
      if (onlyShort && !short.has(r.id)) continue;
      const endCells = rowsOn.map(b => cell(r, endQ, b)).filter(Boolean);
      const winCells = win.flatMap(qq => rowsOn.map(b => cell(r, qq, b))).filter(Boolean);
      if (!winCells.length || (mode === 'current' && !endCells.length)) continue;
      const rawWin = win.flatMap(qq => rowsOn.map(b => r.cells[qq] && r.cells[qq][b])).filter(Boolean);
      for (const b of rowsOn) if (mark(r.cells[endQ] && r.cells[endQ][b]) === 'ff_held') totals.ff.held++;
      for (const c of endCells) {
        totals.ff[isFF(c) ? 'ff' : 'ours']++;
        if (['agree', 'differs', 'missing'].includes(mark(c))) totals.ff[mark(c)]++;
      }
      const st = s => endCells.some(c => c.status === s);
      if (endCells.length) totals.cos++;
      for (const k of ['raised', 'lowered', 'maintained', 'new']) {
        if (st(k)) totals[k]++;
        totals.figs[k] += endCells.filter(c => c.status === k).length;
      }
      if (ffF === 'differs' && !winCells.some(c => mark(c) === 'differs')) continue;
      if (ffF === 'missing' && !winCells.some(c => mark(c) === 'missing')) continue;
      if (ffF === 'ours' && !winCells.some(c => !isFF(c))) continue;
      if (ffF === 'held' && !rawWin.some(c => mark(c) === 'ff_held')) continue;
      if (status === 'raised' && !st('raised')) continue;
      if (status === 'lowered' && !st('lowered')) continue;
      if (status === 'changed' && !st('raised') && !st('lowered')) continue;
      if (status === 'new' && !st('new')) continue;
      const n = s => endCells.filter(c => c.status === s).length, nw = s => winCells.filter(c => c.status === s).length;
      const last = win.filter(qq => rowsOn.some(b => cell(r, qq, b))).pop();
      out.push({ r, up: [n('raised'), -n('lowered'), nw('raised'), -nw('lowered')], down: [n('lowered'), -n('raised'), nw('lowered'), -nw('raised')],
        last: quarters.indexOf(last), cnt: winCells.length,
        tone: n('lowered') ? 'lowered' : n('raised') ? 'raised' : endCells.length ? 'maintained' : '' });
    }
    const lex = (a, b) => { for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return b[i] - a[i]; return 0; };
    const byName = (a, b) => a.r.name.localeCompare(b.r.name);
    if (col) {
      const [cq, cb] = col.key.split('|');
      const v = x => { const c = cell(x.r, cq, cb); return c && c.class === 'pct' && c.mid != null ? c.mid : null; };   // ₹ Cr isn't a %: last
      const m = col.dir === 'asc' ? 1 : -1;
      out.sort((a, b) => { const x = v(a), y = v(b); return x == null && y == null ? byName(a, b) : x == null ? 1 : y == null ? -1 : (x - y) * m || byName(a, b); });
    } else {
      out.sort((a, b) => (sort === 'up' ? lex(a.up, b.up) : sort === 'down' ? lex(a.down, b.down) : sort === 'recent' ? b.last - a.last
        : sort === 'most' ? b.cnt - a.cnt : 0) || byName(a, b));
    }
    return { rows: out, totals };
  }, [data, q, scope, onlyShort, short, rowsOn, endQ, win.join(), mode, status, conf, seg, col, sort, ffF, ffAll]);

  const open = (r, qq, b) => (el, pin) => {
    clearTimeout(hideT.current);
    if (!el) {
      hideT.current = setTimeout(() => setAt(a => (a && a.pinned ? a : null)), 180);
      return;
    }
    const rect = el.getBoundingClientRect();
    setAt(a => {
      const same = a && a.r.id === r.id && a.q === qq && a.b === b;
      if (pin) return same && a.pinned ? null : { r, q: qq, b, rect, pinned: true };
      if (a && a.pinned) return a;
      return same ? a : { r, q: qq, b, rect, pinned: false };
    });
  };
  const colSort = key => setCol(c => (c && c.key === key ? (c.dir === 'desc' ? { key, dir: 'asc' } : null) : { key, dir: 'desc' }));
  const nFilters = (scope !== 'all') + (status !== 'any') + (conf !== 'all') + (!seg) + (rowsOn.length < 3) + (ffF !== 'any') + ffAll;
  const ffr = data && data.ff && data.ff.last_report;
  const shown = rows.slice(0, limit);
  const bRows = BUCKETS.filter(([b]) => rowsOn.includes(b));

  return html`
    <div class="page-head"><h1>Concall guidance</h1>
      <span class="muted">what management guided each quarter for sales, margin and profit — and whether it raised, cut or kept it</span></div>
    <div class="filters cg-bar">
      <${Seg} opts=${[['current', 'Current quarter'], ['all', 'All quarters']]} v=${mode} set=${setMode} />
      <input class="input" placeholder="Search company / NSE / BSE…" value=${q} onInput=${e => setQ(e.target.value)} style="width:220px" />
      <button class=${`btn${onlyShort ? ' cg-on' : ''}`} onClick=${() => setOnlyShort(!onlyShort)} title="your starred companies (kept in this browser)">
        ★ Shortlist${short.size ? ` (${short.size})` : ''}</button>
      <${Menu} label="Filters" count=${nFilters}>
        <div class="cg-mrow"><span>Companies</span><${Seg} opts=${SCOPES} v=${scope} set=${setScope} /></div>
        <div class="cg-mrow"><span>Status in ${endQ || '—'}</span><${Seg} opts=${STATUS_F} v=${status} set=${setStatus} /></div>
        <div class="cg-mrow"><span>Figures</span><${Seg} opts=${[['all', 'All'], ['verified', 'Checked against the PDF / quote']]} v=${conf} set=${setConf} /></div>
        <div class="cg-mrow"><span>Rows</span><div class="row">${BUCKETS.map(([b, l]) => html`<label class="small row" style="gap:4px">
          <input type="checkbox" checked=${rowsOn.includes(b)} onChange=${e => setRowsOn(e.target.checked ? BUCKETS.map(x => x[0]).filter(x => x === b || rowsOn.includes(x)) : (rowsOn.length > 1 ? rowsOn.filter(x => x !== b) : rowsOn))} /> ${l}</label>`)}</div></div>
        <label class="small row" style="gap:6px"><input type="checkbox" checked=${seg} onChange=${e => setSeg(e.target.checked)} /> include segment-only figures</label>
        ${data && data.ff ? html`<div class="cg-mrow"><span>FF check</span><${Seg} opts=${FF_F} v=${ffF} set=${setFfF} /></div>
        <label class="small row" style="gap:6px" title="FF's concall analysis of companies the tracker doesn't follow">
          <input type="checkbox" checked=${ffAll} onChange=${e => setFfAll(e.target.checked)} /> also companies the tracker doesn't follow (from FF)</label>` : null}
        ${nFilters ? html`<button class="btn" style="margin-top:6px" onClick=${() => { setScope('all'); setStatus('any'); setConf('all'); setSeg(true); setRowsOn(BUCKETS.map(b => b[0])); setFfF('any'); setFfAll(false); }}>Clear filters</button>` : null}
      <//>
      <div class="cg-nav">
        <button class="btn" disabled=${ei - WIN < 0} onClick=${() => setEnd(quarters[ei - 1])} aria-label="earlier quarter">←</button>
        <span class="small num">${win[0] || '—'} → ${endQ || '—'}</span>
        <button class="btn" disabled=${ei < 0 || ei >= quarters.length - 1} onClick=${() => setEnd(quarters[ei + 1])} aria-label="later quarter">→</button>
      </div>
      <select class="input" value=${col ? '' : sort} onChange=${e => { setCol(null); setSort(e.target.value); }} aria-label="sort">
        ${col ? html`<option value="">Sort: ${col.key.replace('|', ' ')} ${col.dir === 'desc' ? '↓' : '↑'}</option>` : null}
        ${SORTS.map(([k, l]) => html`<option value=${k}>Sort: ${l}</option>`)}</select>
      <span class="muted small">${rows.length} cos</span>
    </div>
    ${data && endQ ? html`<div class="cg-sum small">
      <b>${endQ}</b><span class="muted">${totals.cos} compan${totals.cos === 1 ? 'y' : 'ies'} gave guidance · of them:</span>
      ${[['raised', 'raised'], ['lowered', 'lowered'], ['maintained', 'maintained'], ['new', 'new']].map(([k, l]) => html`<button
        class=${`cg-sumbtn ${k}${status === k ? ' on' : ''}`} onClick=${() => setStatus(status === k ? 'any' : k)}
        title=${`${totals[k]} of ${totals.cos} companies ${l} at least one of their sales / margin / profit figures in ${endQ} (${totals.figs[k]} figures)${status === k ? ' — click again to show all' : ' — click to show only these'}`}>
        ${STATUS[k][0]} ${totals[k]} ${l}</button>`)}
      <span class="spacer"></span>
      <span class="tiny muted" title="figures from concall transcripts, presentations and results filings · company notes · concall analysis reports and Screener summaries">
        ${data.sources.guidance} figures from filings · ${data.sources.notes + data.sources.files} from notes & reports${data.sources.ff ? ` · ${data.sources.ff} from FF` : ''}</span></div>` : null}
    ${data && endQ && data.ff ? html`<div class="cg-sum cg-ffsum small">
      <b>${endQ} cells</b><span class="muted">${totals.ff.ff} from FF's concall analysis · ${totals.ff.ours} our own reading only · our reading against FF:</span>
      <button class="cg-sumbtn" title="our own figure agrees with FF's (ranges overlap or mids within 1 pt)"><span class="cg-ff agree">≈</span> ${totals.ff.agree} agree</button>
      <button class=${`cg-sumbtn${ffF === 'differs' ? ' on' : ''}`} onClick=${() => setFfF(ffF === 'differs' ? 'any' : 'differs')} title="click to show only companies where our own reading differs from FF in this window"><span class="cg-ff differs">≠</span> ${totals.ff.differs} differ</button>
      <button class=${`cg-sumbtn${ffF === 'missing' ? ' on' : ''}`} onClick=${() => setFfF(ffF === 'missing' ? 'any' : 'missing')} title="cells we have no figure for (a transcript not read, or nothing extracted)">${totals.ff.missing} we don't have</button>
      <button class=${`cg-sumbtn${ffF === 'held' ? ' on' : ''}`} onClick=${() => setFfF(ffF === 'held' ? 'any' : 'held')} title="FF values not used: a quarter's or sequential growth, a number FF worked out itself, or a number not in FF's own quote"><span class="cg-ff held">FF?</span> ${totals.ff.held} FF held back</button>
      ${ffr ? html`<span class="tiny muted" title=${`validation ${ffr.at.slice(0, 10)}, on the 25% of companies held out. Numbers: our figure agrees with FF's in ${ffr.test_agree_pct}% of the cells both have (we have ${ffr.test_reproduced_pct}% of all FF's cells). Tags: our raised/lowered/maintained/new matches FF's in ${ffr.tag_on_ours_test}% of the cells where the numbers agree; our tag rule applied to FF's own figures matches ${ffr.tag_test_current}% (${ffr.tag_test_fitted}% with the fitted rule, ${data.ff.rule_approved ? 'approved' : 'not approved'}).`}>
        accuracy of our own reading vs FF (held out): numbers ${ffr.test_agree_pct}% · tags ${ffr.tag_on_ours_test}%</span>` : null}
    </div>` : null}
    ${error ? html`<div class="card err">Could not load guidance: ${error.message}</div>` : null}
    <div class="card cg-card" style="padding:0">
      <div class="tablewrap cg-wrap ${loading ? 'loading' : ''}">
        <table class="cg">
          <thead><tr>
            <th class="cg-co"><div>Company</div><div class="cg-legend"><span class="up">▲ Up</span> <span class="down">▼ Down</span> <span>= Same</span> <span class="cg-newc">+ New</span></div></th>
            <th class="cg-m">Metric</th>
            ${win.map(qq => html`<th class="cg-q"><div>${qq}</div><div class="cg-qs">${BUCKETS.map(([b, l]) => {
              const k = `${qq}|${b}`, on = col && col.key === k;
              return html`<button class=${on ? 'on' : ''} onClick=${() => colSort(k)} title=${`sort by ${qq} ${l.toLowerCase()} guidance`}>${l} ${on ? (col.dir === 'desc' ? '↓' : '↑') : '⇅'}</button>`;
            })}</div></th>`)}
          </tr></thead>
          ${shown.map(({ r, tone }) => html`<tbody class=${`cg-co-block ${tone}`} key=${r.id}>
            ${bRows.map(([b, l], i) => html`<tr>
              ${i === 0 ? html`<td class="cg-name" rowSpan=${bRows.length}>
                <div class="row" style="gap:6px;align-items:flex-start">
                  ${r.sid ? html`<a class="cg-link" href="#/stock/${encodeURIComponent(r.sid)}" title=${r.name}>${r.name}</a>` : html`<span class="cg-link" title=${r.ff_universe ? `${r.name} — only in FF's concall analysis, not in the tracker` : `${r.name} — from data/companies/${r.id}/reports, not tracked`}>${r.name}</span>`}
                  <button class=${`cg-star${short.has(r.id) ? ' on' : ''}`} onClick=${() => toggleShort(r.id)} aria-label=${short.has(r.id) ? 'remove from shortlist' : 'add to shortlist'} aria-pressed=${short.has(r.id)}>${short.has(r.id) ? '★' : '☆'}</button></div>
                <div class="tiny muted">${[r.nse || r.bse, r.held ? 'held' : r.watch ? 'watchlist' : r.tracked ? null : 'not tracked', r.ff_universe && 'FF only'].filter(Boolean).join(' · ')}</div>
              </td>` : null}
              <td class="cg-m">${l}</td>
              ${win.map(qq => {
                const raw = r.cells[qq] && r.cells[qq][b];
                const c = raw && raw.empty ? raw : visible(raw, f);
                return html`<${Cell} c=${c} onOpen=${open(r, qq, b)} active=${at && at.r.id === r.id && at.q === qq && at.b === b} />`;
              })}
            </tr>`)}
          </tbody>`)}
        </table>
        ${!rows.length && !loading ? html`<${Empty}>${data && data.rows.length ? 'No company matches these filters in this window.' : 'No concall guidance yet. It arrives as transcripts and presentations are read.'}<//>` : null}
      </div>
      ${rows.length > limit ? html`<div class="pager row small"><span class="muted">${limit} of ${rows.length} companies</span><span class="spacer"></span>
        <button class="btn" onClick=${() => setLimit(limit + PAGE)}>Show ${Math.min(PAGE, rows.length - limit)} more</button>
        <button class="btn" onClick=${() => setLimit(rows.length)}>Show all</button></div>` : null}
    </div>
    <div class="tiny muted" style="margin-top:8px">A cell is the quarter's call — Q2 FY27 is the call held after September 2026's results. Status compares
      the figure with the latest earlier one for the same metric and target year (else last quarter's figure). “derived”: a ₹ Cr target shown
      as growth over the last reported year. AI-extracted from filings — verify against the source linked in each cell.
      ${data && data.ff ? html` FF chip: the cell is FF's concall analysis (FF's figure and tag); without it, the cell is our own reading.
      ≈ / ≠: our own reading of that call agrees / differs with FF's (ours in the popover). FF?: FF's figure is not used — a quarter's
      or sequential growth, a number FF worked out itself, or a number not in FF's own quote.` : null}</div>
    ${at && data && at.r.cells[at.q] ? html`<${Popover} at=${at} onEnter=${() => clearTimeout(hideT.current)}
      onLeave=${() => { if (!at.pinned) hideT.current = setTimeout(() => setAt(a => (a && a.pinned ? a : null)), 180); }}
      onClose=${() => setAt(null)} />` : null}`;
}
