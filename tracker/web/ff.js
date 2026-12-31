// Company page → "Quality" tab: our grade (quality.py) and Financially Free's Master Tracker view of the stock
// (ff_master.py). All FF stocks in one list: #/ff (ff_list.js). Labels (quality grade, beat / neutral / missed, targets)
// are FF's own; the CAGRs are worked out from our latest close.
import { html } from 'https://unpkg.com/htm@3.1.1/preact/standalone.module.js';

const GRADE = { good: 'up', moderate: 'mid', poor: 'dn' };
const VERDICT = { beat: ['up', 'Beat'], neutral: ['mid', 'Neutral'], missed: ['dn', 'Missed'] };
const CASE_LABEL = { base: 'Base', bull: 'Bull', bear: 'Bear', management: 'Management' };
const day = s => s ? new Date(s).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' }) : '';
const pct = v => v == null ? '—' : `${v > 0 ? '+' : ''}${v.toFixed(1)}%`;
const rs = v => v == null ? '—' : '₹' + Number(v).toLocaleString('en-IN', { maximumFractionDigits: 2 });

function Lines({ text }) {
  if (!text) return html`<span class="muted">—</span>`;
  return html`${text.split('\n').map(l => l.trim()).filter(Boolean).map(l => html`<div>${l}</div>`)}`;
}

