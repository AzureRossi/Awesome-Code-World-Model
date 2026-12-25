import { esc } from './dom.js';
import * as query from './query.js';
import * as queryExports from './export-formats.js';

const icons = {
  paper: '<path d="M6 3h9l4 4v14H6z"/><path d="M14 3v5h5M9 12h7M9 16h7"/>',
  github:
    '<path fill="currentColor" stroke="none" d="M12 .3a12 12 0 0 0-3.8 23.4c.6.1.8-.3.8-.6v-2c-3.3.7-4-1.6-4-1.6-.6-1.4-1.4-1.8-1.4-1.8-1-.7.1-.7.1-.7 1.2.1 1.8 1.2 1.8 1.2 1 1.8 2.8 1.3 3.5 1 0-.8.4-1.3.7-1.6-2.7-.3-5.5-1.3-5.5-5.9 0-1.3.5-2.4 1.2-3.2 0-.3-.5-1.5.2-3.2 0 0 1-.3 3.3 1.2a11.5 11.5 0 0 1 6 0C17.3 4.7 18.3 5 18.3 5c.7 1.7.2 2.9.1 3.2.8.8 1.2 1.9 1.2 3.2 0 4.6-2.8 5.6-5.5 5.9.5.4.9 1.1.9 2.2v3.3c0 .3.1.7.8.6A12 12 0 0 0 12 .3"/>',
  code: '<path d="m8 7-5 5 5 5m8-10 5 5-5 5"/>',
  project:
    '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.6 3.8 5.6 3.8 9s-1.3 6.4-3.8 9c-2.5-2.6-3.8-5.6-3.8-9S9.5 5.6 12 3"/>',
  data: '<ellipse cx="12" cy="5.5" rx="7.5" ry="2.8"/><path d="M4.5 5.5v13c0 1.5 3.4 2.8 7.5 2.8s7.5-1.3 7.5-2.8v-13M4.5 12c0 1.5 3.4 2.8 7.5 2.8s7.5-1.3 7.5-2.8"/>',
  weights: '<path d="m12 3 8 4.5v9L12 21l-8-4.5v-9z"/><path d="m4 7.5 8 4.5 8-4.5M12 12v9"/>',
  link: '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
  pin: '<path d="M9 3h6l-1 6 3 3H7l3-3zM12 12v9"/>',
  benchmark: '<path d="M3 3v18h18M8 16v-5m5 5V5m5 11V8"/>',
  megaphone: '<path d="M3 8h5l12-5v16L8 14H3zM8 8v6m-3 0 2 7h4l-2-6.5"/>',
  spark:
    '<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/><path d="M19 16l.7 1.8 1.8.7-1.8.7L19 21l-.7-1.8-1.8-.7 1.8-.7z"/>',
  copy: '<rect x="8" y="8" width="13" height="13" rx="2"/><path d="M15 5V4a1 1 0 0 0-1-1H4a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h1"/>',
  agent: '<rect x="4" y="7" width="16" height="12" rx="3"/><path d="M12 3v4M9 12h.01M15 12h.01M9 16h6"/>',
  hf: '<g stroke="none"><circle cx="12" cy="10.6" r="8.6" fill="#FFD21E"/><ellipse cx="8.9" cy="8.7" rx="1.05" ry="1.25" fill="#3A3B45"/><ellipse cx="15.1" cy="8.7" rx="1.05" ry="1.25" fill="#3A3B45"/><path d="M7.6 11.6c.9 2.6 2.6 3.9 4.4 3.9s3.5-1.3 4.4-3.9c-1.4.6-2.9.9-4.4.9s-3-.3-4.4-.9Z" fill="#3A3B45"/><path d="M10.3 14.6c.5.6 1.1.9 1.7.9s1.2-.3 1.7-.9c-.5-.5-1.1-.7-1.7-.7s-1.2.2-1.7.7Z" fill="#FF323D"/><ellipse cx="5.2" cy="17.4" rx="2.9" ry="2.1" transform="rotate(-28 5.2 17.4)" fill="#FF9D0B"/><ellipse cx="18.8" cy="17.4" rx="2.9" ry="2.1" transform="rotate(28 18.8 17.4)" fill="#FF9D0B"/></g>',
};
const icon = (name, cls = '') =>
  `<svg class="icon ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${icons[name] || icons.link}</svg>`;

