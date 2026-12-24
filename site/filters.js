import * as query from './query.js';
import { $, esc, openDialog } from './dom.js';

export function bindFilters(
  { searchUI, topicTree, papers, parse, vocabularies },
  {
    browseFields,
    categoryButtons,
    facetCaption,
    facetDefinitions,
    facetOptionValue,
    infoButton,
    matchesField,
  },
  { hideSuggestions, queryOptions, countLabel, commitDraft, commitCommand, queryEditor, currentQuery },
) {
  const dialog = $('#filter-dialog'),
    panel = $('#home-facets');
  const fields = vocabularies.fields;
  const definitions = new Map(
    [...facetDefinitions].filter(([path]) => {
      // The code role facet combines per-component roles with the paper summary.
      if (path === 'technical_details.code_roles') return false;
      const field = fields[path];
      return (
        field?.queryable &&
        (Object.hasOwn(browseFields, path) ||
          field.vocabulary ||
          field.options ||
          field.reference_name ||
          field.format === 'date' ||
          ['boolean', 'number', 'integer'].includes(field.type))
      );
    }),
  );
  const resources = ['code.linked', 'data.linked', 'weights.linked', 'public_data'].filter((path) =>
    definitions.has(path),
  );
  const common = [...resources, 'domains', 'track.primary', 'year'].filter((path) => definitions.has(path));
  const groups = new Map([['common', { label: 'Common', paths: common }]]);
  for (const label of searchUI.fieldGroups()) {
    const paths = [...definitions.keys()].filter((path) => fields[path].group === label);
    if (paths.length) groups.set(label, { label, paths });
  }
  const title = (path) => {
    if (browseFields[path]) return browseFields[path][0];
    const field = fields[path],
      parent = field.collections.at(-1) || path.split('.').slice(0, -1).join('.');
    return parent && fields[parent] ? fields[parent].label + ' · ' + field.label : field.label;
  };
  let choices = new Map(),
    base = '',
    original = '',
    dirty = false,
    category = 'common',
    filterText = '',
    generation = 0;
  const blank = () => ({ values: new Set() });
  const choice = (path) => choices.get(path) || blank();
  const quoteValue = facetOptionValue,
    caption = facetCaption;
  const text = (draft = choices) => {
    const conditions = query.facetText(draft, fields);
    return base && conditions ? '(' + base + ') and ' + conditions : base || conditions;
  };
  function draftText() {
    return dirty ? text() : original;
  }
  function counts(command) {
    const parsed = parse(command);
    if (parsed.errors.length) throw Error(parsed.errors[0]);
    const result = query.select(papers, parsed, queryOptions(parsed));
    return result.papers.length;
  }
  function setInitial(command) {
    original = command;
    const parsed = parse(command);
    if (parsed.errors.length) throw Error(parsed.errors[0]);
    // Keep predicates without a matching control together in the query bar.
    const editable = new Map(definitions);
    let reconstructed = query.facetDraft(parsed.ast, editable);
    for (const [path, entry] of reconstructed.choices) {
      const field = editable.get(path);
      const range =
        field.format === 'date' || (['number', 'integer'].includes(field.type) && path !== 'year');
      if (
        range
          ? entry.values.size
          : entry.min !== undefined ||
            entry.max !== undefined ||
            [...entry.values].some((value) => !fieldOptions(field).some((row) => row.value === value))
      )
        editable.delete(path);
    }
    if (editable.size !== definitions.size) reconstructed = query.facetDraft(parsed.ast, editable);
    choices = reconstructed.choices;
    base = reconstructed.remainder ? query.expression.print(reconstructed.remainder) : '';
    dirty = false;
  }
  function updateChoice(path, change) {
    const previous = choice(path),
      next = { ...previous, values: new Set(previous.values) };
    change(next);
    if (next.values.size || next.min !== undefined || next.max !== undefined) choices.set(path, next);
    else choices.delete(path);
    dirty = true;
    refresh();
  }
  const cachedOptions = new Map();
  const reviewLabels = {
    primary_metadata: 'Publication metadata',
    primary_abstract: 'Abstract',
    official_project: 'Project page',
    full_text: 'Full text',
  };
  const single = (path, value) => new Map([[path, { values: new Set([value]) }]]);
  // Count real matches once per field, including derived values and nested collections.
  function fieldOptions(field) {
    const path = field.path;
    if (!cachedOptions.has(path)) {
      const rows = resources.includes(path)
        ? [{ value: 'yes', label: title(path) }]
        : field.type === 'boolean'
          ? [...field.options, ...(field.nullable ? [{ value: 'unknown', label: 'Unknown' }] : [])]
          : field.options;
      const available = [];
      for (const row of rows) {
        if (row.value === 'missing') continue;
        const value = quoteValue(field, row.value);
        const example = query.facetText(single(path, value), fields);
        if (browseFields[path]) {
          // Keep the compact common-browsing options ordered by observed
          // frequency. Larger technical groups count visible options lazily.
          const count = query.select(papers, parse(example), { entity: 'papers', topicTree, papers }).papers
            .length;
          if (count) available.push({ value, label: reviewLabels[row.value] || row.label, count, example });
        } else available.push({ value, label: reviewLabels[row.value] || row.label, count: '—', example });
      }
      if (browseFields[path] && path !== 'year') available.sort((a, b) => b.count - a.count);
      cachedOptions.set(path, available);
    }
    return cachedOptions.get(path);
  }
  function option(path, row) {
    const checked = choice(path).values.has(row.value);
    return `<label class="facet-option"><input type="checkbox" data-facet-path="${esc(path)}" data-facet-value="${esc(row.value)}" aria-label="${esc(title(path) + ': ' + row.label)}"${checked ? ' checked' : ''}><span>${esc(row.label)}</span><span class="facet-count" aria-hidden="true">${row.count}</span></label>`;
  }
  function heading(path, example, root) {
    const name = root && path.slice(0, path.lastIndexOf('.')) === root ? fields[path].label : title(path);
    return `<h4><span data-info="${esc(path)}" data-example="${esc(example)}">${esc(name)}</span>${infoButton(path, name, example)}</h4>`;
  }
  function renderField(path, search, root) {
    const field = definitions.get(path);
    const match = matchesField(search, path, title(path), field.group);
    const date = field.format === 'date',
      numeric = ['number', 'integer'].includes(field.type) && path !== 'year';
    let body;
    if (date || numeric) {
      if (!match) return '';
      const input = date ? 'date' : 'number',
        current = choice(path);
      const example = query.facetText(
        new Map([[path, { values: new Set(), min: date ? new Date().getFullYear() + '-01-01' : 100 }]]),
        fields,
      );
      const step = field.type === 'number' ? ' step="any"' : '';
      body =
        heading(path, example, root) +
        `<div class="facet-range"><label>From<input type="${input}"${step} data-facet-range="min" data-facet-path="${esc(path)}" value="${esc(current.min ?? '')}"></label><label>To<input type="${input}"${step} data-facet-range="max" data-facet-path="${esc(path)}" value="${esc(current.max ?? '')}"></label></div>`;
      if (date)
        body += `<div class="facet-quick"><button type="button" data-facet-period="year" data-facet-path="${esc(path)}">This year</button><button type="button" data-facet-period="past" data-facet-path="${esc(path)}">Past year</button></div>`;
    } else {
      if (!match && !field.options.some((row) => row.label.toLowerCase().includes(search))) return '';
      const rows = fieldOptions(field).filter((row) => match || row.label.toLowerCase().includes(search));
      if (!rows.length) return '';
      const selected = choice(path).values;
      const limit = search && !match ? rows.length : 6;
      const visible = rows.filter((row, i) => i < limit || selected.has(row.value));
      const extra = rows.filter((row, i) => i >= limit && !selected.has(row.value));
      body =
        heading(path, rows[0].example, root) +
        `<div class="facet-options">${visible.map((row) => option(path, row)).join('')}</div>`;
      if (extra.length)
        body += `<div class="facet-options" hidden>${extra.map((row) => option(path, row)).join('')}</div><button type="button" class="text-link facet-more" data-more-options="${extra.length}" aria-expanded="false">Show ${extra.length} more</button>`;
    }
    return `<section class="facet-field" data-field-path="${esc(path)}">${body}</section>`;
  }
  function renderModules(paths) {
    const modules = new Map();
    let summary = '';
    for (const path of paths) {
      if (fields[path].reported) {
        summary += renderField(path, '');
        continue;
      }
      const root = searchUI.moduleRoot(path);
      if (!modules.has(root)) modules.set(root, []);
      modules.get(root).push(path);
    }
    return (
      summary +
      [...modules]
        .map(([root, items]) => {
          const content = items.map((path) => renderField(path, '', root)).join('');
          if (!content) return '';
          if (items.length === 1 && items[0] === root) return content;
          return `<section class="facet-module" data-module="${esc(root)}"><h4>${esc(fields[root]?.label || root.replaceAll('_', ' '))}</h4>${content}</section>`;
        })
        .join('')
    );
  }
  function renderCategory() {
    const search = filterText.trim().toLowerCase();
    const group = groups.get(category) || groups.get('common');
    const paths = search ? [...definitions.keys()] : group.paths;
    const technical = searchUI.technicalGroups(fields);
    $('#filter-navigation').innerHTML = categoryButtons(groups, search ? '' : category, 'filter');
    const links = resources
      .filter((path) => paths.includes(path) && matchesField(search, path, title(path), 'Resources'))
      .map((path) => {
        const row = fieldOptions(definitions.get(path))[0];
        return row
          ? `<div class="facet-link" data-field-path="${esc(path)}">${option(path, row)}${infoButton(path, row.label, row.example)}</div>`
          : '';
      })
      .join('');
    const quick = links
      ? `<section class="facet-field facet-shortcuts"><h4>Available links & data</h4>${links}</section>`
      : '';
    const content =
      !search && technical.includes(category)
        ? renderModules(paths)
        : paths
            .filter((path) => !resources.includes(path))
            .map((path) => renderField(path, search))
            .join('');
    $('#facet-body').innerHTML =
      `<h3>${search ? 'Search results' : esc(group.label)}</h3>${quick + content || '<p class="muted">No matching filters.</p>'}`;
    $('#facet-body').scrollTop = 0;
    refresh();
  }
  function renderChips() {
    const chips = [...choices].map(([path, entry]) => {
      const field = definitions.get(path);
      if (!field) return '';
      const values = [...entry.values].map((value) => caption(field, value));
      if (entry.min !== undefined && entry.max !== undefined) values.push(entry.min + ' – ' + entry.max);
      else if (entry.min !== undefined) values.push('≥ ' + entry.min);
      else if (entry.max !== undefined) values.push('≤ ' + entry.max);
      const name = title(path);
      const label =
        resources.includes(path) && entry.values.size === 1 && entry.values.has('true')
          ? name
          : name + ' · ' + values.join(' / ');
      return `<span class="facet-chip"><button type="button" data-facet-edit="${esc(path)}" title="${esc(label)}" aria-label="Edit ${esc(label)}">${esc(label)}</button><button type="button" data-facet-remove="${esc(path)}" aria-label="Remove ${esc(field.label)} filter">×</button></span>`;
    });
    if (base)
      chips.unshift(
        '<button type="button" class="facet-chip" data-facet-base aria-label="Remove custom query">Query expression <span aria-hidden="true">×</span></button><button type="button" class="text-link" id="facet-edit-query">Edit in Query Bar</button>',
      );
    $('#facet-chips').innerHTML = chips.join('');
    $('#facet-chips').hidden = !chips.length;
    $('#filter-clear').disabled = !chips.length;
    for (const button of panel.querySelectorAll('[data-filter-category]')) {
      const count = groups
        .get(button.dataset.filterCategory)
        .paths.filter((path) => choices.has(path)).length;
      button.querySelector('.nav-count').textContent = count || '';
    }
  }
  function refresh() {
    generation++;
    const frame = generation;
    for (const input of panel.querySelectorAll('[data-facet-value]'))
      input.checked = choice(input.dataset.facetPath).values.has(input.dataset.facetValue);
    for (const input of panel.querySelectorAll('[data-facet-range]')) {
      const value = choice(input.dataset.facetPath)[input.dataset.facetRange] ?? '';
      if (input !== document.activeElement) input.value = String(value);
    }
    renderChips();
    let total;
    try {
      for (const [path, { min, max }] of choices) {
        if (min !== undefined && max !== undefined && min > max)
          throw Error(definitions.get(path).label + ' · The start must come before or equal the end.');
      }
      total = counts(draftText());
      $('#filter-done').disabled = false;
      $('#filter-done').textContent = 'Show ' + countLabel(total, 'papers');
      $('#facet-status').textContent = currentQuery().errors.length && !dirty ? 'Last valid query.' : '';
    } catch (error) {
      $('#facet-status').textContent = error.message;
      $('#filter-done').disabled = true;
      $('#filter-done').textContent = 'Show results';
      return;
    }
    const options = [...panel.querySelectorAll('.facet-option')].filter(
      (row) => !row.hidden && row.getClientRects().length,
    );

    // Count choices in small batches so typing, scrolling and clicking stay responsive.
    function batch() {
      if (frame !== generation || !dialog.open) return;
      const start = performance.now();
      while (options.length && performance.now() - start < 10) {
        const row = options.shift(),
          input = row.querySelector('input'),
          path = input.dataset.facetPath,
          value = input.dataset.facetValue;
        const displayed = row.querySelector('.facet-count');
        try {
          // Each option counts just that value with the other fields applied.
          if (input.checked && choice(path).values.size === 1) displayed.textContent = total.toLocaleString();
          else {
            const next = new Map(choices);
            next.set(path, { values: new Set([value]) });
            displayed.textContent = counts(text(next)).toLocaleString();
          }
          input.disabled = !input.checked && displayed.textContent === '0';
        } catch {
          displayed.textContent = '—';
        }
      }
      if (options.length) requestAnimationFrame(batch);
    }
    requestAnimationFrame(batch);
  }
  $('#filter-open').onclick = () => {
    commitDraft();
    hideSuggestions();
    setInitial(currentQuery().text);
    category = 'common';
    filterText = '';
    $('#filter-field-search').value = '';
    openDialog(dialog);
    renderCategory();
    if (!matchMedia('(pointer:coarse)').matches) $('#filter-field-search').focus();
  };
  $('#filter-cancel').onclick = () => dialog.close();
  $('#filter-clear').onclick = () => {
    choices.clear();
    base = '';
    dirty = true;
    refresh();
  };
  $('#filter-done').onclick = () => {
    const command = draftText();
    dialog.close();
    if (dirty || command !== currentQuery().text) commitCommand(command, { scroll: false });
  };
  dialog.addEventListener('close', () => {
    generation++;
  });
  dialog.addEventListener('input', (event) => {
    const el = event.target;
    if (el.id === 'filter-field-search') {
      filterText = el.value;
      renderCategory();
    }
    if (el.hasAttribute('data-facet-range')) {
      updateChoice(el.dataset.facetPath, (next) => {
        const key = el.dataset.facetRange;
        if (el.value) {
          next[key] = el.type === 'number' ? Number(el.value) : el.value;
          next.values.delete('missing');
        } else delete next[key];
      });
    }
  });
  dialog.addEventListener('change', (event) => {
    const el = event.target,
      path = el.dataset.facetPath;
    if (el.hasAttribute('data-facet-value')) {
      updateChoice(path, (next) => {
        if (el.checked) {
          next.values.add(el.dataset.facetValue);
          if (el.dataset.facetValue === 'missing') {
            delete next.min;
            delete next.max;
          }
        } else next.values.delete(el.dataset.facetValue);
      });
      return;
    }
  });
  dialog.addEventListener('click', (event) => {
    const button = event.target.closest('button');
    if (!button) return;
    if (button.hasAttribute('data-info')) return;
    if (button.dataset.moreOptions) {
      const more = button.previousElementSibling;
      if (!more.hidden) {
        for (const input of more.querySelectorAll('input:checked'))
          more.previousElementSibling.append(input.closest('label'));
        button.dataset.moreOptions = more.childElementCount;
        button.hidden = !more.childElementCount;
      }
      more.hidden = !more.hidden;
      button.setAttribute('aria-expanded', String(!more.hidden));
      button.textContent = more.hidden ? 'Show ' + button.dataset.moreOptions + ' more' : 'Show less';
      if (more.hidden) button.scrollIntoView({ block: 'nearest' });
      refresh();
      return;
    }
    if (button.dataset.filterCategory || button.dataset.facetEdit) {
      const path = button.dataset.facetEdit;
      category = button.dataset.filterCategory || (common.includes(path) ? 'common' : fields[path].group);
      filterText = groups.has(category) ? '' : path;
      $('#filter-field-search').value = filterText;
      renderCategory();
      const nav = panel.querySelector('[aria-pressed=true]');
      nav?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
      if (!path) {
        nav?.focus({ preventScroll: true });
        return;
      }
      const field = panel.querySelector(`[data-field-path="${CSS.escape(path)}"]`);
      if (field) {
        const target = field.querySelector('input:checked') || field.querySelector('input');
        field.scrollIntoView({ block: 'start' });
        if (target) {
          target.focus({ preventScroll: true });
          target.scrollIntoView({ block: 'nearest' });
        }
      }
      return;
    }
    if (button.dataset.facetRemove) {
      choices.delete(button.dataset.facetRemove);
      dirty = true;
      refresh();
      return;
    }
    if (button.hasAttribute('data-facet-base')) {
      base = '';
      dirty = true;
      refresh();
      return;
    }
    if (button.id === 'facet-edit-query') {
      dialog.close();
      queryEditor.focus();
      return;
    }
    if (button.dataset.facetPeriod) {
      const now = new Date(),
        from = new Date(now);
      if (button.dataset.facetPeriod === 'year') from.setUTCMonth(0, 1);
      else from.setUTCFullYear(from.getUTCFullYear() - 1);
      updateChoice(button.dataset.facetPath, (next) => {
        next.min = from.toISOString().slice(0, 10);
        next.max = now.toISOString().slice(0, 10);
        next.values.clear();
      });
      return;
    }
  });
}
