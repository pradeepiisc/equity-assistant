// Intraday paper test (tracker/intraday.py): the daily reports, the checkpoint reviews and the 15-day report.
import { html, useState, useEffect } from 'https://unpkg.com/htm@3.1.1/preact/standalone.module.js';
import { api, useApi, Markdown, Empty, go } from './ui.js';

// one or two lines on Today, with the link to the latest report
export function IntradayCard({ card }) {
  if (!card) return null;
  const open = card.final ? 'final' : (card.report ? card.report.split('/').pop().replace(/^day-|\.md$/g, '') : null);
  return html`<div class="card"><h2>Intraday paper test</h2>
    <div class="small">${card.line}</div>
    <div class="small" style="margin-top:6px">
      ${open ? html`<a href=${`#/intraday/${open}`}>${card.final ? '15-day report' : 'Latest report'} →</a>` : null}
      ${card.final && card.report ? html` · <a href=${`#/intraday/${card.report.split('/').pop().replace(/^day-|\.md$/g, '')}`}>latest day</a>` : null}
    </div></div>`;
}

export function IntradayPage({ arg, version }) {
  const list = useApi('/intraday', [version]);
  const [text, setText] = useState('');
  const rows = list.data ? list.data.reports : [];
  const pick = arg || (rows[0] && rows[0].key);
  useEffect(() => {
    const r = rows.find(x => x.key === pick);
    if (!r) { setText(''); return; }
    setText('Loading…');
    api(`/report?path=${encodeURIComponent(r.path)}`).then(x => setText(x.content)).catch(e => setText(`Could not load: ${e.message}`));
  }, [pick, rows.length]);
  return html`
    <div class="page-head"><h1>Intraday paper test</h1><span class="muted">paper trades only · 15 counted days from 1 Dec 2026</span></div>
    <div class="grid g-main-side">
      <div class="card">${text ? html`<${Markdown} text=${text} />` : html`<${Empty}>No report yet. The first one comes after the close (around 3:40 pm).<//>`}</div>
      <div class="stack"><div class="card"><h2>Reports</h2>
        ${rows.length ? rows.map(r => html`<div class="row small" style="padding:3px 0">
          <a href="javascript:void 0" onClick=${() => go(`intraday/${r.key}`)} style=${r.key === pick ? 'font-weight:600' : ''}>${r.title}</a>
          <span class="spacer"></span><span class="muted">${r.note || ''}</span></div>`) : html`<div class="muted small">None yet.</div>`}
      </div></div>
    </div>`;
}
