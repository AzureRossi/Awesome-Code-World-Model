/* Research query grammar, object binding and sorting shared by browser and CLI. */
(function (root, factory) {
  const api = factory(typeof module === 'object' && module.exports ? require('./identity.js') : root.CWM_IDENTITY);
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.CWM_QUERY = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function (identity) {
  'use strict';
  const tokenize = text => [...text.matchAll(/(?:[^\s"']+|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|['"])+/g)].map(match => ({raw:match[0], start:match.index, end:match.index + match[0].length}));
  const unquote = value => value.replace(/^(["'])(.*)\1$/,(_,quote,inner)=>inner.replace(/\\(["'\\])/g,'$1'));
  const encodeValue=value=>/[\s"']/.test(value)?JSON.stringify(value):value;
  const sortOptions = [
    {value:'newest',label:'Newest first'}, {value:'oldest',label:'Oldest first'},
    {value:'title',label:'Title A-Z'}, {value:'stars',label:'GitHub stars'},
    {value:'upvotes',label:'HF upvotes'}, {value:'dataset_count',label:'Most datasets listed'},
    {value:'curation',label:'Curated order'}
  ];
  function nodeEntries(curation={}) {
    const walk=(nodes,tab)=>nodes.flatMap(node=>[{...node,tab},...walk(node.children||[],tab)]);
    return (curation.tabs||[]).flatMap(tab=>walk(tab.nodes||[],tab.id));
  }
  function nodeMembers(curation,node,direct=false) {
    const entry=nodeEntries(curation).find(item=>item.id===node);
    return entry ? (direct ? entry.members : entry.all_members) : null;
  }
  function filterDefinitions(vocabularies, papers, curation={}) {
    const entries = values => Object.entries(values || {}).map(([value,label])=>({value,label}));
    const vocabulary = key => entries(vocabularies.vocabularies?.[key]?.values);
    const indexValues = values => [...new Set(values.filter(Boolean))].sort().map(label=>({value:label.toLowerCase(),label}));
    const available = {
      tasks: papers.some(p=>p.tasks?.length),
      worlds: papers.some(p=>p.worlds?.length),
      models: papers.some(p=>p.models?.length),
      conditioning: papers.some(p=>p.conditioning?.length),
      training: papers.some(p=>p.training?.stages?.length),
      purposes: papers.some(p=>p.datasets?.some(d=>d.purpose?.length)),
      releases: papers.some(p=>p.datasets?.some(d=>d.releases?.length)),
      components: papers.some(p=>p.components?.length),
      evaluations: papers.some(p=>p.evaluations?.length),
    };
    return [
      {key:'scope', label:'Collection scope', group:'Research', options:Object.entries(vocabularies.scopes).map(([value,label])=>({value,label}))},
      {key:'node', label:'Taxonomy node', help:'Exact node members including descendants', options:nodeEntries(curation).map(n=>({value:n.id,label:n.title}))},
      {key:'node_direct', label:'Direct node members', help:'Exact node members without descendants', options:nodeEntries(curation).map(n=>({value:n.id,label:n.title}))},
      {key:'cross_direction', label:'Cross-direction objects', help:'benchmarks | datasets (the same object occurs in both directions)', options:[{value:'benchmarks',label:'Cross-direction benchmarks'},{value:'datasets',label:'Cross-direction datasets'}]},
      {key:'object', label:'Exact object', verbatim:true, help:'paper-id/dataset/local-id or paper-id/benchmark/local-id'},
      {key:'author_term', label:'Author wording', verbatim:true, help:'Search original title, abstract and attributed author statements only'},
      {key:'track', label:'Primary track', group:'Research', options:[...vocabulary('track'),{value:'missing',label:'Unclassified'}]},
      {key:'secondary_track', label:'Secondary track', group:'Research', options:vocabulary('track')},
      {key:'any_track', label:'Any track', group:'Research', options:vocabulary('track')},
      {key:'year', label:'Year', group:'Research', options:[...new Set(papers.filter(p=>p.published).map(p=>p.published.slice(0,4)))].sort().reverse().map(value=>({value,label:value})).concat({value:'unknown',label:'Date unconfirmed'})},
      {key:'month', label:'Published month', group:'Research', help:'YYYY-MM | unknown', options:[...new Set(papers.filter(p => p.published).map(p => p.published.slice(0,7)))].sort().reverse().map(value => ({value,label:value})).concat({value:'unknown',label:'Date unconfirmed'})},
      {key:'task', label:'Reviewed task', group:'Research', module:'classification', visible:available.tasks, options:vocabulary('task')},
      {key:'task_group', label:'Task group', group:'Research', module:'classification', visible:available.tasks, options:(vocabularies.task_groups||[]).map(g=>({value:g.id,label:g.name}))},
      ...vocabularies.dimensions.map(d => ({key:d.id, label:d.name, group:'Mechanisms', options:entries(d.values), dimension:true})),
      {key:'delivery', label:'Delivery mode', group:'Mechanisms', vocabulary:'delivery', help:'Documented delivery in the work overview or a model; missing means no delivery fact is recorded.', options:[...vocabulary('delivery'),{value:'missing',label:'Delivery not recorded'}]},
      {key:'world_dynamics', label:'World dynamics authority', group:'Mechanisms', module:'worlds', visible:available.worlds, vocabulary:'dynamics_authority', options:vocabulary('dynamics_authority')},
      {key:'world_interaction', label:'World interaction', group:'Mechanisms', module:'worlds', visible:available.worlds, vocabulary:'interaction', options:vocabulary('interaction')},
      {key:'model_role', label:'Model role', group:'Mechanisms', module:'models', visible:available.models, help:'Role of the bound model', options:vocabulary('model_role')},
      {key:'condition_signal', label:'Condition signal', group:'Mechanisms', module:'conditioning', visible:available.conditioning, help:'Signal of one condition fact', options:vocabulary('condition_signal')},
      {key:'condition_role', label:'Signal role', group:'Mechanisms', module:'conditioning', visible:available.conditioning, help:'Signal role within the same condition fact', options:vocabulary('condition_role')},
      {key:'condition_stage', label:'Signal stage', group:'Mechanisms', module:'conditioning', visible:available.conditioning, help:'Stage of that condition fact', options:vocabulary('condition_stage')},
      {key:'condition_required', label:'Required signal', group:'Mechanisms', module:'conditioning', visible:available.conditioning, options:[{value:'yes',label:'Required signal'},{value:'no',label:'Confirmed optional signal'},{value:'unknown',label:'Requirement unknown'}]},
      {key:'training_data', label:'Actual training data use', group:'Training', module:'training', visible:available.training, options:[{value:'public',label:'Uses public training data'},{value:'private',label:'Uses private training data'}]},
      {key:'training_access', label:'Data access per stage', group:'Training', module:'training', visible:available.training, help:'mixed | public_only | private_only (one stage; exclusive access requires complete disclosure)', options:[{value:'mixed',label:'Public + private in same stage'},{value:'public_only',label:'Only public, complete disclosure'},{value:'private_only',label:'Only private, complete disclosure'}]},
      {key:'training_method', label:'Training method', group:'Training', module:'training', visible:available.training, help:'Method in that same stage', options:vocabulary('training_method')},
      {key:'data', label:'Data resource link', group:'Data', help:'yes | no (requires a data resource link)', options:[{value:'yes',label:'Data link indexed'}, {value:'no',label:'No data link indexed'}]},
      {key:'public_data', label:'Documented public data', group:'Data', help:'yes | no (confirmed public dataset metadata)', options:[{value:'yes',label:'Public dataset documented'}, {value:'no',label:'No public dataset documented'}]},
      {key:'dataset_name', label:'Dataset name', group:'Data', module:'datasets', verbatim:true, options:indexValues(papers.flatMap(p=>(p.datasets||[]).map(d=>d.name)))},
      {key:'dataset_access', label:'Dataset access', group:'Data', module:'datasets', help:'Access of an individual dataset, or missing metadata', options:[...vocabulary('dataset_access'),{value:'missing',label:'No dataset metadata'}]},
      {key:'dataset_coverage', label:'Dataset release coverage', group:'Data', module:'datasets', vocabulary:'release_coverage', help:'full | partial | unknown (extent of the named dataset release)', options:vocabulary('release_coverage')},
      {key:'dataset_purpose', label:'Dataset purpose', group:'Data', module:'datasets', visible:available.purposes, help:'Declared purpose of that dataset', options:vocabulary('dataset_purpose')},
      {key:'dataset_release_purpose', label:'Release subset purpose', group:'Data', module:'datasets', visible:available.releases, vocabulary:'dataset_purpose', options:vocabulary('dataset_purpose')},
      {key:'dataset_release_access', label:'Release subset access', group:'Data', module:'datasets', visible:available.releases, vocabulary:'release_access', options:vocabulary('release_access')},
      {key:'dataset_release_coverage', label:'Release subset coverage', group:'Data', module:'datasets', visible:available.releases, vocabulary:'release_coverage', options:vocabulary('release_coverage')},
      {key:'dataset_download', label:'Verified dataset download', group:'Data', module:'datasets', visible:available.releases, options:[{value:'public',label:'Verified reachable public release'},{value:'gated',label:'Verified reachable gated release'}]},
      {key:'code', label:'Code resource link', group:'Resources', help:'yes | no (requires a code resource link)', options:[{value:'yes',label:'Code link indexed'}, {value:'no',label:'No code link indexed'}]},
      {key:'weights', label:'Weights resource link', group:'Resources', help:'yes | no (requires a weights resource link)', options:[{value:'yes',label:'Weights link indexed'}, {value:'no',label:'No weights link indexed'}]},
      {key:'resource', label:'Indexed resource links', group:'Resources', help:'available | not_found (includes projects, data and weights)', options:[{value:'available',label:'Any indexed resource link'}, {value:'not_found',label:'No resource link indexed'}]},
      {key:'component_kind', label:'Component', group:'Resources', module:'resources', visible:available.components, help:'Kind of one released or planned component', options:vocabulary('component_kind')},
      {key:'component_release', label:'Release status', group:'Resources', module:'resources', visible:available.components, help:'released | not_released | planned | unknown | not_applicable', options:[{value:'released',label:'Released'},{value:'not_released',label:'Confirmed not released'},{value:'planned',label:'Announced release'},{value:'unknown',label:'Release checked, unknown'},{value:'not_applicable',label:'Not applicable'}]},
      {key:'component_access', label:'Release access', group:'Resources', module:'resources', visible:available.components, vocabulary:'release_access', help:'Access of that component', options:vocabulary('release_access')},
      {key:'component_download', label:'Verified download', group:'Resources', module:'resources', visible:available.components, options:[{value:'public',label:'Verified reachable public release'},{value:'gated',label:'Verified reachable gated release'}]},
      {key:'model_family', label:'Model family', group:'Mechanisms', module:'models', verbatim:true, options:indexValues(papers.flatMap(p=>(p.models||[]).map(m=>m.family)))},
      {key:'code_stage', label:'Code stage', group:'Mechanisms', module:'code', options:vocabulary('code_stage')},
      {key:'code_usage', label:'Code role in use', group:'Mechanisms', module:'code', options:vocabulary('code_role')},
      {key:'benchmark_name', label:'Benchmark protocol name', group:'Evaluation', verbatim:true, options:indexValues(papers.flatMap(p=>(p.benchmarks||[]).map(b=>b.name)))},
      {key:'evaluation_data', label:'Actual evaluation data use', group:'Evaluation', module:'evaluations', visible:available.evaluations, options:[{value:'public',label:'Uses public evaluation data'},{value:'private',label:'Uses private evaluation data'}]},
      {key:'evaluation_role', label:'Evaluation role', group:'Evaluation', module:'evaluations', visible:available.evaluations, options:vocabulary('evaluation_role')},
      {key:'evaluation_suite', label:'Evaluation suite', group:'Evaluation', module:'evaluations', visible:available.evaluations, verbatim:true, help:'Exact benchmark name in the reported evaluation', options:indexValues(papers.flatMap(p=>(p.evaluations||[]).map(e=>e.suite)))},
      {key:'evaluation_task', label:'Evaluation task', group:'Evaluation', module:'evaluations', visible:available.evaluations, verbatim:true, options:indexValues(papers.flatMap(p=>(p.evaluations||[]).map(e=>e.task)))},
      {key:'evaluation_version', label:'Benchmark version', group:'Evaluation', module:'evaluations', visible:available.evaluations, verbatim:true, options:indexValues(papers.flatMap(p=>(p.evaluations||[]).map(e=>e.version)))},
      {key:'evaluation_split', label:'Evaluation split', group:'Evaluation', module:'evaluations', visible:available.evaluations, verbatim:true, options:indexValues(papers.flatMap(p=>(p.evaluations||[]).map(e=>e.split)))},
      {key:'comparison', label:'Compared method', group:'Evaluation', module:'evaluations', visible:available.evaluations, verbatim:true, help:'Exact internal ID, arXiv, DOI or OpenReview ID in the same evaluation. Use label:Method for a verbatim method row.', options:indexValues(papers.flatMap(p=>(p.evaluations||[]).flatMap(e=>(e.comparisons||[]).map(c=>c.label)))).map(o=>({...o,value:'label:'+o.value}))},
      {key:'dim', help:'dimension=value, e.g. feedback=training. Each dimension can also be a key.', options:vocabularies.dimensions.flatMap(d => Object.entries(d.values).map(([v,label]) => ({value:`${d.id}=${v}`, label:`${d.name} / ${label}`})))},
      {key:'sort', help:'newest | oldest | title | stars | upvotes | dataset_count | curation', options:sortOptions},
      {key:'arxiv', help:'Exact arXiv ID or URL; versions share a work.'},
      {key:'doi', help:'Exact DOI or DOI URL.'},
      {key:'openreview', help:'Exact OpenReview ID (case-sensitive) or forum/PDF URL.'},
      {key:'id', help:'Permanent internal paper ID.'}
    ];
  }

  function fields(vocabularies, papers, curation={}) {
    return Object.fromEntries(filterDefinitions(vocabularies,papers,curation)
      .filter(field=>field.options&&!field.dimension)
      .map(field=>[field.key,field.options]));
  }

  const stateKey = key => key==='resource'?'tag':key;
  // Each numbered component group binds its fields to one component. Groups
  // are independent existential conditions, optionally bound to the same model.
  const componentBase=key=>key.replace(/^component[2-8]_/, 'component_');

  function parse(text, vocabularies, papers, curation={}) {
    const definitions = filterDefinitions(vocabularies, papers, curation);
    const allowed = Object.fromEntries(definitions.map(field=>[field.key,field]));
    const catalogIdentity = identity.index(papers);
    const state = {q:'', arxiv:'all', doi:'all', openreview:'all', id:'all', scope:'all', month:'all', code:'all', data:'all', weights:'all', public_data:'all', delivery:'all', tag:'all', sort:'newest'};
    vocabularies.dimensions.forEach(d => { state[d.id] = 'all'; });
    for (const key of Object.keys(allowed)) if ((allowed[key].options||allowed[key].verbatim) && !['dim','resource'].includes(key) && !Object.hasOwn(state,key)) state[key]='all';
    const errors = [], tokens = [], invalidTokens=[], free = [];
    function add(token,field,value) {
      if (tokens.some(t=>t.field===field)) {errors.push(`Repeated filter: ${field}. Use commas or a numbered component group (e.g. component2_kind).`);invalidTokens.push(token);return;}
      state[field] = value;
      tokens.push({...token,field,value});
    }
    for (const token of tokenize(text)) {
      const raw = unquote(token.raw);
      const explicit = raw.match(/^(arxiv|doi|openreview|id):(.*)$/i);
      const identityInput = explicit ? explicit[1]+':'+unquote(explicit[2]) : raw;
      // An internal ID requires an explicit namespace in a general text query.
      const identifier = identity.queryKey(identityInput, catalogIdentity, false);
      if (identifier) {
        const colon = identifier.indexOf(':');
        const field = identifier.slice(0, colon);
        const value = field === 'arxiv' ? identifier.slice(colon + 1) : identifier;
        add(token,field,value);
        continue;
      }
      const match = token.raw.match(/^([a-z_][a-z_0-9]*):(.*)$/i);
      if (!match) { free.push(unquote(token.raw)); continue; }
      let key = match[1].toLowerCase();
      let value = unquote(match[2]);
      if (key !== 'comparison') value = value.toLowerCase();
      if (key === 'dim') {
        const parts = value.match(/^([a-z_]+)=(.+)$/);
        if (parts && vocabularies.dimensions.some(d => d.id === parts[1])) { key = parts[1]; value = parts[2]; }
      }
      const dimension = vocabularies.dimensions.find(d => d.id === key);
      let valid = false;
      const field = stateKey(key);
      const base=componentBase(key);
      const definition = Object.hasOwn(allowed,base) ? allowed[base] : undefined;
      const separator = dimension && value.includes('+') ? '+' : ',';
      let values = key==='sort' ? [value] : value.split(separator);
      if (dimension) valid = values.every(v=>Object.hasOwn(dimension.values,v));
      else if (definition?.verbatim) {
        valid=Boolean(value.trim());
        if (key === 'comparison' && !identity.queryKey(value, catalogIdentity)) value = value.toLowerCase();
        values=[value]; // Preserve punctuation and case-sensitive identifiers.
      }
      else if (definition?.options && key !== 'dim') {
        const vocab=vocabularies.vocabularies?.[definition.vocabulary||key];
        values=values.map(value=>{
          const visited=new Set();
          while (!visited.has(value)) {
            visited.add(value);
            const next=vocab?.aliases?.[value];
            if (!next) break;
            value=next;
          }
          return value;
        });
        valid = values.every(v=>definition.options.some(c=>c.value===v));
      }
      value = [...new Set(values)].join(separator);
      if (!valid) {errors.push(`Unknown filter: ${token.raw}. Use the suggestions or Query syntax.`);invalidTokens.push(token);}
      else add(token,field,value);
    }
    if (active(state,'node','node_direct','cross_direction','object') && ['node','node_direct','cross_direction','object'].filter(key=>active(state,key)).length>1)
      errors.push('Use a single membership or object constraint.');
    if (['node','node_direct','cross_direction'].some(key=>active(state,key)&&state[key].includes(','))) errors.push('Choose one node or cross-direction group.');
    if (active(state,'object') && !/^[a-z0-9-]+\/(dataset|benchmark)\/[a-z0-9_-]+$/.test(state.object)) errors.push('Invalid object ID. Use paper-id/dataset/local-id or paper-id/benchmark/local-id.');
    if (active(state,'object') && !papers.some(p=>objectMatches(p,state.object))) errors.push('Unknown object ID.');
    state.q = free.join(' ');
    return {state, errors, tokens, invalidTokens, terms:free};
  }

  function set(text, key, value, vocabularies, papers, {explicitSort=false,curation={}}={}) {
    const field = stateKey(key);
    const parsed = parse(text, vocabularies, papers, curation);
    const removed = new Set(parsed.tokens.filter(t => t.field === field).map(t => t.start));
    let result = tokenize(text).filter(token => {
      if (removed.has(token.start)) return false;
      const rawKey = token.raw.split(':')[0].toLowerCase();
      return !(rawKey === key ||
        (rawKey === 'dim' && token.raw.slice(4).startsWith(`${key}=`)));
    }).map(token => token.raw).join(' ');
    if (value && value !== 'all' && !(key === 'sort' && value === 'newest' && !explicitSort)) {
      const dimension = vocabularies.dimensions.some(d => d.id === key);
      const rawValue = ['doi','openreview','id'].includes(key) && value.startsWith(key+':') ? value.slice(key.length+1) : value;
      const encoded=encodeValue(rawValue);
      const command = dimension ? `dim:${key}=${value}` : `${key}:${encoded}`;
      result += `${result ? ' ' : ''}${command}`;
    }
    return result;
  }

  function deliveryModes(p) {
    return [...new Set([...(p.model_overview?.delivery||[]),...(p.models||[]).flatMap(model=>model.delivery||[])])];
  }
  function publicData(p) {
    return (p.datasets || []).some(d=>d.access==='public');
  }
  function starRows(p) {
    const rows = (p.github_stars || []).filter(r=>Number.isInteger(r.stars) && r.stars>=0);
    const official = rows.filter(r=>r.role==='official');
    const comparable = p.github_star_basis==='official'||official.length ? official : rows.filter(r=>!['third_party','upstream'].includes(r.role));
    return [...comparable].sort((a,b)=>b.stars-a.stars || a.repository?.localeCompare(b.repository || ''));
  }
  function starCount(p) {
    return starRows(p)[0]?.stars ?? null;
  }
  function datasetRows(p) {
    const datasets = p.datasets || [];
    const resourceIds=new Set(datasets.flatMap(d=>[d.resource,...(d.releases||[]).map(r=>r.resource)]).filter(Boolean));
    return [...datasets, ...(p.resources||[]).filter(r=>r.kind==='data'&&!resourceIds.has(r.id)).map(r=>({
      name:'Indexed data resource',resource:r.id,indexed_resource:true
    }))];
  }
  function matches(value, predicate) {
    if (value===undefined || value==='all') return true;
    return value.includes('+') ? value.split('+').every(predicate) : value.split(',').some(predicate);
  }
  function active(state,...keys) {
    return keys.some(key=>(state[key]!==undefined&&state[key]!=='all') || (key.startsWith('component_') && Object.keys(state).some(field=>componentBase(field)===key&&state[field]!=='all')));
  }
  const factKeys = {
    dataset: ['dataset_access', 'dataset_coverage', 'dataset_purpose','dataset_name'],
    release: ['dataset_release_access', 'dataset_release_coverage', 'dataset_release_purpose', 'dataset_download'],
    condition: ['condition_signal', 'condition_role', 'condition_stage', 'condition_required'],
    training: ['training_access', 'training_method','training_data'],
    component: ['component_kind', 'component_access', 'component_release', 'component_download'],
    world: ['world_dynamics', 'world_interaction'],
    code: ['code_stage','code_usage'],
    evaluation: ['evaluation_role', 'evaluation_suite', 'evaluation_task', 'evaluation_version', 'evaluation_split', 'comparison','evaluation_data']
  };
  const datasetKeys = [...factKeys.dataset, ...factKeys.release];
  function downloadAccess(p,release,resourceId,access,kinds) {
    if (!resourceId||!release||release.applicable===false||release.released!==true||release.access!==access) return false;
    return (p.resources||[]).some(r=>r.id===resourceId&&kinds.includes(r.kind)&&r.role==='official'&&r.reachability==='reachable'&&Boolean(r.checked));
  }
  function matchingReleases(p,d,s) {
    return (d.releases||[]).filter(r=>r.applicable!==false&&r.released===true&&
      matches(s.dataset_release_access,v=>r.access===v)&&
      matches(s.dataset_release_coverage,v=>r.coverage===v)&&
      matches(s.dataset_release_purpose,v=>r.purpose?.includes(v))&&
      matches(s.dataset_purpose,v=>r.purpose?.includes(v))&&
      matches(s.dataset_download,v=>downloadAccess(p,r,r.resource,v,['data'])));
  }
  function matchingDatasets(p,s,vocabularies) {
    const datasets=p.datasets||[];
    if (active(s,...factKeys.training)) {
      const stages=matchingStages(p,s,vocabularies);
      return datasets.filter(dataset=>stages.some(stage=>(stage.data||[])
        .some(row=>trainingDatasetMatches(p,dataset,row,s))));
    }
    return datasets.filter(d=>(s.public_data!=='yes'||d.access==='public') &&
      (!active(s,'dataset_name')||d.name?.toLowerCase()===s.dataset_name)&&
      matches(s.dataset_access,v=>d.access===v) &&
      matches(s.dataset_coverage,v=>d.coverage===v) &&
      (active(s,...factKeys.release)?matchingReleases(p,d,s).length>0:matches(s.dataset_purpose,v=>d.purpose?.includes(v))));
  }
  // When a query joins training and release facts, show only the actual subsets used.
  function matchedDatasetReleases(p,d,s,vocabularies) {
    const releases=matchingReleases(p,d,s);
    if (!active(s,...factKeys.training)) return releases;
    const uses=matchingStages(p,s,vocabularies).flatMap(stage=>stage.data||[]);
    return releases.filter(release=>uses.some(row=>row.subset===release.subset&&trainingDatasetMatches(p,d,row,s)));
  }
  function trainingDatasetMatches(p,d,row,s) {
    if (!d.id || row.dataset!==d.id || (s.public_data==='yes'&&d.access!=='public') || (active(s,'dataset_name')&&d.name?.toLowerCase()!==s.dataset_name)) return false;
    const subset=row.subset?d.releases?.find(r=>r.subset===row.subset):undefined;
    const actualAccess=row.subset?(subset?.applicable!==false&&subset?.released===true?subset.access:undefined):d.access;
    const actualCoverage=row.subset?(subset?.applicable!==false&&subset?.released===true?subset.coverage:undefined):d.coverage;
    if (!matches(s.training_data,v=>actualAccess===v)||!matches(s.dataset_access,v=>actualAccess===v) ||
        !matches(s.dataset_coverage,v=>actualCoverage===v)) return false;
    if (active(s,...factKeys.release)) return Boolean(subset&&matchingReleases(p,d,s).includes(subset));
    return matches(s.dataset_purpose,v=>(row.subset?subset?.purpose:d.purpose)?.includes(v));
  }
  function stageAccess(stage, datasets) {
    const accesses=(stage.data||[]).map(row=>{
      const d=datasets.find(d=>d.id===row.dataset);
      return row.subset?d?.releases?.find(r=>r.subset===row.subset&&r.released===true&&r.applicable!==false)?.access:d?.access;
    });
    if (accesses.includes('public')&&accesses.includes('private')) return 'mixed';
    if (stage.data_disclosure==='complete'&&accesses.length) {
      if (accesses.every(a=>a==='public')) return 'public_only';
      if (accesses.every(a=>a==='private')) return 'private_only';
    }
  }
  function conditionMatches(c,s) {
    return matches(s.condition_signal,v=>c.signal===v)&&matches(s.condition_role,v=>c.role===v)&&
      matches(s.condition_stage,v=>c.stages?.includes(v))&&
      matches(s.condition_required,v=>c.required===(v==='unknown'?null:v==='yes'));
  }
  function termMatches(values,target,vocabularies,vocabulary) {
    const parents=vocabularies?.vocabularies?.[vocabulary]?.parents||{};
    return (values||[]).some(value=>{
      const visited=new Set();
      for (let current=value;current&&!visited.has(current);current=parents[current]) {
        if (current===target) return true;
        visited.add(current);
      }
      return false;
    });
  }
  function trainingUses(p,stage,access) {
    return (stage.data||[]).some(row=>{
      const d=p.datasets?.find(d=>d.id===row.dataset);
      return (row.subset?d?.releases?.find(r=>r.subset===row.subset&&r.released===true&&r.applicable!==false)?.access:d?.access)===access;
    });
  }
  function trainingMatches(p,stage,s,vocabularies) {
    return matches(s.training_access,v=>stageAccess(stage,p.datasets||[])===v)&&
      matches(s.training_data,v=>trainingUses(p,stage,v))&&
      matches(s.training_method,v=>termMatches(stage.methods,v,vocabularies,'training_method'))&&
      (!(active(s,...datasetKeys)||s.public_data==='yes')||(stage.data||[]).some(row=>(p.datasets||[]).some(d=>trainingDatasetMatches(p,d,row,s))));
  }
  function componentMatches(p,c,s) {
    const resourceId=c.release?.resource||c.resource;
    const kinds=c.kind==='weights'?['weights']:c.kind==='assets'?['data','code']:['code'];
    return matches(s.component_kind,v=>c.kind===v)&&
      matches(s.component_access,v=>c.release&&c.release.applicable!==false&&c.release.released===true&&c.release.access===v)&&
      matches(s.component_download,v=>downloadAccess(p,c.release,resourceId,v,kinds))&&
      matches(s.component_release,v=>releaseState(c.release,v));
  }
  function releaseState(release,value) {
    if (!release) return false;
    if (value==='not_applicable') return release.applicable===false;
    if (release.applicable===false) return false;
    if (value==='unknown') return release.released===null;
    if (value==='released') return release.released===true;
    if (value==='not_released') return release.released===false;
    return value==='planned'&&release.plan==='announced';
  }
  function componentGroups(s) {
    const groups={};
    for(const [field,value] of Object.entries(s)) {
      const key=componentBase(field);
      if(!factKeys.component.includes(key)||value==='all')continue;
      const n=field.match(/^component([2-8])_/)?.[1]||'1';
      (groups[n] ||= {})[key]=value;
    }
    return Object.values(groups);
  }
  function componentMatchesGroups(p,s,model) {
    return componentGroups(s).every(group=>(p.components||[]).some(c=>(!model||c.model===model)&&componentMatches(p,c,group)));
  }
  function matchingComponents(p,s,modelIds=null) {
    const groups=componentGroups(s);
    return (p.components||[]).filter(c=>(!modelIds||modelIds.has(c.model))&&groups.some(group=>componentMatches(p,c,group)));
  }
  function matchingModels(p,s,vocabularies) {
    const hasCondition=active(s,...factKeys.condition);
    const hasTraining=active(s,...factKeys.training);
    const hasComponent=active(s,...factKeys.component);
    const hasWorld=active(s,...factKeys.world);
    const hasCode=active(s,...factKeys.code);
    return (p.models||[]).filter(model=>matches(s.model_role,v=>model.role===v)&&matches(s.model_family,v=>model.family?.toLowerCase()===v)&&
      (!hasCondition||(p.conditioning||[]).some(c=>c.target===model.id&&conditionMatches(c,s)))&&
      (!hasTraining||(p.training?.stages||[]).some(stage=>stage.model===model.id&&trainingMatches(p,stage,s,vocabularies)))&&
      (!hasComponent||componentMatchesGroups(p,s,model.id))&&
      (!hasWorld||matchingWorlds(p,s,new Set([model.id])).length>0)&&
      (!hasCode||hasWorld||matchingCodeUsages(p,s,{modelIds:new Set([model.id])}).length>0));
  }
  function matchingStages(p,s,vocabularies,models=matchingModels(p,s,vocabularies)) {
    const ids=new Set(models.map(model=>model.id));
    return (p.training?.stages||[]).filter(stage=>ids.has(stage.model)&&trainingMatches(p,stage,s,vocabularies));
  }

  function codeUsageModelMatches(p,usage,modelIds) {
    if(usage.model)return modelIds.has(usage.model);
    return (p.worlds||[]).some(world=>world.id===usage.world&&modelIds.has(world.model))||
      (p.components||[]).some(component=>component.id===usage.component&&modelIds.has(component.model));
  }
  function matchingCodeUsages(p,s,{worldIds=null,modelIds=null}={}) {
    return (p.code_usage||[]).filter(usage=>matches(s.code_usage,v=>usage.role===v)&&
      matches(s.code_stage,v=>usage.stages?.includes(v))&&
      (!worldIds||worldIds.has(usage.world))&&(!modelIds||codeUsageModelMatches(p,usage,modelIds)));
  }
  function matchingWorlds(p,s,modelIds=null) {
    // A model and a world must be explicitly linked through the world's own
    // model reference or a code usage record connecting the two.
    const hasCode=active(s,...factKeys.code);
    return (p.worlds||[]).filter(world=>{
      if(!matches(s.world_dynamics,v=>world.dynamics?.includes(v))||
         !matches(s.world_interaction,v=>world.interaction?.includes(v)))return false;
      if(!hasCode&&(!modelIds||modelIds.has(world.model)))return true;
      return matchingCodeUsages(p,s,{worldIds:new Set([world.id]),modelIds}).length>0;
    });
  }

  function comparisonMatches(c,value,papers,catalog=identity.index(papers)) {
    if (c.kind === 'ablation') return false;
    if (value==='all'||value===undefined) return true;
    if (value.toLowerCase().startsWith('label:')) return c.label.toLowerCase()===value.slice(6).toLowerCase();
    const identifier = identity.queryKey(value, catalog);
    if (!identifier) return c.label.toLowerCase()===value.toLowerCase();
    const queryTargets = identity.targets(identifier, catalog);
    const reference = identity.resolve(c.reference, catalog);
    if (reference.conflict || queryTargets.size > 1) return false;
    if (reference.target && queryTargets.has(reference.target.id)) return true;
    return identity.recordKeys(c.reference).includes(identifier);
  }
  // Resolve only explicitly identified datasets, whether local to the evaluation
  // or owned by another work. The same object may be referenced in both forms.
  function evaluationDatasets(p,evaluation,papers) {
    const references=[
      ...(evaluation.datasets||[]).map(dataset=>({paper:p.id,dataset})),
      ...(evaluation.dataset_refs||[])
    ];
    const rows=new Map();
    for(const reference of references) {
      const owner=reference.paper===p.id?p:papers.find(paper=>paper.id===reference.paper);
      const dataset=owner?.datasets?.find(row=>row.id===reference.dataset);
      if(dataset)rows.set(owner.id+'/'+dataset.id,dataset);
    }
    return rows;
  }
  function matchingEvaluations(p,s,papers,catalog=null) {
    if (active(s,'comparison') && !catalog) catalog=identity.index(papers);
    const accessMatches=e=>{
      if(!active(s,'evaluation_data'))return true;
      if(e.role==='proposed')return false;
      return [...evaluationDatasets(p,e,papers).values()].some(d=>matches(s.evaluation_data,v=>d.access===v));
    };
    return (p.evaluations||[]).filter(e=>matches(s.evaluation_role,v=>e.role===v)&&accessMatches(e)&&['suite','task','version','split'].every(key=>
      !active(s,'evaluation_'+key)||e[key]?.toLowerCase()===s['evaluation_'+key])&&
      (!active(s,'comparison')||(e.comparisons||[]).some(c=>comparisonMatches(c,s.comparison,papers,catalog))));
  }
  function relatedMatches(p,s,vocabularies,papers,catalog) {
    if (!matches(s.task,v=>p.tasks?.includes(v)) ||
        !matches(s.task_group,v=>vocabularies.task_groups?.find(g=>g.id===v)?.tasks.some(t=>p.tasks?.includes(t)))) return false;
    if (active(s,...factKeys.world)&&!matchingWorlds(p,s).length) return false;
    const hasDatasets=active(s,...datasetKeys);
    if (hasDatasets) {
      const datasets=matchingDatasets(p,s,vocabularies);
      const missing=!(p.datasets||[]).length&&active(s,'dataset_access')&&matches(s.dataset_access,v=>v==='missing')&&!active(s,...datasetKeys.filter(key=>key!=='dataset_access'));
      if (!missing&&!datasets.length) return false;
    }
    const hasCondition=active(s,...factKeys.condition);
    const hasTraining=active(s,...factKeys.training);
    if ((hasCondition||hasTraining||active(s,'model_role','model_family'))&&!matchingModels(p,s,vocabularies).length) return false;
    if (active(s,...factKeys.component)&&!componentMatchesGroups(p,s)) return false;
    if (active(s,...factKeys.code)&&!matchingCodeUsages(p,s).length) return false;
    if (active(s,...factKeys.evaluation)&&!matchingEvaluations(p,s,papers,catalog).length) return false;
    if (active(s,'benchmark_name')&&!(p.benchmarks||[]).some(b=>b.name.toLowerCase()===s.benchmark_name))return false;
    return true;
  }
  function dateOrder(a,b,oldest=false) {
    if (!a.published || !b.published) {
      if (Boolean(a.published)!==Boolean(b.published)) return a.published?-1:1;
    } else if (a.published!==b.published) {
      return (oldest?1:-1)*a.published.localeCompare(b.published);
    }
    return a.id.localeCompare(b.id);
  }
  function sortPapers(items,sort='newest',path) {
    return [...items].sort((a,b)=>{
      if (path && sort==='curation') return path.indexOf(a.id)-path.indexOf(b.id);
      if (sort==='title') return identity.preferredTitle(a).localeCompare(identity.preferredTitle(b))||dateOrder(a,b);
      if (sort==='stars'||sort==='upvotes') {
        const count=sort==='stars'?starCount:(p=>p.hf_upvotes?.upvotes ?? null);
        return (count(b)??-1)-(count(a)??-1)||dateOrder(a,b);
      }
      if (sort==='dataset_count') return (b.datasets?.length||0)-(a.datasets?.length||0)||dateOrder(a,b);
      return dateOrder(a,b,sort==='oldest');
    });
  }
  function sortNotice(papers,items,sort) {
    const metric = sort==='stars' ? 'GitHub star' : sort==='upvotes' ? 'Hugging Face upvote' : null;
    if (!metric) return '';
    const count = sort==='stars' ? starCount : p=>p.hf_upvotes?.upvotes;
    if (!papers.some(p=>count(p)!=null)) return `${metric} counts are unavailable in this catalog. Date order is used.`;
    if (items.length && !items.some(p=>count(p)!=null)) return `No ${metric} counts are recorded for matching papers. Date order is used.`;
    return '';
  }
  function effectiveSort(parsed,options={},path) {
    const sort=options.sort || (path&&!parsed.tokens.some(t=>t.field==='sort')?'curation':parsed.state.sort);
    return sort==='curation'&&!path?'newest':sort;
  }
  function objectMatches(p,object) {
    const [paper,type,id]=object.split('/');
    return p.id===paper&&(p[type==='dataset'?'datasets':'benchmarks']||[]).some(row=>row.id===id);
  }
  function membership(s,curation) {
    if(active(s,'node')) return nodeMembers(curation,s.node)||[];
    if(active(s,'node_direct')) return nodeMembers(curation,s.node_direct,true)||[];
    if(active(s,'cross_direction')) return curation.cross_direction?.[s.cross_direction]||[];
    if(active(s,'object')) {
      const [paper,type,id]=s.object.split('/');
      return [{paper,[type]:id}];
    }
    return null;
  }
  function evaluationMembers(papers,s) {
    if(!active(s,...factKeys.evaluation))return null;
    const catalog=active(s,'comparison')?identity.index(papers):null;
    const protocols=new Map(),datasets=new Map();
    for(const paper of papers)for(const evaluation of matchingEvaluations(paper,s,papers,catalog)) {
      const use={paper:paper.id,evaluation};
      function add(index,key) {
        if(!index.has(key))index.set(key,[]);
        index.get(key).push(use);
      }
      if(evaluation.protocol)add(protocols,evaluation.protocol.paper+'/'+evaluation.protocol.benchmark);
      for(const [key,dataset] of evaluationDatasets(paper,evaluation,papers)) {
        if(matches(s.evaluation_data,v=>dataset.access===v))add(datasets,key);
      }
    }
    return {benchmarks:protocols,datasets};
  }
  function entityRows(p,vocabularies,s,options={}) {
    const entity=options.entity||'papers';
    if(entity==='papers') return [];
    const members=membership(s,options.curation||{});
    const type=entity==='datasets'?'dataset':'benchmark';
    const rows=entity==='datasets'?(active(s,...datasetKeys,...factKeys.training)?matchingDatasets(p,s,vocabularies):datasetRows(p)):(p.benchmarks||[]);
    const evaluations=options.evaluationMembers===undefined?evaluationMembers(options.papers||[p],s):options.evaluationMembers;
    return rows.filter(row=>(entity!=='benchmarks'||!active(s,'benchmark_name')||row.name.toLowerCase()===s.benchmark_name)&&
      (!evaluations||evaluations[entity].has(p.id+'/'+row.id))&&
      (entity!=='datasets'||s.public_data!=='yes'||row.access==='public')&&
      (!members||members.some(m=>m.paper===p.id&&m[type]===row.id&&row.id)));
  }
  function entityObjects(papers,vocabularies,s,options={}) {
    const type=options.entity==='datasets'?'dataset':'benchmark';
    if(!options.entity||options.entity==='papers')return [];
    const evaluations=options.evaluationMembers===undefined?evaluationMembers(options.papers||papers,s):options.evaluationMembers;
    const context={...options,evaluationMembers:evaluations};
    return papers.flatMap(p=>entityRows(p,vocabularies,s,context)
      .filter(row=>row.id||row.indexed_resource).map(row=>{
        const uses=evaluations?.[options.entity].get(p.id+'/'+row.id);
        return {paper:p.id,type,id:row.id||row.resource,kind:row.indexed_resource?'resource':type,record:row,...(uses?{evaluations:uses}:{})};
      }));
  }
  function authorFields(p) {
    return [
      {field:'Original title',text:p.title,source:p.verification?.source},
      {field:'Original abstract',text:p.abstract,source:p.verification?.source},
      ...(p.publications||[]).map(publication=>({field:'Publication title',text:publication.title,source:identity.publicationUrl(publication,p)||publication.source||p.verification?.source})),
      ...(p.author_statements||[]).map(statement=>({field:'Author statement',text:statement.claim,source:statement.evidence?.source,location:statement.evidence?.location,speaker:statement.speaker}))
    ].filter(row=>row.text);
  }
  function authorMatches(p,term) {
    if(!term||term==='all')return [];
    const text=term.toLocaleLowerCase();
    return authorFields(p).filter(row=>row.text.toLocaleLowerCase().includes(text));
  }
  function authorText(p) {
    return authorFields(p).map(row=>row.text).join(' ').toLocaleLowerCase();
  }
  function matchingPapers(papers,vocabularies,parsed,options={}) {
    if (parsed.errors.length) return [];
    const s=parsed.state, terms=parsed.terms.map(t=>t.toLocaleLowerCase());
    const members=membership(s,options.curation||{});
    const hasEntity=options.entity&&options.entity!=='papers';
    const objectScope=members?.some(m=>m.dataset||m.benchmark);
    const allPapers=options.papers||papers;
    const evaluations=options.evaluationMembers===undefined&&(hasEntity||objectScope)?evaluationMembers(allPapers,s):options.evaluationMembers;
    const context={...options,papers:allPapers,evaluationMembers:hasEntity||objectScope?evaluations:null};
    // Evaluation predicates select exact referenced objects for protocol and
    // dataset browsing; the owner work need not itself contain the evaluation.
    const ownerState={...s,...Object.fromEntries(factKeys.evaluation.map(key=>[key,'all']))};
    const requested = [s.arxiv && s.arxiv !== 'all' ? 'arxiv:' + s.arxiv : null,
      ...['doi','openreview','id'].map(kind => s[kind] !== 'all' ? s[kind] : null)].filter(Boolean);
    const catalogIdentity = requested.length || active(s,'comparison') ? identity.index(allPapers) : null;
    const identityMatches = requested.map(key => identity.targets(key,catalogIdentity));
    if (identityMatches.some(ids=>ids.size!==1 || [...ids].some(id=>catalogIdentity.duplicateIds.has(id)))) return [];
    return papers.filter(p=>{
      if (!identityMatches.every(ids=>ids.has(p.id))) return false;
      const scope=members?.filter(m=>m.paper===p.id);
      if (members&&!scope.length) return false;
      if (hasEntity&&!entityRows(p,vocabularies,s,context).length) return false;
      const exactScope=!hasEntity&&scope?.length&&scope.every(m=>m.dataset||m.benchmark);
      if(exactScope) {
        // A typed membership scope stays object-specific even in Papers layout.
        const datasetConstraint=active(s,...datasetKeys,...factKeys.training)||(s.public_data==='yes'&&scope.some(m=>m.dataset));
        if(datasetConstraint&&!entityRows(p,vocabularies,s,{...context,entity:'datasets'}).length)return false;
        if(active(s,'benchmark_name')&&!entityRows(p,vocabularies,s,{...context,entity:'benchmarks'}).length)return false;
        if(active(s,...factKeys.evaluation)&&!['datasets','benchmarks'].some(entity=>entityRows(p,vocabularies,s,{...context,entity}).length))return false;
      }
      const relatedState=hasEntity||exactScope?ownerState:s;
      if (!matches(s.public_data,v=>publicData(p)===(v==='yes')) ||
          !matches(s.delivery,v=>v==='missing'?deliveryModes(p).length===0:termMatches(deliveryModes(p),v,vocabularies,'delivery')) ||
          !matches(s.scope,v=>p.scope===v) ||
          !matches(s.track,v=>(p.track?.primary||'missing')===v) ||
          !matches(s.secondary_track,v=>p.track?.secondary?.includes(v)) ||
          !matches(s.any_track,v=>p.track?.primary===v||p.track?.secondary?.includes(v)) ||
          !['code','data','weights'].every(kind=>matches(s[kind],v=>(p.resources||[]).some(r=>r.kind===kind)===(v==='yes'))) ||
          !matches(s.tag,v=>p.resource_status?.status===v) ||
          !matches(s.month,v=>(p.published?.slice(0,7)||'unknown')===v) ||
          !matches(s.year,v=>(p.published?.slice(0,4)||'unknown')===v) ||
          (active(s,'author_term')&&!authorMatches(p,s.author_term).length) ||
          !vocabularies.dimensions.every(d=>matches(s[d.id],v=>p.dimensions?.[d.id]?.includes(v))) ||
          !relatedMatches(p,relatedState,vocabularies,allPapers,catalogIdentity)) return false;
      if (!terms.length) return true;
      const haystack=[p.title,p.short_title,...(p.authors||[]),p.summary,...(p.contributions||[]),authorText(p),
        ...(p.publications||[]).flatMap(record=>[record.title,...(record.authors||[]),record.venue]),
        ...(p.datasets||[]).flatMap(d=>[d.name,JSON.stringify(d.scale_note),JSON.stringify(d.scale)]),
        ...(p.benchmarks||[]).flatMap(b=>[b.name,b.input,b.artifact,b.checks]),
        ...vocabularies.dimensions.flatMap(d=>(p.dimensions?.[d.id]||[]).map(v=>d.values[v]))].join(' ').toLocaleLowerCase();
      return terms.every(t=>haystack.includes(t));
    });
  }
  function filterPapers(papers,vocabularies,parsed,options={}) {
    const members=membership(parsed.state,options.curation||{});
    const order=members?[...new Set(members.map(m=>m.paper))]:null;
    return sortPapers(matchingPapers(papers,vocabularies,parsed,options),effectiveSort(parsed,options,order),order);
  }
  function search(papers,vocabularies,text,options={}) {
    return filterPapers(papers,vocabularies,parse(text,vocabularies,options.papers||papers,options.curation),options);
  }
  function select(papers,vocabularies,parsed,options={}) {
    const evaluations=evaluationMembers(options.papers||papers,parsed.state);
    const context={...options,evaluationMembers:evaluations};
    const selected=filterPapers(papers,vocabularies,parsed,context);
    return {papers:selected,objects:entityObjects(selected,vocabularies,parsed.state,context),evaluationMembers:evaluations};
  }
  return {identity, parse, set, fields, filterDefinitions, stateKey, tokenize, encodeValue, componentBase, deliveryModes, publicData,
    starRows, starCount, datasetRows, matchingDatasets, matchingReleases, matchedDatasetReleases, matchingModels, matchingStages, matchingWorlds, matchingEvaluations, comparisonMatches, datasetKeys, factKeys, active, stageAccess, conditionMatches, trainingMatches, componentMatches, matchingPapers, filterPapers, search, sortPapers, effectiveSort, matches,
    sortOptions, sortNotice, nodeEntries, nodeMembers, membership, entityRows, entityObjects, matchingComponents, matchingCodeUsages, authorMatches, evaluationMembers, select};
});
