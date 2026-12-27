import { startAnalytics } from './analytics.js';
import { createSearchUI } from './search-ui.js';
import { renderNews } from './news.js';
import * as query from './query.js';
import * as queryExports from './export-formats.js';
import { createViews } from './views.js';
import { $, esc, formatDate, monthName, openDialog } from './dom.js';
import { createFieldControls } from './field-controls.js';
import { create as createEditor } from '../frontend/query-editor.js';
import { renderTaxonomy } from './taxonomy.js';
import { createTrending } from './trending.js';
import { bindColumns, readColumnWidths } from './columns.js';

import { bindFilters } from './filters.js';
import { bindExports } from './export-menu.js';

const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
const narrowScreen = matchMedia('(max-width:700px)');

// The CSS bundler can shorten 180ms to .18s. Web Animations always takes ms.
function durationMs(style, name) {
  const value = style.getPropertyValue(name).trim();
  return parseFloat(value) * (value.endsWith('ms') ? 1 : 1000);
}

function revealView(container) {
  if (!container || reducedMotion.matches) return;
  const motion = getComputedStyle(document.documentElement);
  container.animate([{ opacity: 0.65 }, { opacity: 1 }], {
    duration: durationMs(motion, '--dur-base'),
    easing: motion.getPropertyValue('--ease-out').trim(),
  });
}

function toggleTrackDetails(button) {
  const open = button.getAttribute('aria-expanded') !== 'true';
  button.setAttribute('aria-expanded', String(open));
  if (!open) {
    button.parentElement.querySelector('.track-tooltip')?.remove();
    return;
  }
  const tip = document.createElement('span');
  tip.className = 'track-tooltip';
  tip.setAttribute('role', 'tooltip');
  tip.append(
    'Primary: ' + button.dataset.primary,
    document.createElement('br'),
    'Secondary: ' + button.dataset.secondary,
  );
  button.after(tip);
}

function scrollToResult(el) {
  const table = el.closest('.research-table-scroll');
  if (table) {
    table.scrollTop +=
      el.getBoundingClientRect().top - table.querySelector('thead th').getBoundingClientRect().bottom;
  }
  const top = (table || el).getBoundingClientRect().top;
  window.scrollTo({
    top: window.scrollY + top - $('.command-toolbar').offsetHeight - 8,
    behavior: 'instant',
  });
}
// Ordered section starts let scroll handlers read only a handful of rectangles.
function sectionAt(rows, threshold, top) {
  let low = 0, high = rows.length;
  while (low + 1 < high) {
    const mid = Math.floor((low + high) / 2);
    if (top(rows[mid]) <= threshold) low = mid;
    else high = mid;
  }
  return rows[low];
}

// Timeline links and headings use the same groups, including in table view.
function bindTimeline() {
  const yearExpansion = new Map();
  let distributionRows = [],
    activeRow, groupJump;
  function render(entries, sort) {
    const labels = { title: 'Title', stars: 'Stars', upvotes: 'Upvotes', topic: 'Topic order' };
    $('#distribution-label').textContent = labels[sort.replace(/-asc$/, '')] || 'Published';
    activeRow = groupJump = null;
    distributionRows = entries.map((entry) => ({ ...entry, el: document.getElementById(entry.id) }));
    const dated = ['newest', 'oldest'].includes(sort);
    const isMonth = (e) => dated && /^\d{4}-\d{2}$/.test(e.key);
    const max = Math.max(1, ...entries.filter((e) => !dated || isMonth(e)).map((e) => e.count));
    const month = (e) => {
      const name = isMonth(e) ? monthName(e.key) : e.key === 'Date TBC' ? 'TBC' : e.key;
      return `<a href="#${esc(e.id)}" data-month-link="${esc(e.key)}"><span class="tl-label">${esc(name)}</span><span class="tl-bar"><i style="width:${Math.min(100, (e.count / max) * 100)}%"></i></span><span class="tl-count">${e.count}</span></a>`;
    };
    if (!dated) {
      $('#month-nav').innerHTML = entries.map(month).join('');
    } else {
      const years = new Map();
      for (const e of entries) {
        const y = isMonth(e) ? e.key.slice(0, 4) : e.key;
        if (!years.has(y)) years.set(y, []);
        years.get(y).push(e);
      }
      const firstYear = [...years.keys()].find((y) => /^\d{4}$/.test(y));
      $('#month-nav').innerHTML = [...years]
        .map(([year, list]) => {
          if (!/^\d{4}$/.test(year)) return list.map(month).join('');
          const total = list.reduce((n, e) => n + e.count, 0);
          const byMonth = new Map(list.map((e) => [Number(e.key.slice(5)), e]));
          const peak = Math.sqrt(Math.max(...list.map((e) => e.count)) / max);
          const bars = Array.from({ length: 12 }, (_, i) => {
            const entry = byMonth.get(i + 1);
            if (!entry) return '<span aria-hidden="true"></span>';
            const label = `${formatDate(entry.key + '-01', 'monthYear')} · ${entry.count}`;
            return `<a href="#${esc(entry.id)}" data-month-bar="${esc(entry.key)}" aria-label="${esc(label)}" style="--ratio:${Math.sqrt(entry.count / max)}"></a>`;
          });
          const open = yearExpansion.get(year) ?? year === firstYear;
          return `<div class="tl-year${open ? ' open' : ''}" data-year="${year}">
          <button type="button" class="tl-year-head" data-year-toggle aria-controls="months-${year}" aria-expanded="${open}"><span class="tl-label">${year}</span><span class="tl-count">${total}</span></button>
          <div class="tl-histogram" style="--peak:${peak}">${bars.join('')}</div>
          <div class="tl-fold" id="months-${year}"${open ? '' : ' inert'}><div class="tl-months">${list.map(month).join('')}</div></div></div>`;
        })
        .join('');
    }
  }
  function updateDistribution(reveal = true) {
    if ($('.timeline').hidden || !distributionRows.length || !matchMedia('(min-width:1100px)').matches)
      return;
    const table = $('.research-table-scroll');
    const threshold = table
      ? table.querySelector('thead th').getBoundingClientRect().bottom + 2
      : $('.command-toolbar').getBoundingClientRect().bottom + 12;
    const atEnd = table
      ? table.scrollTop > 0 && table.scrollTop + table.clientHeight >= table.scrollHeight - 1
      : window.scrollY > 0 && window.scrollY + innerHeight >= document.documentElement.scrollHeight - 2;
    // Near the end several links can land at the same scroll limit.
    if (groupJump && (groupJump.y !== window.scrollY || groupJump.top !== table?.scrollTop)) groupJump = null;
    const active =
      groupJump?.entry ||
      (atEnd
        ? distributionRows.at(-1)
        : sectionAt(distributionRows, threshold, (entry) => entry.el.getBoundingClientRect().top));
    if (reveal && activeRow === active) return;
    activeRow = active;
    const key = CSS.escape(active.key);
    const row = $(`#month-nav [data-month-link="${key}"]`);
    const bar = $(`#month-nav [data-month-bar="${key}"]`);
    const current = row?.closest('[inert]') ? bar : row;
    if (!current || current.hasAttribute('aria-current')) return;
    $('#month-nav [aria-current]')?.removeAttribute('aria-current');
    $('#month-nav .is-current')?.classList.remove('is-current');
    current.setAttribute('aria-current', 'location');
    bar?.classList.add('is-current');
    if (!reveal) return;
    const container = $('.timeline .timeline-sticky');
    const offset = current.getBoundingClientRect().top - container.getBoundingClientRect().top;
    if (offset < 0 || offset + current.offsetHeight > container.clientHeight)
      container.scrollTop += offset - container.clientHeight / 2;
  }
  function jumpToGroup(id) {
    const entry = distributionRows.find((item) => item.el.id === id);
    if (!entry) return;
    scrollToResult(entry.el);
    groupJump = { entry, y: window.scrollY, top: $('.research-table-scroll')?.scrollTop };
    updateDistribution();
  }
  $('#month-nav').addEventListener('click', (event) => {
    const toggle = event.target.closest('[data-year-toggle]');
    const link = event.target.closest('a');
    if (!toggle && !link) return;
    const group = event.target.closest('.tl-year');
    if (toggle || link.hasAttribute('data-month-bar')) {
      const open = !toggle || !group.classList.contains('open');
      group.classList.toggle('open', open);
      group.querySelector('.tl-fold').inert = !open;
      group.querySelector('[data-year-toggle]').setAttribute('aria-expanded', String(open));
      yearExpansion.set(group.dataset.year, open);
      activeRow = null;
    }
    if (toggle) {
      updateDistribution(false);
      return;
    }
    event.preventDefault();
    jumpToGroup(link.getAttribute('href').slice(1));
  });
  return { render, update: updateDistribution, jump: jumpToGroup };
}

