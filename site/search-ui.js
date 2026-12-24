/* Search and display preferences built from the published field catalog. */

import * as query from './query.js';

const { identity, sortOptions } = query;
const label = (text) => text.replaceAll('_', ' ').replace(/^./, (s) => s.toUpperCase());
const shortcuts = {
  track: ['Classification', 'Primary track', 'track.primary'],
  secondary_track: ['Classification', 'Secondary tracks', 'track.secondary'],
  date: ['Identity & Publications', 'Published', 'published'],
  venue: ['Identity & Publications', 'Venue'],
  github_stars: ['Resources', 'GitHub stars', 'github.stars'],
  hf_upvotes: ['Resources', 'HF upvotes', 'huggingface.upvotes'],
  authors: ['Identity & Publications', 'Authors', 'authors'],
  taxonomy: ['Classification', 'Taxonomy', 'taxonomy_nodes'],
  tldr: ['Overview', 'TL;DR', 'tldr'],
  contributions: ['Overview', 'Contributions', 'contributions'],
  abstract: ['Overview', 'Abstract', 'abstract'],
  code_role: ['Program & Agent', 'Code roles', 'reported_code_roles'],
  representation: [
    'World Modeling',
    'World representation',
    'technical_details.world_representation.representations',
  ],
  dynamics: ['World Modeling', 'Dynamics', 'technical_details.world_representation.dynamics'],
  feedback: ['Program & Agent', 'Refinement signals', 'technical_details.refinement_signals'],
  interaction: ['World Modeling', 'Interaction', 'technical_details.interaction'],
  evaluation: ['Evaluation', 'Evaluation targets', 'technical_details.evaluation_targets'],
  domain: ['Classification', 'Domain', 'domains'],
  tasks: ['Classification', 'Tasks', 'tasks'],
  links: ['Resources', 'Resource links'],
  code: ['Resources', 'Code link', 'code.linked'],
  data_link: ['Resources', 'Data link', 'data.linked'],
  weights: ['Resources', 'Weights link', 'weights.linked'],
  code_release: ['Resources', 'Code release', 'code.released'],
  weights_release: ['Resources', 'Weights release', 'weights.released'],
  components: ['Resources', 'Component releases', 'components'],
  resource_status: ['Resources', 'Resource status'],
  delivery: ['Technical Details', 'Delivery', 'delivery'],
  base_models: ['Technical Details', 'Base models', 'base_models'],
  acceleration: ['Technical Details', 'Inference acceleration', 'technical_details.acceleration'],
  training_methods: ['Technical Details', 'Training methods', 'technical_details.training.stages.methods'],
  engines: ['Technical Details', 'Engines', 'technical_details.simulation.engines'],
  model_roles: ['Technical Details', 'Models', 'technical_details.models'],
  training_stages: ['Technical Details', 'Training stages', 'technical_details.training.stages'],
  conditioning: ['Technical Details', 'Conditioning', 'technical_details.conditioning'],
  world_states: ['Technical Details', 'World states', 'technical_details.world_states'],
  data: ['Technical Details', 'Datasets & access', 'technical_details.datasets'],
  dataset_access: ['Technical Details', 'Dataset access', 'technical_details.datasets.access'],
  scale: ['Technical Details', 'Dataset scale', 'technical_details.datasets.scale'],
  dataset_purpose: ['Technical Details', 'Dataset purpose', 'technical_details.datasets.purpose'],
  benchmarks: ['Technical Details', 'Benchmarks defined', 'technical_details.benchmarks'],
  benchmark_input: ['Technical Details', 'Benchmark input', 'technical_details.benchmarks.input'],
  benchmark_artifact: ['Technical Details', 'Submitted artifact', 'technical_details.benchmarks.artifact'],
  benchmark_evidence: ['Technical Details', 'Evaluation evidence', 'technical_details.benchmarks.checks'],
  evaluated_on: ['Technical Details', 'Evaluated on', 'evaluated_benchmarks'],
  compared_against: ['Technical Details', 'Compared against', 'baselines'],
  runtime: ['Technical Details', 'Runtime note', 'technical_details.performance_note'],
  verified: ['Verification', 'Verification', 'verification'],
  added: ['Verification', 'Added to catalog', 'added'],
};

