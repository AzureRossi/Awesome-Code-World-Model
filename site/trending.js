import * as query from './query.js';
import { $, esc, formatDate, monthName } from './dom.js';

export function createTrending({ byId }, metrics, views, replaceView) {
  // Trending ranks papers by community metric gains within a period, read from daily snapshots
  // (metrics.js). Week (Mon–Sun) and Month are calendar periods; Any is an inclusive custom range.
  const shiftDate = (iso, days) =>
    new Date(Date.parse(iso + 'T00:00:00Z') + days * 864e5).toISOString().slice(0, 10);
  const spanDays = (from, to) => Math.round((Date.parse(to) - Date.parse(from)) / 864e5) + 1;
  const monthEnd = (month) =>
    new Date(Date.UTC(+month.slice(0, 4), +month.slice(5, 7), 0)).toISOString().slice(0, 10);
  const shiftMonth = (month, n) =>
    new Date(Date.UTC(+month.slice(0, 4), +month.slice(5, 7) - 1 + n, 1)).toISOString().slice(0, 7);
  function period(mode, iso) {
    if (mode === 'week') {
      const start = shiftDate(iso, -((new Date(iso + 'T00:00:00Z').getUTCDay() + 6) % 7));
      return [start, shiftDate(start, 6)];
    }
    if (mode === 'month') return [iso.slice(0, 7) + '-01', monthEnd(iso.slice(0, 7))];
    return [iso, iso];
  }
  const trendModes = [
    ['week', 'Week'],
    ['month', 'Month'],
    ['any', 'Any'],
  ];
  const TREND_TOP = 10,
    TREND_WEIGHTS = { hf: 0.6, stars: 0.4 };
  const trend = { open: false, help: false, draft: null };
  let renderedTrend;
  const metricDays = new Set(),
    metricMonths = new Set();
  if (metrics?.last) {
    for (const entry of Object.values(metrics.papers)) {
      for (const key of Object.keys(TREND_WEIGHTS)) {
        for (const day of entry[key]?.observed_days || []) {
          metricDays.add(day);
          metricMonths.add(day.slice(0, 7));
        }
      }
    }
  }
  // A compressed change point is valid on a day only when it was observed on that day.
  function valueAt(series, day) {
    if (!series) return null;
    if (series.observed_days.includes(day)) {
      const point = series.changes.findLast(([d]) => d <= day);
      if (point) return { day, value: point[1], estimated: false };
    }
    const estimated = series.estimate?.daily?.find(([d]) => d === day);
    return estimated ? { day, value: estimated[1], estimated: true } : null;
  }
  function gain(series, from, to) {
    const end = valueAt(series, to);
    if (!end) return null;
    const start = valueAt(series, shiftDate(from, -1));
    const created = series.created_on;
    const createdInPeriod = created >= from && created <= to && created <= series.observed_days[0];
    if (!start && !createdInPeriod) return null;
    return {
      value: Math.max(0, end.value - (start?.value ?? 0)),
      baselineSource: start ? null : (series.repository ? 'repository creation' : 'first arXiv submission'),
      starHistory: start?.estimated || end.estimated,
    };
  }
  // Rank positive gains independently. Ties share the average one-based rank.
  function percentiles(rows, key) {
    const values = rows.map((row) => row[key]?.value).filter((value) => value > 0);
    return (gain) => {
      if (!gain?.value) return 0;
      const below = values.filter((value) => value < gain.value).length;
      const equal = values.filter((value) => value === gain.value).length;
      return (below + (equal + 1) / 2) / values.length;
    };
  }
  function trendRanking(from, to) {
    const end = to > metrics.last ? metrics.last : to;
    const rows = Object.entries(metrics.papers || {})
      .filter(([id]) => byId.has(id))
      .map(([id, entry]) => ({
        id,
        hf: gain(entry.hf, from, end),
        stars: gain(entry.stars, from, end),
      }))
      .filter((r) => (r.hf?.value || 0) + (r.stars?.value || 0) > 0);
    const pct = { hf: percentiles(rows, 'hf'), stars: percentiles(rows, 'stars') };
    for (const r of rows) {
      r.score = Object.entries(TREND_WEIGHTS).reduce((n, [key, w]) => n + w * pct[key](r[key]), 0);
    }
    return rows.sort(
      (a, b) =>
        b.score - a.score ||
        (b.hf?.value || 0) - (a.hf?.value || 0) ||
        (b.stars?.value || 0) - (a.stars?.value || 0) ||
        a.id.localeCompare(b.id),
    );
  }
  const format = (iso, year) => formatDate(iso, year ? 'dayYear' : 'day');
  const describe = (mode, a, b) =>
    mode === 'month'
      ? formatDate(a, 'monthYear')
      : a === b
        ? format(b, true)
        : `${format(a, a.slice(0, 4) !== b.slice(0, 4))} – ${format(b, true)}`;
  // The popover edits a draft in the current mode; only Apply changes the list.
  function popover() {
    const draft = trend.draft;
    const year = draft.mode === 'month';
    const atStart = year
      ? trend.view.slice(0, 4) <= metrics.first.slice(0, 4)
      : trend.view <= metrics.first.slice(0, 7);
    const atEnd = year
      ? trend.view.slice(0, 4) >= metrics.last.slice(0, 4)
      : trend.view >= metrics.last.slice(0, 7);
    const head = (label, step) =>
      `<div class="cal-head"><button type="button" data-cal-nav="-${step}" aria-label="Previous"${atStart ? ' disabled' : ''}>‹</button><strong>${label}</strong><button type="button" data-cal-nav="${step}" aria-label="Next"${atEnd ? ' disabled' : ''}>›</button></div>`;
    let body;
    if (draft.mode === 'month') {
      const year = trend.view.slice(0, 4);
      body =
        head(year, 12) +
        `<div class="cal-months">${Array.from({ length: 12 }, (_, i) => {
          const month = `${year}-${String(i + 1).padStart(2, '0')}`;
          const disabled = month < metrics.first.slice(0, 7) || month > metrics.last.slice(0, 7);
          const cls = [
            draft.from.slice(0, 7) === month ? 'start end' : '',
            metricMonths.has(month) ? 'has-data' : '',
          ].join(' ');
          return `<button type="button" class="${cls}" data-cal-day="${month}-01"${disabled ? ' disabled' : ''}>${monthName(month)}</button>`;
        }).join('')}</div>`;
    } else {
      const first = trend.view + '-01',
        offset = (new Date(first + 'T00:00:00Z').getUTCDay() + 6) % 7,
        days = spanDays(first, monthEnd(trend.view));
      const cells = [...Array(offset).fill(''), ...Array.from({ length: days }, (_, i) => shiftDate(first, i))];
      while (cells.length % 7) cells.push('');
      const weeks = [];
      for (let i = 0; i < cells.length; i += 7) weeks.push(cells.slice(i, i + 7));
      const cell = (iso) => {
        if (!iso) return '<span></span>';
        const cls = [
          iso >= draft.from && iso <= draft.to ? 'in-range' : '',
          iso === draft.from ? 'start' : '',
          iso === draft.to ? 'end' : '',
          metricDays.has(iso) ? 'has-data' : '',
        ]
          .filter(Boolean)
          .join(' ');
        return `<button type="button" class="${cls}" data-cal-day="${iso}"${iso < period(draft.mode, metrics.first)[0] || (iso > metrics.last && !(draft.mode === 'week' && iso <= period('week', metrics.last)[1])) ? ' disabled' : ''}>${+iso.slice(8)}</button>`;
      };
      body =
        head(formatDate(first, 'monthYear'), 1) +
        `<div class="cal-dows">${['Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa', 'Su'].map((d) => `<span>${d}</span>`).join('')}</div>` +
        weeks.map((week) => `<div class="cal-week">${week.map(cell).join('')}</div>`).join('');
    }
    const hint = { week: 'Pick any day of a week', month: 'Pick a month', any: 'Pick a start and an end' }[
      draft.mode
    ];
    const summary = draft.pending
      ? 'Pick the end date'
      : `${describe(draft.mode, draft.from, draft.to)} <span>· ${spanDays(draft.from, draft.to)} day${spanDays(draft.from, draft.to) === 1 ? '' : 's'}</span>`;
    return `<div class="trend-popover mode-${draft.mode}" id="trend-popover" role="dialog" aria-label="${hint}"><div class="trend-calendar">${body}</div>
      <div class="trend-footer"><span class="trend-draft">${summary}</span><button type="button" class="text-link" data-trend-cancel>Cancel</button><button type="button" class="button primary" data-trend-apply${draft.pending ? ' disabled' : ''}>Apply</button></div></div>`;
  }
  function refreshCalendar(button) {
    const selector = button.hasAttribute('data-cal-day') ? 'data-cal-day' : 'data-cal-nav';
    const value = button.getAttribute(selector);
    $('#trend-popover').outerHTML = popover();
    const next = $('#trend-popover').querySelector('[' + selector + '="' + CSS.escape(value) + '"]:enabled');
    (next || $('[data-trend-open]'))?.focus({ preventScroll: true });
  }
  function helpPopover() {
    return `<div class="trend-help-popover" id="trend-help-popover" role="dialog" aria-label="Trending ranking">
      <p class="trend-help-title">How Trending is ranked</p>
      <code class="trend-help-formula">score = 0.6 × pct(▲) + 0.4 × pct(★)</code>
      <dl class="trend-help-weights">
        <div><dt><span class="trend-mark" aria-hidden="true">▲</span> Hugging Face upvotes</dt><dd>60%</dd></div>
        <div><dt><span class="trend-mark" aria-hidden="true">★</span> GitHub stars</dt><dd>40%</dd></div>
      </dl>
      <p class="trend-help-note">Ranks positive period gains as percentiles within each signal (ties average; missing or zero gains score 0). Ties break by ▲ then ★.</p>
    </div>`;
  }
  function renderHighlights() {
    if (!metrics?.last) return;
    renderedTrend = trendParam();
    if (new URLSearchParams(location.search).get('trend') !== (trendParam() || null)) replaceView();
    const renderer = views();
    const { from, to } = trend;
    const list = trendRanking(from, to).slice(0, TREND_TOP);
    const title = (p) => query.identity.preferredTitle(p);
    const row = (r, i) => {
      const p = byId.get(r.id);
      const repository = metrics.papers[r.id].stars?.repository;
      const star = (p.github_stars || []).find((row) => row.repository === repository);
      const totals = [
        p.hf_upvotes ? `${p.hf_upvotes.upvotes} HF upvotes` : '',
        star ? `${star.stars} GitHub stars · ${repository}` : '',
      ]
        .filter(Boolean)
        .join(' · ');
      const cell = (gain, mark, label) => {
        const notes = [label];
        if (!gain) notes.push('Period data unavailable');
        else if (!gain.value) notes.push('No positive net growth');
        if (gain?.baselineSource) notes.push(`Zero baseline at ${gain.baselineSource}`);
        if (gain?.starHistory) notes.push('Estimated from GitHub star history');
        const prefix = gain?.value ? '+' : '';
        const amount = gain ? prefix + gain.value : '—';
        const classes = gain?.value ? 'trend-gain' : 'trend-gain muted';
        return `<span class="${classes}" title="${esc(notes.join(' · '))}">${amount} ${mark}</span>`;
      };
      return `<li><button type="button" data-detail="${esc(p.id)}" title="${esc(title(p) + (totals ? ' — total ' + totals : ''))}"><span class="trend-rank">${i + 1}</span><time>${esc(p.published || '')}</time><span class="shelf-title">${esc(title(p))}</span><span class="badge-line">${renderer.trackChip(p, false)}${renderer.rankBadge(renderer.bestRanking(p))}</span>${cell(r.hf, '▲', 'Hugging Face upvotes')}${cell(r.stars, '★', repository ? 'GitHub stars · ' + repository : 'GitHub stars')}</button></li>`;
    };
    const modes = `<div class="trend-spans" role="group" aria-label="Trending period">${trendModes.map(([id, text]) => `<button type="button" data-trend-mode="${id}" aria-pressed="${trend.mode === id}">${text}</button>`).join('')}</div>`;
    const picker = `<div class="trend-picker"><div class="trend-step"><button type="button" data-trend-step="-1" aria-label="Previous period"${from <= metrics.first ? ' disabled' : ''}>‹</button><button type="button" class="trend-label" data-trend-open aria-haspopup="dialog" aria-expanded="${trend.open}">${esc(describe(trend.mode, from, to))}</button><button type="button" data-trend-step="1" aria-label="Next period"${to >= metrics.last ? ' disabled' : ''}>›</button></div>${trend.open ? popover() : ''}</div>`;
    const heading = `<div class="trend-heading"><h2>Trending</h2><button type="button" class="trend-help" data-trend-help aria-label="How Trending is ranked" aria-haspopup="dialog" aria-expanded="${trend.help}" aria-controls="trend-help-popover">?</button>${trend.help ? helpPopover() : ''}</div>`;
    $('#highlights').innerHTML =
      `<section class="shelf-rail"><header>${heading}
      <div class="trend-controls">${modes}${picker}</div></header>
      ${list.length ? `<ol>${list.map(row).join('')}</ol>` : '<p class="trend-empty">No gains recorded in this period.</p>'}</section>`;

  }

  function trendParam() {
    if (!metrics?.last) return '';
    if (trend.mode === 'any') return `any:${trend.from}..${trend.to}`;
    return trend.mode === 'week' && trend.from === period('week', metrics.last)[0]
      ? ''
      : `${trend.mode}:${trend.from}`;
  }
  function applyTrendParam(value) {
    if (!metrics?.last) return;
    const valid = (day) =>
      /^\d{4}-\d{2}-\d{2}$/.test(day) && Number.isFinite(Date.parse(day)) && shiftDate(day, 0) === day;
    let [mode, rest = ''] = value.split(':');
    let [from, to] = rest.split('..');
    if (
      !['week', 'month', 'any'].includes(mode) ||
      !valid(from) ||
      (mode === 'any' && (!valid(to) || from > to))
    ) {
      mode = 'week';
      from = metrics.last;
    }
    if (mode !== 'any') [from, to] = period(mode, from);
    if (to < metrics.first || from > metrics.last) {
      mode = 'week';
      [from, to] = period(mode, metrics.last);
    }
    Object.assign(trend, { mode, from, to, open: false, help: false, draft: null, view: to.slice(0, 7) });
  }

  document.addEventListener('click', (event) => {
    if (!event.target.closest('.trend-picker')) closePicker();
    if (!event.target.closest('.trend-heading')) closeHelp();
  }, true);
  $('#highlights').addEventListener('click', (event) => {
    const b = event.target.closest('button');
    if (!b) return;
    if (b.hasAttribute('data-trend-help')) {
      trend.help = !trend.help;
      if (trend.help) closePicker();
      renderHighlights();
      $('[data-trend-help]')?.focus();
    } else if (b.hasAttribute('data-trend-mode')) {
      const mode = b.dataset.trendMode;
      trend.help = false;
      if (mode === 'any') {
        trend.open = true;
        trend.draft = { mode, from: trend.from, to: trend.to, pending: false };
        trend.view = trend.to.slice(0, 7);
      } else {
        [trend.from, trend.to] = period(mode, metrics.last);
        Object.assign(trend, { mode, open: false, draft: null });
      }
      renderHighlights();
    } else if (b.hasAttribute('data-trend-open')) {
      trend.help = false;
      trend.open = !trend.open;
      trend.draft = trend.open ? { mode: trend.mode, from: trend.from, to: trend.to, pending: false } : null;
      trend.view = trend.to > metrics.last ? metrics.last.slice(0, 7) : trend.to.slice(0, 7);
      renderHighlights();
    } else if (b.hasAttribute('data-cal-nav')) {
      const step = Number(b.dataset.calNav);
      trend.view = shiftMonth(trend.view, step);
      refreshCalendar(b);
    } else if (b.hasAttribute('data-cal-day')) {
      const day = b.dataset.calDay,
        draft = trend.draft;
      if (draft.mode !== 'any') {
        const [from, to] = period(draft.mode, day);
        trend.draft = { ...draft, from, to };
      } else if (draft.pending) {
        const [from, to] = [draft.from, day].sort();
        trend.draft = { ...draft, from, to, pending: false };
      } else trend.draft = { ...draft, from: day, to: day, pending: true };
      refreshCalendar(b);
    } else if (b.hasAttribute('data-trend-apply')) {
      const { mode, from, to } = trend.draft;
      Object.assign(trend, { mode, from, to, open: false, draft: null });
      renderHighlights();
      $('[data-trend-open]')?.focus();
    } else if (b.hasAttribute('data-trend-cancel')) {
      closePicker();
    } else if (b.hasAttribute('data-trend-step')) {
      const dir = Number(b.dataset.trendStep);
      let range;
      if (trend.mode === 'month') range = period('month', shiftMonth(trend.from.slice(0, 7), dir) + '-01');
      else if (trend.mode === 'any') {
        const n = spanDays(trend.from, trend.to) * dir;
        range = [shiftDate(trend.from, n), shiftDate(trend.to, n)];
      } else range = period(trend.mode, shiftDate(trend.from, dir * (trend.mode === 'week' ? 7 : 1)));
      [trend.from, trend.to] = range;
      Object.assign(trend, { open: false, help: false, draft: null });
      renderHighlights();
    }
  });
  function closePicker() {
    if (!trend.open) return false;
    trend.open = false;
    trend.draft = null;
    $('#trend-popover')?.remove();
    $('[data-trend-open]')?.setAttribute('aria-expanded', 'false');
    return true;
  }
  function closeHelp() {
    if (!trend.help) return false;
    trend.help = false;
    $('#trend-help-popover')?.remove();
    $('[data-trend-help]')?.setAttribute('aria-expanded', 'false');
    return true;
  }
  function close(restoreFocus = false) {
    const hadPicker = closePicker();
    const hadHelp = closeHelp();
    if (restoreFocus) {
      if (hadHelp) $('[data-trend-help]')?.focus();
      else if (hadPicker) $('[data-trend-open]')?.focus();
    }
    return hadPicker || hadHelp;
  }
  function refresh() {
    if (
      renderedTrend !== trendParam() ||
      (!trend.open && $('#trend-popover')) ||
      (!trend.help && $('#trend-help-popover'))
    )
      renderHighlights();
  }
  return { refresh, close, trendParam, applyTrendParam };
}
