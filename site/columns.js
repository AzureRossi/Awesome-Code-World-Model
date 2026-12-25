import * as query from './query.js';
import { $, esc, openDialog } from './dom.js';

const treePaths = (node) => (node.id ? [node.id] : node.children.flatMap(treePaths));

function readWidths(key) {
  try {
    return JSON.parse(localStorage.getItem(key)) || {};
  } catch {
    return {};
  }
}

const tableKey = 'cwm-column-widths',
  compareKey = 'cwm-compare-widths';
export function readColumnWidths() {
  return { columnWidths: readWidths(tableKey), compareWidths: readWidths(compareKey) };
}

function resetWidths(widths, key) {
  for (const field of Object.keys(widths)) delete widths[field];
  try {
    localStorage.removeItem(key);
  } catch {}
}

function makeResizable(container, tableSelector, widths, key) {
  function save() {
    try {
      localStorage.setItem(key, JSON.stringify(widths));
    } catch {}
  }
  let resizing = null, resizeFrame = 0;
  function flushResize() {
    resizeFrame = 0;
    setWidth(resizing.field, Math.max(72, resizing.width + resizing.latest - resizing.x));
  }
  const colFor = (field) => container.querySelector(`col[data-col="${CSS.escape(field)}"]`);
  const setWidth = (field, width) => {
    const col = colFor(field),
      table = container.querySelector(tableSelector);
    if (!col || !table) return;
    widths[field] = Math.round(width);
    col.style.width = ['paper', '_label'].includes(field) ? `min(${widths[field]}px,45vw)` : widths[field] + 'px';
    table.style.minWidth =
      'calc(' +
      [...table.querySelectorAll('col')].map((c) => c.style.width || c.dataset.minWidth || '0px').join(' + ') +
      ')';
    if (tableSelector === '.cmp-table') $('#compare-auto-widths').hidden = false;
    else $('#reset-columns').hidden = false;
  };
  container.addEventListener('pointerdown', (event) => {
    const handle = event.target.closest('[data-resize]');
    if (!handle || resizing) return;
    event.preventDefault();
    handle.setPointerCapture(event.pointerId);
    resizing = {
      pointer: event.pointerId,
      field: handle.dataset.resize,
      x: event.clientX,
      width: colFor(handle.dataset.resize).getBoundingClientRect().width,
    };
  });
  container.addEventListener('pointermove', (event) => {
    if (!resizing || event.pointerId !== resizing.pointer) return;
    resizing.latest = event.clientX;
    if (!resizeFrame) resizeFrame = requestAnimationFrame(flushResize);
  });
  for (const type of ['pointerup', 'pointercancel'])
    container.addEventListener(type, (event) => {
      if (resizing && event.pointerId === resizing.pointer) {
        if (resizeFrame) {
          cancelAnimationFrame(resizeFrame);
          flushResize();
        }
        resizing = null;
        save();
      }
    });
  container.addEventListener('dblclick', (event) => {
    const handle = event.target.closest('[data-resize]');
    if (!handle) return;
    const field = handle.dataset.resize,
      table = container.querySelector(tableSelector);
    const cols = [...table.querySelectorAll('col')],
      index = cols.findIndex((col) => col.dataset.col === field);
    // Measure every cell of the column on one line, then cap very long text.
    table.classList.add('measuring');
    let widest = 0;
    for (const row of table.rows) {
      if (row.cells.length !== cols.length) continue;
      const cell = row.cells[index];
      const range = document.createRange();
      range.selectNodeContents(cell);
      const style = getComputedStyle(cell);
      widest = Math.max(
        widest,
        range.getBoundingClientRect().width + parseFloat(style.paddingLeft) + parseFloat(style.paddingRight) + 12,
      );
    }
    table.classList.remove('measuring');
    setWidth(field, Math.min(560, Math.max(80, Math.ceil(widest))));
    save();
  });
}
export function bindColumns(
  { searchUI, byId, topicTree, papers, vocabularies },
  { infoButton, matchesField, categoryButtons },
  {
    columnWidths,
    compareWidths,
    getView,
    getDisplay,
    applyDisplay,
    compare,
    selected,
    selection,
    views,
    countLabel,
  },
) {
  const fields = searchUI.displayFields;
  const mainKind = () => (getView() === 'table' ? 'fields' : 'tags');
  function applyFields(next, kind = mainKind(), reset = false) {
    const added = kind === 'fields' ? next.find((field) => !getDisplay().fields.includes(field)) : null;

    if (reset && kind === 'fields') resetWidths(columnWidths, tableKey);
    if (reset && kind === 'compareFields') resetWidths(compareWidths, compareKey);
    applyDisplay(kind, next, added);
  }
  const move = (list, field, before) => {
    const next = list.filter((f) => f !== field);
    const index = before ? next.indexOf(before) : -1;
    next.splice(index < 0 ? next.length : index, 0, field);
    return next;
  };
  const dialog = $('#customize-dialog'),
    tree = $('#customize-tree'),
    search = $('#customize-search'),
    selectedList = $('#customize-selected'),
    selectedScroll = $('#customize-selected-scroll');
  const navigation = $('#customize-navigation');
  let category;
  let kind,
    draft = [],
    trigger,
    reset = false,
    branches = [],
    leaves = [],
    coverage = new Map(),
    matched = new Set(),
    dragging = null,
    presets = new Map();
  const { fieldName } = searchUI;
  // Create the tree once per open. Search and selection modify its
  // existing controls, preserving the reader's scroll position and focus.
  function openPicker(nextKind, button) {
    kind = nextKind;
    trigger = button;
    draft = [...getDisplay()[kind]];
    reset = false;
    coverage = new Map();
    const title = { fields: 'Columns', tags: 'Tags', compareFields: 'Fields' }[kind];
    $('#customize-title').textContent = 'Customize ' + title.toLowerCase();
    const pool = kind === 'compareFields' ? [...selected].map((id) => byId.get(id)) : selection().papers;
    const renderer = views(),
      available = searchUI.availableFields(kind);
    for (const id of available) {
      const field = fields[id];
      coverage.set(
        id,
        pool.filter((p) =>
          kind === 'tags'
            ? renderer.tagValues(p, id).length
            : field.path && vocabularies.fields[field.path]
              ? query.recordedAt(query.project(p, topicTree, null, papers), field.path)
              : renderer.fieldHtml(p, id),
        ).length,
      );
    }
    presets = new Map();
    if (kind !== 'tags')
      for (const [name, ids] of Object.entries(searchUI.fieldPresets)) {
        if (name === 'Interactive Worlds' && !coverage.get('world_states')) continue;
        const present = ids.filter((id) => coverage.get(id));
        if (present.length) presets.set(name, [...new Set(['date', 'track', ...present])]);
      }
    const preset = $('#customize-preset');
    preset.innerHTML =
      '<option value="">Field preset</option>' +
      [...presets.keys()].map((name) => `<option value="${esc(name)}">${esc(name)}</option>`).join('');
    preset.hidden = !presets.size;
    branches = [];
    leaves = [];
    const order = new Map(Object.keys(vocabularies.fields).map((path, i) => [path, i]));
    function options(nodes, prefix = '') {
      return nodes.flatMap((node) => {
        if (!node.id) return options(node.children, prefix + node.label + ' · ');
        const id = node.id,
          path = fields[id].path;
        const label = prefix + ((prefix && vocabularies.fields[path]?.label) || node.label);
        return [{ id, path, label }];
      });
    }
    function renderOption({ id, path, label }) {
      const help = kind === 'tags' && path;
      leaves.push(id);
      return `<div class="facet-link picker-leaf${coverage.get(id) ? '' : ' no-coverage'}" data-picker-leaf="${esc(id)}"><label class="facet-option"${help ? ` data-info="${esc(path)}"` : ''}><input type="checkbox" data-field-toggle="${esc(id)}"><span>${esc(label)}</span><span class="facet-count picker-count" title="${coverage.get(id)} of ${countLabel(pool.length, 'papers')}">${coverage.get(id)}/${pool.length}</span></label>${help ? infoButton(path, label, '') : ''}</div>`;
    }
    function section(node, root = true) {
      const index = branches.length;
      branches.push({ ids: treePaths(node), name: node.label, root });
      const items = options(root ? node.children.filter((child) => child.id) : node.children);
      const groups = root
        ? node.children
            .filter((child) => !child.id)
            .map((child) => section(child, false))
            .join('')
        : '';
      const heading = root ? 'h3' : 'h4';
      if (!root) items.sort((a, b) => (order.get(a.path) ?? Infinity) - (order.get(b.path) ?? Infinity));
      const list = items.length ? `<div class="facet-options">${items.map(renderOption).join('')}</div>` : '';
      const action = items.length
        ? `<label><span data-picker-scope="${index}"></span><input type="checkbox" data-picker-group="${index}"></label>`
        : '';
      return `<section class="picker-branch${root ? '' : ' facet-module'}" data-picker-branch="${index}"><${heading} class="picker-group-row">${esc(node.label)}${action}</${heading}>${list}${groups}</section>`;
    }
    const nodes = searchUI.fieldTree(available).flatMap((node) => {
      if (node.label !== 'Technical Details') return [node];
      const modules = node.children.filter((child) => !child.id);
      const direct = node.children.filter((child) => child.id);
      return direct.length
        ? [...modules, { ...node, label: 'Other technical fields', children: direct }]
        : modules;
    });
    category = nodes[0].label;
    navigation.innerHTML = categoryButtons(
      nodes.map((node) => [node.label, node]),
      category,
      'picker',
    );
    tree.innerHTML =
      nodes.map((node) => section(node)).join('') +
      '<p class="picker-empty muted" role="status" hidden>No matching fields.</p>';
    for (const [i, branch] of branches.entries()) {
      branch.element = tree.querySelector(`[data-picker-branch="${i}"]`);
      branch.scope = branch.element.querySelector(':scope > .picker-group-row [data-picker-scope]');
      branch.checkbox = branch.element.querySelector(':scope > .picker-group-row [data-picker-group]');
    }
    search.value = '';
    setPane('fields');
    filterTree();
    drawSelected();
    selectedScroll.scrollTop = 0;
    navigation.scrollTop = 0;
    navigation.scrollLeft = 0;
    openDialog(dialog);
    if (!matchMedia('(pointer:coarse)').matches) search.focus();
  }
  function refreshChecks() {
    const chosen = new Set(draft),
      searching = Boolean(search.value.trim());
    for (const input of tree.querySelectorAll('[data-field-toggle]'))
      input.checked = chosen.has(input.dataset.fieldToggle);
    for (const branch of branches) {
      if (!branch.checkbox) continue;
      const ids = branch.ids.filter((id) => matched.has(id)),
        count = ids.filter((id) => chosen.has(id)).length;
      branch.checkbox.checked = ids.length > 0 && count === ids.length;
      branch.checkbox.indeterminate = count > 0 && count < ids.length;
      branch.checkbox.setAttribute(
        'aria-label',
        (searching ? 'Select matching fields in ' : 'Select all ') + branch.name,
      );
      branch.scope.textContent = count === ids.length ? 'Clear all' : count ? count + ' selected' : 'Select all';
    }
  }
  navigation.onclick = (event) => {
    const button = event.target.closest('[data-picker-category]');
    if (!button) return;
    category = button.dataset.pickerCategory;
    search.value = '';
    filterTree();
    button.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  };
  function filterTree() {
    const needle = search.value.trim().toLowerCase();
    matched = new Set(
      leaves.filter(
        (id) => !needle || matchesField(needle, fields[id].path || id, fieldName(id), fields[id].group),
      ),
    );
    for (const button of navigation.querySelectorAll('button'))
      button.setAttribute('aria-pressed', String(!needle && button.dataset.pickerCategory === category));
    tree.querySelector('.picker-empty').hidden = matched.size > 0;
    tree.scrollTop = 0;
    for (const row of tree.querySelectorAll('[data-picker-leaf]'))
      row.hidden = !matched.has(row.dataset.pickerLeaf);
    for (const branch of branches) {
      const visible = needle ? branch.ids.some((id) => matched.has(id)) : !branch.root || branch.name === category;
      branch.element.hidden = !visible;
    }
    refreshChecks();
  }
  function drawSelected(focus) {
    const top = selectedScroll.scrollTop;
    selectedList.innerHTML =
      draft
        .map((id, index) => {
          const title = esc(fieldName(id)),
            path = fields[id].path,
            attribution = kind === 'tags' ? null : searchUI.attributedPath(id);
          const visible = attribution ? attribution.split('.').map(esc).join('.<wbr>') : title;
          return `<li draggable="true" data-field-id="${esc(id)}"><span class="drag-handle" aria-hidden="true">⋮⋮</span><span class="picker-name${attribution ? ' picker-path' : ''}" ${kind === 'tags' && path ? `data-info="${esc(path)}"` : `title="${esc(path || fieldName(id))}"`}>${visible}</span><button type="button" data-field-up="${esc(id)}" aria-label="Move ${title} up"${index === 0 ? ' disabled' : ''}>↑</button><button type="button" data-field-down="${esc(id)}" aria-label="Move ${title} down"${index === draft.length - 1 ? ' disabled' : ''}>↓</button><button type="button" data-field-hide="${esc(id)}" aria-label="Remove ${title}">×</button></li>`;
        })
        .join('') || '<li class="picker-none">No fields selected</li>';
    $('#customize-clear').disabled = !draft.length;
    $('#customize-count').textContent = draft.length;
    $('#customize-selected-title').textContent =
      'Selected ' + { fields: 'columns', tags: 'tags', compareFields: 'fields' }[kind] + ' (' + draft.length + ')';
    selectedScroll.scrollTop = top;
    if (focus) {
      const target = selectedList.querySelector(focus);
      const next = target?.disabled ? target.closest('li').querySelector('button:enabled') : target;
      if (next) {
        next.focus({ preventScroll: true });
        next.closest('li').scrollIntoView({ block: 'nearest' });
      } else $('#customize-reset').focus();
    }
  }
  function changeSelection(ids, on) {
    draft = on ? [...new Set([...draft, ...ids])] : draft.filter((id) => !ids.includes(id));
    refreshChecks();
    drawSelected();
    if (on && ids.length === 1) selectedScroll.scrollTop = selectedScroll.scrollHeight;
  }
  function setPane(pane) {
    const panes = dialog.querySelector('.customize-panes');
    panes.dataset.pane = pane;
    for (const button of dialog.querySelectorAll('[data-customize-pane]'))
      button.setAttribute('aria-pressed', String(button.dataset.customizePane === pane));
  }
  $('#reset-columns').onclick = () => {
    applyFields(searchUI.tableDefaults, 'fields', true);
    $('#customize-open').focus({ preventScroll: true });
  };
  $('#customize-open').onclick = (event) => openPicker(mainKind(), event.currentTarget);
  $('#compare-customize-open').onclick = (event) => openPicker('compareFields', event.currentTarget);
  search.oninput = filterTree;
  $('#customize-preset').onchange = (event) => {
    const fields = presets.get(event.target.value);
    if (fields) {
      draft = [...fields];
      reset = false;
      refreshChecks();
      drawSelected();
    }
    event.target.value = '';
  };
  tree.addEventListener('change', (event) => {
    const input = event.target;
    const ids = input.hasAttribute('data-picker-group')
      ? branches[Number(input.dataset.pickerGroup)].ids.filter((id) => matched.has(id))
      : [input.dataset.fieldToggle];
    changeSelection(ids, input.checked);
  });
  selectedList.addEventListener('click', (event) => {
    const button = event.target.closest('button');
    if (!button) return;
    if (button.dataset.fieldHide) {
      const id = button.dataset.fieldHide,
        index = draft.indexOf(id);
      draft = draft.filter((value) => value !== id);
      refreshChecks();
      drawSelected(`[data-field-hide="${CSS.escape(draft[Math.min(index, draft.length - 1)] || '')}"]`);
    } else {
      const id = button.dataset.fieldUp || button.dataset.fieldDown,
        direction = button.dataset.fieldUp ? -1 : 1,
        index = draft.indexOf(id),
        other = index + direction;
      if (other < 0 || other >= draft.length) return;
      [draft[index], draft[other]] = [draft[other], draft[index]];
      drawSelected(`[data-field-${direction === -1 ? 'up' : 'down'}="${CSS.escape(id)}"]`);
    }
  });
  selectedList.addEventListener('dragstart', (event) => {
    dragging = event.target.closest('[data-field-id]')?.dataset.fieldId;
  });
  function clearDrop() {
    selectedList
      .querySelectorAll('.drop-before,.drop-after')
      .forEach((row) => row.classList.remove('drop-before', 'drop-after'));
  }
  function afterMidpoint(event, row) {
    const rect = row.getBoundingClientRect();
    return matchMedia('(min-width:601px)').matches
      ? event.clientX > rect.left + rect.width / 2
      : event.clientY > rect.top + rect.height / 2;
  }
  selectedList.addEventListener('dragover', (event) => {
    const row = event.target.closest('[data-field-id]');
    clearDrop();
    if (!dragging || !row || row.dataset.fieldId === dragging) return;
    event.preventDefault();
    row.classList.add(afterMidpoint(event, row) ? 'drop-after' : 'drop-before');
  });
  selectedList.addEventListener('drop', (event) => {
    const row = event.target.closest('[data-field-id]');
    if (!row || !dragging || dragging === row.dataset.fieldId) return;
    event.preventDefault();
    const before = afterMidpoint(event, row) ? draft[draft.indexOf(row.dataset.fieldId) + 1] : row.dataset.fieldId;
    if (before !== dragging) draft = move(draft, dragging, before);
    dragging = null;
    drawSelected();
  });
  selectedList.addEventListener('dragend', () => {
    dragging = null;
    clearDrop();
  });
  dialog.querySelector('.customize-tabs').addEventListener('click', (event) => {
    const b = event.target.closest('[data-customize-pane]');
    if (b) setPane(b.dataset.customizePane);
  });
  $('#customize-clear').onclick = () => changeSelection([...draft], false);
  $('#customize-reset').onclick = () => {
    draft = searchUI.defaultDisplay()[kind];
    reset = true;
    search.value = '';
    filterTree();
    drawSelected();
    selectedScroll.scrollTop = 0;
  };
  $('#customize-cancel').onclick = () => dialog.close();
  $('#customize-apply').onclick = () => {
    const current = kind,
      next = [...draft],
      restore = reset;
    dialog.close();
    applyFields(next, current, restore);
  };
  dialog.addEventListener('close', () => {
    trigger?.focus({ preventScroll: true });
  });
  makeResizable($('#paper-list'), '.research-table', columnWidths, tableKey);
  makeResizable($('#compare-content'), '.cmp-table', compareWidths, compareKey);
  $('#compare-auto-widths').onclick = () => {
    resetWidths(compareWidths, compareKey);
    compare();
  };
}
