/* Browser selection over the restricted expression AST. */

import * as identity from './identity.js';
import * as expression from './expression.js';

const { name, print } = expression;
const sortOptions = [
  { value: 'newest', label: 'Newest first' },
  { value: 'oldest', label: 'Oldest first' },
  { value: 'stars', label: 'GitHub stars' },
  { value: 'stars-asc', label: 'GitHub stars ↑' },
  { value: 'upvotes', label: 'HF upvotes' },
  { value: 'upvotes-asc', label: 'HF upvotes ↑' },
  { value: 'title', label: 'Title A–Z' },
  { value: 'topic', label: 'Topic order' },
];
function nodeEntries(topicTree = {}) {
  const walk = (nodes, tab) => nodes.flatMap((node) => [{ ...node, tab }, ...walk(node.children || [], tab)]);
  return (topicTree.tabs || []).flatMap((tab) => walk(tab.nodes || [], tab.id));
}
function nodeMembers(topicTree, node, direct = false) {
  const entry = nodeEntries(topicTree).find((item) => item.id === node);
  return entry ? (direct ? entry.members : entry.all_members) : null;
}
function starRows(p) {
  const rows = (p.github_stars || []).filter((r) => Number.isInteger(r.stars) && r.stars >= 0);
  const official = rows.filter((r) => r.role === 'official');
  const comparable =
    p.github_star_basis === 'official' || official.length
      ? official
      : rows.filter((r) => !['third_party', 'upstream'].includes(r.role));
  return [...comparable].sort((a, b) => b.stars - a.stars || a.repository?.localeCompare(b.repository || ''));
}
function starCount(p) {
  return starRows(p)[0]?.stars ?? null;
}
function datasetRows(p) {
  const datasets = technical(p).datasets || [];
  const resourceIds = new Set(
    datasets.flatMap((d) => [d.resource, ...(d.releases || []).map((r) => r.resource)]).filter(Boolean),
  );
  return [
    ...datasets,
    ...(p.resources || [])
      .filter((r) => r.kind === 'data' && !resourceIds.has(r.id))
      .map((r) => ({
        name: 'Indexed data resource',
        resource: r.id,
        indexed_resource: true,
      })),
  ];
}
function stageAccess(stage, datasets) {
  const accesses = (stage.data || []).map((row) => {
    const d = datasets.find((d) => d.id === row.dataset);
    return row.subset
      ? d?.releases?.find((r) => r.subset === row.subset && r.released === true && r.applicable !== false)
          ?.access
      : d?.access;
  });
  if (
    accesses.includes('public') &&
    accesses.some((access) => ['private', 'gated', 'restricted'].includes(access))
  )
    return 'mixed';
  if (stage.data_disclosure === 'complete' && accesses.length) {
    if (accesses.every((a) => a === 'public')) return 'public_only';
    if (accesses.every((a) => a === 'private')) return 'private_only';
  }
}
function dateOrder(a, b, oldest = false) {
  if (!a.published || !b.published) {
    if (Boolean(a.published) !== Boolean(b.published)) return a.published ? -1 : 1;
  } else if (a.published !== b.published) {
    return (oldest ? 1 : -1) * a.published.localeCompare(b.published);
  }
  return a.id.localeCompare(b.id);
}
function sortPapers(items, sort = 'newest', path) {
  const metric = sort.replace(/-asc$/, '');
  const ascending = sort.endsWith('-asc');
  return [...items].sort((a, b) => {
    if (path && sort === 'topic') return path.indexOf(a.id) - path.indexOf(b.id);
    if (sort === 'title')
      return identity.preferredTitle(a).localeCompare(identity.preferredTitle(b)) || dateOrder(a, b);
    if (metric === 'stars' || metric === 'upvotes') {
      const count = metric === 'stars' ? starCount : (p) => p.hf_upvotes?.upvotes;
      const x = count(a), y = count(b);
      if ((x == null) !== (y == null)) return x == null ? 1 : -1;
      return (ascending ? x - y : y - x) || dateOrder(a, b);
    }
    return dateOrder(a, b, sort === 'oldest');
  });
}
function sortNotice(papers, items, sort) {
  sort = sort.replace(/-asc$/, '');
  const metric = sort === 'stars' ? 'GitHub star' : sort === 'upvotes' ? 'Hugging Face upvote' : null;
  if (!metric) return '';
  const count = sort === 'stars' ? starCount : (p) => p.hf_upvotes?.upvotes;
  if (!papers.some((p) => count(p) != null))
    return `${metric} counts are unavailable in this catalog. Date order is used.`;
  if (items.length && !items.some((p) => count(p) != null))
    return `No ${metric} counts are recorded for matching papers. Date order is used.`;
  return '';
}
function authorFields(p) {
  return [
    { field: 'Original title', text: p.title, source: p.verification?.source },
    { field: 'Original abstract', text: p.abstract, source: p.verification?.source },
    ...(p.publications || []).map((publication) => ({
      field: 'Publication title',
      text: publication.title,
      source: identity.publicationUrl(publication, p) || publication.source || p.verification?.source,
    })),
    ...(p.author_statements || []).flatMap((statement) =>
      (Array.isArray(statement.evidence) ? statement.evidence : [statement.evidence]).map((evidence) => ({
        field: 'Author statement',
        text: statement.claim,
        source: evidence?.source,
        location: evidence?.location,
        speaker: statement.speaker,
      })),
    ),
  ].filter((row) => row.text);
}
function authorMatches(p, term) {
  if (!term || term === 'all') return [];
  const text = term.toLocaleLowerCase();
  return authorFields(p).filter((row) => row.text.toLocaleLowerCase().includes(text));
}
function authorText(p) {
  return authorFields(p)
    .map((row) => row.text)
    .join(' ')
    .toLocaleLowerCase();
}
const uniq = (values) => [...new Set(values)];
// Missing child collections can invalidate a negative query over a partial projection.
function incomplete(rows, contexts) {
  if (contexts.length) rows[expression.INCOMPLETE] = contexts;
  return rows;
}