let template;
function cellData(html) {
  if (!html || !/[<&]/.test(html)) return { html, text: (html || '').replace(/\s+/g, ' ').trim() };
  template ??= document.createElement('template');
  template.innerHTML = html;
  const fragment = template.content;
  const blocks = fragment.querySelectorAll('div, h4, p');
  for (const block of blocks) block.append(' ');
  return {
    html,
    text: fragment.textContent.replace(/\s+/g, ' ').trim(),
    rich: fragment.childElementCount > 0,
    expandable: blocks.length > 1 || !!fragment.querySelector('details'),
    count: fragment.querySelectorAll('.bound-fact').length,
  };
}
export function createViews({
  searchUI,
  papers,
  identities,
  vocabularies,
  topicTree,
  topicsById,
  state,
  view,
  sort,
  display,
  selected,
  queryTerms,
  columnWidths = {},
  explanation,
}) {
  const fieldCatalog = vocabularies.fields;
  function date(p) {
    return p.published || 'Date unconfirmed';
  }
  function resourceLabel(r) {
    if (r.kind === 'paper' && /^https:\/\/(www\.)?arxiv\.org\//.test(r.url)) return 'arXiv';
    return (
      {
        paper: 'Paper',
        code: 'Code',
        project: 'Project',
        data: 'Data',
        weights: 'Weights',
        hf_paper: 'HF Paper',
        demo: 'Demo',
        blog: 'Blog',
        docs: 'Docs',
        source: 'Source',
      }[r.kind] || r.kind
    );
  }
  function fieldTitle(field) {
    return { world_states: 'World states', track: 'Track', links: 'Links', 'technical_details.models.bidirectional_context': 'Models · Bidirectional' }[field] || searchUI.fieldName(field);
  }
  const defaultWidths = {
    date: 104,
    track: 110,
    venue: 120,
    github_stars: 122,
    hf_upvotes: 114,
    links: 146,
    tldr: 320,
    abstract: 320,
    data: 300,
    model_roles: 220,
  };
  function columnWidth(field) {
    if (columnWidths[field] || defaultWidths[field]) return columnWidths[field] || defaultWidths[field];
    const descriptor = fieldCatalog[searchUI.displayFields[field]?.path || field];
    const structured = descriptor?.item_type === 'object' || descriptor?.type === 'object';
    return structured ? Math.min(300, Math.max(170, Math.floor(innerWidth * 0.48))) : 170;
  }
  const missing = '<span class="cmp-empty" aria-label="Not recorded">—</span>';
  function matrix(items, anchors) {
    const columns = display.fields;
    const sorting = { date: ['newest', 'oldest'], github_stars: ['stars', 'stars-asc'], hf_upvotes: ['upvotes', 'upvotes-asc'] };
    const head = (field, label) => {
      const path = searchUI.displayFields[field]?.path;
      const modes = sorting[field];
      const active = modes?.includes(sort);
      const direction = active ? sort === modes[0] ? 'descending' : 'ascending' : 'none';
      const heading = `<span class="th-label">${esc(label)}</span>`;
      const text = modes
        ? `<button type="button" class="column-sort" data-sort="${sort === modes[0] ? modes[1] : modes[0]}">${heading}<span aria-hidden="true">${active ? direction === 'ascending' ? '↑' : '↓' : '↕'}</span></button>`
        : heading;
      return `<th scope="col" data-field="${esc(field)}"${path ? ` title="${esc(path)}"` : ''}${modes ? ` aria-sort="${direction}"` : ''}>${text}<span class="col-resize" data-resize="${esc(field)}" title="Drag to resize · double-click to fit" aria-hidden="true"></span></th>`;
    };
    const remaining = columns.reduce((n, f) => n + columnWidth(f), 0);
    const paperWidth = columnWidths.paper ? `min(${columnWidths.paper}px,45vw)` : 'clamp(150px,45vw,250px)';
    const minWidth = `calc(${paperWidth} + ${remaining}px)`;
    const cols = `<col data-col="paper" data-min-width="clamp(150px,45vw,250px)"${columnWidths.paper ? ` style="width:${paperWidth}"` : ''}>${columns.map((f) => `<col data-col="${esc(f)}" data-min-width="${columnWidth(f)}px" style="width:${columnWidth(f)}px">`).join('')}`;
    function cell(p, field) {
      const html =
        field === 'track'
          ? trackChip(p)
          : field === 'links'
            ? iconLinks(p)
            : field === 'data' || field === 'scale'
              ? datasetEntries(p, field)
              : fieldHtml(p, field);
      if (!html) return missing;
      if (field === 'links') return `<div class="icon-links table-links">${html}</div>`;
      if (!searchUI.tableDefaults.includes(field)) {
        const { text, rich, expandable, count } = cellData(html);
        const limit = Math.max(24, Math.floor((columnWidth(field) - 30) / 7) * 2);
        if (text.length > limit || expandable) {
          const prefix = count > 1 ? count + ' associated facts · ' : '';
          const preview = rich ? esc(prefix + text.slice(0, 110) + (text.length > 110 ? '…' : '')) : html;
          return `<details class="matrix-cell-more${rich ? ' matrix-cell-rich' : ''}"><summary${rich ? ' aria-label="' + esc(fieldTitle(field)) + '"' : ''}><span class="tree-chevron" aria-hidden="true"></span><span class="matrix-cell-preview">${preview}</span></summary>${rich ? '<div>' + html + '</div>' : ''}</details>`;
        }
      }
      return html;
    }
    return `<div class="research-table-wrap"><input type="range" class="research-table-xscroll" min="0" max="0" step="any" value="0" aria-label="Scroll paper columns" hidden><div class="table-scroll research-table-scroll" tabindex="0" role="region" aria-label="Paper table"><table class="research-table resizable" style="width:100%;min-width:${minWidth}"><colgroup>${cols}</colgroup><thead><tr>${head('paper', 'Paper')}${columns.map((k) => head(k, fieldTitle(k))).join('')}</tr></thead><tbody>${items
      .map((p) => {
        const short = p.short_title || query.identity.preferredTitle(p);
        const title = `<a class="detail-link" href="index.html?paper=${esc(p.id)}" data-detail="${esc(p.id)}" title="${esc(query.identity.preferredTitle(p))}">${esc(short)}</a>`;
        return `<tr${anchors.has(p) ? ' id="' + esc(anchors.get(p)) + '"' : ''} data-paper="${esc(p.id)}"><th scope="row"><div class="matrix-head">${title}${paperActions(p)}</div>${matchedFactPanel(p, true)}${authorMatches(p, true)}</th>${columns.map((k) => `<td data-field="${esc(k)}"><div class="cell">${cell(p, k)}</div></td>`).join('')}</tr>`;
      })
      .join('')}</tbody></table></div></div>`;
  }
  const bibtex = queryExports.bibtex;
  function checkedTitle(date) {
    return date ? ` title="Checked ${esc(date)}"` : '';
  }
  function evidenceLink(e) {
    if (Array.isArray(e)) return [...new Set(e.flat().filter(Boolean).map(evidenceLink))].join('');
    return e
      ? ` <a class="fact-evidence" href="${esc(e.source)}"${checkedTitle(e.checked)} target="_blank" rel="noopener noreferrer">${esc(e.location)} ↗</a>${e.note ? ` · ${esc(e.note)}` : ''}`
      : '';
  }
  function releaseLabel(r) {
    if (!r) return 'Release not recorded';
    if (r.applicable === false) return 'Not applicable';
    const fact =
      r.released === true
        ? `${vocabLabel('release_access', r.access)} · ${vocabLabel('release_coverage', r.coverage)} release`
        : r.released === false
          ? 'Not released'
          : r.released === null
            ? 'Release unknown'
            : 'Release not recorded';
    return [fact, r.plan ? vocabLabel('release_plan', r.plan) : null].filter(Boolean).join(' · ');
  }
  function releaseBadge(r) {
    const className =
      r?.released === true
        ? r.coverage === 'partial'
          ? 'partial'
          : r.access
        : r?.plan === 'announced'
          ? 'planned'
          : 'unknown';
    return `<span class="release-badge ${esc(className || 'unknown')}">${esc(releaseLabel(r))}</span>`;
  }
  function referenceLink(fact) {
    const keys = query.identity.recordKeys(fact.reference);
    const { target, conflict } = query.identity.resolve(fact.reference, identities);
    const links = [...new Set(keys)].map(
      (key) =>
        `<a href="${esc(query.identity.url(key))}" target="_blank" rel="noopener noreferrer">${esc(key)} ↗</a>`,
    );
    if (target)
      links.unshift(`<a href="index.html?paper=${esc(target.id)}">${esc(target.short_title)} ↗</a>`);
    if (conflict) links.unshift('Conflicting reference identifiers');
    return links.length ? ' · ' + links.join(' · ') : '';
  }
  function identifierDetails(p) {
    const keys = query.identity.recordKeys({ identifiers: p.identifiers });
    if (!keys.length) return '';
    return `<section class="detail-facts"><h3>Other identifiers</h3>
      ${keys.map((key) => `<p><a href="${esc(query.identity.url(key))}" target="_blank" rel="noopener noreferrer">${esc(key)} ↗</a></p>`).join('')}</section>`;
  }
  function publicationHistory(p) {
    const records = p.publications || [];
    if (!records.length) return '';
    const rows = records.map((record, i) => {
      const year = record.year || record.date?.slice(0, 4);
      const title = [record.venue, year && !record.venue?.includes(String(year)) ? year : null, record.type]
        .filter(Boolean)
        .join(' · ');
      const urls = new Map(query.identity.recordKeys(record).map((key) => [query.identity.url(key), key]));
      const source = record.source || query.identity.resourceUrl(p, record.resource);
      if (source && !urls.has(source)) urls.set(source, 'Publication source');
      if (record.provenance && !urls.has(record.provenance))
        urls.set(record.provenance, 'Publication provenance');
      const links = [...urls].map(
        ([url, label]) =>
          `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(label)} ↗</a>`,
      );
      const facts = [
        record.title,
        record.authors?.join(', '),
        record.date,
        record.updated && record.updated !== record.date ? 'Updated ' + record.updated : null,
        record.version,
        ...(record.recognition || []),
      ].filter(Boolean);
      return `<div class="fact-group"><strong>${esc(title || 'Publication')}${records.length > 1 && i === 0 ? ' · Preferred' : ''}</strong>
        ${facts.length ? `<p>${esc(facts.join(' · '))}</p>` : ''}
        ${links.length ? `<p>${links.join(' · ')}</p>` : ''}${evidenceLink(record.evidence)}</div>`;
    });
    return `<section class="detail-facts publication-history"><h3>Publications</h3>${rows.join('')}</section>`;
  }
  function structuredDetails(p) {
    const section = (title, rows) =>
      rows.length ? `<section class="detail-facts"><h3>${esc(title)}</h3>${rows.join('')}</section>` : '';
    const releases = (p.components || []).map(
      (c) =>
        `<p><strong>${esc(vocabLabel('component_kind', c.kind))}:</strong> ${releaseBadge(c.release)}${evidenceLink([c.evidence, c.release?.evidence])}${resourceReference(p, c.release?.resource || c.resource)}</p>`,
    );
    const relations = (p.relations || []).map(
      (fact) =>
        `<p>${esc(fact.label)} · ${esc(fact.kind)}${referenceLink(fact)}${evidenceLink(fact.evidence)}</p>`,
    );
    const coverage = Object.entries(p.module_coverage || {}).map(
      ([key, m]) =>
        `<p><strong>${esc(key.replaceAll('_', ' '))}:</strong> ${esc(vocabLabel('module_status', m.status))}${m.scope ? ' · ' + esc(Array.isArray(m.scope) ? m.scope.join(', ') : m.scope) : ''}${evidenceLink(m.evidence)}</p>`,
    );
    return {
      classification: [
        p.track ? metaRow('Primary track', fieldHtml(p, 'track') + (p.track.secondary?.length ? ` · Secondary: ${fieldHtml(p, 'secondary_track')}` : ''), 'detail-tracks') : '',
        p.domains?.length ? metaRow('Domains', p.domains.map((d) => esc(vocabLabel('work_domain', d))).join(' · ')) : '',
        p.tasks?.length ? metaRow('Research tasks', p.tasks.map((t) => esc(vocabLabel('task', t))).join(' · ') + evidenceLink(p.module_coverage?.classification?.evidence)) : '',
      ].join(''),
      relations: section('Citations & dependencies', relations),
      resources: section('Component availability', releases),
      verification:
        section(
          'Author statements',
          (p.author_statements || []).map(
            (a) =>
              `<p><strong>${esc(a.speaker)}</strong> · ${esc(a.scope)} — ${esc(a.claim)}${evidenceLink(a.evidence)}</p>`,
          ),
        ) + section('Module coverage', coverage),
    };
  }
  function resourceReference(p, id) {
    if (!id) return '';
    const resource = p.resources?.find((r) => r.id === id);
    return resource
      ? ` · <a href="${esc(resource.url)}"${checkedTitle(resource.checked)} target="_blank" rel="noopener noreferrer">${esc(resourceLabel(resource))} ↗</a> (${esc(vocabLabel('resource_role', resource.role))}, ${esc(vocabLabel('reachability', resource.reachability))})`
      : '';
  }
  function resourceDetails(p) {
    const rows = (p.resources || []).map(
      (
        r,
      ) => `<p><a href="${esc(r.url)}"${checkedTitle(r.checked || p.resources_checked)} target="_blank" rel="noopener noreferrer">${esc(resourceLabel(r))} ↗</a>
      ${esc([r.role ? vocabLabel('resource_role', r.role) : null, r.reachability ? vocabLabel('reachability', r.reachability) : null, r.note].filter(Boolean).join(' · '))}
      ${r.provenance && r.provenance !== r.url ? ` <a class="fact-evidence" href="${esc(r.provenance)}" target="_blank" rel="noopener noreferrer">Provenance ↗</a>` : ''}${evidenceLink(r.evidence)}</p>`,
    );
    if (!rows.length && !p.resources_note) return '';
    return `<section class="detail-facts"><h3>Resources</h3>${rows.join('')}${p.resources_note ? `<p class="muted">${esc(p.resources_note)}</p>` : ''}</section>`;
  }
  function metaRow(label, value, cls = '') {
    return `<div class="${cls}"><dt>${esc(label)}</dt><dd>${value}</dd></div>`;
  }
  // Keep a shared citation next to the exact run of records it supports.
  function sourcedRows(items, render, noun = 'Rows') {
    return items.map((item, index) => {
      const source = item.evidence;
      const same = (other) => source && JSON.stringify(source) === JSON.stringify(other?.evidence);
      if (same(items[index + 1])) return render(item, '', index);
      let start = index;
      while (start && same(items[start - 1])) start--;
      const prefix = start < index && (start > 0 || index < items.length - 1)
        ? `<span class="source-range">${noun} ${start + 1}–${index + 1}</span> ` : '';
      return render(item, prefix + evidenceLink(source), index);
    }).join('');
  }
  function recordTable(title, headers, rows, cls) {
    return `<div class="record-table ${cls}"><table aria-label="${esc(title)}">
      <thead><tr>${headers.map((h) => `<th scope="col">${esc(h)}</th>`).join('')}</tr></thead>
      <tbody>${rows}</tbody></table></div>`;
  }
  function recordRow(cells, extra, cls) {
    const notes = extra ? `<details class="cell-notes"><summary>Details</summary>${extra}</details>` : '';
    return `<tr class="${cls}"><th scope="row">${cells[0]}</th>${cells.slice(1).map((v, i) =>
      `<td>${v}${i === cells.length - 2 ? notes : ''}</td>`).join('')}</tr>`;
  }
  function modelTable(items, path, title) {
    const architecture = items.some((m) => m.backbones || m.base_models || m.paradigm || m.architecture);
    const headers = ['Model', 'Role', ...(architecture ? ['Architecture / base'] : []), 'Source & notes'];
    const rows = sourcedRows(items, ({ name, id, roles, backbones, base_models, paradigm, architecture: type, evidence, ...rest }, source) => {
      const specs = [esc(type), valueHtml(backbones), valueHtml(base_models), valueHtml(paradigm, fieldCatalog[path + '.paradigm'])].filter(Boolean);
      return recordRow([esc(name || id), valueHtml(roles, fieldCatalog[path + '.roles']),
        ...(architecture ? [[...new Set(specs)].join(' · ')] : []), source], renderTree(rest, path), 'model-row');
    }, 'Models');
    return recordTable(title, headers, rows, 'model-list');
  }
  function stageTable(items, path, names) {
    const rows = sourcedRows(items, (stage, source, index) => {
      const { id, name, kind, models, methods, note, data, parameter_updates_by_model: updates, evidence, ...rest } = stage;
      const description = name ? esc(name) : valueHtml(kind, fieldCatalog[path + '.kind']) || 'Training';
      const participants = (models || []).map((key) => esc(names.models.get(key) || key)).join(', ');
      const changes = sourcedRows(updates || [], ({ model, methods, note }, citation) => {
        const who = models?.length === 1 && models[0] === model ? '' : esc(names.models.get(model) || model) + ' · ';
        const how = valueHtml(methods, fieldCatalog[path + '.parameter_updates_by_model.methods']);
        return `<div>${who}${how}${note ? ' · ' + esc(note) : ''}${citation}</div>`;
      });
      const inputs = sourcedRows(data || [], ({ dataset, evidence, note, ...fields }, citation) =>
        `<div>${esc(names.datasets.get(dataset) || dataset)}${note ? ' · ' + esc(note) : ''}${citation}${renderTree(fields, path + '.data', names)}</div>`);
      const extra = (note ? `<p>${esc(note)}</p>` : '') +
        (inputs ? `<div class="reading-context">Data · ${inputs}</div>` : '') + renderTree(rest, path, names);
      return recordRow([`${index + 1}. ${description}`, participants,
        valueHtml(methods, fieldCatalog[path + '.methods']) + changes, source], extra, 'stage-row');
    });
    return recordTable('Training stages', ['Stage', 'Models', 'Methods', 'Source & notes'], rows, 'stage-list');
  }
  function benchmarkList(items) {
    return `<div class="detail-benchmarks">${items.map((b) => {
      const extra = additionalFacts(b, 'technical_details.benchmarks',
        ['id', 'name', 'input', 'artifact', 'checks', 'caveat', 'source'], '');
      return `<div class="fact-group"><strong>${esc(b.name || b.id)}</strong>
        <a class="fact-evidence" href="${esc(b.source)}" target="_blank" rel="noopener noreferrer">Protocol ↗</a>
        <dl class="detail-meta">${metaRow('Input', esc(b.input))}${metaRow('Submission', esc(b.artifact))}
        ${metaRow('Evaluation', esc(b.checks))}${metaRow('Scope', esc(b.caveat))}</dl>${extra}</div>`;
    }).join('')}</div>`;
  }
  // Primary reading order is independent of the field picker and export schema.
  function readingSections(details, datasets, names) {
    const { models, training, benchmarks, performance_note, note, datasets: data, ...modules } = details;
    const groups = [
      ['Program & Agent', 'How it works', ['code_usage', 'agentic_construction', 'frameworks', 'code_roles', 'refinement_signals']],
      ['World Modeling', 'World state and simulation', ['world_states', 'simulation', 'reconstruction', 'world_representation', 'interaction']],
      ['Rendering & Conditioning', 'Rendering and inputs', ['proxies', 'conditioning', 'video_generation']],
      ['Model Architecture', 'Models', ['base_model_names']],
      ['Inference', 'Memory and inference', ['memory', 'acceleration']],
      ['Training & Data', 'Training', []],
      ['Datasets', 'Datasets', []],
      ['Evaluation', 'Evaluation', ['evaluations', 'evaluation_targets']],
    ];
    const sections = [];
    function section(group, title, body) {
      if (body) sections.push(`<section class="reading-section" data-group="${esc(group)}" data-page="${esc(title)}"><h3>${esc(title)}</h3>${body}</section>`);
    }
    for (const [group, title, keys] of groups) {
      let body = '';
      if (group === 'Model Architecture' && models?.length)
        body = modelTable(models, 'technical_details.models', 'Models');
      if (group === 'Training & Data' && training) {
        const { stages, evidence, note, status, ...rest } = training;
        const summary = [valueHtml(status, fieldCatalog['technical_details.training.status']), esc(note)].filter(Boolean).join(' · ');
        const shared = stages?.length && stages.every((stage) => evidenceLink(stage.evidence) === evidenceLink(evidence));
        const citation = shared ? '' : evidenceLink(evidence);
        if (summary || citation) body += `<p>${summary}${citation}</p>`;
        if (stages?.length) body += stageTable(stages, 'technical_details.training.stages', names);
        body += renderTree(rest, 'technical_details.training', names);
      }
      if (group === 'Datasets') body += datasets;
      if (group === 'Evaluation' && benchmarks?.length) body += benchmarkList(benchmarks);
      const records = [], context = [];
      for (const key of keys) {
        const value = modules[key];
        delete modules[key];
        if (!value) continue;
        const rows = Array.isArray(value) ? value : [value];
        if (rows.every((r) => r && typeof r === 'object')) {
          for (const row of rows) records.push({ key, row, evidence: row.evidence });
        } else {
          const field = fieldCatalog['technical_details.' + key];
          if (key === 'frameworks' && details.agentic_construction?.tools?.length) {
            const tools = details.agentic_construction.tools.join(' ').toLowerCase();
            if (rows.every((v) => tools.includes(v.toLowerCase()))) continue;
          }
          if (key === 'code_roles' && details.code_usage?.length) continue;
          if (key === 'refinement_signals' && details.agentic_construction?.feedback?.length) continue;
          if (key === 'interaction' && details.world_states?.some((w) => w.interaction)) continue;
          const values = rows.filter((v) => !['not_specified', 'not_reported', 'not_applicable'].includes(v));
          if (values.length) context.push(metaRow(field?.label || key.replaceAll('_', ' '), valueHtml(values, field)));
        }
      }
      body += sourcedRows(records, ({ key, row }, source) => readingEntry(key, row, source, names, true), 'Items');
      if (context.length) body += `<dl class="detail-meta">${context.join('')}</dl>`;
      if (group === 'Evaluation' && performance_note) body += `<p>${esc(performance_note)}</p>`;
      section(group, title, body);
    }
    section('Technical Details', 'Additional notes', (note ? `<p>${esc(note)}</p>` : '') + renderTree(modules, 'technical_details', names));
    return sections.join('');
  }

  function readingNames(p, details) {
    return {
      models: new Map((details.models || []).map((m) => [m.id, m.name || m.id])),
      datasets: new Map((details.datasets || []).map((d) => [d.id, d.name || d.id])),
      multipleWorlds: details.world_states?.length > 1,
      worlds: new Map((details.world_states || []).map((w) => [w.id, w.scope?.length < 75 ? w.scope : null])),
      proxies: new Map((details.proxies || []).map((p) => [p.id, p.name])),
      components: new Map((p.components || []).map((c) => [c.id, vocabLabel('component_kind', c.kind)])),
    };
  }

  function explain(path, html, label = '') {
    const field = fieldCatalog[path];
    const help = explanation?.(path) || field?.description;
    if (!html || !help) return html;
    const text = (label || field?.label || '') + ' — ' + help;
    return `<span class="term-help" data-info="${esc(path)}" tabindex="0" role="term" aria-description="${esc(text)}">${html}</span>`;
  }
  function persistenceRows(rows, path, inline = false) {
    return sourcedRows(rows, ({ scope, boundary, offscreen_retained, offscreen_evolves, note, evidence, ...other }, source) => {
      const heading = explain(path + '.scope', valueHtml(scope, fieldCatalog[path + '.scope']), 'Persistence scope');
      const status = (key, value, yes, no, unknown) => value === undefined ? '' :
        explain(path + '.' + key, value === null ? unknown : value ? yes : no);
      const facts = [
        status('offscreen_retained', offscreen_retained, 'State retained', 'State discarded', 'Retention unknown'),
        status('offscreen_evolves', offscreen_evolves, 'Continues to evolve', 'Does not evolve', 'Evolution unknown'),
      ].filter(Boolean);
      return `<div class="persistence"><strong>${inline ? '' : 'Persistence · '}${heading}</strong>
        ${boundary ? '<p>' + esc(boundary) + '</p>' : ''}
        ${facts.length ? '<p class="reading-context">' + facts.join(' · ') + '</p>' : ''}
        ${note ? '<p>' + esc(note) + '</p>' : ''}${renderTree(other, path)}${source}</div>`;
    });
  }

  function readingEntry(key, row, source, names, detailed = false) {
    const path = 'technical_details.' + key;
    const { id, evidence, ...rest } = row;
    // Do not print local join keys. Only surface links to real human-readable names.
    for (const field of ['proxy', 'world_state', 'world_states', 'component']) {
      if (!rest[field]) continue;
      const refs = [rest[field]].flat();
      const targets = field === 'proxy' ? names.proxies : field === 'component' ? names.components : names.worlds;
      const descriptions = refs.map((ref) => targets.get(ref)).filter(Boolean);
      if (descriptions.length) rest[field] = descriptions;
      else delete rest[field];
    }
    const take = (field, help = true) => {
      const value = rest[field];
      delete rest[field];
      if (value == null) return '';
      const lookup = ['models', 'model', 'target'].includes(field) ? names.models
        : field === 'datasets' ? names.datasets : null;
      const items = Array.isArray(value) ? value : [value];
      const fieldPath = path + '.' + field;
      const text = items.map((item) => valueHtml(lookup?.get(item) || item, fieldCatalog[fieldPath])).join(', ');
      return help ? explain(fieldPath, text) : text;
    };
    const label = fieldCatalog[path]?.label;
    let title = '', lead = [], context = [];
    // Compare uses a compact entry. In the reader, keep a consistent label column.
    if (detailed) {
      const titles = {
        code_usage: () => take('role').replace(' / ', ' and '),
        agentic_construction: () => (take('strategy') || 'Agent') + ' workflow',
        evaluations: () => take('suite') || 'Evaluation protocol',
        conditioning: () => [take('signal'), take('target')].filter(Boolean).join(' → '),
        world_states: () => 'World state',
        world_representation: () => 'World representation',
        proxies: () => 'Rendering proxy',
        simulation: () => 'Simulation',
      };
      title = titles[key]?.() || label || key.replaceAll('_', ' ');
      const ordered = ['scope', 'representation', 'ownership', 'dynamics', 'interaction', 'observations',
        'engines', 'languages', 'stages', 'origin', 'purpose', 'planning', 'feedback', 'refinement', 'tools'];
      const fields = [...new Set([...ordered, ...Object.keys(rest).filter((k) => k !== 'note'), 'note'])];
      const rows = [];
      for (const field of fields) {
        if (!Object.hasOwn(rest, field)) continue;
        const next = path + '.' + field, descriptor = fieldCatalog[next];
        const value = rest[field];
        const caption = field === 'note' ? 'Notes' : descriptor?.label || field.replaceAll('_', ' ');
        let html;
        if (field === 'persistence' && Array.isArray(value)) html = persistenceRows(value, next, true);
        if (field === 'protocol' && value?.paper) {
          const paper = papers.find((p) => p.id === value.paper);
          const benchmark = paper && query.technical(paper).benchmarks?.find((b) => b.id === value.benchmark);
          if (benchmark) html = `<a class="fact-evidence" href="${esc(benchmark.source)}" target="_blank" rel="noopener noreferrer">${esc(benchmark.name)} ↗</a>`;
        }
        if (!html && [value].flat().some((v) => v && typeof v === 'object' && !v.reference)) {
          html = renderTree({ [field]: value }, path, names);
        } else if (!html) {
          html = value === null ? 'Unknown' : take(field, false);
        }
        if (html) rows.push(`<div><dt>${explain(next, esc(caption))}</dt><dd>${html}</dd></div>`);
      }
      return `<article class="reading-entry"><h4><span>${title}</span> ${source}</h4><dl class="detail-meta">${rows.join('')}</dl></article>`;
    }
    const note = take('note');
    switch (key) {
      case 'code_usage': {
        title = take('role').replace(' / ', ' and ');
        lead = [note];
        const origin = take('origin'), languages = take('languages'), engines = take('engines');
        const model = take('model');
        if (!note && engines) title = engines + ' · ' + title;
        context = [[origin, languages, 'code'].filter(Boolean).join(' '), note && engines, model, take('stages')];
        break;
      }
      case 'agentic_construction': {
        const strategy = take('strategy');
        title = strategy ? strategy + ' workflow' : 'Agent workflow';
        lead = [take('planning'), take('refinement'), note];
        const feedback = take('feedback');
        const tools = take('tools');
        const environment = take('execution_environment');
        if (environment) lead.push(environment);
        context = [feedback && 'Feedback: ' + feedback, tools && 'Tools: ' + tools];
        if (rest.models?.length === names.models.size && rest.models.every((m) => names.models.has(m)))
          delete rest.models;
        break;
      }
      case 'evaluations': {
        const suite = take('suite'), task = take('task');
        title = suite || task;
        lead = [suite && task, note, take('verification_scope')];
        context = [take('split'), take('datasets'), take('stages'), take('generalization')];
        const protocol = rest.protocol;
        if (protocol) {
          const paper = papers.find((p) => p.id === protocol.paper);
          const benchmark = paper && query.technical(paper).benchmarks?.find((b) => b.id === protocol.benchmark);
          if (benchmark) {
            context.push(`<a class="fact-evidence" href="${esc(benchmark.source)}" target="_blank" rel="noopener noreferrer">${esc(benchmark.name)} ↗</a>`);
            delete rest.protocol;
          }
        }
        if (rest.role === 'used') delete rest.role;
        break;
      }
      case 'conditioning':
        title = [take('signal'), take('target')].filter(Boolean).join(' → ');
        lead = [take('purpose'), take('injection'), note];
        context = [take('timing'), take('role'), take('stages')];
        break;
      case 'proxies':
        title = 'Rendering proxy';
        lead = [take('representation'), note];
        context = [take('source'), take('engine'), take('modalities')];
        break;
      case 'world_representation':
        title = take('representations');
        context = [take('dynamics')];
        break;
      case 'acceleration':
        title = take('techniques') || label;
        lead = [note, take('cache')];
        context = [take('models')];
        break;
      case 'world_states': {
        const representation = take('representation'), interaction = take('interaction');
        const distinguish = names.multipleWorlds && interaction;
        title = distinguish ? interaction : representation || 'World state';
        lead = [take('scope'), note];
        context = [distinguish && representation, take('ownership'), take('dynamics'), !distinguish && interaction, take('stochasticity')];
        if (rest.observations) context.push('Observations: ' + take('observations'));
        break;
      }
      case 'simulation':
        title = take('engines') || label;
        lead = [take('mechanism'), note];
        context = [take('solvers'), take('models')];
        break;
      case 'reconstruction':
        title = label;
        lead = [take('target'), take('geometry'), take('parameter_estimation'), take('optimization'), note];
        context = [take('methods'), take('models')];
        break;
      case 'memory':
        title = label;
        lead = [take('content'), take('representation'), take('update'), take('retrieval'), note];
        break;
      default:
        title = label;
        lead = [note];
    }
    const prose = lead.filter(Boolean).map((text) => `<p>${text}</p>`).join('');
    const meta = context.filter(Boolean).join(' · ');
    const secondary = renderTree(rest, path, names);
    return `<article class="reading-entry">
      ${title ? `<h4>${title}</h4>` : ''}${prose}
      ${meta ? `<p class="reading-context">${meta}</p>` : ''}
      ${secondary}${source ? `<div class="reading-source">${source}</div>` : ''}
    </article>`;
  }

  function paperDetail(p) {
    const basis = {
      primary_metadata: 'Primary bibliography reviewed',
      primary_abstract: 'Primary metadata + abstract reviewed',
      official_project: 'Official project + available metadata reviewed',
      full_text: 'Relevant full-text sections + metadata reviewed',
    };
    const memberships = (topicTree.reverse?.[p.id] || [])
      .map((m) => {
        const node = topicsById.get(m.node);
        if (!node) return '';
        const object = m.dataset
          ? query.technical(p).datasets?.find((d) => d.id === m.dataset)?.name
          : m.benchmark
            ? query.technical(p).benchmarks?.find((b) => b.id === m.benchmark)?.name
            : null;
        return `<a href="index.html?mode=taxonomy&amp;tab=${esc(m.tab)}&amp;node=${esc(m.node)}">${esc(node.title)}</a>${object ? ` (${esc(object)})` : ''}`;
      })
      .filter(Boolean);
    const preferred = query.identity.preferredPublication(p);
    const repositoryBadges = (p.github_stars || []).length > 1 ? repositoryStars(p) : '';
    // At a glance already shows the top repository; list every repository only when there are several.
    const impact = repositoryBadges ? `<div class="paper-resources">${repositoryBadges}</div>` : '';
    const details = query.technical(p),
      sections = structuredDetails(p);
    const names = readingNames(p, details);
    const datasets = details.datasets?.length
      ? recordTable('Datasets', ['Dataset', 'Use / scale', 'Access', 'Source & notes'], sourcedRows(details.datasets, (d, source) => {
            const scaleFacts = d.scale?.some((measure) => measure.evidence || measure.purpose);
            const extra = additionalFacts(
              d,
              'technical_details.datasets',
              [
                'id', 'name', 'resource', 'parent',
                'access',
                'coverage',
                'origin',
                'purpose',
                'scale_note',
                'evidence',
                'releases',
                ...(!scaleFacts ? ['scale'] : []),
              ],
              '',
            );
            const releases = (d.releases || [])
              .map((r) => {
                const scaleFacts = r.scale?.some((measure) => measure.evidence || measure.purpose);
                return (
                  `<p>${esc(r.subset)} · ${releaseBadge(r)}${r.scale && !scaleFacts ? ' · ' + esc(scaleLabel(r.scale)) : ''}${resourceReference(p, r.resource)}${evidenceLink(r.evidence)}</p>` +
                  additionalFacts(
                    r,
                    'technical_details.datasets.releases',
                    [
                      'subset',
                      'released',
                      'access',
                      'coverage',
                      'plan',
                      'evidence',
                      ...(!scaleFacts ? ['scale'] : []),
                    ],
                    '',
                  )
                );
              })
              .join('');
            const facts = [
              datasetParent(p, d),
              datasetCoverage(d),
              d.origin === 'new' ? 'New dataset' : d.origin === 'existing' ? 'Existing dataset' : d.origin,
              d.purpose?.map((v) => vocabLabel('dataset_purpose', v)).join(', '),
              scaleFacts ? d.scale_note : d.scale || d.scale_note !== undefined ? datasetScale(d) : null,
            ].filter(Boolean);
            const url = datasetUrl(p, d);
            const name = url ? `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(d.name)} ↗</a>` : esc(d.name);
            return recordRow([name, facts.map(esc).join(' · '), d.access ? accessBadge(d.access) : 'Unknown', source],
              extra + releases, 'dataset-row');
          }, 'Datasets'), 'detail-datasets')
      : '';
    const technical = readingSections(details, datasets, names);
    const authors = query.identity.preferredAuthors(p).join(', ');
    const venue =
      venueBadge(p) || esc(preferred ? preferred.type.replace(/^./, (c) => c.toUpperCase()) : 'Project');
    const disclosure = '<span class="tree-chevron" aria-hidden="true"></span>';
    return `
      <button class="close-dialog" aria-label="Close paper details">&times;</button>
      <div class="reader-layout">
      <aside class="reader-sidebar">
        <input type="search" aria-label="Filter this paper" placeholder="Find in this paper…" autocomplete="off">
        <nav class="detail-nav" aria-label="Paper sections"></nav>
        <select aria-label="Paper section"></select>
      </aside>
      <div class="reader-body" tabindex="0" role="region" aria-label="Paper content">
      <div class="reader-status" role="status"></div>
      <section data-page="Overview">
      <div class="record-topline" id="paper-overview"><span title="${esc(dateBasis(p))}">${esc(date(p))}</span><span aria-hidden="true">·</span>${venue} ${metricBadges(p)}</div>
      <h2 id="dialog-title">${esc(query.identity.preferredTitle(p))}</h2>
      ${authors ? `<p class="authors">${esc(authors)}</p>` : ''}
      ${p.institutions?.length ? `<p class="institutions">${esc(p.institutions.join(' · '))}</p>` : ''}
      <div class="at-a-glance">
        <div class="icon-links">${iconLinks(p)}</div>
        <div class="detail-actions">
          <button type="button" class="agent-copy" id="copy-citation">${icon('copy')}Copy BibTeX</button>
          <button type="button" class="agent-copy" data-agent-copy="${esc(p.id)}" title="Paper details, abstract and BibTeX">${icon('copy')}Copy Markdown</button>
        </div>
      </div>
      <p class="detail-summary"><strong>TLDR：</strong>${esc(p.tldr)}</p>
      ${p.abstract ? `<details class="detail-abstract"><summary>${disclosure}Abstract</summary><p class="abstract">${esc(p.abstract)}</p></details>` : ''}
      ${p.contributions?.length ? `<section class="detail-facts"><h3>Contributions</h3><ol>${p.contributions.map((item) => `<li>${esc(item)}</li>`).join('')}</ol></section>` : ''}
      <dl class="detail-meta classification">
        ${sections.classification}
        ${memberships.length ? metaRow('Topics', memberships.join(' · '), 'glance-curated') : ''}
      </dl>
      </section>
      ${technical ? `<section class="detail-facts" id="paper-technical" aria-label="Technical Details">${technical}</section>` : ''}
      <section data-page="Sources &amp; BibTeX"><h3 id="paper-sources">Sources &amp; citation</h3>
      <p class="source-primary"><a href="${esc(p.verification.source)}" target="_blank" rel="noopener noreferrer">Original source ↗</a></p>
      ${impact}${sections.resources}${sections.relations}
      ${p.publications?.length > 1 ? publicationHistory(p) : ''}
      <details class="detail-citation"><summary>${disclosure}BibTeX</summary>
        <pre class="bibtex" id="citation-text">${esc(bibtex(p))}</pre>
      </details>
      <details class="detail-audit"><summary>${disclosure}Verification &amp; catalog metadata</summary>
      ${p.publications?.length === 1 ? publicationHistory(p) : ''}
      ${resourceDetails(p)}${identifierDetails(p)}${sections.verification}
      ${p.taxonomy?.some((entry) => typeof entry === 'object') ? additionalFacts({ taxonomy: p.taxonomy }, '', [], 'Taxonomy details') : ''}
      <footer class="provenance">
        ${esc(basis[p.verification.basis])} · ${esc(p.verification.checked)}
        <br>Catalog ID: ${esc(p.id)} · Added ${esc(p.added)}
      </footer></details></section></div></div>`;
  }
  // Comparison rows follow the chosen field order; a group heading marks each change of group.
  function comparisonContext(p) {
    const record = query.identity.preferredPublication(p);
    const year = record?.year || record?.date?.slice(0, 4) || p.published?.slice(0, 4);
    const venue = record?.venue || (record?.type === 'preprint' ? 'Preprint' : record?.type);
    const stars = query.starCount(p);
    return esc([year && !venue?.includes(String(year)) ? year : '', venue, stars == null ? '' : '★ ' + compact(stars)].filter(Boolean).join(' · '));
  }
  function comparison(items, fields, differences, widths = {}, collapsed = new Set(), hideEmpty = true) {
    const rows = fields.map((id) => {
      const cells = items.map((p) => fieldHtml(p, id));
      const distinct = new Set(cells);
      const differs =
        items.length < 2 ||
        (distinct.size > 1 && new Set([...distinct].map((html) => cellData(html).text || html)).size > 1);
      return { id, field: searchUI.displayFields[id], cells, differs };
    });
    const visible = rows.filter((r) => (!hideEmpty || r.cells.some(Boolean)) && (!differences || r.differs));
    const empty = !fields.length
      ? 'Choose fields in Customize.'
      : !rows.some((r) => r.cells.some(Boolean))
        ? 'No data recorded for these fields.'
        : 'No differences in the selected fields.';
    // Only adjacent rows share a heading. A later run of the same group is independent.
    const groups = [];
    for (const row of visible) {
      const name = row.field.group;
      if (groups.at(-1)?.name !== name) groups.push({ name, rows: [] });
      groups.at(-1).rows.push(row);
    }
    const body = groups
      .map(({ name, rows }) => {
        const key = rows[0].id;
        const grouped = rows.length > 1;
        const open = !grouped || !collapsed.has(key);
        const heading = grouped
          ? `<tr class="cmp-group"><th colspan="${items.length + 1}" scope="rowgroup"><button type="button" class="cmp-collapse" data-compare-collapse="${esc(key)}" aria-expanded="${open}"><span class="tree-chevron" aria-hidden="true"></span>${esc(name)}</button></th></tr>`
          : '';
        if (!open) return heading;
        return (
          heading +
          rows
            .map(
              (row) =>
                `<tr class="${row.differs ? '' : 'cmp-same'}"><th scope="row" title="${esc(row.field.path || row.field.title)}">${esc(fieldTitle(row.id))}</th>${row.cells.map((c) => `<td>${c || missing}</td>`).join('')}</tr>`,
            )
            .join('')
        );
      })
      .join('');
    // Auto paper columns share the space left by the field column and
    // manually resized columns. Only minimum readable widths force scrolling.
    const handle = (key) =>
      `<span class="col-resize" data-resize="${esc(key)}" title="Drag to resize · double-click to fit" aria-hidden="true"></span>`;
    const labelDefault = 'min(180px,26vw)',
      paperMinimum = 'clamp(162px,74vw - 72px,230px)';
    const labelWidth = widths._label ? `min(${widths._label}px,45vw)` : labelDefault;
    const colgroup = `<colgroup><col data-col="_label" data-min-width="${labelDefault}" style="width:${labelWidth}">${items.map((p) => `<col data-col="${esc(p.id)}" data-min-width="${paperMinimum}"${widths[p.id] ? ` style="width:${widths[p.id]}px"` : ''}>`).join('')}</colgroup>`;
    const minima = items.map((p) => widths[p.id] ? widths[p.id] + 'px' : paperMinimum);
    const minWidth = `calc(${[labelWidth, ...minima].join(' + ')})`;
    const head = `<tr><th class="cmp-corner" scope="col">Field${handle('_label')}</th>${items.map((p) => `<th scope="col" data-cmp-paper="${esc(p.id)}">${detailTitle(p, esc(p.short_title))}<button class="cmp-remove" data-compare="${esc(p.id)}" aria-label="Remove ${esc(p.short_title)} from comparison">×</button><span class="cmp-context">${comparisonContext(p)}</span>${handle(p.id)}</th>`).join('')}</tr>`;
    return `<div class="table-scroll cmp-scroll" tabindex="0" aria-label="Selected paper comparison"><table class="cmp-table" style="width:100%;min-width:${minWidth}">${colgroup}<thead>${head}</thead><tbody>${body || `<tr><td colspan="${items.length + 1}" class="cmp-empty">${empty}</td></tr>`}</tbody></table></div>`;
  }
  const terms = (queryTerms || []).filter(Boolean).sort((a, b) => b.length - a.length);
  const pattern = terms.map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|');
  const highlightPattern = pattern && new RegExp(`(${pattern})`, 'gi');
  function highlighted(value) {
    const text = String(value || '');
    if (!highlightPattern) return esc(text);
    return text
      .split(highlightPattern)
      .map((part, i) => (i % 2 ? `<mark>${esc(part)}</mark>` : esc(part)))
      .join('');
  }
  function paperActionIcon(kind) {
    const paths = {
      compare: '<path d="m16 3 4 4-4 4M20 7H4M8 21l-4-4 4-4M4 17h16"/>',
      selected: '<rect x="3.5" y="3.5" width="17" height="17" rx="4"/><path d="m8 12.5 3 3 5.5-6"/>',
      cite: '<path fill="currentColor" stroke="none" d="M4.5 18.5c-.8-1-1.2-2.3-1.2-3.8 0-3.6 2.2-6.6 5.6-8.4l.9 1.4c-2.3 1.4-3.4 3-3.6 4.7.3-.1.6-.1.9-.1 1.8 0 3.1 1.3 3.1 3.1 0 1.9-1.4 3.3-3.3 3.3-1 0-1.8-.1-2.4-.2Zm10 0c-.8-1-1.2-2.3-1.2-3.8 0-3.6 2.2-6.6 5.6-8.4l.9 1.4c-2.3 1.4-3.4 3-3.6 4.7.3-.1.6-.1.9-.1 1.8 0 3.1 1.3 3.1 3.1 0 1.9-1.4 3.3-3.3 3.3-1 0-1.8-.1-2.4-.2Z"/>',
    };
    return `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${paths[kind]}</svg>`;
  }
  // The same two actions on every paper surface; titles open the detail view.
  function paperActions(p) {
    const on = selected.has(p.id),
      title = esc(p.short_title || query.identity.preferredTitle(p));
    return `<div class="paper-actions"><button data-cite="${esc(p.id)}" title="Copy BibTeX" aria-label="Copy BibTeX for ${title}">${paperActionIcon('cite')}</button><button class="compare-toggle" data-compare="${esc(p.id)}" aria-pressed="${on}" title="Compare" aria-label="Compare ${title}">${paperActionIcon('compare')}${paperActionIcon('selected')}</button></div>`;
  }
  const detailTitle = (p, text) =>
    `<a class="detail-link" href="index.html?paper=${esc(p.id)}" data-detail="${esc(p.id)}">${text}</a>`;

  function repositoryStars(p) {
    return p.github_stars
      .map((r) => {
        const basis =
          r.role === 'official'
            ? 'Official GitHub implementation'
            : ['third_party', 'upstream'].includes(r.role)
              ? r.role.replace('_', ' ') + ' repository'
              : 'Associated GitHub repository';
        const checked = r.checked_at ? ' · checked ' + r.checked_at : ' · snapshot date unrecorded';
        return `<a class="impact-badge star-badge" href="${esc(r.url)}" target="_blank" rel="noopener noreferrer" title="${esc(basis + ' · ' + r.repository + checked)}" aria-label="${esc(basis + ' ' + r.repository + ': ' + r.stars + ' stars' + checked)}">★ ${r.stars.toLocaleString()} · ${esc(r.repository)}</a>`;
      })
      .join('');
  }

  const RANK_LIMIT = 10,
    RANK_STRONG = 3;
  const compact = (n) =>
    n >= 1000 ? (n / 1000).toFixed(n >= 10000 ? 0 : 1).replace(/\.0$/, '') + 'k' : String(n);
  function trackChip(p, interactive = true) {
    if (!p.track?.primary) return '';
    const main = vocabLabel('track', p.track.primary),
      secondary = (p.track.secondary || []).map((id) => vocabLabel('track', id));
    if (!secondary.length)
      return `<span class="track-chips"><span class="track-chip primary" data-track="${esc(p.track.primary)}">${esc(main)}</span></span>`;
    if (!interactive)
      return `<span class="track-chips"><span class="track-chip primary" data-track="${esc(p.track.primary)}" title="Primary: ${esc(main)}; Secondary: ${esc(secondary.join(', '))}">${esc(main)}</span></span>`;
    return `<span class="track-chips"><button type="button" class="track-chip primary track-more" data-track="${esc(p.track.primary)}" aria-expanded="false" aria-label="${esc(main)}; secondary tracks: ${esc(secondary.join(', '))}">${esc(main)} +${secondary.length}</button><span class="track-tooltip" role="tooltip">Primary: ${esc(main)}<br>Secondary: ${esc(secondary.join(', '))}</span></span>`;
  }
  // The strongest qualifying placement: lower rank wins, weekly wins a tie.
  function bestRanking(p) {
    return (
      (p.hf_rankings || [])
        .filter((r) => r.rank <= RANK_LIMIT)
        .sort((a, b) => a.rank - b.rank || (a.period === 'weekly' ? -1 : 1))[0] || null
    );
  }
  function rankBadge(r) {
    if (!r) return '';
    const period = r.period === 'weekly' ? 'Weekly' : 'Daily';
    const basis = `Ranked by Hugging Face upvotes among ${period} Papers of ${r.date} · snapshot ${r.snapshot}`;
    return `<span class="rank-badge ${r.rank <= RANK_STRONG ? 'strong' : 'listed'}" title="${esc(basis)}" aria-label="${esc(`#${r.rank} in Hugging Face ${period} Papers. ${basis}`)}">${icon('hf')} #${r.rank} ${period}</span>`;
  }
  function metricBadges(p, compactView = false) {
    const hf = p.hf_upvotes,
      star = query.starRows(p)[0];
    const parts = [rankBadge(bestRanking(p))];
    if (compactView) {
      if (hf)
        parts.push(
          `<span aria-label="${esc(hf.upvotes)} Hugging Face upvotes">▲ ${esc(compact(hf.upvotes))}</span>`,
        );
      if (star)
        parts.push(`<span aria-label="${esc(star.stars)} GitHub stars">★ ${esc(compact(star.stars))}</span>`);
      return parts.join('');
    }
    if (hf)
      parts.push(
        `<a class="metric-badge hf" href="${esc(hf.url)}" target="_blank" rel="noopener noreferrer" title="${esc('Hugging Face upvotes · snapshot ' + hf.checked_at)}">${icon('hf')} ↑ ${esc(compact(hf.upvotes))}</a>`,
      );
    if (star)
      parts.push(
        `<a class="metric-badge stars" href="${esc(star.url)}" target="_blank" rel="noopener noreferrer" title="${esc((star.role === 'official' ? 'Official implementation' : 'Associated repository') + ' · ' + star.repository + ' · GitHub stars · ' + (star.checked_at ? 'snapshot ' + star.checked_at : 'snapshot date unrecorded'))}">${icon('github')} ★ ${esc(compact(star.stars))}</a>`,
      );
    return parts.join('');
  }
  function venueBadge(p) {
    const preferred = query.identity.preferredPublication(p);
    if (!preferred) return '';
    const year = preferred.year || preferred.date?.slice(0, 4);
    const venue =
      preferred.venue ||
      { conference: 'Conference', journal: 'Journal', workshop: 'Workshop' }[preferred.type];
    const label = venue && year && !venue.includes(String(year)) ? venue + ' ' + year : venue;
    const awards = (preferred.recognition || []).filter(
      (v) => !label?.toLowerCase().includes(v.toLowerCase()),
    );
    return (
      (label ? `<span class="venue-tag">${esc(label)}</span>` : '') +
      awards.map((v) => `<span class="venue-tag award">${esc(v)}</span>`).join('')
    );
  }
  // One badge order everywhere: type, venue/award, HF rank, HF upvotes, GitHub stars.
  function badges(p, compactView = false) {
    return trackChip(p) + venueBadge(p) + metricBadges(p, compactView);
  }
  function curatedMark(p) {
    const memberships = topicTree.reverse?.[p.id] || [];
    if (!memberships.length) return '';
    const list = [...new Set(memberships.map((m) => m.node))].map((id) => topicsById.get(id)).filter(Boolean);
    if (!list.length) return '';
    const [first, ...more] = list;
    const topicButton = (node, primary = false) =>
      `<button type="button" class="curated-mark" data-goto-node="${esc(node.id)}" data-goto-tab="${esc(node.tab)}" aria-label="${esc('Open ' + node.title + ' in Taxonomy')}">${primary ? icon('pin') : ''}<span>${esc(node.title)}</span></button>`;
    return `<div class="curated-topics">${topicButton(first, true)}${more.length ? `<details class="curated-more"><summary aria-label="Show or hide ${more.length} more topics"><span class="curated-more-count">+${more.length}</span><span class="curated-more-close" aria-hidden="true">−</span></summary><div class="curated-topic-list">${more.map((node) => topicButton(node)).join('')}</div></details>` : ''}</div>`;
  }
  function iconLinks(p) {
    const seen = new Map();
    return queryExports
      .cardResources(p)
      .map((r) => {
        const github = /^https:\/\/github\.com\//.test(r.url);
        const base = r.kind === 'hf_paper' ? 'HF' : github && r.kind === 'code' ? 'GitHub' : resourceLabel(r);
        seen.set(base, (seen.get(base) || 0) + 1);
        const label = seen.get(base) > 1 ? `${base} ${seen.get(base)}` : base;
        const glyph = icon(
          r.kind === 'hf_paper'
            ? 'hf'
            : github && r.kind === 'code'
              ? 'github'
              : ['paper', 'source'].includes(r.kind)
                ? 'paper'
                : r.kind,
        );
        return `<a class="icon-link" href="${esc(r.url)}" data-resource="${esc(r.kind)}" target="_blank" rel="noopener noreferrer" title="${esc(label)}" aria-label="${esc(label)} for ${esc(p.short_title || query.identity.preferredTitle(p))} (opens in a new tab)">${glyph}<span>${esc(label)}</span></a>`;
      })
      .join('');
  }

  const vocabLabel = (key, value) =>
    value && typeof value === 'object'
      ? JSON.stringify(value)
      : vocabularies.vocabularies?.[key]?.values?.[value] ||
        String(value ?? 'Not recorded').replaceAll('_', ' ');
  function valueHtml(value, field) {
    if (value === undefined) return '';
    if (value === null) return 'Unknown';
    if (value === true) return 'Yes';
    if (value === false) return 'No';
    if (Array.isArray(value)) {
      if (value.some((item) => item && typeof item === 'object'))
        return value.map((item) => `<div class="fact-entry">${valueHtml(item, field)}</div>`).join('');
      return value.length ? value.map((v) => valueHtml(v, field)).join(' · ') : 'None recorded';
    }
    if (typeof value === 'object') {
      if (value.reference === true) return esc(query.expression.nameLabel(value));
      return renderTree(value, field?.path || '');
    }
    return (
      esc(field?.vocabulary ? vocabLabel(field.vocabulary, value) : value) +
      (field?.unit ? ' ' + esc(field.unit) : '')
    );
  }
  function additionalFacts(record, path, excluded, label) {
    const extra = Object.fromEntries(Object.entries(record).filter(([key]) => !excluded.includes(key)));
    if (!Object.keys(extra).length) return '';
    return factBlock(label, renderTree(extra, path));
  }
  function rowLabel(row, path, fallback) {
    const join = (parts) => [...new Set(parts.filter(Boolean))].join(' · ');
    const terms = (key, values) => (values || []).map((value) => vocabLabel(key, value)).join(', ');
    if (path === 'technical_details.world_states') return row.scope || join(['Modeled world', terms('state_representation', row.representation)]);
    if (path === 'technical_details.conditioning') {
      return join([
        row.target,
        row.signal && vocabLabel('condition_signal', row.signal),
        row.role && vocabLabel('condition_role', row.role),
        terms('condition_stage', row.stages),
        row.timing && vocabLabel('condition_timing', row.timing),
        row.proxy && 'Proxy ' + row.proxy,
        row.source_model && 'Source ' + row.source_model,
        row.configuration && 'Configuration ' + row.configuration,
      ]);
    }
    if (path === 'world_persistence' || path === 'technical_details.world_states.persistence') {
      return join([row.world_state, row.scope && vocabLabel('persistence_scope', row.scope), row.boundary]);
    }
    if (path === 'world_observability' || path === 'technical_details.world_states.observability') {
      return join([
        row.world_state,
        row.observer && vocabLabel('observer', row.observer),
        row.model,
        row.scope,
      ]);
    }
    if (path === 'training_data_uses' || path === 'technical_details.training.stages.data') {
      return join([row.stage, row.name, row.dataset, row.version, row.subset, ...(row.models || [])]);
    }
    if (path === 'dataset_releases' || path === 'dataset_scales') {
      return join([
        row.dataset_name,
        row.dataset,
        row.subset,
        row.scope,
        row.unit && vocabLabel('scale_unit', row.unit),
      ]);
    }
    if (path === 'evaluation_comparisons') {
      return join([row.suite, row.version, row.task, row.split, row.label]);
    }
    if (path === 'technical_details.code_usage') {
      return join([
        row.role && vocabLabel('code_role', row.role),
        terms('code_stage', row.stages),
        row.model,
        row.world_state,
        row.proxy,
        row.component,
      ]);
    }
    return (
      join([
        row.name,
        !row.name && !path.startsWith('technical_details.') && row.id,
        row.label,
        row.suite,
        row.subset,
        row.content,
        row.target,
        row.world_state,
        row.stage,
        row.model,
        row.observer,
        row.scope,
        ...(row.models || []),
        ...(row.world_states || []),
      ]) || fallback
    );
  }
  function factBlock(label, body, className = '') {
    return `<div class="fact-block${className ? ' ' + className : ''}">${label ? `<div class="fact-label">${esc(label)}</div>` : ''}${body}</div>`;
  }
  function renderTree(value, path, names) {
    return Object.entries(value)
      .map(([key, item]) => {
        const next = path ? path + '.' + key : key,
          field = fieldCatalog[next],
          label = field?.label || key.replaceAll('_', ' ');
        if (key === 'taxonomy' && Array.isArray(item) && item.every((node) => typeof node === 'string'))
          return '';
        if (key === 'id' && path.startsWith('technical_details.')) return '';
        if (key === 'observability' && Array.isArray(item)) {
          return sourcedRows(item, ({ observer, model, access, scope, note, evidence, ...other }, source) => {
            const who = [valueHtml(observer, fieldCatalog[next + '.observer']), model && esc(names?.models.get(model) || model)].filter(Boolean);
            const permission = explain(next + '.access', valueHtml(access, fieldCatalog[next + '.access']));
            return `<div class="fact-group"><strong>${who.join(' · ')} · ${permission} access</strong>
              ${scope ? '<p>' + explain(next + '.scope', esc(scope)) + '</p>' : ''}
              ${note ? '<p>' + esc(note) + '</p>' : ''}${renderTree(other, next, names)}${source}</div>`;
          });
        }
        if (next === 'technical_details.video_generation.configurations') {
          return sourcedRows(item, ({ id, delivery, resolution, duration_seconds, frame_rate, chunk_frames,
            generation_throughput, context, granularity, note, evidence, ...rest }, source) => {
            const format = (key, value) => explain(next + '.' + key, valueHtml(value, fieldCatalog[next + '.' + key]));
            const specs = [format('delivery', delivery), esc(resolution), format('duration_seconds', duration_seconds),
              frame_rate && 'Playback ' + format('frame_rate', frame_rate),
              generation_throughput && 'Generation ' + format('generation_throughput', generation_throughput),
              chunk_frames && esc(chunk_frames) + ' frames per chunk'].filter(Boolean);
            const prose = [granularity, context, note].filter(Boolean).map((v) => '<p>' + esc(v) + '</p>').join('');
            return `<div class="fact-group"><strong>${specs.join(' · ')}</strong>${prose}${renderTree(rest, next, names)}${source}</div>`;
          });
        }
        if (key === 'persistence' && Array.isArray(item)) return persistenceRows(item, next);
        if (key === 'evidence') return '<p>' + evidenceLink(item) + '</p>';
        if (key === 'reference')
          return `<p><strong>Reference</strong>${referenceLink({ reference: item })}</p>`;
        if (Array.isArray(item) && item.some((row) => row && typeof row === 'object')) {
          const heading = `${label} (${item.length})`;
          if (next === 'technical_details.models')
            return modelTable(item, next, heading);
          if (next === 'technical_details.training.stages' && names) return stageTable(item, next, names);
          if (key === 'scale' && item.every((m) => m.unit && m.qualifier)) {
            return sourcedRows(item, (measure, citation) => {
              const purpose = measure.purpose && vocabLabel('dataset_purpose', measure.purpose);
              const quantity = scaleLabel([{ ...measure, scope: null, unit: measure.unit.replaceAll('_', ' ') }]);
              const description = [explain(next + '.scope', esc(measure.scope)), esc(purpose)].filter(Boolean).join(' · ');
              return `<p><strong>${esc(quantity)}</strong>${description ? ' · ' + description : ''}${citation}</p>`;
            }, 'Measures');
          }
          if (key === 'comparisons') {
            const comparisons = sourcedRows(item, ({ label, result_source, evidence, ...fields }, citation) => {
              const result = valueHtml(result_source, fieldCatalog[next + '.result_source']);
              return `<div>${esc(label)}${result ? ' · ' + result : ''}${citation}${renderTree(fields, next, names)}</div>`;
            });
            return factBlock('Compared with', comparisons);
          }
          const rows = item.map((row) => {
            if (!row || typeof row !== 'object') return `<p>${valueHtml(row, field)}</p>`;
            if (typeof row.name !== 'string' && typeof row.id !== 'string')
              return `<div class="fact-group">${renderTree(row, next, names)}</div>`;
            const { name, id, ...rest } = row;
            const title = esc(name || (next.startsWith('technical_details.') ? '' : id));
            return `<div class="fact-group">${title ? `<strong>${title}</strong>` : ''}${renderTree(rest, next, names)}</div>`;
          });
          return factBlock(heading, rows.join(''));
        }
        if (item && typeof item === 'object' && !Array.isArray(item))
          return factBlock(label, renderTree(item, next, names));
        const lookup = names && (['model', 'models'].includes(key) ? names.models : ['dataset', 'datasets'].includes(key) ? names.datasets : null);
        const resolve = (v) => lookup?.get(v) || v;
        const text = valueHtml(Array.isArray(item) ? item.map(resolve) : resolve(item), field);
        if (key === 'note') return `<p class="fact-note">${text}</p>`;
        return `<p class="fact-line"><strong>${explain(next, esc(label))}:</strong> ${text}</p>`;
      })
      .join('');
  }
  function boundEntries(p, path) {
    const field = fieldCatalog[path];
    if (!field) return [];
    const projection = field.derived ? query.project(p, topicTree, null, papers) : p;
    let entries = [{ value: projection, labels: [] }],
      prefix = '';
    for (const part of path.split('.')) {
      prefix = prefix ? prefix + '.' + part : part;
      entries = entries.flatMap(({ value, labels }) => {
        if (value == null || !Object.hasOwn(value, part)) return [];
        const item = value[part];
        if (field.collections.includes(prefix))
          return (item || []).map((row) => ({
            value: row,
            labels: [...labels, rowLabel(row, prefix, part)],
          }));
        return [{ value: item, labels }];
      });
    }
    return entries;
  }
  function boundField(p, path) {
    const entries = boundEntries(p, path);
    const key = path.split('.')[1];
    if (path === 'technical_details.' + key && [
      'world_states', 'conditioning', 'code_usage', 'simulation', 'proxies', 'memory',
      'reconstruction', 'agentic_construction', 'evaluations', 'world_representation', 'acceleration', 'video_generation',
    ].includes(key)) {
      const names = readingNames(p, query.technical(p));
      const records = entries.flatMap(({ value }) => value).filter(Boolean);
      return sourcedRows(records, (record, source) =>
        `<div class="bound-fact">${readingEntry(key, record, source, names)}</div>`, 'Items');
    }
    if (path === 'technical_details.world_states.persistence')
      return persistenceRows(entries.flatMap(({ value }) => value), path);
    return entries
      .map(({ value, labels }) => {
        const label = labels.length && !path.endsWith('.scope') ? '<strong>' + esc(labels.join(' / ')) + ':</strong> ' : '';
        return `<div class="bound-fact">${label}${explain(path, valueHtml(value, fieldCatalog[path]))}</div>`;
      })
      .join('');
  }
  function scaleLabel(scale) {
    if (!scale) return 'Not recorded';
    return (
      scale
        .map((m) => {
          const number =
            m.qualifier === 'range'
              ? `${m.minimum}–${m.maximum}`
              : m.qualifier === 'at_least'
                ? `≥ ${m.minimum ?? m.value}`
                : m.qualifier === 'at_most'
                  ? `≤ ${m.maximum ?? m.value}`
                  : `${m.qualifier === 'approximate' ? '≈ ' : ''}${m.value}`;
          return `${number} ${m.unit}${m.scope ? ' (' + m.scope + ')' : ''}`;
        })
        .join(' · ') || 'Not recorded'
    );
  }
  function datasetScale(d) {
    const values = [d.scale ? scaleLabel(d.scale) : null, d.scale_note].filter(Boolean);
    if (values.length) return values.join(' · ');
    return d.scale_note === null ? 'Scale unconfirmed' : 'Not recorded';
  }
  function accessBadge(access) {
    return `<span class="dataset-access ${esc(access || 'unknown')}">${esc(access === 'unknown' ? 'Unconfirmed' : vocabLabel('dataset_access', access))}</span>`;
  }
  function datasetCoverage(d) {
    return d.coverage ? 'Release coverage: ' + vocabLabel('release_coverage', d.coverage) : null;
  }
  function datasetParent(p, d) {
    const parent = query.technical(p).datasets?.find((candidate) => candidate.id === d.parent);
    return parent ? 'Subset of ' + parent.name : null;
  }
  function datasetUrl(p, d) {
    return query.identity.resourceUrl(p, d.resource);
  }
  function datasetReleases(p, d) {
    const relevant = query.matchedReleases(p, d, state, topicTree, papers);
    return relevant
      .map(
        (r) =>
          `<div class="dataset-release"><strong>${esc(r.subset)}</strong> ${releaseBadge(r)}<span class="dataset-meta">${esc([r.purpose?.map((v) => vocabLabel('dataset_purpose', v)).join(', '), r.scale && scaleLabel(r.scale)].filter(Boolean).join(' · '))}${resourceReference(p, r.resource)}${evidenceLink(r.evidence)}</span></div>`,
      )
      .join('');
  }
  function displayedDatasets(p, rows = query.datasetRows(p)) {
    const rowsForEntity = query.entityRows(p, state, { entity: 'datasets', topicTree, papers });
    return rows.filter((row) =>
      rowsForEntity.some((match) =>
        match.id ? match.id === row.id : match.indexed_resource && match.resource === row.resource,
      ),
    );
  }
  function datasetEntries(p, field) {
    const rows = query.datasetRows(p),
      matching = new Set(displayedDatasets(p, rows));
    const entry = (d) =>
      `<div class="dataset-entry">${datasetUrl(p, d) ? `<a href="${esc(datasetUrl(p, d))}" target="_blank" rel="noopener noreferrer">${esc(d.name)} ↗</a>` : `<strong>${esc(d.name)}</strong>`}${field === 'data' ? ` ${accessBadge(d.access)}${datasetParent(p, d) ? `<span class="dataset-meta">${esc(datasetParent(p, d))}</span>` : ''}${d.coverage ? `<span class="dataset-meta">${esc(datasetCoverage(d))}</span>` : ''}${d.purpose?.length ? `<span class="dataset-meta">${esc(d.purpose.map((v) => vocabLabel('dataset_purpose', v)).join(' · '))}</span>` : ''}${datasetReleases(p, d)}` : ''}${field === 'scale' ? `<span class="dataset-meta">${esc(datasetScale(d))}</span>` : ''}</div>`;
    if (!rows.length) return '';
    const matched = rows.filter((d) => matching.has(d)),
      other = rows.filter((d) => !matching.has(d));
    return (
      matched.map(entry).join('') +
      (other.length
        ? `<details><summary>${other.length} other dataset${other.length === 1 ? '' : 's'}</summary>${other.map(entry).join('')}</details>`
        : '')
    );
  }
  // An empty string means nothing is recorded.
  function fieldHtml(p, field) {
    const list = (values, fmt = (v) => esc(v)) =>
      values
        .filter((v) => v != null && v !== '')
        .map((v) => `<div>${fmt(v)}</div>`)
        .join('');
    const tick = (kind) => {
      const value = query.project(p, topicTree, null, papers)[kind].linked;
      return value === true ? '<span class="cmp-yes">✓</span>' : value === false ? 'No link recorded' : '';
    };
    const path = searchUI.displayFields[field]?.path || field;
    switch (field) {
      case 'code_role':
      case 'representation':
      case 'dynamics':
      case 'feedback':
      case 'interaction':
      case 'evaluation':
      case 'domain': {
        const { derived, vocabulary } = fieldCatalog[path];
        const record = derived ? query.project(p, topicTree, null, papers) : p;
        return esc(
          query
            .valuesAt(record, path)
            .map((v) => vocabLabel(vocabulary, v))
            .join(' · '),
        );
      }
      case 'track':
        return p.track?.primary
          ? `<span class="track-chip primary" data-track="${esc(p.track.primary)}">${esc(vocabLabel('track', p.track.primary))}</span>`
          : '';
      case 'secondary_track':
        return esc((p.track?.secondary || []).map((v) => vocabLabel('track', v)).join(' · '));
      case 'contributions':
        return (p.contributions || []).length
          ? `<ol class="cell-list">${p.contributions.map((c) => `<li>${esc(c)}</li>`).join('')}</ol>`
          : '';
      case 'date':
        return p.published
          ? `<time datetime="${esc(p.published)}" title="${esc(dateBasis(p))}">${esc(p.published)}</time>`
          : '';
      case 'venue':
        return venueBadge(p);
      case 'github_stars': {
        const value = query.starCount(p);
        return value == null ? '' : esc(value.toLocaleString('en-US'));
      }
      case 'hf_upvotes':
        return p.hf_upvotes?.upvotes == null ? '' : esc(p.hf_upvotes.upvotes.toLocaleString('en-US'));
      case 'authors':
        return esc(query.identity.preferredAuthors(p).join(', '));
      case 'taxonomy': {
        const titles = (topicTree.reverse?.[p.id] || [])
          .map((m) => topicsById.get(m.node)?.title)
          .filter(Boolean);
        return esc([...new Set(titles)].join(' · '));
      }
      case 'tldr':
        return esc(p.tldr || '');
      case 'abstract':
        return esc(p.abstract || '');
      case 'tasks':
        return esc((p.tasks || []).map((t) => vocabLabel('task', t)).join(' · '));
      case 'links': {
        const html = iconLinks(p);
        return html ? `<div class="icon-links">${html}</div>` : '';
      }
      case 'code':
        return tick('code');
      case 'data_link':
        return tick('data');
      case 'weights':
        return tick('weights');
      case 'components':
        return list(
          (p.components || []).filter((c) => c.release),
          (c) => `${esc(vocabLabel('component_kind', c.kind))} ${releaseBadge(c.release)}`,
        );
      case 'resource_status':
        return p.resource_status?.status
          ? esc(vocabLabel('resource_status', p.resource_status.status).replaceAll('_', ' '))
          : '';
      case 'delivery':
        return esc(
          query
            .deliveryModes(p)
            .map((v) => vocabLabel('delivery', v))
            .join(' · '),
        );
      case 'training_methods':
        return boundField(p, 'technical_details.training.reported_methods') + boundField(p, path);
      case 'model_roles':
        return sourcedRows(query.technical(p).models || [], (m, citation) => {
          const roles = (m.roles || []).map((role) => vocabLabel('model_role', role)).join(', ');
          return `<div><strong>${esc(m.name || m.id)}</strong>${roles ? ' · ' + esc(roles) : ''}${citation}</div>`;
        }, 'Models');
      case 'training_stages': {
        const stages = query.technical(p).training?.stages || [];
        return sourcedRows(stages, (stage, citation, i) => {
          const title = stage.name || (stage.kind && vocabLabel('training_kind', stage.kind)) || 'Training';
          const methods = stage.methods?.map((v) => vocabLabel('training_method', v)).join(', ');
          return `<div class="bound-fact"><strong>${i + 1}. ${esc(title)}</strong>${methods ? ' · ' + esc(methods) : ''}${citation}</div>`;
        });
      }
      case 'data':
        return sourcedRows(query.technical(p).datasets || [], (d, citation) =>
          `<div><strong>${esc(d.name)}</strong> ${accessBadge(d.access)}${citation}</div>`, 'Datasets');
      case 'scale':
        return list(query.technical(p).datasets || [], (d) => esc(datasetScale(d)));
      case 'dataset_purpose':
        return list(query.technical(p).datasets || [], (d) =>
          esc(d.purpose?.map((v) => vocabLabel('dataset_purpose', v)).join(', ') || ''),
        );
      case 'benchmarks':
        return list(query.technical(p).benchmarks || [], (b) =>
          `<strong>${esc(b.name)}</strong> <a class="fact-evidence" href="${esc(b.source)}" target="_blank" rel="noopener noreferrer">Protocol ↗</a>`);
      case 'benchmark_input':
        return list((query.technical(p).benchmarks || []).map((b) => b.input));
      case 'benchmark_artifact':
        return list((query.technical(p).benchmarks || []).map((b) => b.artifact));
      case 'benchmark_evidence':
        return list((query.technical(p).benchmarks || []).map((b) => b.checks));
      case 'runtime':
        return esc(query.technical(p).performance_note || '');
      case 'verified':
        return p.verification
          ? esc(`${p.verification.checked} · ${String(p.verification.basis || '').replaceAll('_', ' ')}`)
          : '';
      case 'added':
        return esc(p.added || '');
    }
    return boundField(p, path);
  }
  function tagValues(p, field) {
    const paths =
      field === 'training_methods'
        ? ['technical_details.training.reported_methods', 'technical_details.training.stages.methods']
        : field === 'base_models'
          ? ['technical_details.base_model_names', 'technical_details.models.base_models']
          : [searchUI.displayFields[field].path];
    const tags = [];
    for (const path of paths) {
      const descriptor = fieldCatalog[path];
      if (!descriptor) continue;
      for (const { value, labels } of boundEntries(p, path)) {
        for (const raw of [value].flat()) {
          const value = raw?.reference === true ? query.expression.nameLabel(raw) : raw;
          if (value === undefined || value === '' || (typeof value === 'object' && value !== null)) continue;
          const name =
            value === null
              ? 'Unknown'
              : typeof value === 'boolean'
                ? value
                  ? 'Released'
                  : 'Not released'
                : descriptor.vocabulary
                  ? vocabLabel(descriptor.vocabulary, value)
                  : String(value);
          const prefix = labels.length
            ? labels.join(' / ')
            : {
                dataset_access: 'Data',
                base_models: 'Base',
                code_release: 'Code',
                weights_release: 'Weights',
                training_methods: 'Training',
              }[field];
          const text = prefix ? `${prefix} · ${name}` : name;
          const title = `${searchUI.displayFields[field].title}: ${text}`;
          const filter =
            descriptor.queryable && !labels.length && (value !== null || descriptor.type === 'boolean')
              ? query.clause(
                  path,
                  typeof value === 'boolean' ? (value ? 'yes' : 'no') : value === null ? 'unknown' : value,
                  fieldCatalog,
                )
              : null;
          if (!tags.some((tag) => tag.text === text && tag.filter === filter))
            tags.push({ text, title, filter });
        }
      }
    }
    return tags;
  }
  function cardTags(p) {
    const groups = display.tags.map((id) => tagValues(p, id)).filter((tags) => tags.length);
    const tags = [...groups.map((tags) => tags[0]), ...groups.flatMap((tags) => tags.slice(1))];
    if (!tags.length) return '';
    return `<div class="card-tags" role="group" aria-label="Paper tags">${tags
      .map((tag, index) => {
        const attrs = `class="card-tag" title="${esc(tag.title)}"${index >= 3 ? ' hidden' : ''}`;
        return tag.filter
          ? `<button type="button" ${attrs} data-tag-query="${esc(tag.filter)}">${esc(tag.text)}</button>`
          : `<span ${attrs}>${esc(tag.text)}</span>`;
      })
      .join(
        '',
      )}<button type="button" class="tag-more" data-expand-tags aria-expanded="false" aria-label="Show all ${tags.length} tags"${tags.length <= 3 ? ' hidden' : ''}>+${Math.max(1, tags.length - 3)}</button></div>`;
  }
  function dateBasis(p) {
    return p.date_basis === 'arxiv_first_submission'
      ? 'First arXiv submission'
      : p.date_basis === 'official_release'
        ? 'First documented official release'
        : 'Date unconfirmed';
  }
  function matchedFactPanel(p, collapsed = false) {
    if (!state.ast) return '';
    const rows = query.paperWitnesses(p, state, { topicTree, papers }).map(({ row, field, condition }) => {
      const label = rowLabel(row, field.path, field.label);
      return `<p><strong>${esc(label)}</strong> · ${esc(query.expression.print(condition))}${evidenceLink(row.evidence)}</p>`;
    });
    return rows.length
      ? `<details class="matched-facts"${collapsed ? '' : ' open'}><summary>Matching facts (${rows.length})</summary>${rows.join('')}</details>`
      : '';
  }
  function authorMatches(p, collapsed = false) {
    const matches = query.authorMatches(p, state.author_term);
    if (!matches.length) return '';
    return `<details class="matched-facts author-matches" aria-label="Matched author wording"${collapsed ? '' : ' open'}><summary>Matched author wording</summary>${matches
      .map((row) => {
        const offset = row.text.toLocaleLowerCase().indexOf(state.author_term.toLocaleLowerCase());
        const start = Math.max(0, offset - 65),
          end = Math.min(row.text.length, offset + state.author_term.length + 85);
        return `<p><strong>${esc(row.field)}</strong>${row.speaker ? ' · ' + esc(row.speaker) : ''} · ${row.source ? `<a href="${esc(row.source)}" target="_blank" rel="noopener noreferrer">${esc(row.location || 'Source')} ↗</a>` : ''}<br>${start ? '…' : ''}${esc(row.text.slice(start, end))}${end < row.text.length ? '…' : ''}</p>`;
      })
      .join('')}</details>`;
  }
  function cardLinks(p) {
    return `<div class="card-links"><div class="icon-links">${iconLinks(p)}</div>${paperActions(p)}</div>`;
  }

  // Cards keep the same header, title, summary and resource actions.
  function paperCard(p) {
    return `<article class="paper-card" data-paper="${esc(p.id)}" data-month="${p.published ? p.published.slice(0, 7) : 'unknown'}">
      <div class="record-topline"><div class="topline-facts">${p.published ? fieldHtml(p, 'date') : 'Date TBC'}${badges(p)}</div>${curatedMark(p)}</div>
      <h3>${detailTitle(p, highlighted(query.identity.preferredTitle(p)))}</h3>
      <p class="paper-summary">${highlighted(p.tldr)}</p>
      ${matchedFactPanel(p)}${authorMatches(p)}
      <div class="paper-card-bottom">${cardTags(p)}${cardLinks(p)}</div></article>`;
  }

  function results(items, sort) {
    if (!items.length)
      return {
        html: `<div class="empty-state"><h3>No matching records</h3><p>Use fewer words or remove a filter. Missing metadata can limit the results.</p><button data-reset class="button primary">Clear query</button></div>`,
        groups: [],
      };
    const rows = new Map();
    for (const paper of items) {
      const key = searchUI.sortGroup(paper, sort);
      if (!rows.has(key)) rows.set(key, []);
      rows.get(key).push(paper);
    }
    const groups = Array.from(rows, ([key, list]) => ({ key, id: groupId(key, sort), count: list.length }));
    if (view === 'table') {
      const anchors = new Map(groups.map(({ key, id }) => [rows.get(key)[0], id]));
      return { html: matrix(items, anchors), groups };
    }
    const html = groups
      .map(
        ({ key, id, count }) =>
          `<h2 class="month-heading" id="${esc(id)}" data-group-heading="${esc(key)}"><span>${esc(key)}</span><span class="month-count">${count}</span></h2><div class="month-group">${rows.get(key).map(paperCard).join('')}</div>`,
      )
      .join('');
    return { html, groups };
  }
  function groupId(key, sort) {
    return ['newest', 'oldest'].includes(sort)
      ? 'commit-' + (key === 'Date TBC' ? 'unknown' : key)
      : 'group-' + String(key).replace(/[^\w]+/g, '-');
  }
  // A Taxonomy pick reads like a reference: title, the editorial reason, then a quiet meta line.
  function memberCard(p, member, object) {
    const kind = member.dataset ? 'Dataset' : member.benchmark ? 'Benchmark' : null;
    return `<li class="member-card" data-paper="${esc(p.id)}">
      <div class="member-title">${detailTitle(p, esc(object?.name || query.identity.preferredTitle(p)))}${object && object.name !== p.short_title ? `<span class="member-object"> · ${kind} in ${esc(p.short_title)}</span>` : ''}</div>
      ${member.reason ? `<p class="member-reason">${esc(member.reason)}</p>` : ''}
      <div class="member-meta"><time>${esc(date(p))}</time>${badges(p, true)}${cardLinks(p)}</div></li>`;
  }
  return {
    results,
    paperDetail,
    comparison,
    fieldHtml,
    tagValues,
    trackChip,
    rankBadge,
    memberCard,
    bestRanking,
    icon,
  };
}