function technicalGroups(fields) {
  return [...new Set(Object.values(fields || {}).map((field) => field.group))].filter(
    (group) => group && !paperSections.includes(group),
  );
}
const paperSections = [
  'Identity & Publications',
  'Overview',
  'Classification',
  'Technical Details',
  'Resources',
  'Verification',
];
function validateSearchPreset(config, vocabularies, papers) {
  // Older exports also contained layout preferences. Only the query is portable.
  if (typeof config?.query !== 'string') throw Error('Choose a preset with a query.');
  const queryText = migrateLegacy(config.query, vocabularies, papers);
  const parsed = query.parse(queryText, vocabularies, papers);
  if (parsed.errors.length) throw Error(parsed.errors.join(' '));
  return { query: queryText };
}
// Only saved old URLs and presets pass through this migration. Reject ambiguous cases.
function migrateLegacy(text, vocabularies, papers) {
  if (!text || text.startsWith('text:') || !query.parse(text, vocabularies, papers).errors.length) return text;
  const tokens = text.match(/(?:[^\s"']+|"[^"]*"|'[^']*')+/g) || [];
  if (!tokens.some((t) => /^\w+:/.test(t))) return text;
  const out = [];
  let index;
  for (const token of tokens) {
    const identityKey = identity.queryKey(token, () => (index ??= identity.index(papers)), false);
    if (identityKey) {
      out.push(JSON.stringify(identityKey) + ' in identifier_keys');
      continue;
    }
    const match = token.match(/^([a-z_][\w]*):(.*)$/);
    if (!match) {
      out.push(JSON.stringify(token) + ' in search_text');
      continue;
    }
    let [, key, value] = match;
    value = value.replace(/^(["'])(.*)\1$/, '$2');
    if (
      key === 'scope' ||
      key === 'sort' ||
      /[+,]/.test(value) ||
      /^(component|condition|training|world|evaluation_|dataset_release)/.test(key)
    )
      throw Error('This saved filter needs manual migration: ' + token);
    if (key === 'dim') {
      [key, value] = value.split('=');
      if (!value) throw Error('Cannot migrate ' + token);
    }
    out.push(query.clause(key, value, vocabularies.fields));
  }
  return out.length === 1 ? out[0] : out.map((t) => '(' + t + ')').join(' and ');
}
const displayParams = { fields: 'fields', tags: 'tags', cfields: 'compareFields' };
const reserved = new Set([
  'q',
  'paper',
  'mode',
  'tab',
  'layout',
  'entity',
  'density',
  'sort',
  'trend',
  'widths',
  'select',
  'compare',
  'cwidths',
  ...Object.keys(displayParams),
]);
function fromParams(params, vocabularies, papers) {
  if (params.getAll('q').length > 1) throw Error('Repeated query URL parameter.');
  const reading = params.get('mode') === 'taxonomy' || params.has('tab');
  const filters = [];
  if (params.get('q')) filters.push(migrateLegacy(params.get('q'), vocabularies, papers));
  for (const [key, value] of params.entries()) {
    if (reserved.has(key) || (reading && key === 'node')) continue;
    filters.push(migrateLegacy(key + ':' + value, vocabularies, papers));
  }
  if (filters.length <= 1) return filters[0] || '';
  return filters
    .map((text) => {
      const parsed = query.parse(text, vocabularies, papers);
      if (parsed.errors.length) throw Error(parsed.errors[0]);
      return '(' + query.expression.print(parsed.ast) + ')';
    })
    .join(' and ');
}
const queryExamples = [
  { title: 'Code and weights', query: 'code.linked == True and weights.linked == True' },
  { title: 'Code and data', query: 'code.linked == True and data.linked == True' },
  { title: 'Surveys', query: 'track.primary == "survey"' },
  { title: '100+ GitHub stars', query: 'github.stars >= 100' },
  { title: 'Video papers with code', query: '"video" in domains and code.linked == True' },
  { title: 'Games with code', query: '"games" in domains and code.linked == True' },
  { title: 'Reported closed-loop interaction', query: '"closed_loop" in technical_details.interaction' },
  { title: 'Streaming models', query: '"streaming" in delivery' },
  {
    title: 'Learned explicit state without writeback',
    query:
      'any("explicit_state" in w.representation and "learned" in w.dynamics and w.writeback == "none" for w in technical_details.world_states)',
    candidate: true,
  },
  {
    title: 'Online depth conditioning',
    query: 'any(c.signal == "depth" and c.timing == "online" for c in technical_details.conditioning)',
    candidate: true,
  },
  {
    title: 'Partial state access for policies',
    query: 'any(o.observer == "policy" and o.access == "partial" for o in world_observability)',
    candidate: true,
  },
  { title: 'Physics solvers', query: '"physical" in domains and "solver" in reported_code_roles' },
  {
    title: 'Papers defining benchmarks with code',
    query: 'exists(technical_details.benchmarks) and code.linked == True',
  },
  {
    title: 'Public datasets with links',
    query: 'any(d.access == "public" and exists(d.resource) for d in technical_details.datasets)',
  },
];
const fieldPresets = {
  'Generative Rendering': ['delivery', 'model_roles', 'base_models', 'conditioning', 'acceleration', 'runtime'],
  'Interactive Worlds': [
    'world_states',
    'technical_details.world_states.ownership',
    'technical_details.world_states.dynamics',
    'technical_details.world_states.writeback',
    'world_persistence.offscreen_evolves',
    'code_role',
  ],
  'Training & Data': ['training_methods', 'training_stages', 'data', 'dataset_access', 'scale', 'base_models'],
  Reproducibility: ['links', 'code_release', 'weights_release', 'components', 'data', 'dataset_access'],
  Benchmark: [
    'benchmarks',
    'benchmark_input',
    'benchmark_artifact',
    'benchmark_evidence',
    'evaluated_on',
    'compared_against',
  ],
};
function sortGroup(p, sort) {
  sort = sort.replace(/-asc$/, '');
  if (sort === 'title') {
    const title = identity.preferredTitle(p);
    return /^[A-Z]/.test(title.toUpperCase()) ? title[0].toUpperCase() : '#';
  }
  if (sort === 'stars' || sort === 'upvotes') {
    const count = sort === 'stars' ? query.starCount(p) : p.hf_upvotes?.upvotes;
    return count == null
      ? 'Unknown'
      : count === 0
        ? '0'
        : count < 10
          ? '1–9'
          : count < 100
            ? '10–99'
            : count < 1000
              ? '100–999'
              : '1,000+';
  }
  if (sort === 'topic') return 'Topic order';
  return p.published?.slice(0, 7) || 'Date TBC';
}
export { queryExamples, displayParams };
export function createSearchUI(descriptors) {
  function sourcePath(path) {
    const [root, ...rest] = path.split('.');
    const source = descriptors[root]?.source_path;
    return source ? [source, ...rest].join('.') : path;
  }
  function moduleRoot(path) {
    const parts = sourcePath(path).split('.');
    return parts.slice(0, parts[0] === 'technical_details' ? 2 : 1).join('.');
  }
  function fieldGroups() {
    return paperSections.flatMap((section) =>
      section === 'Technical Details' ? [section, ...technicalGroups(descriptors)] : [section],
    );
  }
  const classificationOrder = ['track', 'tasks', 'domains', 'taxonomy'];
  const displayFields = {};
  for (const [id, [group, title, path]] of Object.entries(shortcuts))
    displayFields[id] = { group: descriptors[path]?.group || group, title, path };
  const used = new Set(Object.values(displayFields).map((f) => f.path));
  for (const field of Object.values(descriptors)) {
    if (
      used.has(field.path) ||
      field.type === 'object' ||
      field.item_type === 'object' ||
      field.path.includes('.evidence') ||
      field.path.includes('identifiers.')
    )
      continue;
    displayFields[field.path] = { group: field.group, title: field.label, path: field.path };
  }
  const compareDefaults = [
    'track',
    'secondary_track',
    'date',
    'venue',
    'github_stars',
    'hf_upvotes',
    'links',
    'taxonomy',
    'tldr',
    'contributions',
    'code_role',
    'domain',
    'code',
    'data_link',
    'weights',
    'model_roles',
    'world_states',
    'conditioning',
    'delivery',
    'acceleration',
    'data',
    'scale',
    'benchmarks',
    'benchmark_input',
    'benchmark_evidence',
    'evaluated_on',
    'runtime',
    'technical_details.memory.content',
    'technical_details.memory.mechanism',
  ];
  const tableDefaults = ['date', 'track', 'venue', 'github_stars', 'hf_upvotes', 'links'];
  const tagDefaults = ['domain', 'code_role'];
  const tagFields = [
    'domain',
    'code_role',
    'tasks',
    'delivery',
    'base_models',
    'dataset_access',
    'code_release',
    'weights_release',
    'training_methods',
  ];
  const defaultDisplay = () => ({
    fields: [...tableDefaults],
    tags: [...tagDefaults],
    compareFields: compareDefaults.filter((id) => displayFields[id]),
    density: 'comfortable',
  });
  function availableFields(kind) {
    const ids = Object.keys(displayFields).filter((id) => id !== 'technical_details.code_roles');
    if (kind !== 'tags') return ids.filter((id) => !descriptors[id]?.source_path);
    return [
      ...new Set([
        ...tagFields,
        ...ids.filter((id) => {
          const field = descriptors[displayFields[id].path];
          return field?.vocabulary && field.queryable && !field.path.startsWith('module_coverage.');
        }),
      ]),
    ].filter((id) => displayFields[id]);
  }
  function fieldName(id) {
    const field = displayFields[id],
      path = (field.path || id).split('.');
    if (field.path === 'domains') return 'Domains';
    const peers = Object.entries(displayFields).filter(
      ([key, other]) => key !== id && other.title === field.title,
    );
    if (peers.length && path.length > 1) {
      for (let size = 2; size <= path.length; size++) {
        const suffix = path.slice(-size).join('.');
        if (!peers.some(([, other]) => other.path?.split('.').slice(-size).join('.') === suffix))
          return path.slice(-size, -1).map(label).join(' · ') + ' · ' + field.title;
      }
    }
    if (
      field.title === label(path.at(-1)) &&
      path.length > 1 &&
      !['technical_details', 'track', 'verification'].includes(path.at(-2))
    )
      return label(path.at(-2)) + ' · ' + field.title;
    return field.title;
  }
  function attributedPath(id) {
    const field = displayFields[id];
    if (!field?.path?.includes('.')) return null;
    const ambiguous = Object.entries(displayFields).some(
      ([other, definition]) => other !== id && definition.title === field.title,
    );
    return !paperSections.includes(field.group) || field.group === 'Technical Details' || ambiguous
      ? field.path
      : null;
  }
  function fieldTree(ids, definitions = displayFields) {
    const roots = [];
    for (const id of ids) {
      const def = definitions[id];
      if (!def) continue;
      const parts = (def.path || id).split('.');
      const source = descriptors[parts[0]]?.source_path;
      if (source) parts.unshift(moduleRoot(source).split('.')[1]);
      if (parts[0] === 'technical_details') parts.shift();
      const path = [def.group || 'General'];
      if (!descriptors[def.path]?.reported) path.push(...parts.slice(0, -1));
      if (!paperSections.includes(def.group)) path.unshift('Technical Details');
      if (def.group === 'Classification') {
        if (def.path === 'track') path.push('track');
        if (parts[0] === 'taxonomy' || !classificationOrder.includes(parts[0])) path.push('taxonomy');
      }
      let children = roots,
        key = '';
      for (const segment of path) {
        key += (key ? '/' : '') + segment;
        let node = children.find((node) => !node.id && node.key === key);
        if (!node) {
          node = { key, label: label(segment), children: [] };
          children.push(node);
        }
        children = node.children;
      }
      let title = def.title || def.label;
      if (def.group === 'Classification') {
        if (def.path === 'domains') title = 'Domains';
        if (def.path === 'track') title = 'Track assignment';
        if (def.path === 'taxonomy') title = 'Paper topics';
        if (def.path === 'taxonomy_nodes') title = 'Topics including descendants';
      }
      if (id === 'technical_details') title = 'Coverage';
      children.push({ id, key: key + '/' + id, label: title, children: [] });
    }
    function organize(nodes) {
      for (const branch of nodes.filter((node) => node.children.length)) {
        const leaf = nodes.find(
          (node) => node.id && !node.children.length && node.label.toLowerCase() === branch.label.toLowerCase(),
        );
        if (leaf) {
          nodes.splice(nodes.indexOf(leaf), 1);
          leaf.label += ' overview';
          branch.children.unshift(leaf);
        }
        organize(branch.children);
      }
    }
    organize(roots);
    const technical = technicalGroups(descriptors);
    for (const root of roots) {
      if (root.label === 'Technical Details') {
        const rank = (node) => (node.id ? technical.length : technical.indexOf(node.label));
        root.children.sort((a, b) => rank(a) - rank(b));
        // Display shortcuts must not change the catalog order of modules.
        const order = [...new Set(Object.keys(descriptors).map((path) => moduleRoot(path).split('.').at(-1)))];
        for (const group of root.children) {
          const position = (node) => (node.id ? order.length : order.indexOf(node.key.split('/').at(-1)));
          group.children.sort((a, b) => position(a) - position(b));
        }
      }
      if (root.label === 'Classification') {
        const rank = (node) =>
          classificationOrder.indexOf(node.id ? definitions[node.id].path : node.key.split('/')[1]);
        root.children.sort((a, b) => rank(a) - rank(b));
      }
    }
    return roots.sort((a, b) => paperSections.indexOf(a.label) - paperSections.indexOf(b.label));
  }
  function validateDisplay(config) {
    if (
      !config ||
      typeof config !== 'object' ||
      Array.isArray(config) ||
      !Object.keys(config).every((key) =>
        ['fields', 'tags', 'compareFields', 'density', 'view', 'sort'].includes(key),
      ) ||
      (config.view !== undefined && !['list', 'table'].includes(config.view)) ||
      (config.density !== undefined && !['comfortable', 'compact'].includes(config.density)) ||
      (config.sort !== undefined &&
        !sortOptions.some((option) => option.value === config.sort))
    )
      throw Error('Unsupported display configuration.');
    const display = defaultDisplay();
    for (const kind of ['fields', 'tags', 'compareFields']) {
      if (!Object.hasOwn(config, kind)) continue;
      const available = availableFields(kind);
      if (!Array.isArray(config[kind])) throw Error('Unsupported display fields.');
      let selected = config[kind].flatMap((field) =>
        field === 'summary' ? ['tldr'] : field === 'impact' ? ['venue', 'github_stars', 'hf_upvotes'] : [field],
      );
      selected = selected.map((id) =>
        id === 'technical_details.code_roles'
          ? 'code_role'
          : kind === 'tags'
            ? id
            : descriptors[id]?.source_path || id,
      );
      const reading = ['date', 'track', 'tldr', 'representation', 'venue', 'github_stars', 'hf_upvotes', 'links'];
      if (
        kind === 'fields' &&
        !Object.hasOwn(config, 'tags') &&
        !Object.hasOwn(config, 'compareFields') &&
        selected.join(',') === reading.join(',')
      )
        selected = tableDefaults;
      if (!selected.every((field) => typeof field === 'string' && available.includes(field)))
        throw Error('Unsupported display fields.');
      display[kind] = [...new Set(selected)];
    }
    display.density = config.density || display.density;
    return display;
  }
  return {
    displayParams,
    displayFields,
    technicalGroups,
    sourcePath,
    moduleRoot,
    fieldGroups,
    fieldTree,
    tableDefaults,
    defaultDisplay,
    availableFields,
    fieldName,
    attributedPath,
    validateDisplay,
    validateSearchPreset,
    queryExamples,
    fieldPresets,
    fromParams,
    sortGroup,
  };
}