function bindPaperReader(content) {
  const body = content.querySelector('.reader-body');
  const input = content.querySelector('input[type=search]');
  const nav = content.querySelector('.detail-nav');
  const select = content.querySelector('select');
  const status = body.querySelector('.reader-status');
  const pages = [...body.querySelectorAll('[data-page]')];
  for (const table of body.querySelectorAll('.record-table table')) {
    const headers = [...table.tHead.rows[0].cells].map((cell) => cell.textContent);
    for (const cell of table.querySelectorAll('td')) cell.dataset.label = headers[cell.cellIndex];
  }
  const opened = new Set();
  let previousPosition = null;
  const controls = pages.map((page, index) => {
    const title = page.dataset.page;
    const count = page.querySelectorAll('.reading-entry, .record-table tbody tr, .detail-benchmarks > .fact-group').length;
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = title;
    button.setAttribute('aria-label', title);
    if (count) {
      const total = document.createElement('span');
      total.textContent = count;
      button.append(total);
    }
    nav.append(button);
    const option = new Option(title + (count ? ' (' + count + ')' : ''), index);
    select.add(option);
    button.onclick = () => choose(page);
    return { page, button, option };
  });
  let visible, activePage = null;
  function syncContents() {
    const threshold = body.getBoundingClientRect().top + 56;
    const atEnd = body.scrollTop > 0 && body.scrollTop + body.clientHeight >= body.scrollHeight - 2;
    const current = atEnd
      ? visible.at(-1)
      : sectionAt(visible, threshold, (item) => item.page.getBoundingClientRect().top);
    if (current === activePage && (!current || current.option.selected)) return;
    activePage?.button.removeAttribute('aria-current');
    activePage = current;
    select.disabled = !current;
    if (current) {
      current.button.setAttribute('aria-current', 'location');
      current.option.selected = true;
    } else select.selectedIndex = -1;
    if (current && nav.offsetHeight) {
      const link = current.button.getBoundingClientRect();
      const rail = nav.parentElement;
      const bounds = rail.getBoundingClientRect();
      if (link.bottom > bounds.bottom) rail.scrollTop += link.bottom - bounds.bottom;
      if (link.top < bounds.top) rail.scrollTop -= bounds.top - link.top;
    }
  }
  function choose(page) {
    const top = body.scrollTop + page.getBoundingClientRect().top - body.getBoundingClientRect().top - 18;
    body.scrollTo({ top: Math.max(0, top), behavior: reducedMotion.matches ? 'instant' : 'smooth' });
    body.focus({ preventScroll: true });
  }
  body.onscroll = syncContents;
  function render() {
    const term = input.value.trim().toLowerCase();
    if (term && previousPosition === null) previousPosition = body.scrollTop;
    for (const mark of body.querySelectorAll('mark')) {
      const parent = mark.parentNode;
      mark.replaceWith(mark.textContent);
      parent.normalize();
    }
    for (const details of opened) details.open = false;
    opened.clear();
    let matches = 0;
    for (const { page, button, option } of controls) {
      const hit = term && page.textContent.toLowerCase().includes(term);
      page.hidden = button.hidden = option.hidden = !!term && !hit;
      if (hit) {
        matches++;
        const walker = document.createTreeWalker(page, NodeFilter.SHOW_TEXT);
        const nodes = [];
        while (walker.nextNode()) nodes.push(walker.currentNode);
        for (const node of nodes) {
          let text = node;
          let at;
          while ((at = text.data.toLowerCase().indexOf(term)) >= 0) {
            const match = text.splitText(at);
            text = match.splitText(term.length);
            const mark = document.createElement('mark');
            match.replaceWith(mark);
            mark.append(match);
            for (let el = mark.parentElement; el !== page; el = el.parentElement) {
              if (el.matches('details:not([open])')) {
                opened.add(el);
                el.open = true;
              }
            }
          }
        }
      }
    }
    visible = controls.filter(({ page }) => !page.hidden);
    const tech = body.querySelector('#paper-technical');
    if (tech) tech.hidden = !tech.querySelector('[data-page]:not([hidden])');
    status.textContent = !term ? '' : matches ? matches + (matches === 1 ? ' matching section' : ' matching sections') : 'No matches in this paper.';
    body.scrollTop = term ? 0 : previousPosition || 0;
    if (!term) previousPosition = null;
    body.querySelector('mark')?.scrollIntoView({ block: 'nearest' });
    syncContents();
  }
  select.onchange = () => choose(controls[select.selectedIndex].page);
  input.oninput = render;
  input.onkeydown = (event) => {
    if (event.key === 'Escape' && input.value) {
      event.preventDefault();
      input.value = '';
      render();
    }
  };
  render();
}