export function FFTab({ ff }) {
  const v = ff.valuation;
  const cases = v ? Object.entries(v.cases) : [];
  const fetched = ff.fetch && ff.fetch.ok_at;
  return html`<div class="stack">
    <div class="card">
      <h2>FF's business quality <span class="muted">FF's grade${ff.quality_source === 'admin' ? ', set by an FF admin' : ff.quality_source === 'ai' ? ', AI from ROCE, growth, stability, debt and cash flow' : ''}</span></h2>
      ${ff.quality_grade
        ? html`<div class="row wrap" style="gap:10px;align-items:baseline">
            <span class=${'reg ' + (GRADE[ff.quality_grade] || 'mid')}>${ff.quality_grade[0].toUpperCase() + ff.quality_grade.slice(1)}</span>
            <span>${ff.quality_summary}</span>
            <span class="muted small">${day(ff.quality_at)}</span></div>
          ${ff.quality_log && ff.quality_log.length > 1 ? html`<p class="muted small" style="margin-top:6px">Earlier: ${ff.quality_log.slice(1).map(q => `${q.grade} (${day(q.assessed_at)})`).join(' · ')}</p>` : null}`
        : html`<p class="muted">Not graded (too little history).</p>`}
    </div>

    ${v ? html`<div class="card">
      <h2>FF valuation <span class="muted">CAGR from ${rs(ff.price)} (close ${ff.price_d || '—'}) to each target, to 31 March of its year</span></h2>
      <div class="tablewrap"><table class="t"><thead><tr><th>Case</th><th class="n">Target</th><th>For</th><th>Method</th><th class="n">CAGR</th></tr></thead>
        <tbody>${cases.map(([k, c]) => html`<tr>
          <td>${CASE_LABEL[k] || k}${c.probability != null ? html` <span class="muted small">${c.probability}%</span>` : null}</td>
          <td class="n">${rs(c.price)}</td><td>${c.year || '—'}</td><td class="muted">${c.method || '—'}</td>
          <td class=${'n ' + (c.cagr == null ? '' : c.cagr >= 0 ? 'up' : 'down')}>${pct(c.cagr)}</td></tr>`)}</tbody></table></div>
      <p class="muted small" style="margin-top:6px">V-score ${v.vscore == null ? '—' : 'V' + v.vscore} (base CAGR in 5-point bands; FF reads V0–V1 as expensive, V2–V4 fair to good)
        ${v.updated_at ? html` · targets updated ${day(v.updated_at)}` : null}. Valuation information only: these prices raise no alerts.</p>
    </div>` : null}

    <div class="card">
      <h2>Guidance vs actual <span class="muted">FF's call each quarter: beat / neutral / missed the earlier guidance</span></h2>
      ${ff.quarters.length ? html`<div class="tablewrap"><table class="t"><thead><tr><th>Quarter</th><th>FF's call</th><th>Guidance</th><th>Actual</th></tr></thead>
        <tbody>${ff.quarters.map(q => { const [cls, label] = VERDICT[q.verdict] || ['mid', '—']; return html`<tr>
          <td>${q.quarter}</td><td><span class=${'reg ' + cls}>${label}</span></td>
          <td class="small"><${Lines} text=${q.guidance} /></td><td class="small"><${Lines} text=${q.actual} /></td></tr>`; })}</tbody></table></div>`
        : html`<p class="muted">No quarters filled in yet.</p>`}
    </div>

    <div class="card">
      <h2>Key triggers <span class="muted">${ff.status === 'passive' ? 'passive: FF is not following every quarter' : 'active tracking'}</span></h2>
      <div class="small"><${Lines} text=${ff.key_triggers} /></div>
      ${ff.supports && ff.supports.length ? html`<p class="small" style="margin-top:6px">FF's support levels: ${ff.supports.map(rs).join(' · ')}</p>` : null}
      <p class="small" style="margin-top:8px">
        ${ff.thesis_doc ? html`<a href=${ff.thesis_doc} target="_blank" rel="noopener">Thesis doc ↗</a> ` : null}
        ${ff.thesis_video ? html`<a href=${ff.thesis_video} target="_blank" rel="noopener">Thesis video ↗</a> ` : null}
        ${ff.valuation_sheet ? html`<a href=${ff.valuation_sheet} target="_blank" rel="noopener">Valuation sheet ↗</a>` : null}
      </p>
    </div>
    <p class="muted small">From FF's Master Tracker${ff.ff_updated_at ? `, FF last edited this stock ${day(ff.ff_updated_at)}` : ''}${fetched ? `; pulled ${day(fetched)}` : ''}.</p>
  </div>`;
}

// our own grade (tracker/quality.py): Screener's annual numbers → points → Good / Moderate / Poor, rule fitted on FF's grades
const FIG = [['roce_med5', 'ROCE, 5y median', '%'], ['rev_cagr5', 'Revenue CAGR 5y', '%'], ['rev_cagr3', 'Revenue CAGR 3y', '%'],
             ['pat_cagr5', 'PAT CAGR 5y', '%'], ['cfo_pat5', 'CFO/PAT, 5y cumulative', '%'], ['de', 'Debt/equity', ''],
             ['loss_years5', 'Loss years (last 5)', ''], ['promoter', 'Promoter holding', '%'], ['promoter_chg', 'Promoter change, 1y', ' pt']];

function OurGrade({ o, ffGrade, rule }) {
  if (!o) return html`<div class="card"><h2>Business quality <span class="muted">our grade</span></h2>
    <p class="muted">Not graded yet: a few stocks are graded each tick from their Screener numbers.</p></div>`;
  const m = o.metrics || {};
  const agree = ffGrade && o.grade ? (ffGrade === o.grade ? 'same as FF' : `FF says ${ffGrade}`) : '';
  return html`<div class="card">
    <h2>Business quality <span class="muted">our grade from ${o.basis || ''} annual numbers to FY${o.latest_year || '—'}${agree ? ' · ' + agree : ''}</span></h2>
    ${o.grade ? html`<div class="row wrap" style="gap:10px;align-items:baseline">
        <span class=${'reg ' + (GRADE[o.grade] || 'mid')}>${o.grade[0].toUpperCase() + o.grade.slice(1)}</span><span>${o.reason}</span></div>`
      : html`<p class="muted">${o.error || o.reason || 'Not graded'}</p>`}
    ${o.metrics ? html`<div class="tablewrap" style="margin-top:8px"><table class="t"><tbody>
      ${FIG.filter(([k]) => m[k] != null).map(([k, label, u]) => html`<tr><td>${label}</td><td class="n">${typeof m[k] === 'number' ? (Number.isInteger(m[k]) ? m[k] : m[k].toFixed(k === 'de' ? 2 : 1)) : m[k]}${u}</td></tr>`)}
    </tbody></table></div>` : null}
    <p class="muted small" style="margin-top:6px">${rule ? html`<b>Poor</b> on any red flag: negative cumulative 5y cash from operations
      (or CFO/PAT ≤ ${rule.cfo_bad}%), ${rule.loss_max}+ loss years, ROCE under ${rule.roce_poor}%, D/E over ${rule.de_bad}.
      <b>Good</b> when ROCE ≥ ${rule.roce_good}%, revenue CAGR ≥ ${rule.growth_good}% and CFO/PAT ≥ ${rule.cfo_good}%, with no loss year.
      Moderate otherwise. Thresholds fitted on 75% of FF's grades; agreed with FF on ${Math.round((rule.test_acc || 0) * 100)}% of the
      held-out 25%. ` : null}Graded ${day(o.graded_at)}.</p>
  </div>`;
}

export function QualityTab({ q }) {
  if (!q) return html`<div class="muted">Loading…</div>`;
  return html`<div class="stack">
    <${OurGrade} o=${q.ours} ffGrade=${q.ff && q.ff.quality_grade} rule=${q.rule} />
    ${q.ff ? html`<${FFTab} ff=${q.ff} />` : html`<p class="muted small">FF's Master Tracker does not follow this stock.</p>`}
  </div>`;
}