function downloadAccess(p, release, resource, kinds) {
  if (!release?.released || release.applicable === false) return undefined;
  return (p.resources || []).some(
    (r) =>
      r.id === resource &&
      kinds.includes(r.kind) &&
      r.role === 'official' &&
      r.reachability === 'reachable' &&
      r.checked,
  )
    ? release.access
    : undefined;
}
const term = (value) => (typeof value === 'object' && value !== null ? JSON.stringify(value) : value);
const technical = (p) => p.technical_details || {};
function deliveryModes(p) {
  const facts = technical(p);
  return uniq([
    ...(facts.video_generation?.configurations || []).flatMap((config) => config.delivery || []),
    ...(facts.models || []).flatMap((model) => model.delivery || []),
  ]);
}
function names(rows, field) {
  return rows.map((row) => (row[field] ? name(row[field], row.version) : null)).filter(Boolean);
}
function release(p, kinds) {
  const rows = (p.components || []).filter((c) => kinds.includes(c.kind) && c.release?.applicable !== false);
  if (rows.some((row) => row.release?.released === true)) return true;
  if (rows.length && rows.every((row) => row.release?.released === false)) return false;
  if (rows.length && rows.every((row) => row.release?.released !== undefined)) return null;
}
const projectionCache = new WeakMap();
function project(p, topicTree = {}, object = null, allPapers = [p]) {
  if (!object) {
    const cached = projectionCache.get(p);
    if (cached?.topicTree === topicTree && cached.all === allPapers) return cached.record;
  }
  const sourceText = (value) =>
    typeof value === 'string'
      ? value
      : Array.isArray(value)
        ? value.map(sourceText).join(' ')
        : value && typeof value === 'object'
          ? Object.values(value).map(sourceText).join(' ')
          : '';
  const facts = technical(p),
    details = { ...facts };
  let searchText, authorTerms, identifiers;
  const out = {
    ...p,
    get search_text() {
      return (searchText ??= sourceText(p));
    },
    get author_text() {
      return (authorTerms ??= authorText(p));
    },
    get identifier_keys() {
      return (identifiers ??= ['id:' + p.id, ...identity.paperKeys(p)]);
    },
    objects: ['datasets', 'benchmarks'].flatMap((kind) =>
      (facts[kind] || []).map((row) => p.id + '/' + kind.slice(0, -1) + '/' + row.id),
    ),
  };
  if (p.technical_details || object?.record.id) out.technical_details = details;
  const codeRoles = (facts.code_usage || [])
    .map((row) => row.role)
    .filter((role) => !['unknown', 'not_reported', 'not_applicable'].includes(role));
  if (codeRoles.length || facts.code_roles)
    out.reported_code_roles = uniq(codeRoles.length ? codeRoles : facts.code_roles);
  for (const [key, source] of [
    ['world_observability', 'observability'],
    ['world_persistence', 'persistence'],
    ['world_feedback', 'feedback'],
  ]) {
    if (facts.world_states?.some((row) => Array.isArray(row[source]))) {
      const context = (state) => ({
        world_state: state.id,
        ...(state.scope ? { world_scope: state.scope } : {}),
      });
      out[key] = incomplete(
        facts.world_states.flatMap((state) =>
          (state[source] || []).map((row) => ({
            ...row,
            ...context(state),
            ...(row.evidence || !state.evidence ? {} : { evidence: state.evidence }),
          })),
        ),
        facts.world_states.filter((state) => !Array.isArray(state[source])).map(context),
      );
    }
  }
  if (p.track) out.track = { ...p.track, any: [p.track.primary, ...(p.track.secondary || [])] };
  if (p.published) {
    out.year = Number(p.published.slice(0, 4));
    out.month = p.published.slice(0, 7);
  }
  const stars = starCount(p);
  if (stars !== null) out.github = { stars };
  if (p.hf_upvotes) out.huggingface = { upvotes: p.hf_upvotes.upvotes };
  for (const kind of ['code', 'data', 'weights']) {
    out[kind] = {};
    if (p.resources_checked || p.resources)
      out[kind].linked = (p.resources || []).some((r) => r.kind === kind);
    const value = release(
      p,
      kind === 'code'
        ? [
            'training',
            'pretraining',
            'finetuning',
            'inference',
            'evaluation',
            'data_processing',
            'preprocessing',
            'configuration',
            'environment',
          ]
        : kind === 'weights'
          ? ['weights']
          : [],
    );
    if (value !== undefined) out[kind].released = value;
  }
  const datasets = object?.type === 'dataset' ? (object.record.id ? [object.record] : []) : facts.datasets;
  if (datasets) {
    details.datasets = datasets.map((d) => ({
      ...d,
      ...(d.releases
        ? {
            releases: d.releases.map((r) => ({
              ...r,
              ...(downloadAccess(p, r, r.resource, ['data']) ? { download_access: r.access } : {}),
            })),
          }
        : {}),
    }));
    if (datasets.some((d) => d.access === 'public')) out.public_data = true;
    else if (datasets.length && datasets.every((d) => ['private', 'restricted', 'gated'].includes(d.access)))
      out.public_data = false;
    if (datasets.some((d) => Array.isArray(d.releases))) {
      const context = (d) => ({ dataset: d.id, dataset_name: d.name, dataset_access: d.access });
      out.dataset_releases = incomplete(
        details.datasets.flatMap((d) => (d.releases || []).map((r) => ({ ...r, ...context(d) }))),
        datasets.filter((d) => !Array.isArray(d.releases)).map(context),
      );
    }
  }
  if (datasets?.some((d) => Array.isArray(d.scale) || d.releases?.some((r) => Array.isArray(r.scale)))) {
    const unknownScales = datasets.flatMap((d) => [
      ...(!object?.subset && !Array.isArray(d.scale) ? [{ dataset: d.id, dataset_name: d.name }] : []),
      ...(d.releases || [])
        .filter((release) => !Array.isArray(release.scale))
        .map((release) => ({ dataset: d.id, dataset_name: d.name, subset: release.subset })),
    ]);
    out.dataset_scales = incomplete(
      datasets.flatMap((d) => {
        const context = { dataset: d.id, dataset_name: d.name };
        return [
          ...(object?.subset ? [] : (d.scale || []).map((measure) => ({ ...measure, ...context }))),
          ...(d.releases || []).flatMap((release) =>
            (release.scale || []).map((measure) => ({ ...measure, ...context, subset: release.subset })),
          ),
        ];
      }),
      unknownScales,
    );
  }
  if (p.components)
    out.components = p.components.map((c) => ({
      ...c,
      ...(downloadAccess(
        p,
        c.release,
        c.release?.resource || c.resource,
        c.kind === 'weights' ? ['weights'] : c.kind === 'assets' ? ['data', 'code'] : ['code'],
      )
        ? { download_access: c.release.access }
        : {}),
    }));
  const contexts = object ? object.uses?.map((use) => use.evaluation) : facts.evaluations;
  if (object) {
    if (contexts?.length) details.evaluations = contexts;
    else delete details.evaluations;
  }
  if (contexts) {
    let index;
    details.evaluations = contexts.map((e) => {
      const projected = { ...e };
      if (e.comparisons) {
        projected.comparisons = e.comparisons.map((c) => {
          const resolved = identity.resolve(c.reference, (index ??= identity.index(allPapers)));
          const keys = identity.recordKeys(c.reference);
          return {
            ...c,
            ...(c.kind === 'ablation'
              ? {}
              : {
                  target_keys: uniq([
                    ...keys,
                    ...(resolved.target
                      ? ['id:' + resolved.target.id, ...identity.paperKeys(resolved.target)]
                      : []),
                  ]),
                }),
          };
        });
        if (e.role === 'used') {
          const rows = projected.comparisons.filter((c) => c.kind !== 'ablation');
          projected.baselines = names(rows, 'label');
          projected.baseline_keys = uniq(rows.flatMap((c) => c.target_keys || []));
        }
      }
      return projected;
    });
    if (details.evaluations.some((e) => Array.isArray(e.comparisons))) {
      const context = (e) =>
        Object.fromEntries(
          ['suite', 'version', 'task', 'split', 'role']
            .filter((key) => Object.hasOwn(e, key))
            .map((key) => [key, e[key]]),
        );
      out.evaluation_comparisons = incomplete(
        details.evaluations.flatMap((e) =>
          (e.comparisons || []).map((row) => ({ ...row, kind: row.kind || 'comparison', ...context(e) })),
        ),
        details.evaluations.filter((e) => !Array.isArray(e.comparisons)).map(context),
      );
    }
    const actual = contexts.filter((e) => e.role === 'used');
    const evalNames = actual.flatMap((e) => {
      if (e.suite) return [name(e.suite, e.version)];
      if (e.protocol) {
        const protocol = technical(
          allPapers.find((owner) => owner.id === e.protocol.paper) || {},
        ).benchmarks?.find((b) => b.id === e.protocol.benchmark);
        if (protocol) return [name(protocol.name, e.version)];
      }
      return [];
    });
    if (evalNames.length || !contexts.length)
      out.evaluated_benchmarks = incomplete(
        evalNames,
        actual.filter((e) => !e.suite && !e.protocol),
      );
    const comparisons = actual.flatMap((e) => (e.comparisons || []).filter((c) => c.kind !== 'ablation'));
    if (comparisons.length || actual.some((e) => Array.isArray(e.comparisons)))
      out.baselines = incomplete(
        names(comparisons, 'label'),
        actual.filter((e) => !Array.isArray(e.comparisons)),
      );
  }
  if (facts.training) {
    details.training = { ...facts.training };
    if (facts.training.stages) {
      const stages = facts.training.stages.filter(
        (stage) => object?.type !== 'dataset' || stage.data?.some((use) => use.dataset === object.record.id),
      );
      details.training.stages = stages.map((stage) => {
        const result = { ...stage };
        const access = stageAccess(stage, facts.datasets || []);
        if (access) result.access = access;
        if (stage.data) {
          result.data = stage.data
            .filter(
              (use) =>
                object?.type !== 'dataset' ||
                (use.dataset === object.record.id && (!object.subset || use.subset === object.subset)),
            )
            .map((use) => {
              const dataset = facts.datasets?.find((d) => d.id === use.dataset);
              const source = use.subset
                ? dataset?.releases?.find(
                    (r) => r.subset === use.subset && r.released === true && r.applicable !== false,
                  )
                : dataset;
              return {
                ...use,
                ...(source?.access ? { access: source.access } : {}),
                ...(dataset?.name
                  ? { name: dataset.name, ...(dataset.version ? { version: dataset.version } : {}) }
                  : {}),
              };
            });
          result.dataset_names = names(result.data, 'name');
          const accesses = uniq(result.data.map((use) => use.access).filter(Boolean));
          if (accesses.length || !result.data.length)
            result.data_accesses = incomplete(
              accesses,
              result.data.filter(
                (use) => !use.access || ['unknown', 'not_reported', 'not_applicable'].includes(use.access),
              ),
            );
          if (result.data.some((use) => !use.name)) incomplete(result.dataset_names, [{}]);
        }
        return result;
      });
      if (stages.some((stage) => stage.parameter_updates_by_model)) {
        const context = (stage) => ({ stage: stage.id, ...(stage.kind ? { kind: stage.kind } : {}) });
        const known = (stage) => stage.parameter_updates_by_model || [];
        out.training_model_updates = incomplete(
          stages.flatMap((stage) =>
            known(stage).map((row) => ({
              ...row,
              ...context(stage),
              ...(row.evidence || !stage.evidence ? {} : { evidence: stage.evidence }),
            })),
          ),
          stages.flatMap((stage) =>
            (stage.models || [])
              .filter((model) => !known(stage).some((row) => row.model === model))
              .map((model) => ({ ...context(stage), model })),
          ),
        );
      }
      const uses = details.training.stages.flatMap((stage) => stage.data || []);
      if (uses.length || (stages.length && stages.every((s) => Array.isArray(s.data))))
        out.training_datasets = incomplete(
          names(
            (datasets || []).filter((d) => uses.some((u) => u.dataset === d.id)),
            'name',
          ),
          stages.filter((stage) => !Array.isArray(stage.data)),
        );
      if (stages.length)
        details.training.multi_stage = stages.some((s) =>
          (s.models || []).some((model) => stages.filter((t) => t.models?.includes(model)).length > 1),
        );
      if (details.training.stages.some((stage) => Array.isArray(stage.data))) {
        const context = (stage) => ({
          stage: stage.id,
          models: stage.models,
          ...(stage.methods ? { methods: stage.methods } : {}),
        });
        out.training_data_uses = incomplete(
          details.training.stages.flatMap((stage) =>
            (stage.data || []).map((use) => ({ ...use, ...context(stage) })),
          ),
          details.training.stages.filter((stage) => !Array.isArray(stage.data)).map(context),
        );
      }
    }
  }
  const base = [
    ...(facts.base_model_names || []),
    ...(facts.models || []).flatMap((model) => model.base_models || []),
  ];
  if (base.length) out.base_models = base.map((v) => name(v));
  const delivery = deliveryModes(p);
  if (delivery.length) out.delivery = delivery;
  const match = (m) =>
    m.paper === p.id && (!object || (Boolean(object.record.id) && m[object.type] === object.record.id));
  const nodes = nodeEntries(topicTree);
  out.taxonomy_nodes = nodes.filter((n) => (n.all_members || []).some(match)).map((n) => n.id);
  out.direct_nodes = nodes.filter((n) => (n.members || []).some(match)).map((n) => n.id);
  out.cross_direction = Object.entries(topicTree.cross_direction || {})
    .filter(([, members]) => members.some(match))
    .map(([type]) => type);
  if (object) {
    out.objects = object.record.id ? [p.id + '/' + object.type + '/' + object.record.id] : [];
    if (object.type !== 'dataset') details[object.type + 's'] = [object.record];
  }
  if (!object) projectionCache.set(p, { topicTree, all: allPapers, record: out });
  return out;
}
// A short list of common controls points into the generated field catalog.
const controls = {
  track: 'track.primary',
  secondary_track: 'track.secondary',
  any_track: 'track.any',
  task: 'tasks',
  year: 'year',
  month: 'month',
  node: 'taxonomy_nodes',
  node_direct: 'direct_nodes',
  object: 'objects',
  cross_direction: 'cross_direction',
  code: 'code.linked',
  data: 'data.linked',
  weights: 'weights.linked',
  public_data: 'public_data',
  delivery: 'delivery',
  resource: 'resource_status.status',
  id: 'id',
  arxiv: 'identifier_keys',
  doi: 'identifier_keys',
  openreview: 'identifier_keys',
  code_role: 'reported_code_roles',
  representation: 'technical_details.world_representation.representations',
  dynamics: 'technical_details.world_representation.dynamics',
  feedback: 'technical_details.refinement_signals',
  interaction: 'technical_details.interaction',
  evaluation: 'technical_details.evaluation_targets',
  domain: 'domains',
  author_term: 'author_text',
  dataset_name: 'technical_details.datasets.name',
  dataset_access: 'technical_details.datasets.access',
  dataset_coverage: 'technical_details.datasets.coverage',
  dataset_purpose: 'technical_details.datasets.purpose',
  benchmark_name: 'technical_details.benchmarks.name',
  evaluation_suite: 'technical_details.evaluations.suite',
  evaluation_role: 'technical_details.evaluations.role',
  evaluation_version: 'technical_details.evaluations.version',
  evaluation_task: 'technical_details.evaluations.task',
  evaluation_split: 'technical_details.evaluations.split',
  comparison: 'baselines',
  model_role: 'technical_details.models.roles',
  model_family: 'technical_details.models.family',
  world_dynamics: 'technical_details.world_states.dynamics',
  world_interaction: 'technical_details.world_states.interaction',
  condition_signal: 'technical_details.conditioning.signal',
  condition_stages: 'technical_details.conditioning.stages',
  condition_role: 'technical_details.conditioning.role',
  condition_required: 'technical_details.conditioning.required',
  training_method: 'technical_details.training.stages.methods',
  training_access: 'technical_details.training.stages.access',
  component_kind: 'components.kind',
  component_access: 'components.release.access',
  code_stage: 'technical_details.code_usage.stages',
  code_usage: 'technical_details.code_usage.role',
};
function valuesAt(p, path) {
  let rows = [p];
  for (const part of path.split('.'))
    rows = rows.flatMap((row) => (row != null && Object.hasOwn(row, part) ? [row[part]].flat() : []));
  return rows;
}
function recordedAt(record, path) {
  const parts = path.split('.');
  function visit(value, index) {
    if (index === parts.length) return value !== undefined;
    if (Array.isArray(value)) return value.some((item) => visit(item, index));
    return value != null && Object.hasOwn(value, parts[index]) && visit(value[parts[index]], index + 1);
  }
  return visit(record, 0);
}
const optionsFor = (value) => {
  const text = String(value?.reference === true ? expression.nameLabel(value) : term(value));
  return { value: text, label: text };
};
const filterCache = new WeakMap();
function filterDefinitions(vocabularies, papers, topicTree = {}) {
  const cached = filterCache.get(vocabularies);
  if (cached?.papers === papers && cached.topicTree === topicTree) return cached.result;
  const fields = vocabularies.fields || {},
    vocab = vocabularies.vocabularies || {};
  let projections;
  const map = new Map(Object.entries(controls).map(([key, path]) => [path, key]));
  const common = new Set([
    'track',
    'secondary_track',
    'any_track',
    'year',
    'code',
    'data',
    'weights',
    'public_data',
    'task',
    'delivery',
  ]);
  const result = [];
  for (const field of Object.values(fields)) {
    if (field.collections.length > 1 || field.path.includes('.evidence')) continue;
    if (field.item_type === 'object' && field.collections.length) continue;
    const key = map.get(field.path) || field.path;
    const label =
      {
        track: 'Primary track',
        secondary_track: 'Secondary track',
        any_track: 'Any track',
        task: 'Tasks',
        code: 'Code resource link',
        data: 'Data resource link',
        weights: 'Weights resource link',
        node: 'Taxonomy node',
        node_direct: 'Direct taxonomy node',
      }[key] || field.label;
    let options;
    result.push({
      ...field,
      key,
      label,
      common: common.has(key),
      help:
        field.path +
        (field.collections.length ? ' · Same ' + field.collections.at(-1).split('.').at(-1) + ' object' : ''),
      // Most fields are never opened in Filters or requested by completion.
      get options() {
        if (options) return options;
        options = [];
        if (['node', 'node_direct'].includes(key))
          options.push(...nodeEntries(topicTree).map((n) => ({ value: n.id, label: n.title })));
        else if (field.type === 'boolean')
          options.push({ value: 'yes', label: 'True' }, { value: 'no', label: 'False' });
        else if (field.vocabulary)
          options.push(
            ...Object.entries(vocab[field.vocabulary]?.values || {})
              .filter(([value]) => !field.options || field.options.includes(value))
              .map(([value, label]) => ({ value, label })),
          );
        else if (field.options) options.push(...field.options.map(optionsFor));
        else if (
          !['string', 'number'].includes(field.type) ||
          field.reference_name ||
          field.derived ||
          common.has(key)
        ) {
          const records = field.derived
            ? (projections ??= papers.map((p) => project(p, topicTree, null, papers)))
            : papers;
          const byValue = new Map();
          for (const paper of records) {
            for (const value of valuesAt(paper, field.path)) {
              if (value == null || (typeof value === 'object' && value.reference !== true)) continue;
              const option = optionsFor(value);
              const token = field.reference_name ? expression.normalized(option.value) : option.value;
              if (!byValue.has(token)) byValue.set(token, option);
            }
            if (!field.reference_name && byValue.size > 100) return options;
          }
          options.push(...byValue.values());
        }
        if (key === 'track') options.push({ value: 'missing', label: 'Unclassified' });
        return options;
      },
    });
  }
  result.push({ key: 'sort', label: 'Sort', options: sortOptions });
  filterCache.set(vocabularies, { papers, topicTree, result });
  return result;
}
function structured(text, fields) {
  const bare = text.match(/^(?:not\s+)?([a-z_][\w.]*)/);
  if (
    bare &&
    ((Object.hasOwn(fields, bare[1]) && fields[bare[1]].type === 'boolean' && bare[0] === text) ||
      (bare[1].includes('.') &&
        Object.keys(fields).some((path) => path.startsWith(bare[1].split('.')[0] + '.'))))
  )
    return true;
  const operator = text.match(/^([a-z_][\w.]*)\s+(?:is|(?:not\s+)?in)\b/);
  if (operator && Object.hasOwn(fields, operator[1])) return true;
  const membership = text.match(/^(?:-?\d+(?:\.\d+)?|True|False|None)\s+(?:not\s+)?in\s+([a-z_][\w.]*)/);
  if (membership && Object.hasOwn(fields, membership[1])) return true;
  return /(?:==|!=|<=|>=|(?:^|\s)[<>]|\b(?:exists|missing|any)\s*\(|\b(?:in|not in)\s*["'\[]|["'\]]\s+(?:not\s+)?in\s+\w|\b(?:import|lambda)\s|\b[a-z_][\w.]*\s*=)/i.test(
    text,
  );
}
const emptyState = () => ({
  ...Object.fromEntries(Object.keys(controls).map((key) => [key, 'all'])),
  sort: 'newest',
  q: '',
});
function clause(field, value, fields) {
  const path = Object.hasOwn(controls, field) ? controls[field] : field;
  const info = fields[path];
  if (!info) throw Error('Unknown filter field ' + field);
  if (info.collections.length > 1) throw Error('Choose a field in a single object collection.');
  const quote = (v) => print({ kind: 'literal', value: v });
  const values = Array.isArray(value) ? value : [value];
  const aliases = { yes: true, no: false, unknown: null };
  const first = values.map((v) =>
    v === 'missing'
      ? v
      : info.type === 'boolean' && Object.hasOwn(aliases, v)
        ? aliases[v]
        : ['number', 'integer'].includes(info.type)
          ? Number(v)
          : v,
  );
  if (first.some((v) => typeof v === 'number' && !Number.isFinite(v)))
    throw Error('Expected a finite number for ' + field);
  let subject = path;
  if (info.collections.length) {
    const collection = info.collections.at(-1);
    subject = 'x' + path.slice(collection.length);
  }
  const conditions = first.map((v) => {
    if (v === 'missing') return 'missing(' + subject + ')';
    if (field === 'author_term') return quote(v) + ' in ' + subject;
    if (['arxiv', 'doi', 'openreview'].includes(field) && !String(v).startsWith(field + ':'))
      v = field + ':' + v;
    return info.type === 'list' ? quote(v) + ' in ' + subject : subject + ' == ' + quote(v);
  });
  let text = conditions.length === 1 ? conditions[0] : '(' + conditions.join(' or ') + ')';
  if (info.collections.length) text = 'any(' + text + ' for x in ' + info.collections[0] + ')';
  return text;
}
// Read only the common, losslessly representable subset of the shared AST.
// A more complex expression stays intact in the Query Bar.
function facetChoices(ast, eligible) {
  const result = new Map(),
    bindings = new Set();
  const empty = () => ({ values: new Set() });
  function atom(node, bound) {
    let field, values, range;
    if (node.kind === 'path' && node.field.type === 'boolean') {
      field = node.field;
      values = ['true'];
    } else if (node.kind === 'not' && node.child.kind === 'path' && node.child.field.type === 'boolean') {
      field = node.child.field;
      values = ['false'];
    } else if (node.kind === 'presence') {
      field = node.path.field;
      values = [node.op];
    } else if (node.kind === 'compare') {
      const { left, right, op } = node;
      if (left.kind === 'path' && right.kind === 'literal') {
        field = left.field;
        if (op === '==' && !Array.isArray(right.value)) values = [JSON.stringify(right.value)];
        else if (op === 'in' && Array.isArray(right.value) && field.type !== 'list')
          values = right.value.map((value) => JSON.stringify(value));
        else if (
          ['>=', '<='].includes(op) &&
          (typeof right.value === 'number' || (field.format === 'date' && typeof right.value === 'string'))
        )
          range = { [op === '>=' ? 'min' : 'max']: right.value };
      } else if (
        op === 'in' &&
        left.kind === 'literal' &&
        right.kind === 'path' &&
        right.field.type === 'list'
      ) {
        field = right.field;
        values = [JSON.stringify(left.value)];
      }
    }
    if (!field || !eligible.has(field.path) || field.collections.at(-1) !== bound || (!values && !range))
      return null;
    return { path: field.path, values, range };
  }
  function read(node, bound) {
    if (node.kind === 'and') return node.children.every((child) => read(child, bound));
    if (node.kind === 'any' && !bound) {
      const collection = node.collection.field.path;
      if (bindings.has(collection)) return false;
      bindings.add(collection);
      return read(node.condition, collection);
    }
    const atoms = node.kind === 'or' ? node.children.map((child) => atom(child, bound)) : [atom(node, bound)];
    if (
      atoms.some((item) => !item) ||
      new Set(atoms.map((item) => item.path)).size !== 1 ||
      (atoms.length > 1 && atoms.some((item) => !item.values))
    )
      return false;
    const { path } = atoms[0],
      prior = result.get(path) || empty();
    if (atoms[0].range) {
      const key = Object.keys(atoms[0].range)[0];
      if (prior.values.size || Object.hasOwn(prior, key)) return false;
      Object.assign(prior, atoms[0].range);
    } else {
      if (result.has(path)) return false;
      prior.values = new Set(atoms.flatMap((item) => item.values));
    }
    result.set(path, prior);
    return true;
  }
  return !ast || read(ast, undefined) ? result : null;
}
function facetDraft(ast, eligible) {
  const complete = facetChoices(ast, eligible);
  if (complete) return { choices: complete, remainder: null };
  const clauses = topClauses(ast).map((node) => ({ node, choices: facetChoices(node, eligible) }));
  const scopes = new Map(),
    blocked = new Set();
  for (const entry of clauses) {
    if (!entry.choices) {
      blocked.add(entry);
      continue;
    }
    const keys = new Set(
      [...entry.choices.keys()].map((path) => eligible.get(path).collections.at(-1) || path),
    );
    for (const key of keys) {
      if (!scopes.has(key)) scopes.set(key, []);
      scopes.get(key).push(entry);
    }
  }
  for (const entries of scopes.values()) {
    if (entries.length < 2) continue;
    // A simple inclusive numeric/date range can merge across conjunctions.
    const path = [...entries[0].choices.keys()][0];
    const values = entries.map((entry) => entry.choices.get(path));
    if (
      !eligible.get(path).collections.length &&
      values.every((value) => value && !value.values.size) &&
      values.filter((value) => value.min !== undefined).length <= 1 &&
      values.filter((value) => value.max !== undefined).length <= 1
    )
      continue;
    // Independent bindings or conflicting scalar constraints stay intact.
    entries.forEach((entry) => blocked.add(entry));
  }
  const choices = new Map(),
    remainder = [];
  for (const entry of clauses) {
    if (blocked.has(entry)) remainder.push(entry.node);
    else for (const [path, value] of entry.choices) choices.set(path, { ...choices.get(path), ...value });
  }
  return {
    choices,
    remainder: remainder.length > 1 ? { kind: 'and', children: remainder } : remainder[0] || null,
  };
}
// Every generated predicate uses the published field metadata and normal
// parser. Conditions on the same object collection share a single binding.
function facetText(facets, fields) {
  const conditions = [],
    scoped = new Map();
  const quote = (value) => print({ kind: 'literal', value });
  for (const [path, choice] of facets) {
    const field = fields[path],
      collection = field.collections.at(-1);
    const subject = collection ? 'x' + path.slice(collection.length) : path;
    const values = [...choice.values].map((value) => {
      if (value === 'exists' || value === 'missing') return value + '(' + subject + ')';
      const literal = quote(JSON.parse(value));
      return field.type === 'list' ? literal + ' in ' + subject : subject + ' == ' + literal;
    });
    const range = [];
    if (choice.min !== undefined) range.push(subject + ' >= ' + quote(choice.min));
    if (choice.max !== undefined) range.push(subject + ' <= ' + quote(choice.max));
    if (range.length) values.push(range.length > 1 ? '(' + range.join(' and ') + ')' : range[0]);
    if (!values.length) continue;
    const condition = values.length === 1 ? values[0] : '(' + values.join(' or ') + ')';
    if (collection) {
      if (!scoped.has(collection)) scoped.set(collection, []);
      scoped.get(collection).push(condition);
    } else conditions.push(condition);
  }
  for (const [collection, parts] of scoped)
    conditions.push('any(' + parts.join(' and ') + ' for x in ' + collection + ')');
  return conditions.join(' and ');
}
function topClauses(ast) {
  return ast?.kind === 'and' ? ast.children.flatMap(topClauses) : ast ? [ast] : [];
}
function clausePath(ast) {
  if (ast.kind === 'compare' && ['==', 'in'].includes(ast.op))
    return ast.left.field?.path || ast.right.field?.path;
  if (ast.kind === 'presence' && ast.op === 'missing') return ast.path.field?.path;
  if (ast.kind === 'or') {
    const paths = new Set(ast.children.map(clausePath));
    return paths.size === 1 ? [...paths][0] : undefined;
  }
  if (ast.kind === 'any') return clausePath(ast.condition);
}
function clauseValue(ast) {
  if (ast.kind === 'compare') return ast.left.kind === 'literal' ? ast.left.value : ast.right.value;
  if (ast.kind === 'presence' && ast.op === 'missing') return 'missing';
  if (ast.kind === 'any') return clauseValue(ast.condition);
  if (ast.kind === 'or') return ast.children.map(clauseValue);
}
function keyFor(path) {
  return Object.keys(controls).find((k) => controls[k] === path) || path;
}
function parse(text, vocabularies, papers) {
  const state = emptyState(),
    errors = [],
    diagnostics = [],
    tokens = [];
  const fields = vocabularies.fields || {};
  let ast = null,
    terms = [],
    identityKey;
  try {
    const raw = text.trim();
    if (raw) {
      if (raw.length > 8192) throw Error('Query is too long.');
      let index;
      const getIndex = () => (index ??= identity.index(papers));
      const explicit = raw.match(/^(id|arxiv|doi|openreview):(["'])(.*)\2$/i);
      identityKey = identity.queryKey(explicit ? explicit[1] + ':' + explicit[3] : raw, getIndex, false);
      if (identityKey) {
        const targets = identity.targets(identityKey, getIndex());
        if (targets.size > 1) throw Error('Ambiguous publication identity.');
      }
      if (identityKey) {
        ast = expression.parse(JSON.stringify(identityKey) + ' in identifier_keys', fields);
      } else if (raw.startsWith('text:')) {
        terms = raw.slice(5).trim().split(/\s+/).filter(Boolean);
      } else if (structured(raw, fields) || /^(True|False|None)$/.test(raw)) {
        ast = expression.parse(raw, fields, vocabularies.vocabularies || {});
      } else {
        const old = raw.match(/(?:^|\s)([a-z_][\w]*):(?=\S)/);
        if (old && (controls[old[1]] || ['scope', 'dim', 'sort'].includes(old[1])))
          throw Error('Legacy query syntax. Use a Python comparison, or prefix literal text with text:.');
        if (/^[\w.]+\s*\(/.test(raw) && !/[A-Z]/.test(raw))
          throw Error('Unsupported function. Use exists(), missing(), any(), or text:.');
        terms = (raw.match(/"[^"]+"|'[^']+'|[^\s]+/g) || []).map((value) =>
          value.replace(/^("|')(.*)\1$/, '$2'),
        );
      }
    }
    if (terms.length) {
      state.q = terms.join(' ');
      ast = expression.parse(terms.map((t) => JSON.stringify(t) + ' in search_text').join(' and '), fields);
    }
    if (ast) {
      for (const item of topClauses(ast)) {
        const path = clausePath(item),
          key = keyFor(path);
        const value = clauseValue(item);
        if (key && value !== undefined && path !== 'search_text') {
          const encoded = (v) =>
            v === true ? 'yes' : v === false ? 'no' : v === null ? 'unknown' : String(v);
          state[key] = Array.isArray(value) ? value.map(encoded).join(',') : encoded(value);
        }
        if (path !== 'search_text')
          tokens.push({ raw: print(item), field: key, value: state[key], ast: item });
      }
    }
  } catch (error) {
    const offset = text.length - text.trimStart().length;
    const start = Math.min(text.length, offset + (error.start ?? error.position ?? 0));
    const end = Math.min(
      text.length,
      offset + (error.end ?? (error.position !== undefined ? error.position + 1 : text.length)),
    );
    errors.push(error.message);
    diagnostics.push({ message: error.message, start, end: Math.max(start, end) });
  }
  state.ast = ast;
  return { ast, state, errors, diagnostics, tokens, terms };
}
function withoutTrack(ast) {
  const clauses = topClauses(ast);
  const rest = clauses.filter((node) => clausePath(node) !== 'track.primary');
  if (rest.length === clauses.length) return ast;
  return rest.length > 1 ? { kind: 'and', children: rest } : rest[0] || null;
}
const active = (state, ...keys) => keys.some((key) => state[key] !== undefined && state[key] !== 'all');
function membersFor(state, topicTree) {
  if (active(state, 'node')) return state.node.split(',').flatMap((id) => nodeMembers(topicTree, id) || []);
  if (active(state, 'node_direct'))
    return state.node_direct.split(',').flatMap((id) => nodeMembers(topicTree, id, true) || []);
  if (active(state, 'cross_direction'))
    return state.cross_direction.split(',').flatMap((id) => topicTree.cross_direction?.[id] || []);
  if (active(state, 'object'))
    return state.object.split(',').map((key) => {
      const [paper, kind, id] = key.split('/');
      return { paper, [kind]: id };
    });
  return null;
}
function matchesAst(ast, p, topicTree, object, allPapers) {
  return !ast || expression.evaluate(ast, project(p, topicTree, object, allPapers)) === true;
}
const useCache = new WeakMap();
function evaluationUses(papers) {
  if (useCache.has(papers)) return useCache.get(papers);
  const entries = new Map();
  for (const paper of papers)
    for (const evaluation of technical(paper).evaluations || []) {
      const keys = new Set();
      if (evaluation.protocol)
        keys.add(evaluation.protocol.paper + '/benchmark/' + evaluation.protocol.benchmark);
      for (const id of evaluation.datasets || []) keys.add(paper.id + '/dataset/' + id);
      for (const ref of evaluation.dataset_refs || []) keys.add(ref.paper + '/dataset/' + ref.dataset);
      for (const key of keys) {
        if (!entries.has(key)) entries.set(key, []);
        entries.get(key).push({ paper: paper.id, evaluation });
      }
    }
  useCache.set(papers, entries);
  return entries;
}
function objectContext(p, type, record, papers) {
  return { type, record, uses: evaluationUses(papers).get(p.id + '/' + type + '/' + record.id) };
}
function paperContexts(p, matches, all) {
  const scoped = matches?.filter((m) => m.paper === p.id);
  if (!scoped?.length || !scoped.every((m) => m.dataset || m.benchmark)) return [null];
  return scoped.flatMap((m) => {
    const type = m.dataset ? 'dataset' : 'benchmark';
    const row = technical(p)[type + 's']?.find((o) => o.id === m[type]);
    return row ? [objectContext(p, type, row, all)] : [];
  });
}
function usesEvaluation(ast, derivedOnly = false) {
  if (!ast) return false;
  if (ast.kind === 'path') {
    const path = ast.field.path;
    return (
      /^(evaluated_benchmarks|baselines|evaluation_comparisons)(?:$|\.)/.test(path) ||
      (!derivedOnly && /^technical_details\.evaluations(?:$|\.)/.test(path))
    );
  }
  if (ast.kind === 'not') return usesEvaluation(ast.child);
  const children =
    ast.kind === 'compare'
      ? [ast.left, ast.right]
      : ast.kind === 'any'
        ? [ast.collection, ast.condition]
        : ast.kind === 'presence'
          ? [ast.path]
          : ast.children || [];
  return children.some((child) => usesEvaluation(child, derivedOnly));
}
function entityRows(p, state, options = {}) {
  const entity = options.entity || 'papers';
  if (entity === 'papers') return [];
  const type = entity.slice(0, -1),
    all = options.papers || [p];
  const rows = entity === 'datasets' ? datasetRows(p) : technical(p).benchmarks || [];
  return rows.filter((record) =>
    matchesAst(state.ast, p, options.topicTree || {}, objectContext(p, type, record, all), all),
  );
}
function select(papers, parsed, options = {}) {
  if (parsed.errors.length) return { papers: [], objects: [] };
  const topicTree = options.topicTree || {},
    all = options.papers || papers;
  const entity = options.entity || 'papers';
  const members = options.node ? nodeMembers(topicTree, options.node, options.direct) || [] : null;
  const matches = members ?? membersFor(parsed.state, topicTree);
  const order = matches ? uniq(matches.map((m) => m.paper)) : null;
  const selected = [],
    objects = [];
  for (const paper of papers) {
    if (members && !members.some((m) => m.paper === paper.id)) continue;
    if (entity === 'papers') {
      const matched = paperContexts(paper, matches, all).some((context) =>
        matchesAst(parsed.ast, paper, topicTree, context, all),
      );
      if (matched) selected.push(paper);
    } else {
      const type = entity.slice(0, -1);
      const rows = entityRows(paper, parsed.state, { ...options, entity, papers: all }).filter(
        (row) => !members || members.some((m) => m.paper === paper.id && m[type] === row.id),
      );
      if (rows.length) selected.push(paper);
      for (const row of rows) {
        const context = objectContext(paper, type, row, all);
        // Evaluation quantifiers may bind different rows. Preserve the rows
        // that witnessed the full query instead of testing it on each row.
        const uses = usesEvaluation(parsed.ast)
          ? evaluationWitnesses(parsed.ast, paper, topicTree, context, all)
          : undefined;
        objects.push({
          paper: paper.id,
          type,
          id: row.id || row.resource,
          kind: row.indexed_resource ? 'resource' : type,
          record: row,
          ...(uses?.length ? { evaluations: uses } : {}),
        });
      }
    }
  }
  const sorted = sortPapers(selected, effectiveSort(options.sort, order), order);
  const position = new Map(sorted.map((p, i) => [p.id, i]));
  objects.sort((a, b) => position.get(a.paper) - position.get(b.paper));
  return { papers: sorted, objects };
}
function matchingPapers(papers, parsed, options) {
  return select(papers, parsed, options).papers;
}
function search(papers, vocabularies, text, options = {}) {
  return matchingPapers(papers, parse(text, vocabularies, papers), options);
}
function effectiveSort(sort, members) {
  return sort && sort !== 'topic' ? sort : members ? 'topic' : 'newest';
}
function hasPath(ast, prefix) {
  if (!ast) return false;
  if (ast.kind === 'path') return ast.field.path === prefix || ast.field.path.startsWith(prefix + '.');
  if (ast.kind === 'compare') return hasPath(ast.left, prefix) || hasPath(ast.right, prefix);
  if (ast.kind === 'any') return hasPath(ast.collection, prefix) || hasPath(ast.condition, prefix);
  if (ast.kind === 'presence') return hasPath(ast.path, prefix);
  if (ast.kind === 'not') return hasPath(ast.child, prefix);
  return ast.children?.some((child) => hasPath(child, prefix)) || false;
}
function matchedReleases(p, d, state, topicTree, papers) {
  const rows = d.releases || [];
  const ast = state.ast;
  if (
    !hasPath(ast, 'dataset_releases') &&
    !hasPath(ast, 'training_data_uses') &&
    !hasPath(ast, 'dataset_scales')
  )
    return rows;
  return rows.filter((release) => {
    const context = {
      ...objectContext(p, 'dataset', { ...d, releases: [release] }, papers),
      subset: release.subset,
    };
    return matchesAst(ast, p, topicTree, context, papers);
  });
}
function witnesses(ast, record, locals = new Map(), budget = { left: 20000 }) {
  if (!ast || expression.evaluate(ast, record, locals, budget) !== true) return [];
  if (ast.kind === 'any') {
    const collection = expression.evaluate(ast.collection, record, locals, budget);
    return collection.flatMap((row, index) => {
      const bound = new Map(locals).set(ast.variable, row);
      if (expression.evaluate(ast.condition, record, bound, budget) !== true) return [];
      return [
        { row, index, field: ast.collection.field, condition: ast.condition },
        ...witnesses(ast.condition, record, bound, budget),
      ];
    });
  }
  if (ast.children) return ast.children.flatMap((child) => witnesses(child, record, locals, budget));
  return [];
}
function evaluationWitnesses(ast, p, topicTree, context, papers) {
  if (!context.uses?.length) return [];
  const record = project(p, topicTree, context, papers);
  const rows = witnesses(ast, record);
  const direct = rows.filter((row) => row.field?.path === 'technical_details.evaluations');
  // Derived fields and negated predicates do not necessarily identify an
  // individual evaluation. In that case return the associated evaluations.
  if (!direct.length || usesEvaluation(ast, true)) return context.uses;
  const indices = new Set(direct.map((row) => row.index));
  return context.uses.filter((_, index) => indices.has(index));
}
function paperWitnesses(p, state, { topicTree = {}, papers = [p], node, direct } = {}) {
  if (!state.ast) return [];
  const matches = node ? nodeMembers(topicTree, node, direct) : membersFor(state, topicTree);
  return paperContexts(p, matches, papers).flatMap((context) => {
    const rows = witnesses(state.ast, project(p, topicTree, context, papers));
    return rows.map((row) => ({
      ...row,
      ...(context ? { object: { type: context.type, id: context.record.id } } : {}),
    }));
  });
}
export {
  identity,
  expression,
  technical,
  structured,
  facetDraft,
  facetText,
  parse,
  withoutTrack,
  clause,
  topClauses,
  project,
  valuesAt,
  filterDefinitions,
  active,
  recordedAt,
  matchedReleases,
  paperWitnesses,
  deliveryModes,
  starRows,
  starCount,
  datasetRows,
  sortOptions,
  sortNotice,
  effectiveSort,
  nodeEntries,
  nodeMembers,
  membersFor as membership,
  entityRows,
  select,
  matchingPapers,
  search,
  authorMatches,
};