function start(catalog, metrics) {
  const {
    repository,
    news = [],
    papers,
    vocabularies,
    taxonomy: topicTree = {},
    taxonomy_html: taxonomyHtml = { tabs: {}, nodes: {} },
    curated_at,
    module_coverage,
  } = catalog;
  const byId = new Map(papers.map((p) => [p.id, p]));
  const nodes = query.nodeEntries(topicTree);
  const tabs = (topicTree.tabs || []).filter((tab) => tab.nodes.length);
  const parse = (text) => query.parse(text, vocabularies, papers);
  const identities = query.identity.index(papers);
  const topicsById = new Map(nodes.map((node) => [node.id, node]));

  const searchUI = createSearchUI(vocabularies.fields);
  const { columnWidths, compareWidths } = readColumnWidths();
  const library = {
    searchUI,
    byId,
    nodes,
    tabs,
    taxonomyHtml,
    papers,
    vocabularies,
    topicTree,
    topicsById,
    parse,
    curated_at,
    module_coverage,
  };
  const controls = createFieldControls(library);
  const { bindFieldHelp, facetCaption, facetDefinitions, facetFieldLabel, filterDefinitions } = controls;
  const siteUrl =
    location.protocol === 'file:' ? document.body.dataset.siteUrl : new URL('./', location.href).href;

  const trackEvent = startAnalytics();
  const selected = new Set();
  const displayKey = 'cwm-display';
  let displayParameterError = '';
  let display;
  let state;
  let applied;
  let draft = { text: '', errors: [] };
  let toastTimer, commandTimer, queryEditor, closeQueryHelp;
  let renderer, resultKey;

  function loadState() {
    const params = new URLSearchParams(location.search);
    displayParameterError = '';
    display = searchUI.defaultDisplay();
    try {
      const saved = JSON.parse(localStorage.getItem(displayKey));
      if (saved) display = searchUI.validateDisplay(saved);
    } catch {
      displayParameterError = 'Stored display preferences could not be loaded.';
    }
    for (const [param, kind] of Object.entries(searchUI.displayParams)) {
      if (!params.has(param)) continue;
      try {
        display = searchUI.validateDisplay({
          ...display,
          [kind]: params.get(param) ? params.get(param).split(',') : [],
        });
      } catch {
        displayParameterError = 'Unsupported display fields in this URL.';
      }
    }
    readView(params);
    const taxonomy = params.get('mode') === 'taxonomy' || params.has('tab');
    let requested;
    try {
      requested = searchUI.fromParams(params, vocabularies, papers);
    } catch (error) {
      requested = params.get('q') || [...params.entries()].map(([k, v]) => k + ':' + v).join(' ');
      displayParameterError = error.message;
    }
    const activeNode = taxonomy ? params.get('node') || '' : '';
    state = {
      view: params.get('layout') === 'table' ? 'table' : 'list',
      mode: taxonomy ? 'taxonomy' : 'paper-index',
      tab: tabs.some((tab) => tab.id === params.get('tab')) ? params.get('tab') : tabs[0]?.id || '',
      focusNode: activeNode,
    };
    if (state.focusNode) {
      const moved = topicsById.get(state.focusNode);
      if (moved) state.tab = moved.tab;
      else state.focusNode = '';
    }
    state.sort = query.sortOptions.some((o) => o.value === params.get('sort')) ? params.get('sort') : 'topic';
    if (!acceptQuery(requested, false)) applyResults(applied?.text || '', applied?.parsed || parse(''));
  }
  function saveDisplay() {
    try {
      localStorage.setItem(displayKey, JSON.stringify(display));
    } catch {}
  }
  let readingTimer, pendingReading;
  function readingUrl(tab, node) {
    const url = new URL(location.href);
    url.searchParams.set('tab', tab);
    if (node) url.searchParams.set('node', node);
    else url.searchParams.delete('node');
    return url;
  }
  function clearReadingUpdate() {
    clearTimeout(readingTimer);
    pendingReading = null;
  }
  function remember() {
    const url = pendingReading ? readingUrl(...pendingReading) : location.href;
    clearReadingUpdate();
    history.replaceState(
      { ...history.state, selected: [...selected], scroll: window.scrollY, width: innerWidth },
      '',
      url,
    );
  }
  function changeView(patch) {
    commitDraft();
    Object.assign(state, patch);
    if (patch.sort) applyResults(applied.text, applied.parsed);
    navigate({ scroll: !patch.view });
  }
  function editQuery(edit) {
    commitDraft();
    if (draft.errors.length) return toast('Correct the query before changing filters, or clear it.');
    const text = edit(applied.parsed);
    if (text !== undefined) commitCommand(text);
  }
  function currentSort(parsed = applied.parsed) {
    const members = query.membership(parsed.state, topicTree);
    return query.effectiveSort(state.sort, members);
  }
  function queryOptions(parsed = applied.parsed) {
    return { topicTree, sort: currentSort(parsed), papers };
  }
  function applyResults(text, parsed) {
    const result = query.select(papers, parsed, queryOptions(parsed));
    const ast = query.withoutTrack(parsed.ast);
    const pool =
      ast === parsed.ast ? result.papers : query.matchingPapers(papers, { ...parsed, ast }, { topicTree });
    renderSegments(pool, parsed.state.track);
    applied = { text, parsed, result, ids: new Set(result.papers.map((paper) => paper.id)) };
  }
  function render() {
    cancelTopicScroll();
    renderer = createViews({
      explanation: controls.explanation,
      ...library,
      identities,
      state: applied.parsed.state,
      queryTerms: applied.parsed.terms,
      view: state.view,
      sort: currentSort(),
      display,
      selected,
      columnWidths,
    });
    readingHeight = 0;
    const taxonomyMode = state.mode === 'taxonomy';
    $('#taxonomy-sidebar').hidden = !taxonomyMode;
    $('#taxonomy-content').hidden = !taxonomyMode;
    $('.command-toolbar').hidden = taxonomyMode;
    $('.command-results').hidden = taxonomyMode;
    $('.timeline').hidden = taxonomyMode;
    $('#index-heading').hidden = taxonomyMode;
    if (!taxonomyMode) {
      if (!$('#news').childElementCount) renderNews(news, byId);
      trending.refresh();
    }
    $('#news').hidden = taxonomyMode || !$('#news').childElementCount;
    $('#highlights').hidden = taxonomyMode || !$('#highlights').childElementCount;
    if (document.body.dataset.mode !== state.mode) document.body.dataset.mode = state.mode;
    document.querySelectorAll('.view-tabs a[data-mode-link]').forEach((anchor) => {
      if (state.mode === anchor.dataset.modeLink) anchor.setAttribute('aria-current', 'page');
      else anchor.removeAttribute('aria-current');
    });
    if (taxonomyMode) {
      // The article is static. Selection changes update its buttons in place.
      if (!headings) {
        renderTaxonomy(library, renderer);
        const sections = $('#taxonomy-content').querySelectorAll('.taxonomy-title,.taxonomy-node');
        headings = Array.from(sections, (el) => ({
          el,
          tab: el.closest('[data-chapter]').dataset.chapter,
          node: el.dataset.node || '',
          top: 0,
        }));
        for (const heading of headings) headingById.set(heading.el.id, heading);
      }
      syncTaxonomyToc();
    } else renderCommandResults(applied.result.papers);
    syncCompareTray();
    scheduleScrollSync();
  }
  async function copy(text, message = 'BibTeX copied.') {
    let fallback;
    try {
      if (navigator.clipboard && window.isSecureContext) await navigator.clipboard.writeText(text);
      else {
        fallback = document.createElement('textarea');
        fallback.value = text;
        (document.querySelector('dialog[open]') || document.body).append(fallback);
        fallback.select();
        if (!document.execCommand('copy')) throw new Error('copy');
      }
      toast(message);
      return true;
    } catch {
      toast('Copy unavailable. Select and copy the text manually.');
    } finally {
      fallback?.remove();
    }
  }
  function toast(message) {
    clearTimeout(toastTimer);
    (document.querySelector('dialog[open]') || document.body).append($('#toast'));
    $('#toast').textContent = message;
    $('#toast').hidden = false;
    toastTimer = setTimeout(() => {
      $('#toast').hidden = true;
    }, 3000);
  }
  async function copyCitation(paper) {
    if (await copy(queryExports.bibtex(paper))) trackEvent('bibtex_copy', { paper: paper.id });
  }
  let historyClosingDetail = false;
  function detail(id, fromHistory = false) {
    const paper = byId.get(id);
    if (!paper) return;
    const content = $('#detail-content');
    content.innerHTML = renderer.paperDetail(paper);
    const dialog = $('#detail-dialog');
    bindPaperReader(content);
    $('#copy-citation').onclick = () => copyCitation(paper);
    const url = pendingReading ? readingUrl(...pendingReading) : new URL(location.href);
    if (url.searchParams.get('paper') !== id) {
      if (!fromHistory) remember();
      url.searchParams.set('paper', id);
      history[fromHistory ? 'replaceState' : 'pushState'](
        { ...history.state, ...(!fromHistory ? { detailEntry: true } : {}) },
        '',
        url,
      );
    }
    trackEvent('paper_open', { paper: paper.id });
    if (!dialog.open) openDialog(dialog);
    dialog.scrollTop = 0;
    content.querySelector('.reader-body').onscroll();
  }
  function compare() {
    const items = [...selected].map((id) => byId.get(id));
    if (items.length < 2) {
      if ($('#compare-dialog').open) $('#compare-dialog').close();
      return;
    }
    const previous = $('#compare-dialog').open && $('.cmp-scroll');
    const left = previous && previous.scrollLeft;
    const top = previous && previous.scrollTop;
    $('#compare-content').innerHTML = renderer.comparison(
      items,
      display.compareFields,
      $('#compare-differences').checked,
      compareWidths,
      collapsedCompare,
      $('#compare-hide-empty').checked,
    );
    const groups = [...document.querySelectorAll('#compare-content [data-compare-collapse]')];
    const toggle = $('#compare-groups');
    toggle.hidden = !groups.length;
    toggle.textContent = groups.some((group) => group.getAttribute('aria-expanded') === 'true') ? 'Collapse all' : 'Expand all';
    if (previous) $('.cmp-scroll').scrollTo(left, top);
    $('#compare-auto-widths').hidden = !['_label', ...selected].some((key) => compareWidths[key]);
    if (!$('#compare-dialog').open) {
      openDialog($('#compare-dialog'));
      trackEvent('compare_open', { count: items.length });
    }
    replaceView();
  }

  function syncCommandControls() {
    $('#search-clear').hidden = !queryEditor.text();
    const active = applied.parsed.tokens;
    $('#filter-count').textContent = String(active.length + draft.errors.length);
    $('#filter-count').hidden = !active.length && !draft.errors.length;
    $('#filter-open').classList.toggle('has-filters', active.length > 0);
    document
      .querySelectorAll('[data-view]')
      .forEach((button) => button.setAttribute('aria-pressed', String(button.dataset.view === state.view)));
    const table = state.view === 'table';
    const customize = $('#customize-open');
    const label = table ? 'Customize columns' : 'Customize tags';
    customize.querySelector('.toolbar-label').textContent = label;
    customize.setAttribute('aria-label', label);
    customize.title = label;
    $('#column-status').hidden = !table;
    $('#column-count').textContent = countLabel(display.fields.length + 1, 'columns');
    $('#reset-columns').hidden = display.fields.join(',') === searchUI.tableDefaults.join(',') && !Object.keys(columnWidths).length;
    if (document.body.dataset.layout !== state.view) document.body.dataset.layout = state.view;
    const sort = $('#result-sort');
    sort.querySelector('[value="topic"]').hidden = !query.membership(applied.parsed.state, topicTree);
    sort.value = currentSort();
  }
  // Everything that shapes the view lives in the URL; defaults are omitted.
  function viewParams(params) {
    const value = state.mode === 'taxonomy' ? '' : trending.trendParam();
    if (value) params.set('trend', value);
    else params.delete('trend');
    const comparing = selected.size > 1 && $('#compare-dialog')?.open;
    if (comparing) params.set('compare', [...selected].join(','));
    else params.delete('compare');
    const previous = new URLSearchParams(location.search);
    const defaults = searchUI.defaultDisplay();
    for (const [param, kind] of Object.entries(searchUI.displayParams)) {
      if (state.mode === 'taxonomy' && kind !== 'compareFields') continue;
      const value = display[kind].join(',');
      if (previous.has(param) || value !== defaults[kind].join(',')) params.set(param, value);
      else params.delete(param);
    }
    for (const key of ['select', 'widths', 'cwidths', 'density', 'mode']) params.delete(key);
    return params;
  }
  function replaceView() {
    const url = new URL(location.href);
    viewParams(url.searchParams);
    history.replaceState(history.state, '', url);
  }
  function readView(params) {
    trending.applyTrendParam(params.get('trend') || '');
    const compare = params.get('compare');
    let ids = (compare && compare !== '1' ? compare : params.get('select') || '').split(',');
    if (!params.has('select') && !params.has('compare')) {
      try {
        ids = JSON.parse(sessionStorage.getItem('cwm-selection') || '[]');
      } catch {}
    }
    const previous = new Set(selected);
    selected.clear();
    if (Array.isArray(ids)) for (const id of ids) if (byId.has(id)) selected.add(id);
    for (const id of new Set([...previous, ...selected])) {
      if (previous.has(id) !== selected.has(id)) syncSelection(id);
    }
  }
  let searchTimer;
  function commitDraft() {
    if (queryEditor.composing() || queryEditor.text() === draft.text) return;
    commitCommand(queryEditor.text());
    if (!draft.errors.length && draft.text.trim()) {
      const results = applied.result.papers.length;
      searchTimer = setTimeout(() => trackEvent('search', { results }), 1000);
    }
  }
  function acceptQuery(text, recordHistory = true) {
    clearTimeout(commandTimer);
    clearTimeout(searchTimer);
    queryEditor.setText(text, recordHistory);
    const parsed = parse(text);
    draft = { text, errors: parsed.errors };
    try {
      if (!draft.errors.length) applyResults(text, parsed);
      queryEditor.diagnostics(parsed.diagnostics || []);
    } catch (error) {
      draft.errors = [error.message];
      queryEditor.diagnostics([{ start: 0, end: text.length, message: error.message }]);
    }
    return !draft.errors.length;
  }
  function queryStatus(notice = '') {
    const status = $('#query-status');
    status.classList.toggle('has-errors', Boolean(draft.errors.length));
    status.textContent = draft.errors.length
      ? draft.errors.join(' ') + ' Showing last valid results.'
      : displayParameterError || notice;
  }
  function commitCommand(text, options) {
    if (!acceptQuery(text)) {
      syncCommandControls();
      queryStatus();
      return;
    }
    displayParameterError = '';
    navigate(options);
  }
  function navigate({ push = true, scroll = true, returning = false } = {}) {
    const params = new URLSearchParams();
    // Only shareable, non-default state goes into the URL; a tab implies the Taxonomy view.
    if (state.mode === 'taxonomy') {
      params.set('tab', state.tab);
      if (state.focusNode) params.set('node', state.focusNode);
    } else {
      if (applied.text.trim()) params.set('q', applied.text.trim());
      if (
        state.sort !== 'topic' &&
        (state.sort !== 'newest' || query.membership(applied.parsed.state, topicTree))
      )
        params.set('sort', state.sort);
      if (state.view === 'table') params.set('layout', 'table');
    }
    viewParams(params);
    const next = location.pathname + (params.size ? '?' + params : '');
    if (next !== location.pathname + location.search + location.hash) {
      const previousDepth = history.state?.returnDepth || 0;
      remember();
      const returnDepth = returning
        ? 1
        : state.mode === 'paper-index' && previousDepth
          ? previousDepth + (push ? 1 : 0)
          : 0;
      history[push ? 'pushState' : 'replaceState']({ selected: [...selected], returnDepth }, '', next);
    }
    syncCommandControls();
    render();
    // After a change, bring the start of the results back into view only when the reader
    // had scrolled past it; never jump up to the page header.
    if (state.mode === 'taxonomy') {
      if (scroll) scrollToTopic();
      return true;
    }
    const anchor = $('#index-heading');
    if (scroll && window.scrollY) {
      const top = anchor.getBoundingClientRect().top + window.scrollY;
      if (window.scrollY > top) window.scrollTo({ top, behavior: 'instant' });
    }
    return true;
  }
  // Measure only the three candidate tags and the expansion button per card.
  // Batch DOM writes and reads so the whole list fits in one layout pass.
  let tagFitFrame = 0;
  function scheduleTagFit() {
    if (!tagFitFrame)
      tagFitFrame = requestAnimationFrame(() => {
        tagFitFrame = 0;
        fitCardTags();
      });
  }
  // Preserve measured heights for timeline jumps while skipping offscreen cards
  // during modal focus changes. Remeasure after wrapping or font changes.
  function deferPaperCards(container) {
    const cards = [...container.querySelectorAll('.paper-card')];
    if (cards.length < 30) return;
    // contain-intrinsic-height reserves the content box, excluding padding and borders.
    const heights = cards.map((card) => {
      const style = getComputedStyle(card);
      const edges = [style.paddingTop, style.paddingBottom, style.borderTopWidth, style.borderBottomWidth];
      return card.getBoundingClientRect().height - edges.reduce((sum, edge) => sum + parseFloat(edge), 0);
    });
    cards.forEach((card, i) => {
      card.style.containIntrinsicHeight = `auto ${heights[i]}px`;
    });
    container.classList.add('defer-cards');
  }
  function fitCardTags() {
    if (state.mode === 'taxonomy') return;
    const container = $('#paper-list');
    container.classList.remove('defer-cards');
    const groups = [...document.querySelectorAll('#paper-list .card-tags:not([data-expanded=true])')].map(
      (group) => ({
        group,
        tags: [...group.querySelectorAll('.card-tag')],
        more: group.querySelector('.tag-more'),
      }),
    );
    for (const { tags, more } of groups) {
      tags.forEach((tag, i) => {
        if (tag.hidden !== i >= 3) tag.hidden = i >= 3;
      });
      const hidden = tags.length <= 3,
        label = '+' + Math.max(1, tags.length - 3);
      if (more.hidden !== hidden) more.hidden = hidden;
      if (more.textContent !== label) more.textContent = label;
    }
    // The normal layout already fits most cards. Measure individual chips only on overflow.
    const overflowing = groups.filter(({ group }) => group.scrollWidth > group.clientWidth);
    for (const { tags, more } of overflowing) {
      more.hidden = false;
      more.textContent = '+' + tags.length;
    }
    const sizes = overflowing.map(({ group, tags, more }) => ({
      width: group.clientWidth,
      widths: tags.slice(0, 3).map((tag) => tag.getBoundingClientRect().width),
      reserve: more.getBoundingClientRect().width,
      gap: parseFloat(getComputedStyle(group).columnGap) || 0,
    }));
    overflowing.forEach(({ tags, more }, i) => {
      const { width, widths, reserve, gap } = sizes[i];
      let visible = Math.min(tags.length, 3);
      const total = (n) => widths.slice(0, n).reduce((sum, w) => sum + w, 0) + Math.max(0, n - 1) * gap;
      if (tags.length > 3 || total(visible) > width)
        while (visible > 0 && total(visible) + reserve + gap > width) visible--;
      tags.forEach((tag, i) => (tag.hidden = i >= visible));
      more.hidden = visible === tags.length;
      more.textContent = '+' + (tags.length - visible);
    });
    deferPaperCards(container);
  }
  let tableScrollObserver;
  function connectTableScroll(previousLeft) {
    tableScrollObserver?.disconnect();
    const scroller = $('.research-table-scroll'),
      rail = $('.research-table-xscroll');
    if (!scroller || !rail) return;
    function syncRail() {
      rail.value = scroller.scrollLeft;
      rail.setAttribute(
        'aria-valuetext',
        Math.round((scroller.scrollLeft / Math.max(1, Number(rail.max))) * 100) + '% across table',
      );
    }
    function updateRail() {
      const width = scroller.clientWidth,
        max = scroller.scrollWidth - width;
      rail.hidden = max <= 1;
      if (rail.hidden) return;
      rail.max = max;
      rail.style.width = width + 'px';
      rail.style.setProperty(
        '--scroll-thumb-width',
        Math.max(24, (width * width) / scroller.scrollWidth) + 'px',
      );
      syncRail();
    }
    rail.addEventListener('input', () => {
      scroller.scrollLeft = Number(rail.value);
    });
    let left = scroller.scrollLeft, top = scroller.scrollTop;
    scroller.addEventListener('scroll', () => {
      if (left !== scroller.scrollLeft) syncRail();
      if (top !== scroller.scrollTop) scheduleScrollSync();
      left = scroller.scrollLeft;
      top = scroller.scrollTop;
    });
    tableScrollObserver = new ResizeObserver(updateRail);
    tableScrollObserver.observe(scroller);
    tableScrollObserver.observe(scroller.querySelector('table'));
    scroller.scrollLeft = previousLeft;
    updateRail();
  }
  function revealTableColumn(field) {
    const scroller = $('.research-table-scroll'),
      header = scroller?.querySelector(`th[data-field="${CSS.escape(field)}"]`);
    if (!header) return;
    const rect = header.getBoundingClientRect(),
      left = scroller.querySelector('thead th').getBoundingClientRect().right;
    const right = scroller.getBoundingClientRect().left + scroller.clientWidth;
    if (rect.left < left || rect.right > right) {
      const shift = rect.width > right - left || rect.left < left ? rect.left - left : rect.right - right;
      scroller.scrollLeft += shift;
      const rail = $('.research-table-xscroll');
      if (rail && !rail.hidden) rail.value = scroller.scrollLeft;
    }
  }
  function countLabel(count, plural) {
    return count.toLocaleString() + ' ' + (count === 1 ? plural.slice(0, -1) : plural);
  }
  let lastCount;
  function updateCount(count) {
    const label = $('#result-count');
    const filtered = Boolean(applied.text.trim());
    label.classList.toggle('sr-only', !filtered);
    if (count === lastCount) return;
    label.textContent = countLabel(count, 'papers');
    if (lastCount !== undefined && !reducedMotion.matches) {
      const target = filtered ? label : $('#type-segments [data-segment="all"] strong');
      target?.classList.add('count-changed');
    }
    lastCount = count;
  }
  function renderCommandResults(items) {
    $('#results-agent').textContent = `Copy list (${items.length})`;
    updateCount(items.length);
    const sort = currentSort();
    queryStatus(query.sortNotice(papers, items, sort));
    if (document.body.dataset.density !== display.density) document.body.dataset.density = display.density;
    $('#filter-done').textContent = 'Show ' + countLabel(items.length, 'papers');
    $('#active-filters').innerHTML = applied.parsed.tokens
      .map((token, index) => {
        const { choices, remainder } = query.facetDraft(token.ast, facetDefinitions);
        if (remainder || !choices.size || (choices.size === 1 && choices.has('track.primary'))) return '';
        const labels = [...choices].map(([path, choice]) => {
          const field = facetDefinitions.get(path);
          const values = [...choice.values].map((value) => facetCaption(field, value));
          if (choice.min !== undefined || choice.max !== undefined)
            values.push([choice.min ?? 'Any', choice.max ?? 'Any'].join(' – '));
          return facetFieldLabel(field) + ' · ' + values.join(' / ');
        });
        const label = labels.join(' · ');
        return `<button data-home-remove="${index}" title="${esc(token.raw)}" aria-label="Remove ${esc(label)}">${esc(label)} <span aria-hidden="true">&times;</span></button>`;
      })
      .join('');
    const node = nodes.find(
      (n) => n.id === applied.parsed.state.node || n.id === applied.parsed.state.node_direct,
    );
    $('#result-context').hidden = !node;
    $('#result-context').innerHTML = node
      ? `<div><h2>${esc(node.title)}</h2><p>${applied.parsed.state.node_direct !== 'all' ? 'Direct members' : 'Includes descendants'}</p></div><button data-return-node="${esc(node.id)}">Taxonomy ↗</button>`
      : '';
    // History navigation through paper details leaves the underlying results intact.
    const key = JSON.stringify([applied.text, sort, state.view, display.tags, display.fields, display.density]);
    if (resultKey === key) return;
    const previousLeft = $('.research-table-scroll')?.scrollLeft || 0;
    const { html, groups } = renderer.results(items, sort);
    $('#paper-list').classList.remove('defer-cards');
    $('#paper-list').innerHTML = html;
    connectTableScroll(previousLeft);
    scheduleTagFit();
    timeline.render(groups, sort);
    resultKey = key;
  }
  // Type counts keep the other active conditions, like status counts in a task queue.
  // Primary tracks partition the catalog, so the counts add up to All.
  function renderSegments(pool, current = 'all') {
    const ids = Object.keys(vocabularies.vocabularies?.track?.values || {});
    const trackCounts = new Map();
    for (const paper of pool) {
      const track = paper.track?.primary || 'missing';
      trackCounts.set(track, (trackCounts.get(track) || 0) + 1);
    }
    const count = (id) => trackCounts.get(id) || 0;
    const kinds = [
      ['all', 'All', pool.length],
      ...ids.map((id) => [id, vocabularies.vocabularies.track.values[id], count(id)]),
      ['missing', 'Unclassified', count('missing')],
    ];
    $('#type-segments').innerHTML = kinds
      .filter(([id, , n]) => n || id === current)
      .map(
        ([id, label, n]) =>
          `<button type="button" data-segment="${id}" aria-pressed="${current === id}"${id !== 'all' && id !== 'missing' ? ` data-track="${id}"` : ''}><strong>${n}</strong> ${esc(label)}</button>`,
      )
      .join('');
  }

  const collapsedCompare = new Set();
  function changeSelection(id) {
    if (!id) selected.clear();
    else if (!selected.delete(id)) selected.add(id);
    syncSelection(id);
    syncCompareTray();
    remember();
    if ($('#compare-dialog').open) compare();
    else if (new URLSearchParams(location.search).has('select')) replaceView();
  }
  function syncSelection(id) {
    const selector = id
      ? '.compare-toggle[data-compare="' + CSS.escape(id) + '"]'
      : '.compare-toggle[aria-pressed=true]';
    document
      .querySelectorAll(selector)
      .forEach((button) => button.setAttribute('aria-pressed', String(selected.has(id))));
  }
  function syncCompareTray() {
    try {
      sessionStorage.setItem('cwm-selection', JSON.stringify([...selected]));
    } catch {}
    $('#compare-tray').hidden = selected.size === 0;
    const back = $('#back-to-top');
    if (back.classList.contains('above-tray') !== (selected.size > 0)) {
      back.classList.toggle('above-tray', selected.size > 0);
      if (narrowScreen.matches) back.hidden = true;
    }
    $('#compare-chips').innerHTML =
      [...selected]
        .map((id) => {
          const p = byId.get(id);
          const outside = state.mode !== 'taxonomy' && !applied.ids.has(id);
          return `<span class="compare-chip${outside ? ' outside' : ''}" title="${esc(query.identity.preferredTitle(p))}${outside ? ' · not in current results' : ''}">${esc(p.short_title)}<button type="button" data-compare="${esc(id)}" aria-label="Remove ${esc(p.short_title)} from comparison">×</button></span>`;
        })
        .join('') + `<span class="compare-count">${selected.size}</span>`;
    $('#compare-open').disabled = selected.size < 2;
  }

  const resultRows = () => $('#paper-list').querySelectorAll('[data-paper]');
  let distributionFrame = 0;
  function scheduleScrollSync() {
    if (!distributionFrame)
      distributionFrame = requestAnimationFrame(() => {
        distributionFrame = 0;
        if (state.mode === 'taxonomy') updateTaxonomyToc();
        else timeline.update();
      });
  }
  function syncTaxonomyToc(animate = false) {
    const tree = $('#taxonomy-tree');
    const previous = tree.querySelector('[aria-current=page]');
    const chapter = tree.querySelector(`[data-taxonomy-tab="${CSS.escape(state.tab)}"]`);
    tree.classList.toggle('switching', animate);
    if (previous !== chapter) {
      if (previous) {
        previous.setAttribute('aria-current', 'false');
        previous.setAttribute('aria-expanded', 'false');
        previous.nextElementSibling.inert = true;
      }
      if (chapter) {
        chapter.setAttribute('aria-current', 'page');
        chapter.setAttribute('aria-expanded', 'true');
        chapter.nextElementSibling.inert = false;
      }
    }
    const oldNode = tree.querySelector('[aria-current=location]');
    const node = state.focusNode && tree.querySelector(`[data-taxonomy-node="${CSS.escape(state.focusNode)}"]`);
    if (oldNode !== node) {
      oldNode?.setAttribute('aria-current', 'false');
      if (node) node.setAttribute('aria-current', 'location');
    }
    $('#taxonomy-mobile').value = state.focusNode || 'tab:' + state.tab;
    alignContents();
  }
  function alignContents() {
    const tree = $('#taxonomy-tree');
    if (!tree.offsetWidth) return;
    const chapter = tree.querySelector('[aria-current=page]');
    if (!chapter) return;
    const fold = chapter.nextElementSibling;
    const node = fold.querySelector('[aria-current=location]');
    const marker = fold.querySelector('.toc-marker');
    const box = tree.parentElement;
    const current = node || chapter;
    const delta = current.getBoundingClientRect().top - box.getBoundingClientRect().top;
    const height = current.offsetHeight;
    const excess = delta + height - box.clientHeight;
    if (node) {
      const x = node.closest('.tree-children')?.offsetLeft ?? 2;
      marker.style.transform = `translate(${x}px,${node.offsetTop + 4}px) scaleY(${height - 8})`;
    }
    marker.hidden = !node;
    // Recheck the final position on transitionend after an explicit chapter click.
    if (
      tree.classList.contains('switching') &&
      fold.getAnimations().some((a) => a.transitionProperty === 'grid-template-rows')
    ) return;
    if (delta < 0 || excess > 0) {
      box.scrollBy({ top: delta < 0 ? delta - 8 : excess + 8, behavior: 'instant' });
    }
  }
  const topicThreshold = 110;
  const headingById = new Map();
  let headings, pendingTopic;
  let topicFrame = 0;
  let readingHeight = 0;
  // Section boundaries change with text wrapping, not with the scroll offset.
  function measureArticle() {
    if (state.mode !== 'taxonomy' || !headings?.length) return;
    const y = window.scrollY;
    for (const heading of headings) heading.top = y + heading.el.getBoundingClientRect().top;
    readingHeight = document.documentElement.scrollHeight;
  }
  function cancelTopicScroll() {
    cancelAnimationFrame(topicFrame);
    topicFrame = 0;
    pendingTopic = null;
  }
  function currentTopicId() {
    return state.focusNode ? 'node-' + state.focusNode : 'chapter-' + state.tab;
  }
  function scrollToTopic(fromToc = false) {
    cancelTopicScroll();
    const target = document.getElementById(currentTopicId());
    if (!target) return;
    if (fromToc && $('#taxonomy-mobile').getClientRects().length) {
      // A pending viewport resize can restore the old scroll anchor after selection.
      // Re-align once before letting scroll tracking update the URL again.
      target.scrollIntoView({ block: 'start', behavior: 'instant' });
      topicFrame = requestAnimationFrame(() => scrollToTopic());
      return;
    }
    // Text reflow above a deep link can move it by several lines on first load.
    target.scrollIntoView({ block: 'start', behavior: 'instant' });
    if (document.fonts.status === 'loading') {
      const landing = { y: window.scrollY };
      pendingTopic = landing;
      document.fonts.ready.then(() => {
        if (pendingTopic !== landing) return;
        pendingTopic = null;
        if (target.isConnected && state.mode === 'taxonomy')
          target.scrollIntoView({ block: 'start', behavior: 'instant' });
        scheduleScrollSync();
      });
    }
  }
  function setReadingPosition(tab, node, push) {
    if (tab === state.tab && node === state.focusNode) return;
    state.tab = tab;
    state.focusNode = node;
    syncTaxonomyToc(push);
    if (push) {
      remember();
      history.pushState({ selected: [...selected] }, '', readingUrl(tab, node));
      return;
    }
    // WebKit rate-limits history writes. Track every heading but save only
    // the final position of a burst, or flush it before explicit navigation.
    clearTimeout(readingTimer);
    pendingReading = [tab, node];
    readingTimer = setTimeout(() => {
      pendingReading = null;
      history.replaceState(history.state, '', readingUrl(tab, node));
    }, 200);
  }
  function goToTopic(tab, node = '') {
    if (topicsById.has(node)) trackEvent('taxonomy_open', { node });
    if (state.mode !== 'taxonomy') {
      changeView({ mode: 'taxonomy', tab, focusNode: node });
      return;
    }
    setReadingPosition(tab, node, true);
    scrollToTopic(true);
  }
  function updateTaxonomyToc() {
    if (state.mode !== 'taxonomy' || !tabs.length || topicFrame || $('#detail-dialog').open) return;
    // Ignore our own landing, but let the reader take over while fonts are loading.
    if (pendingTopic?.y === window.scrollY) return;
    pendingTopic = null;
    if (!readingHeight) measureArticle();
    const y = window.scrollY;
    // Keep the active heading through small reversals around the reading line.
    const active = headingById.get(currentTopicId());
    const threshold = y + topicThreshold;
    let current = sectionAt(headings, threshold + (active?.top > threshold ? 12 : -12), (heading) => heading.top);
    if (y + innerHeight >= readingHeight - 2)
      current = active?.node && active.top >= y ? active : headings.at(-1);
    setReadingPosition(current.tab, current.node, false);
  }
  function switchView(view) {
    if (view === state.view) return;
    // Both layouts use the same record order.
    const edge = ($('.research-table thead th') || $('.command-toolbar')).getBoundingClientRect().bottom;
    const index =
      $('#paper-list').getBoundingClientRect().top <= edge + 12
        ? Array.from(resultRows()).findIndex((row) => row.getBoundingClientRect().bottom > edge + 10)
        : -1;
    changeView({ view });
    revealView($('#paper-list'));
    if (index >= 0) {
      const row = resultRows()[index];
      if (row) scrollToResult(row);
    }
  }
  function initializeControls() {
    for (const type of ['animationend', 'animationcancel']) {
      $('.command-toolbar').addEventListener(type, (event) => {
        if (event.animationName === 'count-change') event.target.classList.remove('count-changed');
      });
    }
    if (repository) {
      for (const link of document.querySelectorAll('#github-link, #github-home-link'))
        link.href = 'https://github.com/' + repository;
    }
    $('#result-sort').onchange = (event) => changeView({ sort: event.target.value });
    $('#result-sort').innerHTML = query.sortOptions
      .map(
        (s) =>
          `<option value="${esc(s.value)}"${s.value === 'topic' ? ' hidden' : ''}>${esc(s.label)}</option>`,
      )
      .join('');
  }

  let exampleCache;
  function paperExamples() {
    return (exampleCache ??= searchUI.queryExamples
      .map((example) => {
        const parsed = parse(example.query);
        const count = parsed.errors.length
          ? 0
          : query.select(papers, parsed, { topicTree, papers }).papers.length;
        return { ...example, count };
      })
      .filter((example) => example.count));
  }
  function bindSearch() {
    const help = $('#query-help'),
      trigger = $('#syntax-open'),
      row = $('.command-query-row');
    closeQueryHelp = (focus = false) => {
      if (help.hidden) return false;
      help.hidden = true;
      trigger.setAttribute('aria-expanded', 'false');
      if (focus) trigger.focus();
      return true;
    };
    function hideSuggestions() {
      queryEditor.hideSuggestions();
      closeQueryHelp();
    }
    function schedule() {
      clearTimeout(searchTimer);
      clearTimeout(commandTimer);
      $('#search-clear').hidden = !queryEditor.text();
      closeQueryHelp();
      commandTimer = setTimeout(commitDraft, 150);
    }
    queryEditor = createEditor($('#query-editor'), {
      expression: query.expression,
      vocabularies,
      definitions: filterDefinitions,
      isStructured: query.structured,
      onChange: schedule,
      onCommit: commitDraft,
      onComplete: () => closeQueryHelp(),
      onComposition: (active) => {
        if (active) {
          clearTimeout(commandTimer);
          clearTimeout(searchTimer);
        } else schedule();
      },
      onEscape: () => {
        if (!closeQueryHelp(true)) {
          commitCommand('');
          queryEditor.focus();
        }
      },
    });
    function positionHelp() {
      if (help.hidden) return;
      const rect = row.getBoundingClientRect();
      const below = window.innerHeight - rect.bottom - 16,
        above = rect.top - 16;
      const flip = below < 320 && above > below;
      help.classList.toggle('above', flip);
      help.style.maxHeight = Math.max(80, Math.min(480, flip ? above : below)) + 'px';
    }
    trigger.onclick = () => {
      if (closeQueryHelp()) return;
      queryEditor.hideSuggestions();
      const renderExample = (example) =>
        `<button type="button" data-query-example="${esc(example.query)}"><strong>${esc(example.title)}<span>${example.count ?? ''}</span></strong><code>${esc(example.query || 'All results')}</code></button>`;
      const examples = paperExamples();
      const section = (title, rows) => rows.length ? `<h3>${title}</h3>${rows.map(renderExample).join('')}` : '';
      const advanced = (example) => example.query.includes(' for ');
      $('#query-examples').innerHTML =
        section('Common filters', examples.filter((ex) => !advanced(ex))) +
        section('Advanced expressions', examples.filter(advanced));
      let saved = null;
      try {
        saved = searchUI.validateSearchPreset(
          JSON.parse(localStorage.getItem('cwm-search-preset')),
          vocabularies,
          papers,
        );
      } catch {}
      $('#query-saved').hidden = !saved;
      $('#query-saved').innerHTML = saved ? renderExample({ title: 'Saved query', query: saved.query }) : '';
      help.hidden = false;
      trigger.setAttribute('aria-expanded', 'true');
      positionHelp();
      ($('#query-examples button') || $('#query-browse')).focus({ preventScroll: true });
    };
    help.onclick = (event) => {
      const button = event.target.closest('[data-query-example]');
      if (!button) return;
      closeQueryHelp();
      commitCommand(button.dataset.queryExample, { scroll: false });
      queryEditor.focus();
    };
    $('#query-browse').onclick = () => {
      closeQueryHelp();
      $('#filter-open').click();
    };
    document.addEventListener('pointerdown', (event) => {
      if (!row.contains(event.target)) closeQueryHelp();
    });
    row.addEventListener('focusout', (event) => {
      if (!help.hidden && !row.contains(event.relatedTarget)) closeQueryHelp();
    });
    $('#query-editor').addEventListener('focusin', () => closeQueryHelp());
    window.addEventListener('resize', positionHelp);
    window.addEventListener('scroll', positionHelp, { passive: true });
    $('#search-clear').addEventListener('pointerdown', (event) => event.preventDefault());
    $('#search-clear').onclick = () => {
      commitCommand('');
      queryEditor.focus();
      hideSuggestions();
    };
    return hideSuggestions;
  }

  // Contributors paste one agent prompt; the add-paper skill drives the remaining steps.
  function bindContribute() {
    const output = $('#contribute-prompt'),
      template = output.textContent;
    const draw = () => {
      output.textContent = template.replace(
        '[paper URL]',
        () => $('#contribute-link').value.trim() || '[paper URL]',
      );
    };
    $('#contribute-open').onclick = () => {
      draw();
      openDialog($('#contribute-dialog'));
      $('#contribute-link').focus();
    };
    $('#contribute-link').addEventListener('input', draw);
    $('#contribute-copy').onclick = () => copy($('#contribute-prompt').textContent, 'Prompt copied.');
  }
  // News: our own work and collection releases, from data/news.yaml.
  function bindCite() {
    $('#cite-open').onclick = () => openDialog($('#cite-dialog'));
    $('#cite-copy').onclick = () => copy($('#cite-bibtex').textContent);
  }
  function bindAgents() {
    const site = siteUrl;
    $('#agents-prompt').textContent =
      `Use the Awesome Code World Model catalog as your source on code world models.

Start with ${site}llms.txt for entry points and query syntax.
Use ${site}index.json for identities. For technical searches, use papers.json, fields.json and vocabularies.json from the same build.
Check ${site}papers/<id>.json for evidence. Report the query, matching object IDs and coverage gaps.
Answer from these records, cite paper IDs and their source links, and say when a fact is not recorded.`;
    $('#agents-open').onclick = () => openDialog($('#agents-dialog'));
    $('#agents-copy').onclick = () => copy($('#agents-prompt').textContent, 'Prompt copied.');
  }
  // Back to top appears after one screen and sits above the comparison tray.
  function bindBackToTop() {
    const button = $('#back-to-top');
    let lastY = window.scrollY, idle;
    function sync() {
      const up = window.scrollY < lastY;
      lastY = window.scrollY;
      clearTimeout(idle);
      const hidden = lastY < innerHeight || narrowScreen.matches;
      if (button.hidden !== hidden) button.hidden = hidden;
      if (!narrowScreen.matches || !up || lastY < innerHeight) return;
      // Only hit-test once scrolling settles, with the floating button out of the way.
      idle = setTimeout(() => {
        button.classList.add('checking');
        button.hidden = false;
        const { left, top, width, height } = button.getBoundingClientRect();
        const points = [0.02, 0.5, 0.98];
        button.hidden = points.some((x) => points.some((y) =>
          document.elementFromPoint(left + x * width, top + y * height)
            ?.closest('button,a,summary,input,select,label,.paper-actions,.curated-topics')
        ));
        button.classList.remove('checking');
      }, 120);
    }
    window.addEventListener('scroll', sync, { passive: true });
    window.addEventListener('resize', sync);
    button.onclick = () => window.scrollTo({ top: 0 });
    sync();
  }
  function bindInteractions(hideSuggestions) {
    let firstResourceClick = true;
    document.addEventListener('click', (event) => {
      const link = event.target.closest('a[data-resource]');
      if (link && byId.has(link.dataset.resourcePaper)) {
        trackEvent('resource_click', {
          paper: link.dataset.resourcePaper,
          kind: link.dataset.resource,
          first: firstResourceClick,
        });
        firstResourceClick = false;
      }
      if (event.target.closest('#highlights button'))
        trackEvent('trending_interaction');
    }, true);
    $('#detail-dialog').addEventListener('close', () => {
      if (historyClosingDetail) {
        historyClosingDetail = false;
        return;
      }
      const url = new URL(location.href);
      if (!url.searchParams.has('paper')) return;
      if (history.state?.detailEntry) {
        history.back();
        return;
      }
      url.searchParams.delete('paper');
      history.replaceState(history.state, '', url);
    });
    // Follow layout shifts without intercepting native scrolling or trackpad inertia.
    const articleResize = new ResizeObserver(() => {
      measureArticle();
      updateTaxonomyToc();
    });
    articleResize.observe($('#taxonomy-content'));
    articleResize.observe(document.body);
    $('#taxonomy-tree').addEventListener('transitionend', (event) => {
      if (event.propertyName === 'grid-template-rows') alignContents();
    });
    $('#taxonomy-mobile').onchange = (event) => {
      const value = event.target.value;
      if (value.startsWith('tab:')) goToTopic(value.slice(4));
      else {
        const n = topicsById.get(value);
        goToTopic(n?.tab || state.tab, value);
      }
    };
    $('#compare-open').onclick = compare;
    $('#compare-groups').onclick = () => {
      const groups = [...document.querySelectorAll('#compare-content [data-compare-collapse]')];
      const collapse = groups.some((group) => group.getAttribute('aria-expanded') === 'true');
      for (const button of groups) {
        const key = button.dataset.compareCollapse;
        if (collapse) collapsedCompare.add(key);
        else collapsedCompare.delete(key);
      }
      compare();
      $('.cmp-scroll').scrollTop = 0;
    };
    $('#compare-clear').onclick = () => changeSelection();
    $('#compare-differences').onchange = compare;
    $('#compare-hide-empty').onchange = compare;
    const agentText = (items) =>
      queryExports.agentContext(items, { vocabularies, topicTree, siteUrl, curatedAt: curated_at });
    const copyComparison = () => {
      const items = [...selected].map((id) => byId.get(id));
      copy(agentText(items), `Comparison copied.`);
    };
    $('#compare-agent').onclick = copyComparison;
    $('#compare-agent-dialog').onclick = copyComparison;
    $('#results-agent').onclick = () => {
      const items = applied.result.papers;
      copy(
        queryExports.agentList(items, {
          vocabularies,
          siteUrl,
          curatedAt: curated_at,
          query: applied.text.trim(),
        }),
        'List copied.',
      );
    };
    $('#compare-dialog').addEventListener('close', replaceView);
    document.addEventListener('click', (event) => {
      const button = event.target.closest('button, a[data-detail], a[data-goto-node]');
      if (!button) return;
      if (button.matches('a')) {
        if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button !== 0) return;
        event.preventDefault();
      }
      if (button.hasAttribute('data-tag-query')) {
        editQuery(({ ast }) => {
          const clause = button.dataset.tagQuery;
          if (query.topClauses(ast).some((node) => query.expression.print(node) === clause)) return;
          return ast ? '(' + query.expression.print(ast) + ') and (' + clause + ')' : clause;
        });
        queryEditor.focus();
        hideSuggestions();
      } else if (button.hasAttribute('data-expand-tags')) {
        const group = button.closest('.card-tags'),
          open = group.dataset.expanded !== 'true';
        group.dataset.expanded = String(open);
        button.setAttribute('aria-expanded', String(open));
        button.setAttribute(
          'aria-label',
          open ? 'Show fewer tags' : 'Show all ' + group.querySelectorAll('.card-tag').length + ' tags',
        );
        if (open) {
          group.querySelectorAll('.card-tag').forEach((tag) => (tag.hidden = false));
          button.textContent = '−';
        } else fitCardTags();
      } else if (button.hasAttribute('data-sort')) {
        const field = button.closest('th').dataset.field;
        changeView({ sort: button.dataset.sort });
        document.querySelector(`th[data-field="${CSS.escape(field)}"] .column-sort`)?.focus({ preventScroll: true });
      } else if (button.hasAttribute('data-view')) switchView(button.dataset.view);
      else if (button.hasAttribute('data-node-members')) {
        Object.assign(state, { mode: 'paper-index', view: 'list', sort: 'topic' });
        commitCommand(JSON.stringify(button.dataset.nodeMembers) + ' in taxonomy_nodes', {
          scroll: false,
          returning: true,
        });
        $('#index-heading').scrollIntoView();
      } else if (button.hasAttribute('data-taxonomy-tab')) goToTopic(button.dataset.taxonomyTab);
      else if (button.hasAttribute('data-taxonomy-node')) {
        event.preventDefault();
        goToTopic(state.tab, button.dataset.taxonomyNode);
      } else if (button.hasAttribute('data-segment'))
        editQuery(({ ast }) => {
          const rest = query.withoutTrack(ast);
          const track = button.dataset.segment;
          const clause = track === 'all' ? '' : query.clause('track', track, vocabularies.fields);
          return [rest && query.expression.print(rest), clause]
            .filter(Boolean)
            .map((part) => '(' + part + ')')
            .join(' and ');
        });
      else if (button.hasAttribute('data-return-node')) {
        const depth = history.state?.returnDepth;
        if (Number.isInteger(depth) && depth > 0) history.go(-depth);
        else {
          const n = topicsById.get(button.dataset.returnNode);
          if (n) changeView({ mode: 'taxonomy', tab: n.tab, focusNode: n.id });
        }
      } else if (button.hasAttribute('data-home-remove')) {
        editQuery(({ ast, tokens }) => {
          const token = tokens[Number(button.dataset.homeRemove)];
          if (token)
            return query
              .topClauses(ast)
              .filter((node) => node !== token.ast)
              .map((node) => '(' + query.expression.print(node) + ')')
              .join(' and ');
        });
      } else if (button.hasAttribute('data-compare-collapse')) {
        const key = button.dataset.compareCollapse;
        if (collapsedCompare.has(key)) collapsedCompare.delete(key);
        else collapsedCompare.add(key);
        compare();
        document.querySelector(`[data-compare-collapse="${CSS.escape(key)}"]`)?.focus();
      } else if (button.classList.contains('track-more')) toggleTrackDetails(button);
      else if (button.hasAttribute('data-reset')) commitCommand('');
      else if (button.hasAttribute('data-detail')) detail(button.dataset.detail);
      else if (button.hasAttribute('data-goto-node'))
        goToTopic(button.dataset.gotoTab, button.dataset.gotoNode);
      else if (button.hasAttribute('data-cite')) copyCitation(byId.get(button.dataset.cite));
      else if (button.hasAttribute('data-agent-copy'))
        copy(agentText([byId.get(button.dataset.agentCopy)]), 'Markdown copied.');
      else if (button.hasAttribute('data-compare')) changeSelection(button.dataset.compare);
      else if (button.classList.contains('close-dialog')) button.closest('dialog').close();
    });
    document.querySelectorAll('dialog').forEach((dialog) =>
      dialog.addEventListener('click', (event) => {
        if (event.target !== dialog) return;
        const rect = dialog.getBoundingClientRect();
        if (
          event.clientX < rect.left ||
          event.clientX > rect.right ||
          event.clientY < rect.top ||
          event.clientY > rect.bottom
        )
          dialog.close();
      }),
    );
    document.addEventListener('keydown', (event) => {
      if (
        event.defaultPrevented ||
        event.isComposing ||
        queryEditor.composing() ||
        document.querySelector('dialog[open]')
      )
        return;
      if (event.key === 'Escape' && closeQueryHelp(true)) {
        event.preventDefault();
        return;
      }
      if (event.key === 'Escape' && trending.close(true)) {
        event.preventDefault();
        return;
      }
      const editing = event.target.closest('input,textarea,select,[contenteditable="true"]');
      if (
        (event.key === '/' && !editing) ||
        ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k')
      ) {
        event.preventDefault();
        if (state.mode === 'taxonomy') changeView({ mode: 'paper-index' });
        queryEditor.focus();
      }
      if (event.key === 'Escape' && !editing) {
        event.preventDefault();
        commitCommand('');
        hideSuggestions();
        queryEditor.focus();
      }
    });
    document.querySelectorAll('[data-mode-link]').forEach((anchor) =>
      anchor.addEventListener('click', (event) => {
        if (event.metaKey || event.ctrlKey || event.shiftKey) return;
        event.preventDefault();
        const mode = anchor.dataset.modeLink;
        const changed = mode !== state.mode;
        changeView({ mode, focusNode: '' });
        // Keep the sticky navigation and the long document out of the fade.
        if (changed) {
          const title = mode === 'taxonomy' ? document.getElementById('chapter-' + state.tab) : $('#index-heading');
          revealView(title);
        }
      }),
    );
    // Native scroll events already coalesce per frame. Publish the reading
    // position before other frame callbacks, even when the article is still painting.
    window.addEventListener('scroll', () => {
      if (state.mode === 'taxonomy') updateTaxonomyToc();
      else scheduleScrollSync();
    }, { passive: true });
    let listWidth = 0;
    new ResizeObserver(([{ contentRect }]) => {
      if (!contentRect.width || contentRect.width === listWidth) return;
      listWidth = contentRect.width;
      scheduleTagFit();
    }).observe($('#paper-list'));
    const footer = $('.command-footer');
    new ResizeObserver(() => {
      $('.command-layout').style.setProperty('--footer-height', footer.offsetHeight + 'px');
    }).observe(footer);
    window.addEventListener('resize', () => {
      if (state.mode === 'taxonomy') alignContents();
      scheduleScrollSync();
    });
    document.fonts.ready.then(scheduleTagFit);
    new ResizeObserver(() => {
      document.body.style.setProperty('--toolbar-height', `${$('.command-toolbar').offsetHeight}px`);
      scheduleScrollSync();
    }).observe($('.command-toolbar'));
    window.addEventListener('popstate', () => {
      clearReadingUpdate();
      clearTimeout(commandTimer);
      hideSuggestions();
      loadState();
      const reflow = history.state?.width !== innerWidth;
      syncCommandControls();
      render();
      const paper = new URLSearchParams(location.search).get('paper');
      if (paper && byId.has(paper)) detail(paper, true);
      else if ($('#detail-dialog').open) {
        historyClosingDetail = true;
        $('#detail-dialog').close();
      }
      if (location.hash.startsWith('#commit-')) timeline.jump(location.hash.slice(1));
      else if (state.mode === 'taxonomy' && (history.state?.scroll == null || reflow))
        scrollToTopic();
      else window.scrollTo({ top: history.state?.scroll || 0, behavior: 'instant' });
    });
  }

  function init() {
    // Read open-dialog flags before the first render rewrites the URL.
    const initial = new URLSearchParams(location.search);
    const node = location.hash.match(/^#node-([a-z0-9-]+)$/);
    const work = location.hash.match(/^#paper-([a-z0-9-]+)$/);
    if (node) {
      const entry = topicsById.get(node[1]);
      if (entry) {
        initial.set('tab', entry.tab);
        initial.set('node', entry.id);
      }
    }
    if (work && byId.has(work[1])) initial.set('paper', work[1]);
    if (node || work) history.replaceState(history.state, '', location.pathname + '?' + initial);
    initializeControls();
    const hideSuggestions = bindSearch();
    bindFieldHelp($('#filter-dialog'));
    bindFieldHelp($('#customize-dialog'));
    for (const id of ['#results', '#detail-dialog', '#compare-dialog']) bindFieldHelp($(id));
    bindFilters(library, controls, {
      hideSuggestions,
      queryOptions,
      countLabel,
      commitDraft,
      commitCommand,
      queryEditor,
      currentQuery: () => ({ text: applied.text, errors: draft.errors }),
    });
    bindExports(library, {
      copy,
      currentView: () => ({ display, state, ...applied, sort: currentSort() }),
    });
    bindColumns(library, controls, {
      columnWidths,
      compareWidths,
      getView: () => state.view,
      getDisplay: () => display,
      compare,
      selected,
      selection: () => applied.result,
      views: () => renderer,
      countLabel,
      applyDisplay(kind, next, added) {
        display = { ...display, [kind]: next };
        saveDisplay();
        if (kind === 'compareFields') {
          collapsedCompare.clear();
          compare();
        } else {
          resultKey = null; // A reset can change widths without changing the fields.
          navigate({ push: false, scroll: false });
          if (added) revealTableColumn(added);
        }
      },
    });
    bindContribute();
    $('#feed-copy').onclick = () => copy(new URL('feed.xml', siteUrl).href, 'RSS feed URL copied.');
    bindAgents();
    bindCite();
    bindBackToTop();
    bindInteractions(hideSuggestions);
    // popstate restores either a saved offset or the heading after a reflow.
    // Native restoration would overwrite that position with the old pixel offset.
    history.scrollRestoration = 'manual';
    loadState();
    // Rewrite older or verbose URLs to their canonical form without adding history.
    navigate({ push: false, scroll: false });
    if (location.hash.startsWith('#commit-'))
      requestAnimationFrame(() => timeline.jump(location.hash.slice(1)));
    if (state.mode === 'taxonomy' && state.focusNode) trackEvent('taxonomy_open', { node: state.focusNode });
    if (state.mode === 'taxonomy' && (state.focusNode || initial.has('tab'))) scrollToTopic();
    if (initial.get('compare')) compare();
    else if (initial.get('paper')) detail(initial.get('paper'), true);
  }
  const timeline = bindTimeline();
  const trending = createTrending(library, metrics, () => renderer, replaceView);
  init();
}
start(window.CWM_CATALOG, window.CWM_METRICS);
