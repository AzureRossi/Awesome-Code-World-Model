/* Consistent citation, resource link and tabular projections. */

import * as query from './query.js';

const { identity, deliveryModes } = query;

function bibtex(p) {
  const tex = (s) =>
    String(s).replace(
      /[\\{}%&#_$]/g,
      (c) =>
        ({
          '\\': '\\textbackslash{}',
          '{': '\\{',
          '}': '\\}',
          '%': '\\%',
          '&': '\\&',
          '#': '\\#',
          _: '\\_',
          $: '\\$',
        })[c],
    );
  const record = identity.preferredPublication(p);
  const keys = identity.recordKeys(record);
  const value = (kind) => keys.find((key) => key.startsWith(kind + ':'))?.slice(kind.length + 1);
  const arxiv = value('arxiv'),
    doi = value('doi');
  const type =
    { conference: 'inproceedings', workshop: 'inproceedings', journal: 'article' }[record?.type] || 'misc';
  const year = record ? record.year || record.date?.slice(0, 4) : p.published?.slice(0, 4);
  const soleReport = record?.type === 'report' && p.publications.length === 1;
  const link = identity.publicationUrl(record, p) || (!record || soleReport ? identity.primaryUrl(p) : '');
  const authors = identity.preferredAuthors(p);
  const fields = [
    ['title', identity.preferredTitle(p)],
    ['author', authors.length ? authors.map(tex).join(' and ') : null],
    ['year', year],
  ];
  if (record?.venue)
    fields.push([
      type === 'article' ? 'journal' : type === 'inproceedings' ? 'booktitle' : 'howpublished',
      record.venue,
    ]);
  if (doi) fields.push(['doi', doi]);
  if (arxiv) fields.push(['eprint', arxiv], ['archivePrefix', 'arXiv']);
  if (link) fields.push(['url', link]);
  function fieldValue(name, value) {
    if (name === 'author') return value;
    if (name === 'url') return value.replace(/[{}\\]/g, (c) => encodeURIComponent(c));
    if (name === 'doi' || name === 'eprint') return value.replace(/[{}\\]/g, (c) => tex(c));
    return tex(value);
  }
  return `@${type}{${p.id.replace(/-/g, '')},\n${fields
    .filter(([, value]) => value)
    .map(([name, value]) => `  ${name} = {${fieldValue(name, value)}}`)
    .join(',\n')}\n}`;
}

function cardResources(p) {
  const kinds = ['paper', 'code', 'data', 'weights', 'project', 'hf_paper', 'demo', 'blog', 'docs', 'source'];
  const resources = p.resources || [];
  const urls = new Set(resources.map((resource) => resource.url));
  const publicationLinks = [];
  for (const publication of p.publications || []) {
    const url = identity.publicationUrl(publication, p);
    if (url && !urls.has(url)) {
      publicationLinks.push({ kind: 'paper', url });
      urls.add(url);
    }
  }
  if (!publicationLinks.length && !resources.length && p.verification?.source)
    return [{ kind: 'source', url: p.verification.source }];
  return [...publicationLinks, ...resources].sort((a, b) => kinds.indexOf(a.kind) - kinds.indexOf(b.kind));
}

function csvCell(value) {
  const text = String(value ?? '');
  const safe = /^[=+\-@\t\r\n]/.test(text) ? "'" + text : text;
  return /[",\r\n]/.test(safe) ? '"' + safe.replace(/"/g, '""') + '"' : safe;
}

function csv(papers) {
  const structured = [
    'tasks',
    'domains',
    'track',
    'contributions',
    'technical_details',
    'taxonomy',
    'components',
    'module_coverage',
    'hf_upvotes',
    'resources',
    'identifiers',
    'publications',
    'relations',
    'author_statements',
  ];
  const header = [
    'id',
    'title',
    'published',
    'date_basis',
    'benchmark_names',
    'benchmark_protocols',
    'delivery',
    'datasets',
    'github_stars',
    'source',
    'tldr',
    ...structured,
    'identifier_keys',
    'preferred_publication',
    'preferred_title',
    'preferred_authors',
    'record',
  ];
  const rows = papers.map((p) => ({
    ...p,
    benchmark_names: (query.technical(p).benchmarks || []).map((b) => b.name).join('; '),
    benchmark_protocols: query.technical(p).benchmarks?.length
      ? JSON.stringify(query.technical(p).benchmarks)
      : '',
    delivery: deliveryModes(p).join('; '),
    datasets: query.technical(p).datasets?.length ? JSON.stringify(query.technical(p).datasets) : '',
    github_stars: p.github_stars?.length ? JSON.stringify(p.github_stars) : '',
    source: p.verification.source,
    identifier_keys: JSON.stringify(identity.paperKeys(p)),
    preferred_publication: identity.preferredPublication(p)
      ? JSON.stringify(identity.preferredPublication(p))
      : '',
    preferred_title: identity.preferredTitle(p),
    preferred_authors: identity.preferredAuthors(p).join('; '),
    record: JSON.stringify(p),
    ...Object.fromEntries(structured.map((key) => [key, p[key] === undefined ? '' : JSON.stringify(p[key])])),
  }));
  return (
    [header, ...rows.map((row) => header.map((key) => row[key]))]
      .map((row) => row.map(csvCell).join(','))
      .join('\r\n') + '\r\n'
  );
}
function authorMatches(papers, state) {
  if (!query.active(state, 'author_term')) return {};
  return {
    author_matches: papers.flatMap((p) =>
      query.authorMatches(p, state.author_term).map((row) => ({ paper: p.id, ...row })),
    ),
  };
}

// Markdown context for coding and research agents. Facts are catalog summaries;
// each paper links its machine-readable record so an agent can fetch evidence.
function agentContext(
  items,
  { vocabularies, topicTree = {}, siteUrl = '', curatedAt = '', compact = items.length > 12 } = {},
) {
  const vocab = (key, value) =>
    value && typeof value === 'object'
      ? JSON.stringify(value)
      : vocabularies?.vocabularies?.[key]?.values?.[value] || String(value ?? '').replaceAll('_', ' ');
  const site = siteUrl.replace(/\/?$/, '/');
  const nodes = query.nodeEntries(topicTree);
  const line = (label, value) => (value ? `- ${label}: ${value}\n` : '');
  const placements = (p) =>
    nodes.flatMap((node) =>
      (node.members || [])
        .filter((m) => m.paper === p.id)
        .map(
          (m) =>
            `${node.title}${m.benchmark || m.dataset ? ` (${m.benchmark || m.dataset})` : ''} ${m.reason ? '— ' + m.reason : ''}`,
        ),
    );
  function block(p, i) {
    const pub = identity.preferredPublication(p);
    const star = query.starRows(p)[0];
    const metrics = [
      p.hf_upvotes ? `HF upvotes ${p.hf_upvotes.upvotes} (${p.hf_upvotes.checked_at})` : null,
      star ? `GitHub stars ${star.stars} for ${star.repository} (${star.checked_at || 'date unrecorded'})` : null,
    ]
      .filter(Boolean)
      .join('; ');
    const track = p.track
      ? [
          vocab('track', p.track.primary) + ' (primary)',
          ...(p.track.secondary || []).map((v) => vocab('track', v)),
        ].join(', ')
      : '';
    const datasets = (query.technical(p).datasets || []).map(
      (d) =>
        `${d.name} — ${d.access ? vocab('dataset_access', d.access) : 'access not recorded'}${d.scale_note ? `, ${d.scale_note}` : ''}`,
    );
    const benchmarks = (query.technical(p).benchmarks || []).map(
      (b) => `${b.name} — input: ${b.input}; artifact: ${b.artifact}; evidence: ${b.checks}`,
    );
    const links = cardResources(p)
      .map((r) => `${r.kind} ${r.url}`)
      .join(' · ');
    const placed = placements(p);
    let text = `## ${i + 1}. ${identity.preferredTitle(p)}\n\n`;
    text +=
      line('ID', p.id) +
      line(
        'First public',
        p.published
          ? `${p.published} (${p.date_basis === 'official_release' ? 'official release' : 'first arXiv submission'})`
          : 'unconfirmed',
      );
    text +=
      line('Venue', [pub?.venue, ...(pub?.recognition || [])].filter(Boolean).join(', ')) +
      line('Track', track) +
      line('Domains', (p.domains || []).map((v) => vocab('work_domain', v)).join(', '));
    if (!compact) text += line('Authors', identity.preferredAuthors(p).join(', '));
    text +=
      line('Links', links) +
      line('Full record (JSON)', site + `papers/${p.id}.json`) +
      line('Community metrics', metrics);
    text += line('Primary source', p.verification?.source) + line('Source checked', p.verification?.checked);
    if (!compact && p.technical_details) text += line('Technical details', JSON.stringify(p.technical_details));
    if (!compact) {
      if (datasets.length) text += `- Datasets:\n${datasets.map((d) => `  - ${d}\n`).join('')}`;
      if (benchmarks.length) text += `- Benchmarks defined:\n${benchmarks.map((b) => `  - ${b}\n`).join('')}`;
    }
    if (placed.length) text += `- Topics in Taxonomy:\n${placed.map((x) => `  - ${x}\n`).join('')}`;
    if (p.contributions?.length)
      text += `- Contribution highlights:\n${p.contributions.map((c) => `  - ${c}\n`).join('')}`;
    text += `\nTL;DR: ${p.tldr}\n`;
    if (!compact && p.abstract) text += `\nAbstract: ${p.abstract}\n`;
    return text;
  }
  const cell = (v) =>
    String(v || '—')
      .replaceAll('|', '\\|')
      .replace(/\n/g, ' ');
  const table =
    items.length > 1
      ? `## Comparison\n\n| Field | ${items.map((p) => cell(p.short_title)).join(' | ')} |\n|---|${items.map(() => '---').join('|')}|\n` +
        [
          ['First public', (p) => p.published],
          [
            'Track',
            (p) =>
              p.track
                ? [p.track.primary, ...(p.track.secondary || [])].map((v) => vocab('track', v)).join(', ')
                : '',
          ],
          ['Domains', (p) => (p.domains || []).map((v) => vocab('work_domain', v)).join(', ')],
          ...['code', 'data', 'weights'].map((kind) => [
            kind[0].toUpperCase() + kind.slice(1) + ' link',
            (p) => (p.resources?.some((r) => r.kind === kind) ? 'yes' : 'not recorded'),
          ]),
          [
            'Public dataset documented',
            (p) => (query.technical(p).datasets?.some((d) => d.access === 'public') ? 'yes' : 'not recorded'),
          ],
          ['Technical details', (p) => (p.technical_details ? JSON.stringify(p.technical_details) : '')],
          ['Benchmarks', (p) => (query.technical(p).benchmarks || []).map((b) => b.name).join(', ')],
          ['Datasets', (p) => (query.technical(p).datasets || []).map((d) => d.name).join(', ')],
        ]
          .map(([label, get]) => `| ${label} | ${items.map((p) => cell(get(p))).join(' | ')} |`)
          .join('\n') +
        '\n\n'
      : '';
  const head =
    `# Awesome Code World Model — ${items.length} paper${items.length === 1 ? '' : 's'}\n\n` +
    `Source: ${site} (catalog snapshot ${curatedAt}). ${compact ? 'Compact view. ' : ''}Verify claims and module coverage in the linked records and primary sources.\n\n`;
  return (
    head +
    table +
    items.map(block).join('\n') +
    (compact ? '' : `\n## BibTeX\n\n\`\`\`bibtex\n${items.map(bibtex).join('\n\n')}\n\`\`\`\n`)
  );
}

function agentList(items, { vocabularies, siteUrl = '', curatedAt = '', query: text = '' } = {}) {
  const site = siteUrl.replace(/\/?$/, '/');
  const track = (p) =>
    p.track
      ? [p.track.primary, ...(p.track.secondary || [])]
          .map((v) => vocabularies?.vocabularies?.track?.values?.[v] || v)
          .join(', ')
      : 'unclassified';
  const head =
    `# Awesome Code World Model — ${items.length} papers\n\nSource: ${site} (catalog snapshot ${curatedAt})\n` +
    (text ? `Query: ${text}\n` : '') +
    'See each JSON record for evidence and module coverage.\n\n';
  return (
    head +
    items
      .map((p) => {
        const links = cardResources(p)
          .map((r) => `[${r.kind}](${r.url})`)
          .join(' ');
        return `- \`${p.id}\` ${identity.preferredTitle(p)} (${p.published || 'date unconfirmed'}; ${track(p)}) ${links} · record: ${site}papers/${p.id}.json`;
      })
      .join('\n') +
    '\n'
  );
}

export { bibtex, cardResources, csv, authorMatches, agentContext, agentList };
