import * as query from './query.js';
import { $, esc } from './dom.js';

// Keep one article in the DOM. Only the active chapter expands in the contents.
export function renderTaxonomy({ byId, nodes, tabs, taxonomyHtml }, renderer) {
  const count = (n) =>
    `<span class="node-count" aria-label="${esc(n)} ${n === 1 ? 'paper' : 'papers'}">${esc(n)}</span>`;
  const tabPapers = (t) => new Set(t.nodes.flatMap((n) => (n.all_members || []).map((m) => m.paper))).size;
  if (!tabs.length) {
    $('#taxonomy-content').textContent = 'No taxonomy sections are available.';
    return;
  }
  const tree = (list) =>
    list
      .map((item) => {
        const children = item.children || [];
        return `<div class="tree-item"><button type="button" data-taxonomy-node="${esc(item.id)}" aria-current="false"><span>${esc(item.title)}</span>${count(item.counts?.papers ?? 0)}</button>${children.length ? `<div class="tree-children">${tree(children)}</div>` : ''}</div>`;
      })
      .join('');
  $('#taxonomy-tree').innerHTML = tabs
    .map(
      (t) => `<div class="toc-section">
      <button type="button" class="toc-section-head" aria-expanded="false" aria-controls="toc-${esc(t.id)}" data-taxonomy-tab="${esc(t.id)}" aria-current="false"><span>${esc(t.title)}</span>${count(tabPapers(t))}</button>
      <div class="toc-fold" id="toc-${esc(t.id)}" inert><div class="toc-nodes">${tree(t.nodes)}<span class="toc-marker" aria-hidden="true" hidden></span></div></div></div>`,
    )
    .join('');
  $('#taxonomy-mobile').innerHTML = tabs
    .map(
      (t) =>
        `<optgroup label="${esc(t.title)}"><option value="tab:${esc(t.id)}">${esc(t.title)} · overview</option>${nodes
          .filter((n) => n.tab === t.id)
          .map((n) => `<option value="${esc(n.id)}">${esc(n.title)}</option>`)
          .join('')}</optgroup>`,
    )
    .join('');

  function member(m) {
    const p = byId.get(m.paper);
    if (!p) return '';
    const object = m.dataset
      ? query.technical(p).datasets?.find((d) => d.id === m.dataset)
      : m.benchmark
        ? query.technical(p).benchmarks?.find((b) => b.id === m.benchmark)
        : null;
    return renderer.memberCard(p, m, object);
  }
  function section(item, depth = 0) {
    const members = (item.members || []).map(member).join('');
    const total = item.counts?.papers ?? 0;
    const papers = total === 1 ? '1 paper' : `${total} papers`;
    const link = total
      ? `<button type="button" class="node-count" data-node-members="${esc(item.id)}" title="View in Paper Index" aria-label="View ${papers} on ${esc(item.title)} in Paper Index">${papers} <span aria-hidden="true">→</span></button>`
      : '';
    const tag = depth ? 'h4' : 'h3';
    const heading = `<header class="topic-heading"><${tag}>${esc(item.title)}</${tag}>${link}</header>`;
    const text = taxonomyHtml.nodes[item.id] || '';
    return `<section class="taxonomy-node depth-${depth}" id="node-${esc(item.id)}" data-node="${esc(item.id)}">${heading}
        ${text ? `<div class="node-prose">${text}</div>` : ''}
        ${members ? `<ul class="member-list">${members}</ul>` : ''}${(item.children || []).map((child) => section(child, depth + 1)).join('')}</section>`;
  }
  $('#taxonomy-content').innerHTML = tabs
    .map(
      (tab) => `<section class="taxonomy-chapter" data-chapter="${esc(tab.id)}">
      <header class="taxonomy-intro"><h2 class="taxonomy-title" id="chapter-${esc(tab.id)}">${esc(tab.title)}</h2>
      ${taxonomyHtml.tabs[tab.id] ? `<div class="node-prose">${taxonomyHtml.tabs[tab.id]}</div>` : ''}</header>
      ${tab.nodes.map((item) => section(item)).join('')}</section>`,
    )
    .join('');
}
