/* Query grammar shared by the command UI and regression tests. */
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.CWM_QUERY = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';
  const aliases = {generate:'generation', understand:'understanding', related:'adjacent'};
  const trackValue = value => ({generation:'generate', understanding:'understand', adjacent:'related'}[value] || value);
  const tokenize = text => [...text.matchAll(/(?:[^\s"']+|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')+/g)].map(match => ({raw:match[0], start:match.index, end:match.index + match[0].length}));
  const unquote = value => value.replace(/^(["'])(.*)\1$/,(_,quote,inner)=>inner.replace(/\\(["'\\])/g,'$1'));
  const encodeValue=value=>/[\s"']/.test(value)?JSON.stringify(value):value;
  const sortOptions = [
    {value:'newest',label:'Newest first'}, {value:'oldest',label:'Oldest first'},
    {value:'title',label:'Title A-Z'}, {value:'stars',label:'GitHub stars'},
    {value:'upvotes',label:'HF upvotes'}, {value:'dataset_count',label:'Most datasets listed'},
    {value:'path',label:'Reading path order'}
  ];
  const displayFields = {
    date:{title:'First public date'}, summary:{title:'TL;DR'}, category:{title:'Category / focus'},
    data:{title:'Datasets & access'}, scale:{title:'Dataset scale'}, links:{title:'Resource links'},
    impact:{title:'Publication & community'}, track:{title:'Research direction'}, scope:{title:'Collection scope'},
    code_role:{title:'Code role'}, representation:{title:'Representation'}, dynamics:{title:'Dynamics'},
    feedback:{title:'Feedback'}, interaction:{title:'Interaction'}, evaluation:{title:'Evaluation'}, domain:{title:'Domain'}
  };
  const presets = {
    reading:{version:1,view:'list',fields:['date','summary','category','impact','links'],density:'comfortable'},
    datasets:{version:1,view:'table',fields:['date','data','scale','links'],density:'comfortable'},
    mechanisms:{version:1,view:'table',fields:['date','code_role','dynamics','interaction','evaluation','category'],density:'comfortable'}
  };
  function validateDisplay(config) {
    if (!config || config.version!==1 || !['list','table'].includes(config.view) ||
        !Array.isArray(config.fields) || config.fields.length>Object.keys(displayFields).length ||
        !config.fields.every(field=>typeof field==='string' && Object.hasOwn(displayFields,field)) ||
        (config.density!==undefined && !['comfortable','compact'].includes(config.density)))
      throw new Error('Unsupported display configuration.');
    const sort = ({date:'newest',size:'dataset_count'})[config.sort] || config.sort;
    if (sort!==undefined && !sortOptions.some(option=>option.value===sort)) throw new Error('Unknown sort.');
    return {version:1,view:config.view,fields:[...new Set(config.fields)],
      density:config.density || 'comfortable', ...(sort===undefined?{}:{sort})};
  }

  // 目录按论文收录，同一论文的不同 arXiv 版本共用一个编号。
  function arxivId(text) {
    const url = text.match(/^https?:\/\/(?:www\.)?arxiv\.org\/(?:abs|pdf|html)\/([^/?#]+)\/?(?:[?#].*)?$/i);
    const value = url ? url[1].replace(/\.pdf$/i, '') : text.replace(/^arxiv:/i, '');
    return value.match(/^(\d{4}\.\d{4,5})(?:v[1-9]\d*)?$/i)?.[1];
  }

  function fields(taxonomy, papers) {
    const vocabulary=key=>Object.entries(taxonomy.vocabularies?.[key]?.values||{}).map(([value,label])=>({value,label}));
    const indexValues=values=>[...new Set(values.filter(Boolean))].sort().map(label=>({value:label.toLowerCase(),label}));
    return {
      track: [{value:'generate', label:taxonomy.tracks.find(t => t.id === 'generation').name}, {value:'understand', label:taxonomy.tracks.find(t => t.id === 'understanding').name}, {value:'related', label:taxonomy.tracks.find(t => t.id === 'adjacent').name}],
      cat: taxonomy.categories.map(c => ({value:c.id, label:c.name})),
      scope: Object.entries(taxonomy.scopes).map(([value,label]) => ({value,label})),
      dim: taxonomy.dimensions.flatMap(d => Object.entries(d.values).map(([v,label]) => ({value:`${d.id}=${v}`, label:`${d.name} / ${label}`}))),
      collection: [...taxonomy.collection_sections, ...taxonomy.collections].map(c => ({value:c.id, label:c.name})),
      month: [...new Set(papers.filter(p => p.published).map(p => p.published.slice(0,7)))].sort().reverse().map(value => ({value,label:value})).concat({value:'unknown',label:'Date unconfirmed'}),
      year: [...new Set(papers.filter(p=>p.published).map(p=>p.published.slice(0,4)))].sort().reverse().map(value=>({value,label:value})).concat({value:'unknown',label:'Date unconfirmed'}),
      code: [{value:'yes',label:'Code link indexed'}, {value:'no',label:'No code link indexed'}],
      data: [{value:'yes',label:'Data link indexed'}, {value:'no',label:'No data link indexed'}],
      weights: [{value:'yes',label:'Weights link indexed'}, {value:'no',label:'No weights link indexed'}],
      public_data: [{value:'yes',label:'Public dataset documented'}, {value:'no',label:'No public dataset documented'}],
      delivery: [{value:'streaming',label:'Causal observation streaming'}, {value:'world_streaming',label:'On-demand world expansion'}, {value:'unknown',label:'Delivery unconfirmed'}],
      classic: [{value:'yes',label:'Representative works'}, {value:'no',label:'Other works'}],
      resource: [{value:'available',label:'Any indexed resource link'}, {value:'not_found',label:'No resource link indexed'}],
      dataset_access: [...vocabulary('dataset_access'),{value:'missing',label:'No dataset metadata'}],
      dataset_purpose: vocabulary('dataset_purpose'),
      dataset_release_purpose:vocabulary('dataset_purpose'),
      dataset_release_access:vocabulary('release_access'),
      dataset_release_coverage:vocabulary('release_coverage'),
      dataset_download:[{value:'public',label:'Verified reachable public release'},{value:'gated',label:'Verified reachable gated release'}],
      model_role: vocabulary('model_role'),
      condition_signal: vocabulary('condition_signal'),
      condition_role: vocabulary('condition_role'),
      condition_stage: vocabulary('condition_stage'),
      condition_required:[{value:'yes',label:'Required signal'},{value:'no',label:'Confirmed optional signal'},{value:'unknown',label:'Requirement unknown'}],
      training_access: [{value:'mixed',label:'Public + private in same stage'},{value:'public_only',label:'Only public, complete disclosure'},{value:'private_only',label:'Only private, complete disclosure'}],
      training_method: vocabulary('training_method'),
      component_kind: vocabulary('component_kind'),
      component_access: vocabulary('release_access'),
      component_download:[{value:'public',label:'Verified reachable public release'},{value:'gated',label:'Verified reachable gated release'}],
      component_release: [{value:'released',label:'Released'},{value:'not_released',label:'Confirmed not released'},{value:'planned',label:'Announced release'},{value:'unknown',label:'Release checked, unknown'},{value:'not_applicable',label:'Not applicable'}],
      task:vocabulary('task'),
      task_group:(taxonomy.task_groups||[]).map(g=>({value:g.id,label:g.name})),
      world_dynamics:vocabulary('dynamics_authority'),
      world_interaction:vocabulary('interaction'),
      evaluation_suite: indexValues(papers.flatMap(p=>(p.evaluations||[]).map(e=>e.suite))),
      evaluation_task: indexValues(papers.flatMap(p=>(p.evaluations||[]).map(e=>e.task))),
      evaluation_version: indexValues(papers.flatMap(p=>(p.evaluations||[]).map(e=>e.version))),
      evaluation_split: indexValues(papers.flatMap(p=>(p.evaluations||[]).map(e=>e.split))),
      comparison: indexValues(papers.flatMap(p=>(p.evaluations||[]).flatMap(e=>(e.comparisons||[]).map(c=>c.label)))).map(o=>({...o,value:'label:'+o.value})),
      sort: sortOptions
    };
  }

  function parse(text, taxonomy, papers) {
    const allowed = fields(taxonomy, papers);
    const state = {q:'', arxiv:'all', track:'all', category:'all', scope:'all', collection:'all', month:'all', code:'all', data:'all', weights:'all', public_data:'all', delivery:'all', classic:'all', tag:'all', sort:'newest'};
    taxonomy.dimensions.forEach(d => { state[d.id] = 'all'; });
    for (const key of Object.keys(allowed)) if (!['cat','dim','resource'].includes(key) && !Object.hasOwn(state,key)) state[key]='all';
    const errors = [], tokens = [], free = [];
    for (const token of tokenize(text)) {
      const id = arxivId(unquote(token.raw));
      if (id) {
        state.arxiv = id;
        tokens.push({...token, field:'arxiv', value:id});
        continue;
      }
      const match = token.raw.match(/^([a-z_]+):(.*)$/i);
      if (!match) { free.push(unquote(token.raw)); continue; }
      let key = match[1].toLowerCase(), value = unquote(match[2]).toLowerCase();
      if (key === 'category') key = 'cat';
      if (key === 'scope' && value === 'peripheral') value='adjacent';
      if (key === 'cat' && value === 'a_streaming') { key='collection'; value='d_streaming'; }
      if (key === 'dim') {
        const parts = value.match(/^([a-z_]+)[=:](.+)$/);
        if (parts && (parts[1] === 'delivery' || taxonomy.dimensions.some(d => d.id === parts[1]))) { key = parts[1]; value = parts[2]; }
      }
      const dimension = taxonomy.dimensions.find(d => d.id === key);
      let valid = false, field = key;
      const separator = dimension && value.includes('+') ? '+' : ',';
      let values = key==='sort' ? [value] : value.split(separator);
      if (dimension) valid = values.every(v=>Object.hasOwn(dimension.values,v));
      else if (key === 'track') { values=values.map(v=>aliases[v]||v); valid = values.every(v=>taxonomy.tracks.some(t=>t.id===v)); }
      else if (key === 'cat') { field = 'category'; valid = values.every(v=>allowed.cat.some(c=>c.value===v)); }
      else if (key === 'resource') { field = 'tag'; valid = values.every(v=>allowed.resource.some(c=>c.value===v)); }
      else if (['evaluation_suite','evaluation_task','evaluation_version','evaluation_split','comparison'].includes(key)) {
        valid=Boolean(value.trim());
        values=[value]; // Suite and method labels are verbatim, including punctuation.
      }
      else if (Array.isArray(allowed[key]) && key !== 'dim') {
        const vocab=taxonomy.vocabularies?.[({component_access:'release_access',dataset_release_access:'release_access',dataset_release_coverage:'release_coverage',dataset_release_purpose:'dataset_purpose',world_dynamics:'dynamics_authority',world_interaction:'interaction'})[key]||key];
        values=values.map(value=>{
          const visited=new Set();
          while (!visited.has(value)) {
            visited.add(value);
            const next=vocab?.aliases?.[value]||vocab?.retired?.[value];
            if (!next) break;
            value=next;
          }
          return value;
        });
        valid = values.every(v=>allowed[key].some(c=>c.value===v));
      }
      value = [...new Set(values)].join(separator);
      if (!valid) errors.push(`Unknown filter: ${token.raw}. Use the suggestions or Query syntax.`);
      else { state[field] = value; tokens.push({...token, field, value}); }
    }
    state.q = free.join(' ');
    return {state, errors, tokens, terms:free};
  }

  function set(text, key, value, taxonomy, papers) {
    const field = key === 'cat' ? 'category' : key === 'resource' ? 'tag' : key;
    const parsed = parse(text, taxonomy, papers);
    const removed = new Set(parsed.tokens.filter(t => t.field === field).map(t => t.start));
    let result = tokenize(text).filter(token => {
      if (removed.has(token.start)) return false;
      const rawKey = token.raw.split(':')[0].toLowerCase();
      return !(rawKey === key || (key === 'cat' && rawKey === 'category') ||
        (rawKey === 'dim' && token.raw.slice(4).startsWith(`${key}=`)));
    }).map(token => token.raw).join(' ');
    if (value && value !== 'all' && !(key === 'sort' && value === 'newest')) {
      const dimension = taxonomy.dimensions.some(d => d.id === key);
      const encoded=key==='track'?value.split(',').map(trackValue).join(','):encodeValue(value);
      const command = dimension ? `dim:${key}=${value}` : `${key}:${encoded}`;
      result += `${result ? ' ' : ''}${command}`;
    }
    return result;
  }

  function complete(text, caret, taxonomy, papers) {
    const start = text.lastIndexOf(' ', Math.max(0,caret - 1)) + 1;
    let end = text.indexOf(' ', caret);
    if (end < 0) end = text.length;
    const fragment = text.slice(start,caret).toLowerCase();
    const options = fields(taxonomy,papers);
    const match = fragment.match(/^([a-z_]+):(.*)$/);
    let items = [];
    if (match) {
      const key = match[1] === 'category' ? 'cat' : match[1];
      const direct = taxonomy.dimensions.find(d => d.id === key);
      const list = direct ? Object.entries(direct.values).map(([value,label]) => ({value,label})) : options[key];
      if (Array.isArray(list)) items = list.filter(item => item.value.startsWith(match[2]) || item.label.toLowerCase().includes(match[2])).map(item => ({text:`${key}:${encodeValue(item.value)}`, label:item.label}));
    } else if (fragment && /^[a-z_]+$/.test(fragment)) {
      items = Object.keys(options).filter(key => key.startsWith(fragment)).map(key => ({text:`${key}:`, label:`Filter by ${key}`}));
    }
    return {start,end,items};
  }

  function fromParams(params, taxonomy, papers) {
    let query = params.get('q') || '';
    for (const key of ['arxiv','category',...Object.keys(fields(taxonomy,papers)).filter(k=>k!=='dim'),...taxonomy.dimensions.map(d => d.id)]) {
      if (params.has(key)) {
        query = set(query, key === 'category' ? 'cat' : key, params.get(key), taxonomy, papers);
        if (key==='sort'&&params.get(key)==='newest') query+=(query?' ':'')+'sort:newest';
      }
    }
    const tag = params.get('tag');
    if (tag === 'classic') query = set(query,'classic','yes',taxonomy,papers);
    if (tag === 'code' || tag === 'no-code') query = set(query,'code',tag === 'code' ? 'yes' : 'no',taxonomy,papers);
    if (tag === 'available' || tag === 'not_found') query = set(query,'resource',tag,taxonomy,papers);
    return query;
  }
  function bibtex(p) {
    const tex=s=>String(s).replace(/[\\{}%&#_$]/g,c=>({'\\':'\\textbackslash{}','{':'\\{','}':'\\}','%':'\\%','&':'\\&','#':'\\#','_':'\\_','$':'\\$'}[c]));
    const r=p.resources.find(r=>r.kind==='paper')||p.resources[0];
    return `@misc{${p.id.replace(/-/g,'')},\n  title = {${tex(p.title)}},\n${p.authors.length?`  author = {${p.authors.map(tex).join(' and ')}},\n`:''}${p.published?`  year = {${p.published.slice(0,4)}},\n`:''}${p.arxiv?`  eprint = {${p.arxiv}},\n  archivePrefix = {arXiv},\n`:''}  url = {${tex(r.url)}}\n}`;
  }

  function cardResources(p) {
    const kinds = ['paper','code','data','weights','project','demo'];
    return [...p.resources].sort((a,b)=>kinds.indexOf(a.kind)-kinds.indexOf(b.kind));
  }

  function csvCell(value) {
    const text = String(value ?? '');
    const safe = /^[=+\-@\t\r\n]/.test(text) ? "'" + text : text;
    return /[",\r\n]/.test(safe) ? '"' + safe.replace(/"/g,'""') + '"' : safe;
  }

  function csv(papers, taxonomy) {
    const dimensions = taxonomy.dimensions.map(d=>d.id);
    const structured=['tasks','contributions','worlds','code_usage','proxies','models','conditioning','training','components','evaluations','module_coverage','hf_upvotes'];
    const header = ['id','title','published','date_basis','type','track','category','scope','collections','benchmark_names','benchmark_protocols',...dimensions,'delivery','datasets','github_stars','source','summary',...structured];
    const rows = papers.map(p=>({
      ...p,
      collections:p.collections.join('; '),
      benchmark_names:p.benchmarks.map(b=>b.name).join('; '),
      benchmark_protocols:p.benchmarks.length?JSON.stringify(p.benchmarks):'',
      ...Object.fromEntries(dimensions.map(d=>[d,p.dimensions[d].join('; ')])),
      delivery:deliveryModes(p).join('; '),
      datasets:p.datasets?.length?JSON.stringify(p.datasets):'',
      github_stars:p.github_stars?.length?JSON.stringify(p.github_stars):'',
      source:p.verification.source,
      ...Object.fromEntries(structured.map(key=>[key,p[key]===undefined?'':JSON.stringify(p[key])]))
    }));
    return [header,...rows.map(row=>header.map(key=>row[key]))].map(row=>row.map(csvCell).join(',')).join('\r\n')+'\r\n';
  }
  function deliveryModes(p) {
    return (p.model?.inference_acceleration?.techniques || []).filter(v=>['streaming','world_streaming'].includes(v));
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
    const urls = new Set(datasets.map(d=>d.url));
    const resourceIds=new Set(datasets.flatMap(d=>[d.resource,...(d.releases||[]).map(r=>r.resource)]).filter(Boolean));
    return [...datasets, ...p.resources.filter(r=>r.kind==='data'&&!urls.has(r.url)&&!resourceIds.has(r.id)).map(r=>({
      name:'Indexed data resource',origin:'unknown',access:'unknown',scale:null,url:r.url,indexed_resource:true
    }))];
  }
  function matches(value, predicate) {
    if (value===undefined || value==='all') return true;
    return value.includes('+') ? value.split('+').every(predicate) : value.split(',').some(predicate);
  }
  function active(state,...keys) {
    return keys.some(key=>state[key]!==undefined && state[key]!=='all');
  }
  const datasetKeys=['dataset_access','dataset_purpose','dataset_release_access','dataset_release_coverage','dataset_release_purpose','dataset_download'];
  function downloadAccess(p,release,resourceId,access) {
    if (!release||release.applicable===false||release.released!==true||release.access!==access) return false;
    return p.resources.some(r=>r.id===resourceId&&Boolean(resourceId)&&r.role==='official'&&r.reachability==='reachable'&&Boolean(r.checked));
  }
  function matchingReleases(p,d,s) {
    return (d.releases||[]).filter(r=>r.applicable!==false&&r.released===true&&
      matches(s.dataset_release_access,v=>r.access===v)&&
      matches(s.dataset_release_coverage,v=>r.coverage===v)&&
      matches(s.dataset_release_purpose,v=>r.purpose?.includes(v))&&
      matches(s.dataset_purpose,v=>r.purpose?.includes(v))&&
      matches(s.dataset_download,v=>downloadAccess(p,r,r.resource,v)));
  }
  function matchingDatasets(p,s,taxonomy) {
    const datasets=p.datasets||[];
    if (active(s,'training_access','training_method')&&active(s,...datasetKeys)) {
      const bound=new Set();
      const models=new Set(matchingModels(p,s,taxonomy).map(m=>m.id));
      for (const stage of p.training?.stages||[]) {
        if (!models.has(stage.model)||!trainingMatches(p,stage,s,taxonomy)) continue;
        for(const dataset of datasets) if((stage.data||[]).some(row=>row.dataset===dataset.id&&trainingDatasetMatches(p,dataset,row,s))) bound.add(dataset);
      }
      return datasets.filter(d=>bound.has(d));
    }
    return datasets.filter(d=>(s.public_data!=='yes'||d.access==='public') &&
      matches(s.dataset_access,v=>d.access===v) &&
      (active(s,...datasetKeys.slice(2))?matchingReleases(p,d,s).length>0:matches(s.dataset_purpose,v=>d.purpose?.includes(v))));
  }
  function trainingDatasetMatches(p,d,row,s) {
    if (!d.id || row.dataset!==d.id || (s.public_data==='yes'&&d.access!=='public')) return false;
    const subset=row.subset?d.releases?.find(r=>r.subset===row.subset):undefined;
    const actualAccess=row.subset?(subset?.applicable!==false&&subset?.released===true?subset.access:undefined):d.access;
    if (!matches(s.dataset_access,v=>actualAccess===v)) return false;
    if (active(s,...datasetKeys.slice(2))) return Boolean(subset&&matchingReleases(p,d,s).includes(subset));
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
  function methodMatches(values,target,taxonomy) {
    const parents=taxonomy?.vocabularies?.training_method?.parents||{};
    return (values||[]).some(value=>{
      const visited=new Set();
      for (let current=value;current&&!visited.has(current);current=parents[current]) {
        if (current===target) return true;
        visited.add(current);
      }
      return false;
    });
  }
  function trainingMatches(p,stage,s,taxonomy) {
    return matches(s.training_access,v=>stageAccess(stage,p.datasets||[])===v)&&
      matches(s.training_method,v=>methodMatches(stage.methods,v,taxonomy))&&
      (!active(s,...datasetKeys)||(stage.data||[]).some(row=>(p.datasets||[]).some(d=>trainingDatasetMatches(p,d,row,s))));
  }
  function componentMatches(p,c,s) {
    const resourceId=c.release?.resource||c.resource;
    const resource=p.resources.find(r=>resourceId&&r.id===resourceId);
    const kindMatches=resource&&(c.kind==='weights'?resource.kind==='weights':c.kind==='assets'?['data','code'].includes(resource.kind):resource.kind==='code');
    return matches(s.component_kind,v=>c.kind===v)&&
      matches(s.component_access,v=>c.release&&c.release.applicable!==false&&c.release.released===true&&c.release.access===v)&&
      matches(s.component_download,v=>kindMatches&&downloadAccess(p,c.release,resourceId,v))&&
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
  function matchingModels(p,s,taxonomy) {
    const hasCondition=active(s,'condition_signal','condition_role','condition_stage','condition_required');
    const hasTraining=active(s,'training_access','training_method');
    const hasComponent=active(s,'component_kind','component_access','component_release','component_download');
    return (p.models||[]).filter(model=>matches(s.model_role,v=>model.role===v)&&
      (!hasCondition||(p.conditioning||[]).some(c=>c.target===model.id&&conditionMatches(c,s)))&&
      (!hasTraining||(p.training?.stages||[]).some(stage=>stage.model===model.id&&trainingMatches(p,stage,s,taxonomy)))&&
      (!hasComponent||(p.components||[]).some(c=>c.model===model.id&&componentMatches(p,c,s))));
  }
  function comparisonMatches(c,value,papers) {
    if (value==='all'||value===undefined) return true;
    if (value.startsWith('label:')) return c.label.toLowerCase()===value.slice(6);
    const doi=value.replace(/^https?:\/\/(?:dx\.)?doi\.org\//,'').replace(/^doi:/,'');
    const identifier=arxivId(value);
    const paperDois=paper=>[paper.doi,paper.publication?.doi].filter(Boolean).map(value=>value.toLowerCase());
    const reference=papers.find(paper=>paper.id===value||(identifier&&paper.arxiv===identifier)||paperDois(paper).includes(doi));
    if (!identifier&&!/^10\.\d{4,9}\//.test(doi)&&!reference) return c.label.toLowerCase()===value;
    return (identifier&&c.reference?.arxiv===identifier) ||
      c.reference?.doi?.toLowerCase()===doi ||
      (reference&&((reference.arxiv&&c.reference?.arxiv===reference.arxiv)||
        (paperDois(reference).includes(c.reference?.doi?.toLowerCase()))));
  }
  function matchingEvaluations(p,s,papers) {
    return (p.evaluations||[]).filter(e=>['suite','task','version','split'].every(key=>
      s['evaluation_'+key]==='all'||e[key]?.toLowerCase()===s['evaluation_'+key])&&
      (s.comparison==='all'||(e.comparisons||[]).some(c=>comparisonMatches(c,s.comparison,papers))));
  }
  function relatedMatches(p,s,taxonomy,papers) {
    if (!matches(s.task,v=>p.tasks?.includes(v)) ||
        !matches(s.task_group,v=>taxonomy.task_groups?.find(g=>g.id===v)?.tasks.some(t=>p.tasks?.includes(t)))) return false;
    if (active(s,'world_dynamics','world_interaction')&&!(p.worlds||[]).some(world=>
      matches(s.world_dynamics,v=>world.dynamics?.includes(v))&&matches(s.world_interaction,v=>world.interaction?.includes(v)))) return false;
    const hasDatasets=active(s,...datasetKeys);
    const datasets=matchingDatasets(p,s,taxonomy);
    if (hasDatasets) {
      const missing=!(p.datasets||[]).length&&active(s,'dataset_access')&&matches(s.dataset_access,v=>v==='missing')&&!active(s,...datasetKeys.slice(1));
      if (!missing&&!datasets.length) return false;
    }
    const hasCondition=active(s,'condition_signal','condition_role','condition_stage','condition_required');
    const hasTraining=active(s,'training_access','training_method');
    if ((hasCondition||hasTraining||active(s,'model_role'))&&!matchingModels(p,s,taxonomy).length) return false;
    if (active(s,'component_kind','component_access','component_release','component_download')&&!(p.components||[]).some(c=>componentMatches(p,c,s))) return false;
    if (active(s,'evaluation_suite','evaluation_task','evaluation_version','evaluation_split','comparison')&&!matchingEvaluations(p,s,papers).length) return false;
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
      if (path && sort==='path') return path.papers.indexOf(a.id)-path.papers.indexOf(b.id);
      if (sort==='title') return a.title.localeCompare(b.title)||dateOrder(a,b);
      if (sort==='stars'||sort==='upvotes') {
        const count=sort==='stars'?starCount:(p=>p.hf_upvotes?.upvotes ?? null);
        return (count(b)??-1)-(count(a)??-1)||dateOrder(a,b);
      }
      if (sort==='dataset_count') return (b.datasets?.length||0)-(a.datasets?.length||0)||dateOrder(a,b);
      return dateOrder(a,b,sort==='oldest');
    });
  }
  function effectiveSort(parsed,options={},path) {
    const sort=options.sort || (path&&!parsed.tokens.some(t=>t.field==='sort')?'path':parsed.state.sort);
    return sort==='path'&&!path?'newest':sort;
  }
  function filterPapers(papers,taxonomy,parsed,options={}) {
    if (parsed.errors.length) return [];
    const s=parsed.state, terms=parsed.terms.map(t=>t.toLocaleLowerCase());
    const path=taxonomy.reading_paths.find(p=>p.id===options.path);
    const category=id=>taxonomy.categories.find(c=>c.id===id);
    const collection=id=>taxonomy.collections.find(c=>c.id===id);
    const result=papers.filter(p=>{
      if (s.arxiv!=='all' && p.arxiv!==s.arxiv) return false;
      if (!matches(s.track,v=>p.track===v) ||
          !matches(s.category,v=>p.category===v||p.cross_categories.includes(v)) ||
          !matches(s.collection,v=>p.collections.includes(v)||p.collections.some(c=>collection(c)?.section===v)) ||
          (options.view==='benchmarks'&&!p.benchmarks.length) ||
          (options.view==='tasks'&&!p.tasks?.length) ||
          (options.view==='datasets'&&!(active(s,...datasetKeys)?matchingDatasets(p,s,taxonomy):
            datasetRows(p)).some(d=>s.public_data!=='yes'||d.access==='public')) ||
          !matches(s.public_data,v=>publicData(p)===(v==='yes')) ||
          !matches(s.delivery,v=>v==='unknown'?deliveryModes(p).length===0:deliveryModes(p).includes(v)) ||
          !matches(s.scope,v=>p.scope===v) ||
          !['code','data','weights'].every(kind=>matches(s[kind],v=>p.resources.some(r=>r.kind===kind)===(v==='yes'))) ||
          !matches(s.classic,v=>p.classic===(v==='yes')) ||
          !matches(s.tag,v=>p.resource_status.status===v) ||
          !matches(s.month,v=>(p.published?.slice(0,7)||'unknown')===v) ||
          !matches(s.year,v=>(p.published?.slice(0,4)||'unknown')===v) ||
          (path&&!path.papers.includes(p.id)) ||
          !taxonomy.dimensions.every(d=>matches(s[d.id],v=>p.dimensions[d.id].includes(v))) ||
          !relatedMatches(p,s,taxonomy,papers)) return false;
      if (!terms.length) return true;
      const haystack=[p.title,p.short_title,...p.authors,p.summary,p.abstract,
        ...(p.datasets||[]).flatMap(d=>[d.name,JSON.stringify(d.scale)]),
        ...p.collections.map(c=>collection(c)?.name),...p.benchmarks.flatMap(b=>[b.name,b.input,b.artifact,b.checks]),
        ...p.cross_categories.map(c=>category(c)?.name),category(p.category)?.name,
        ...taxonomy.dimensions.flatMap(d=>p.dimensions[d.id].map(v=>d.values[v]))].join(' ').toLocaleLowerCase();
      return terms.every(t=>haystack.includes(t));
    });
    return sortPapers(result,effectiveSort(parsed,options,path),path);
  }
  function search(papers,taxonomy,text,options={}) {
    return filterPapers(papers,taxonomy,parse(text,taxonomy,papers),options);
  }
  function sortGroup(p,sort) {
    if (sort==='title') return /^[A-Z]/.test(p.title.toUpperCase())?p.title[0].toUpperCase():'#';
    if (sort==='dataset_count') return String(p.datasets?.length||0);
    if (sort==='stars'||sort==='upvotes') {
      const count=sort==='stars'?starCount(p):p.hf_upvotes?.upvotes;
      if (count==null) return 'Unknown';
      return count===0?'0':count<10?'1–9':count<100?'10–99':count<1000?'100–999':'1,000+';
    }
    if (sort==='path') return 'Reading order';
    return p.published?.slice(0,7)||'Date TBC';
  }
  return {parse, set, complete, fields, fromParams, tokenize, bibtex, csv, cardResources, deliveryModes, publicData,
    starRows, starCount, datasetRows, matchingDatasets, matchingReleases, matchingModels, matchingEvaluations, comparisonMatches, datasetKeys, stageAccess, conditionMatches, trainingMatches, componentMatches, filterPapers, search, sortPapers, sortGroup, effectiveSort, matches,
    displayFields, presets, validateDisplay,sortOptions};
});

/* 数据来自统一目录；所有动态文本在插入 HTML 前转义。 */
(() => {
  'use strict';
  if (typeof document === 'undefined') return;
  const {papers, taxonomy, curated_at} = window.CWM_CATALOG;
  const $ = s => document.querySelector(s);
  const query = window.CWM_QUERY;
  const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const byId = new Map(papers.map(p => [p.id, p]));
  const cat = id => taxonomy.categories.find(c => c.id === id);
  const dim = id => taxonomy.dimensions.find(d => d.id === id);
  const collection = id => taxonomy.collections.find(c=>c.id===id) || taxonomy.collection_sections.find(c=>c.id===id);
  const labels = (p, id) => p.dimensions[id].map(v => dim(id).values[v]);
  const selected = new Set();
  const defaults = {...query.parse('',taxonomy,papers).state, view:'list', path:'all'};
  const displayKey='cwm-display-v1';
  let display={...query.presets.reading,fields:[...query.presets.reading.fields]};
  try { const saved=localStorage.getItem(displayKey); if(saved) display=query.validateDisplay(JSON.parse(saved)); } catch {}
  let state = {...defaults}, parsedQuery=query.parse('',taxonomy,papers);
  let toastTimer;
  let commandText = '', queryErrors = [], queryTerms = [], homeMonthTargets = [], homeScrollRows = [], monthFrame = 0, commandTimer;
  let lastResultIds=new Set();

  function setParsed(text) {
    parsedQuery=query.parse(text,taxonomy,papers);
    queryErrors=parsedQuery.errors;
    queryTerms=parsedQuery.terms;
  }

  function loadState() {
    const params = new URLSearchParams(location.search);
    commandText = query.fromParams(params, taxonomy, papers);
    setParsed(commandText);
    state = {...defaults, ...parsedQuery.state};
    if (['list','categories','benchmarks','datasets','matrix','table','timeline','tasks'].includes(params.get('view'))) {
      state.view = params.get('view')==='table'?'matrix':params.get('view');
    } else { state.view=history.state?.view || (display.view==='table'?'matrix':'list'); }
    if (taxonomy.reading_paths.some(p => p.id === params.get('path'))) state.path = params.get('path');
    if (location.hash === '#benchmark-entry') state.view = 'benchmarks';
    if (!parsedQuery.tokens.some(t=>t.field==='sort') && !params.has('sort') && state.path==='all') {
      state.sort=display.sort||'newest';
    }
    history.replaceState({...history.state,view:state.view},'',location.href);
  }

  function saveDisplay() {
    try { localStorage.setItem(displayKey,JSON.stringify(display)); } catch {}
  }

  function update(patch, reset=false) {
    commandText = $('#search').value;
    if (reset) { commandText = ''; state = {...defaults,view:state.view}; }
    for (const [key,value] of Object.entries(patch)) {
      if (key === 'view' || key === 'path') state[key] = value;
      else commandText = query.set(commandText, key === 'category' ? 'cat' : key === 'tag' ? 'resource' : key, value, taxonomy, papers);
    }
    const displayOnly=Object.hasOwn(patch,'view');
    if (displayOnly&&['list','matrix'].includes(state.view)) {
      display.view=state.view==='matrix'?'table':'list';
      saveDisplay();
    }
    if (Object.hasOwn(patch,'sort')) {
      display.sort=patch.sort;
      saveDisplay();
      // Explicit newest matters on reading paths and when sharing local preferences.
      if (patch.sort==='newest') commandText += (commandText?' ':'')+'sort:newest';
    }
    commitCommand(commandText,true,!displayOnly);
  }

  function currentSort() {
    const path=taxonomy.reading_paths.find(p=>p.id===state.path);
    return query.effectiveSort(parsedQuery,{sort:!parsedQuery.tokens.some(t=>t.field==='sort')&&state.path==='all'?state.sort:undefined},path);
  }
  function filtered() {
    return query.filterPapers(papers,taxonomy,parsedQuery,{path:state.path,view:state.view,sort:currentSort()});
  }
  function date(p) { return p.published || 'Date unconfirmed'; }
  function trackName(p) { return p.track==='generation'?'GENERATION':p.track==='understanding'?'UNDERSTANDING':'RELATED'; }
  function badge(p) {return `<span class="track-label ${esc(p.track)}">${trackName(p)}</span>`;}
  function icon(kind) {return `<svg class="status-icon" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><path d="${{available:'m5 12 4 4L19 6',not_found:'m6 6 12 12M6 18 18 6',classic:'m12 3 3 6 7 1-5 5 1 7-6-3-6 3 1-7-5-5 7-1Z'}[kind]}"/></svg>`;}
  function resourceLabel(r) {if(r.kind==='paper' && /^https:\/\/(www\.)?arxiv\.org\//.test(r.url)) return 'arXiv'; return {paper:'Paper',code:'Code',project:'Project',data:'Data',weights:'Weights'}[r.kind]||r.kind;}
  function links(p, all=false) {
    const list = all?p.resources:p.resources.slice(0,2);
    return list.map(r=>`<a href="${esc(r.url)}" data-resource="${esc(r.kind)}" target="_blank" rel="noopener noreferrer" aria-label="${esc(resourceLabel(r))} for ${esc(p.short_title)} (opens in a new tab)">${esc(resourceLabel(r))} <span aria-hidden="true">↗</span></a>`).join('');
  }
  function compareButton(p) {return `<button class="compare-toggle" data-compare="${esc(p.id)}" aria-pressed="${selected.has(p.id)}" aria-label="${selected.has(p.id)?'Remove':'Add'} ${esc(p.short_title)} ${selected.has(p.id)?'from':'to'} comparison">${selected.has(p.id)?'✓ Selected':'+ Compare'}</button>`;}
  function categoryList(items) {
    return taxonomy.categories.map(c=>{
      const group=items.filter(p=>p.category===c.id||p.cross_categories.includes(c.id));
      if(!group.length)return '';
      return `<section class="category-block"><h3>${esc(c.name)}</h3><p class="muted">${esc(c.question)}</p>${group.map(p=>`<p class="category-entry${p.classic?' is-classic':''}" data-category-paper="${esc(p.id)}"><span class="entry-month">[${p.published?p.published.slice(0,7):'Date TBC'}]</span> ${icon(p.resource_status.status)}${p.classic?icon('classic'):''}${p.classic?`<span class="entry-note">(${esc(p.classic_note)})</span> `:''}<button data-detail="${esc(p.id)}">${esc(p.title)}</button> <span class="entry-links">${links(p)}</span></p>`).join('')}</section>`;
    }).join('');
  }
  function taskList(items) {
    return (taxonomy.task_groups||[]).map(group=>{
      const list=items.filter(p=>group.tasks.some(t=>p.tasks?.includes(t)));
      if (!list.length) return '';
      return `<section class="category-block"><h3>${esc(group.name)}</h3><p class="muted">${list.length} papers with reviewed task facts</p>${list.map(p=>`<p class="category-entry" data-category-paper="${esc(p.id)}"><a href="${esc(primaryUrl(p))}" target="_blank" rel="noopener noreferrer">${esc(p.title)} ↗</a> · ${esc(p.tasks.filter(t=>group.tasks.includes(t)).map(t=>vocabLabel('task',t)).join(' · '))} <button data-detail="${esc(p.id)}" class="text-link">Details</button></p>`).join('')}</section>`;
    }).join('');
  }
  const hasField=id=>display.fields.includes(id);
  function displayColumns() {
    return display.fields.filter(field=>field!=='scale'||!hasField('data'));
  }
  function fieldTitle(field) {
    if (field==='data'&&hasField('scale')) return 'Dataset · Access · Purpose · Scale';
    return query.displayFields[field].title;
  }
  function matrix(items) {
    const columns=displayColumns();
    return `<div class="table-scroll research-table-scroll" tabindex="0" aria-label="Paper comparison table"><table class="research-table"><thead><tr><th scope="col">Paper</th>${columns.map(k=>`<th scope="col" data-field="${esc(k)}">${esc(fieldTitle(k))}</th>`).join('')}</tr></thead><tbody>${items.map(p=>`<tr data-paper="${esc(p.id)}"><th scope="row"><a class="matrix-title" href="${esc(primaryUrl(p))}" target="_blank" rel="noopener noreferrer">${esc(p.short_title)} ↗</a><div class="matrix-actions"><button data-detail="${esc(p.id)}" class="text-link">Details</button>${compareButton(p)}</div>${matchedFactPanel(p,true)}</th>${columns.map(k=>`<td data-field="${esc(k)}">${fieldContent(p,k,true)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
  }
  function benchmarkAtlas(items) {
    return `<p class="atlas-intro">Compare the task and evidence of success. Each row is a named suite within a research record. <a href="benchmarks.html">Reading guide ↗</a></p><div class="table-scroll" tabindex="0" aria-label="Benchmark protocol comparison"><table class="benchmark-table"><thead><tr><th>Benchmark / paper</th><th>Input → artifact</th><th>Evaluation evidence</th><th>Boundary / version</th></tr></thead><tbody>${items.flatMap(p=>p.benchmarks.map(b=>`<tr data-benchmark="${esc(p.id)}"><td><button class="matrix-title" data-detail="${esc(p.id)}">${esc(b.name)}</button><p class="muted">${esc(date(p))}</p>${compareButton(p)}</td><td><p>${esc(b.input)}</p><p class="artifact-arrow">↓ ${esc(b.artifact)}</p></td><td>${esc(b.checks)}</td><td>${esc(b.caveat)}<p><a href="${esc(b.source)}" target="_blank" rel="noopener noreferrer">Protocol ↗</a></p></td></tr>`)).join('')}</tbody></table></div>`;
  }
  function render() {
    renderCommandResults(filtered());
  }
  const bibtex = query.bibtex;
  function evidenceLink(e) {
    return e?` <a class="fact-evidence" href="${esc(e.source)}" target="_blank" rel="noopener noreferrer">${esc(e.location)} ↗</a><span class="muted"> · Checked ${esc(e.checked)}</span>`:'';
  }
  function releaseLabel(r) {
    if (!r) return 'Release not recorded';
    if (r.applicable===false) return 'Not applicable';
    const fact=r.released===true?`${vocabLabel('release_access',r.access)} · ${vocabLabel('release_coverage',r.coverage)} release`:
      r.released===false?'Confirmed not released':r.released===null?'Release unknown':'Release not recorded';
    return [fact,r.plan?vocabLabel('release_plan',r.plan):null].filter(Boolean).join(' · ');
  }
  function releaseBadge(r) {
    const className=r?.released===true?(r.coverage==='partial'?'partial':r.access):r?.plan==='announced'?'planned':'unknown';
    return `<span class="release-badge ${esc(className||'unknown')}">${esc(releaseLabel(r))}</span>`;
  }
  function structuredDetails(p) {
    const modelName=id=>p.models?.find(m=>m.id===id)?.name||id;
    const datasetName=id=>p.datasets?.find(d=>d.id===id)?.name||id;
    const section=(title,rows)=>rows.length?`<section class="detail-facts"><h3>${esc(title)}</h3>${rows.join('')}</section>`:'';
    const modelFacts=(p.models||[]).map(m=>`<p><strong>${esc(m.name||m.id)}</strong> · ${esc(vocabLabel('model_role',m.role))}${m.version?' · '+esc(m.version):''}${evidenceLink(m.evidence)}</p>`);
    const conditions=(p.conditioning||[]).map(c=>`<p><strong>${esc(modelName(c.target))}</strong> · ${esc(vocabLabel('condition_signal',c.signal))} · ${esc(vocabLabel('condition_role',c.role))} · ${esc(c.stages.map(v=>vocabLabel('condition_stage',v)).join(', '))}${c.required===true?' · Required':c.required===false?' · Optional':c.required===null?' · Requirement unknown':''}${c.injection?' · '+esc(c.injection):''}${evidenceLink(c.evidence)}</p>`);
    const worlds=(p.worlds||[]).map(w=>`<div class="fact-group"><strong>${esc(w.id)}</strong>${w.state_representation?`<p>State · ${esc(w.state_representation.map(v=>vocabLabel('state_representation',v)).join(', '))}</p>`:''}${w.dynamics?`<p>Dynamics · ${esc(w.dynamics.map(v=>vocabLabel('dynamics_authority',v)).join(', '))}</p>`:''}${w.interaction?`<p>Interaction · ${esc(w.interaction.map(v=>vocabLabel('interaction',v)).join(', '))}</p>`:''}${evidenceLink(w.evidence)}</div>`);
    const training=(p.training?.stages||[]).map(stage=>`<div class="fact-group"><strong>${esc(stage.name||stage.id)} · ${esc(modelName(stage.model))}</strong><p>${esc((stage.methods||[]).map(v=>vocabLabel('training_method',v)).join(', '))} · Disclosure: ${esc(vocabLabel('data_disclosure',stage.data_disclosure))}${query.stageAccess(stage,p.datasets||[])?' · '+esc(query.stageAccess(stage,p.datasets||[]).replaceAll('_',' ')):''}${evidenceLink(stage.evidence)}</p>${(stage.data||[]).map(d=>`<p>${esc(datasetName(d.dataset))}${d.subset?' · '+esc(d.subset):''}${d.sampling_ratio!=null?' · '+esc((d.sampling_ratio*100).toFixed(2).replace(/\.?0+$/,''))+'% ('+esc(d.ratio_basis)+')':''}${evidenceLink(d.evidence)}</p>`).join('')}</div>`);
    const releases=(p.components||[]).map(c=>`<p><strong>${esc(vocabLabel('component_kind',c.kind))}</strong> · ${releaseBadge(c.release)}${evidenceLink(c.release?.evidence||c.evidence)}${resourceReference(p,c.release?.resource||c.resource)}</p>`);
    const referenceLink=c=>{
      const arxiv=c.reference?.arxiv,doi=c.reference?.doi;
      const target=papers.find(other=>(arxiv&&other.arxiv===arxiv)||(doi&&[other.doi,other.publication?.doi].some(value=>value?.toLowerCase()===doi.toLowerCase())));
      if(target) return ` · <a href="index.html?paper=${esc(target.id)}">${esc(target.short_title)} ↗</a>`;
      if(arxiv) return ` · <a href="https://arxiv.org/abs/${esc(arxiv)}">arXiv ↗</a>`;
      return doi?` · DOI ${esc(doi)}`:'';
    };
    const evaluations=(p.evaluations||[]).map(e=>`<div class="fact-group"><strong>${esc([e.suite,e.version,e.task,e.split].filter(Boolean).join(' · '))||'Comparison evidence'}</strong>${evidenceLink(e.evidence)}${(e.comparisons||[]).map(c=>`<p>${esc(c.label)}${referenceLink(c)}${c.result_source?' · '+esc(c.result_source):''}${evidenceLink(c.evidence)}</p>`).join('')}</div>`);
    const coverage=Object.entries(p.module_coverage||{}).map(([key,m])=>`<p><strong>${esc(key.replaceAll('_',' '))}</strong> · ${esc(vocabLabel('module_status',m.status))}${m.scope?' · '+esc(Array.isArray(m.scope)?m.scope.join(', '):m.scope):''}${evidenceLink(m.evidence)}</p>`);
    return section('Research tasks',(p.tasks||[]).map(task=>`<p>${esc(vocabLabel('task',task))}${evidenceLink(p.module_coverage?.classification?.evidence)}</p>`))+
      section('Worlds & state',worlds)+section('Models',modelFacts)+section('Condition input & targets',conditions)+section('Training stages',training)+
      section('Component availability',releases)+section('Evaluation & comparisons',evaluations)+
      (coverage.length?section('Module coverage',coverage):'<p class="muted">Module-level technical coverage has not been recorded.</p>');
  }
  function resourceReference(p,id) {
    const resource=p.resources.find(r=>r.id===id);
    return resource?` · <a href="${esc(resource.url)}" target="_blank" rel="noopener noreferrer">${esc(resourceLabel(resource))} ↗</a> (${esc(vocabLabel('resource_role',resource.role))}, ${esc(vocabLabel('reachability',resource.reachability))}${resource.checked?', checked '+esc(resource.checked):''})`:'';
  }
  function detail(id) {
    const p=byId.get(id);if(!p)return;
    $('#detail-content').innerHTML=`<div class="paper-meta">${badge(p)}<span>${esc(date(p))} · ${esc(p.type)}</span></div><h2 id="dialog-title">${esc(p.title)}</h2><p class="authors">${esc(p.authors.join(', ')||'See the official project for attribution.')}</p><div class="link-group">${links(p,true)}</div><h3>Why this work belongs here</h3><p class="detail-summary">${esc(p.summary)}</p><p class="muted">Primary: ${esc(cat(p.category).name)}${p.cross_categories.length?' · Also relevant to: '+p.cross_categories.map(c=>esc(cat(c).name)).join(', '):''}</p>${p.performance_note?`<p class="detail-note">${esc(p.performance_note)}</p>`:''}<dl class="dimensions-grid">${taxonomy.dimensions.map(d=>`<div><dt>${esc(d.name)}</dt><dd>${esc(labels(p,d.id).join(' · '))}</dd></div>`).join('')}</dl>${p.abstract?`<details><summary>Read the source abstract</summary><p class="abstract">${esc(p.abstract)}</p></details>`:''}<h3>Citation <button class="text-link" id="copy-citation">Copy BibTeX ↗</button></h3><pre class="bibtex" id="citation-text">${esc(bibtex(p))}</pre><p class="provenance">Source checked ${esc(p.verification.checked)} · ${p.verification.basis==='primary_abstract'?'arXiv metadata + abstract reviewed':'Official project reviewed'}. Classification is an editorial reading, not an independent reproduction. ${p.published?'Date = first arXiv submission.':'Publication date is unconfirmed; repository creation is not used as a publication date.'}<br><a href="${esc(p.verification.source)}" target="_blank" rel="noopener noreferrer">Source: ${esc(p.verification.source)}</a><br>Resource links are distinguished by type. A linked project or repository does not certify a runnable or open-source release.</p>`;
    $('#copy-citation').onclick=()=>copy(bibtex(p));
    const anchor=$('#detail-content .dimensions-grid');
    if (p.publication?.venue || p.github_stars?.length || p.publication?.badges?.length || p.hf_upvotes)
      anchor.insertAdjacentHTML('beforebegin',`<div class="world-resources">${impactBadges(p,true)}</div>`);
    if (p.datasets?.length) anchor.insertAdjacentHTML('beforebegin',`<section class="detail-datasets"><h3>Datasets</h3>${p.datasets.map(d=>`<div class="fact-group"><p><strong>${esc(d.name)}</strong> · ${accessBadge(d.access)} · ${esc(d.origin||'Origin not recorded')} · ${esc(d.purpose?.join(', ')||'Purpose not recorded')} · ${esc(scaleLabel(d.scale))}${d.scale_note?' · '+esc(d.scale_note):''}${datasetUrl(p,d)?` · <a href="${esc(datasetUrl(p,d))}" target="_blank" rel="noopener noreferrer">Data ↗</a>`:''}${evidenceLink(d.evidence)}</p>${(d.releases||[]).map(r=>`<p>${esc(r.subset)} · ${releaseBadge(r)} · ${esc(scaleLabel(r.scale))}${resourceReference(p,r.resource)}${evidenceLink(r.evidence)}</p>`).join('')}</div>`).join('')}</section>`);
    anchor.insertAdjacentHTML('afterend',structuredDetails(p));
    if (p.model?.inference_acceleration) {
      const info=p.model.inference_acceleration;
      const modes=query.deliveryModes(p).map(v=>v==='streaming'?'Causal observation streaming':'On-demand world expansion');
      if (modes.length || info.note) anchor.insertAdjacentHTML('beforebegin',`<p class="detail-note"><strong>Delivery / inference:</strong> ${esc([...modes,info.note].filter(Boolean).join(' · '))}</p>`);
    }
    if(p.collections.length)anchor.insertAdjacentHTML('beforebegin',`<p class="muted">Indexes: ${p.collections.map(c=>esc(collection(c).name)).join(' · ')}</p>`);
    if(p.benchmarks.length)anchor.insertAdjacentHTML('beforebegin',`<section class="detail-benchmarks"><h3>Benchmark protocol</h3>${p.benchmarks.map(b=>`<h4>${esc(b.name)}</h4><dl><dt>Input</dt><dd>${esc(b.input)}</dd><dt>Submitted artifact</dt><dd>${esc(b.artifact)}</dd><dt>Evaluation evidence</dt><dd>${esc(b.checks)}</dd><dt>Boundary / version</dt><dd>${esc(b.caveat)}</dd></dl><a href="${esc(b.source)}" target="_blank" rel="noopener noreferrer">Protocol source ↗</a>`).join('')}</section>`);
    const basis={primary_abstract:'arXiv metadata + abstract reviewed',official_project:'Official project + available metadata reviewed',full_text:'Relevant full-text sections + metadata reviewed'};
    const provenance=$('#detail-content .provenance');
    provenance.innerHTML=`Source checked ${esc(p.verification.checked)} · ${esc(basis[p.verification.basis])}. ${esc(dateBasis(p))}.${p.updated?' Version updated '+esc(p.updated)+'.':''} Added ${esc(p.added)}.<br><a href="${esc(p.verification.source)}" target="_blank" rel="noopener noreferrer">Source: ${esc(p.verification.source)}</a><br>Resource links are distinguished by type. A linked project or repository does not certify a runnable or open-source release.`;
    const detailUrl=new URL(location.href);
    detailUrl.searchParams.set('paper',id);
    history.replaceState(history.state,'',detailUrl);
    $('#detail-dialog').showModal();
  }
  async function copy(text,message='BibTeX copied.') {
    let fallback;
    try {
      if(navigator.clipboard && window.isSecureContext) await navigator.clipboard.writeText(text);
      else {fallback=document.createElement('textarea');fallback.value=text;(document.querySelector('dialog[open]')||document.body).append(fallback);fallback.select();if(!document.execCommand('copy'))throw new Error('copy');}
      toast(message);
    } catch {toast('Copy unavailable. Select and copy the text manually.');}
    finally {fallback?.remove();}
  }
  function toast(message) {
    clearTimeout(toastTimer);
    (document.querySelector('dialog[open]')||document.body).append($('#toast'));
    $('#toast').textContent=message;$('#toast').hidden=false;
    toastTimer=setTimeout(()=>{$('#toast').hidden=true;},3000);
  }
  function fieldValue(p,key) {
    if (key==='date') return p.published;
    if (key==='category') return cat(p.category).name;
    if (key==='track') return taxonomy.tracks.find(t=>t.id===p.track).name;
    if (key==='scope') return taxonomy.scopes[p.scope];
    if (key==='data'||key==='scale') return p.datasets?.length?p.datasets.map(datasetLabel).join(' | '):null;
    if (key==='links') return p.resources.map(r=>r.url).join(' | ');
    if (key==='impact') return [p.publication?.venue,query.starCount(p),p.hf_upvotes?.upvotes].filter(v=>v!=null).join(' · ')||null;
    if (dim(key)) return labels(p,key).join(' · ');
    return p[key]||null;
  }
  function comparisonRows(items) {
    const rows=Object.entries(query.displayFields).map(([key,field])=>({key,label:field.title,values:items.map(p=>fieldValue(p,key))}));
    rows.push({key:'primary_question',label:'Primary research question',values:items.map(p=>cat(p.category).question)});
    for(const [key,label] of [['name','Benchmark protocols'],['input','Benchmark input'],['artifact','Submitted artifact'],['checks','Evaluation evidence'],['caveat','Evaluation boundary']])
      rows.push({key:'benchmark_'+key,label,values:items.map(p=>p.benchmarks.map(b=>b[key]).join(' · ')||null)});
    rows.push({key:'performance',label:'Reported runtime context',values:items.map(p=>p.performance_note||null)});
    return rows.filter(row=>(!$('#compare-differences').checked||new Set(row.values).size>1)&&
      (!$('#compare-hide-empty').checked||row.values.some(v=>v!=null)));
  }
  function compare() {
    const items=[...selected].map(id=>byId.get(id));
    const rows=comparisonRows(items);
    $('#compare-content').innerHTML=`<div class="table-scroll" tabindex="0" aria-label="Selected paper comparison"><table><thead><tr><th>Field</th>${items.map(p=>`<th>${esc(p.short_title)}</th>`).join('')}</tr></thead><tbody>${rows.map(row=>`<tr><th>${esc(row.label)}</th>${row.values.map(v=>`<td>${esc(v??'Not recorded')}</td>`).join('')}</tr>`).join('')}<tr><th>Source</th>${items.map(p=>`<td><div class="link-group">${links(p)}</div></td>`).join('')}</tr></tbody></table></div>`;
    if (!$('#compare-dialog').open) $('#compare-dialog').showModal();
  }
  function highlighted(value) {
    const text = String(value || '');
    const terms = queryTerms.filter(Boolean).sort((a,b)=>b.length-a.length);
    if (!terms.length) return esc(text);
    const pattern = terms.map(t=>t.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')).join('|');
    return text.split(new RegExp(`(${pattern})`,'gi')).map((part,i)=>i%2?`<mark>${esc(part)}</mark>`:esc(part)).join('');
  }
  function worldActionIcon(kind) {
    const paths={detail:'<circle cx="12" cy="12" r="9"/><path d="M12 11v6m0-10v1"/>',compare:'<path d="M3 5h7v14H3zM14 5h7v14h-7z"/>',cite:'<path d="M9 4H5v16h4m6-16h4v16h-4M10 9l-3 3 3 3m4-6 3 3-3 3"/>'};
    return `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true">${paths[kind]}</svg>`;
  }
  function primaryUrl(p) {
    return p.resources.find(r=>r.kind==='paper')?.url||p.verification.source;
  }
  function impactBadges(p, all=false) {
    const visible = all ? (p.github_stars||[]) : query.starRows(p).slice(0,1);
    const badges = p.publication?.badges || [];
    const venue = p.publication?.venue;
    const venueLabel = venue && !badges.some(b=>b.label.toLowerCase().includes(venue.toLowerCase())) ? `<span class="impact-badge venue-badge">${esc(venue)}</span>` : '';
    const stars=visible.map(r=>{
      const basis=r.role==='official'?'Official GitHub implementation': ['third_party','upstream'].includes(r.role)?r.role.replace('_',' ')+' repository':'Associated GitHub repository';
      const checked=r.checked_at?' · checked '+r.checked_at:' · snapshot date unrecorded';
      return `<a class="impact-badge star-badge" href="${esc(r.url)}" target="_blank" rel="noopener noreferrer" title="${esc(basis+' · '+r.repository+checked)}" aria-label="${esc(basis+' '+r.repository+': '+r.stars+' stars'+checked)}">★ ${r.stars.toLocaleString()}${all?' · '+esc(r.repository):''}</a>`;
    }).join('');
    const hf=p.hf_upvotes;
    const upvotes=hf?`<a class="impact-badge upvote-badge" href="${esc(hf.url)}" target="_blank" rel="noopener noreferrer" title="${esc('Hugging Face upvotes · checked '+hf.checked_at)}">HF ↑ ${hf.upvotes.toLocaleString()}</a>`:'';
    const links=badges.map(b=>`<a class="impact-badge venue-badge" href="${esc(b.url)}" target="_blank" rel="noopener noreferrer"${/hf daily/i.test(b.label)?' title="Hugging Face paper link; no dated rank recorded"':''}>${esc(/hf daily/i.test(b.label)&&!all?'HF Paper':b.label)}</a>`).join('');
    return stars + upvotes + venueLabel + links;
  }

  const vocabLabel=(key,value)=>taxonomy.vocabularies?.[key]?.values?.[value]||value?.replaceAll('_',' ')||'Not recorded';
  function scaleLabel(scale) {
    if (!scale) return 'Not recorded';
    if (!Array.isArray(scale)) return scale;
    return scale.map(m=>{
      const number=m.qualifier==='range'?`${m.minimum}–${m.maximum}`:
        m.qualifier==='at_least'?`≥ ${m.minimum??m.value}`:m.qualifier==='at_most'?`≤ ${m.maximum??m.value}`:
        `${m.qualifier==='approximate'?'≈ ':''}${m.value}`;
      return `${number} ${m.unit}${m.scope?' ('+m.scope+')':''}`;
    }).join(' · ')||'Not recorded';
  }
  function accessBadge(access) {
    return `<span class="dataset-access ${esc(access||'unknown')}">${esc(access==='unknown'?'Unconfirmed':vocabLabel('dataset_access',access))}</span>`;
  }
  function datasetLabel(d) {
    return [d.name,vocabLabel('dataset_access',d.access),d.purpose?.map(v=>vocabLabel('dataset_purpose',v)).join(' / '),scaleLabel(d.scale),d.scale_note].filter(Boolean).join(' · ');
  }
  function datasetUrl(p,d) {
    return d.url||p.resources.find(r=>d.resource&&r.id===d.resource)?.url;
  }
  function datasetReleases(p,d) {
    const selected=query.datasetKeys.slice(2).some(key=>state[key]!=='all');
    const relevant=selected?query.matchingReleases(p,d,state):d.releases||[];
    return relevant.map(r=>`<div class="dataset-release"><strong>${esc(r.subset)}</strong> ${releaseBadge(r)}<span class="dataset-meta">${esc(r.purpose?.map(v=>vocabLabel('dataset_purpose',v)).join(', ')||'Purpose not recorded')}${r.scale?' · '+esc(scaleLabel(r.scale)):''}${resourceReference(p,r.resource)}${evidenceLink(r.evidence)}</span></div>`).join('');
  }
  function displayedDatasets(p, rows=query.datasetRows(p)) {
    if (state.public_data==='yes') rows=rows.filter(d=>d.access==='public');
    if (query.datasetKeys.some(key=>state[key]!=='all')) {
      const matching=new Set(query.matchingDatasets(p,state,taxonomy));
      rows=rows.filter(d=>matching.has(d));
    }
    return rows;
  }
  function datasetEntries(p,field) {
    const rows=query.datasetRows(p), matching=new Set(displayedDatasets(p,rows));
    const entry=d=>`<div class="dataset-entry">${datasetUrl(p,d)?`<a href="${esc(datasetUrl(p,d))}" target="_blank" rel="noopener noreferrer">${esc(d.name)} ↗</a>`:`<strong>${esc(d.name)}</strong>`}${field==='data'?` ${accessBadge(d.access)}<span class="dataset-meta">${esc(d.purpose?.map(v=>vocabLabel('dataset_purpose',v)).join(' · ')||'Purpose not recorded')}</span>${datasetReleases(p,d)}`:''}${field==='scale'||hasField('scale')?`<span class="dataset-meta">${esc(scaleLabel(d.scale))}${d.scale_note?' · '+esc(d.scale_note):''}</span>`:''}</div>`;
    if (!rows.length) return 'No dataset metadata recorded';
    const matched=rows.filter(d=>matching.has(d)), other=rows.filter(d=>!matching.has(d));
    return matched.map(entry).join('')+(other.length?`<details><summary>${other.length} other dataset${other.length===1?'':'s'}</summary>${other.map(entry).join('')}</details>`:'');
  }
  function datasetTable(items) {
    return `<div class="table-scroll" tabindex="0" aria-label="Dataset comparison"><table class="dataset-table"><thead><tr><th>Dataset / record</th><th>Origin</th><th>Access</th><th>Purpose</th><th>Scale</th><th>Source</th></tr></thead><tbody>${items.flatMap(p=>displayedDatasets(p).map(d=>`<tr data-dataset="${esc(p.id)}"><td><button class="matrix-title" data-detail="${esc(p.id)}">${esc(d.name)}</button><p class="muted">${esc(p.short_title)}</p>${compareButton(p)}${datasetReleases(p,d)}</td><td>${esc(d.origin||'Not recorded')}</td><td>${accessBadge(d.access)}</td><td>${esc(d.purpose?.map(v=>vocabLabel('dataset_purpose',v)).join(' · ')||'Not recorded')}</td><td>${esc(scaleLabel(d.scale))}${d.scale_note?' · '+esc(d.scale_note):''}</td><td>${datasetUrl(p,d)?`<a href="${esc(datasetUrl(p,d))}" target="_blank" rel="noopener noreferrer">Data ↗</a>`:`<a href="${esc(p.verification.source)}" target="_blank" rel="noopener noreferrer">Paper ↗</a>`}</td></tr>`)).join('')}</tbody></table></div>`;
  }
  function resourceLinks(p) {
    const links=query.cardResources(p).map(r=>`<a href="${esc(r.url)}" data-resource="${esc(r.kind)}" target="_blank" rel="noopener noreferrer" aria-label="${esc(resourceLabel(r))} for ${esc(p.short_title)} (opens in a new tab)">${esc(resourceLabel(r))}<span aria-hidden="true">↗</span></a>`).join('');
    const releaseMarks=(p.components||[]).filter(c=>c.release).map(c=>`<span class="component-badge"><span>${esc(vocabLabel('component_kind',c.kind))}</span> ${releaseBadge(c.release)}</span>`);
    return links+releaseMarks.join('');
  }
  function fieldContent(p,field,table=false) {
    if (field==='date') return `<time title="${esc(dateBasis(p))}"${p.published?` datetime="${esc(p.published)}"`:''}>${esc(p.published||'Date TBC')}</time>`;
    if (field==='summary') return table?esc(p.summary):highlighted(p.summary);
    if (field==='data'||field==='scale') return datasetEntries(p,field);
    if (field==='links') return `<div class="world-resources">${resourceLinks(p)}</div>`;
    if (field==='impact') return impactBadges(p)|| (table||!hasField('summary')?'Not recorded':'');
    if (field==='track') return badge(p);
    if (field==='scope') return esc(taxonomy.scopes[p.scope]);
    if (field==='category') {
      const focus=p.dimensions.representation[0];
      return `<button data-command="category" data-value="${esc(p.category)}" aria-pressed="${state.category===p.category}">${esc(cat(p.category).name)}</button>${focus&&focus!=='unknown'&&!table&&!hasField('representation')?`<button data-signature="representation" data-value="${esc(focus)}" aria-pressed="${state.representation===focus}" aria-label="Filter representation: ${esc(dim('representation').values[focus])}">${esc(dim('representation').values[focus])}</button>`:''}`;
    }
    if (dim(field)) return labels(p,field).map(v=>`<span class="tag">${esc(v)}</span>`).join(' ');
    return 'Not recorded';
  }
  function dateBasis(p) {
    return p.date_basis==='arxiv_first_submission'?'First arXiv submission':p.date_basis==='official_release'?'First documented official release':'Date unconfirmed';
  }
  function matchedFactPanel(p,collapsed=false) {
    const has=(...keys)=>keys.some(key=>state[key]!=='all');
    const models=query.matchingModels(p,state,taxonomy), modelIds=new Set(models.map(m=>m.id));
    const modelName=id=>models.find(m=>m.id===id)?.name||id;
    const rows=[];
    function fact(text,evidence,module) {
      rows.push(`<li>${esc(text)}${evidenceLink(evidence||p.module_coverage?.[module]?.evidence)}</li>`);
    }
    if (has(...query.datasetKeys)) for (const d of query.matchingDatasets(p,state,taxonomy)) {
      if (has(...query.datasetKeys.slice(2))) for(const release of query.matchingReleases(p,d,state))
        fact(`${d.name} · ${release.subset} · ${releaseLabel(release)}`,release.evidence,'datasets');
      else fact(datasetLabel(d),d.evidence,'datasets');
    }
    if (has('condition_signal','condition_role','condition_stage','condition_required')) for (const c of p.conditioning||[])
      if (modelIds.has(c.target)&&query.conditionMatches(c,state)) fact(`${modelName(c.target)} · ${c.signal} · ${c.role||'role not recorded'} · ${c.stages.join(', ')}${c.required===true?' · required':''}`,c.evidence,'conditioning');
    if (has('training_access','training_method')) for (const stage of p.training?.stages||[])
      if(modelIds.has(stage.model)&&query.trainingMatches(p,stage,state,taxonomy)) {
        const datasets=(stage.data||[]).map(row=>p.datasets?.find(d=>d.id===row.dataset)?.name||row.dataset);
        fact([`${modelName(stage.model)} · ${stage.id}`,query.stageAccess(stage,p.datasets||[])?.replaceAll('_',' '),stage.methods?.join(', '),datasets.join(', ')].filter(Boolean).join(' · '),stage.evidence,'training');
      }
    if(has('model_role')&&!has('condition_signal','condition_role','condition_stage','condition_required','training_access','training_method'))
      for(const model of models)fact(`${model.name||model.id} · ${vocabLabel('model_role',model.role)}`,model.evidence,'models');
    if(has('component_kind','component_access','component_release','component_download')) for(const c of p.components||[])
      if(query.componentMatches(p,c,state)&&(!has('model_role','condition_signal','condition_role','condition_stage','condition_required','training_access','training_method')||modelIds.has(c.model)))
        fact(`${vocabLabel('component_kind',c.kind)} · ${releaseLabel(c.release)}`,c.release?.evidence||c.evidence,'resources');
    if(has('world_dynamics','world_interaction')) for(const world of p.worlds||[])
      if(query.matches(state.world_dynamics,v=>world.dynamics?.includes(v))&&query.matches(state.world_interaction,v=>world.interaction?.includes(v)))
        fact([`World ${world.id}`,world.dynamics?.map(v=>vocabLabel('dynamics_authority',v)).join(', '),world.interaction?.map(v=>vocabLabel('interaction',v)).join(', ')].filter(Boolean).join(' · '),world.evidence,'worlds');
    if(has('evaluation_suite','evaluation_task','evaluation_version','evaluation_split','comparison')) for(const e of query.matchingEvaluations(p,state,papers)) {
      const comparisons=(e.comparisons||[]).filter(c=>query.comparisonMatches(c,state.comparison,papers));
      if(comparisons.length)for(const c of comparisons)fact([e.suite,e.version,e.task,c.label].filter(Boolean).join(' · '),c.evidence||e.evidence,'evaluations');
      else fact([e.suite,e.version,e.task].filter(Boolean).join(' · '),e.evidence,'evaluations');
    }
    if(!rows.length)return '';
    const body=`<ul>${rows.join('')}</ul>`;
    return collapsed?`<details class="matched-facts"><summary>Matching facts (${rows.length})</summary>${body}</details>`:
      `<section class="matched-facts" aria-label="Matching technical facts"><strong>Matching facts</strong>${body}</section>`;
  }
  function worldCard(p) {
    const fields=displayColumns();
    const extra=fields.filter(f=>!['date','summary','category','impact','links','track','scope'].includes(f));
    return `<article class="paper-card${p.classic?' is-classic':''}" data-paper="${esc(p.id)}" data-track="${esc(p.track)}" data-month="${p.published?p.published.slice(0,7):'unknown'}">
      <div class="record-topline">${hasField('date')?fieldContent(p,'date'):''}<div class="record-flags">${hasField('track')?badge(p):''}${hasField('scope')?`<span class="scope-badge">${esc(taxonomy.scopes[p.scope])}</span>`:''}${p.classic?`<span class="classic-badge" title="${esc(p.classic_note)}">★ Representative</span>`:''}${hasField('impact')?impactBadges(p):''}</div></div>
      <div class="world-heading"><div class="world-heading-line"><h3><a href="${esc(primaryUrl(p))}" target="_blank" rel="noopener noreferrer">${highlighted(p.title)}</a></h3></div></div>
      ${hasField('summary')?`<p class="paper-summary">${fieldContent(p,'summary')}</p>`:''}
      ${matchedFactPanel(p)}
      ${hasField('category')?`<div class="world-signature" role="group" aria-label="Filter by paper tags">${fieldContent(p,'category')}</div>`:''}
      ${extra.length?`<dl class="card-extra">${extra.map(field=>`<div><dt>${esc(fieldTitle(field))}</dt><dd>${fieldContent(p,field)}</dd></div>`).join('')}</dl>`:''}
      <div class="world-card-bottom">${hasField('links')?`<div class="world-resources">${resourceLinks(p)}</div>`:''}<div class="world-actions"><button data-detail="${esc(p.id)}" title="Paper details" aria-label="Details for ${esc(p.short_title)}">${worldActionIcon('detail')}</button><button class="compare-toggle" data-compare="${esc(p.id)}" aria-pressed="${selected.has(p.id)}" title="Compare paper" aria-label="${selected.has(p.id)?'Remove':'Add'} ${esc(p.short_title)} ${selected.has(p.id)?'from':'to'} comparison">${worldActionIcon('compare')}</button><button data-cite="${esc(p.id)}" title="Copy BibTeX" aria-label="Copy BibTeX for ${esc(p.short_title)}">${worldActionIcon('cite')}</button></div></div></article>`;
  }

  function syncCommandControls() {
    if ($('#search').value !== commandText) $('#search').value = commandText;
    $('#search-clear').hidden = !commandText;
    const active = Object.entries(state).filter(([key,value])=>value!==defaults[key]&&!['q','view','path','sort'].includes(key));
    $('#filter-count').textContent = String(active.length);
    $('#filter-count').hidden = !active.length;
    $('#filter-open').classList.toggle('has-filters',active.length>0);
    document.querySelectorAll('[data-command]').forEach(button=>{
      const key=button.dataset.command;
      const value=key==='track'?({generate:'generation',understand:'understanding',related:'adjacent'}[button.dataset.value]||button.dataset.value):button.dataset.value;
      button.setAttribute('aria-pressed',String(state[key]===value));
    });
    const topicTrack=state.track!=='all'&&!state.track.includes(',')?state.track:(taxonomy.categories.find(c=>c.id===state.category)?.track||'all');
    $('#direction-topics').hidden=topicTrack==='all';
    document.querySelectorAll('[data-topic-track]').forEach(button=>{button.hidden=button.dataset.topicTrack!==topicTrack;});
    document.querySelectorAll('[data-view]').forEach(button=>button.setAttribute('aria-pressed',String(button.dataset.view===state.view)));
    document.querySelectorAll('[data-facet]').forEach(select=>{
      const key=select.dataset.facet;
      const field=key==='cat'?'category':key==='resource'?'tag':key;
      const value=key==='sort'?currentSort():key==='track'?({generation:'generate',understanding:'understand',adjacent:'related'}[state[field]]||state[field]):state[field];
      select.value=value;
      if(select.selectedIndex<0) select.value='all';
    });
  }
  function commitCommand(text, push=true, scroll=true) {
    clearTimeout(commandTimer);
    commandText = text;
    setParsed(text);
    const {view,path} = state;
    state = {...defaults,...parsedQuery.state,view,path};
    if (!parsedQuery.tokens.some(t=>t.field==='sort')&&path==='all') state.sort=display.sort||'newest';
    const params=new URLSearchParams();
    if(text.trim())params.set('q',text.trim());
    params.set('view',view==='matrix'?'table':view);
    if(path!=='all')params.set('path',path);
    const next=location.pathname+(params.size?'?'+params:'');
    if(next!==location.pathname+location.search+location.hash)history[push?'pushState':'replaceState']({view},'',next);
    syncCommandControls(); render();
    const top=$('.command-header').offsetHeight;
    if(scroll&&window.scrollY>top)window.scrollTo(0,top);
  }
  function renderCommandResults(items) {
    const dataRows=state.view==='datasets'?items.flatMap(p=>displayedDatasets(p)):null;
    const dataLinks=dataRows?.filter(d=>d.indexed_resource).length||0;
    $('#result-count').textContent=dataRows===null?`${items.length} papers`:
      `${dataRows.length-dataLinks} datasets${dataLinks?' · '+dataLinks+' data links':''} · ${items.length} papers`;
    const sort=currentSort();
    $('#query-status').classList.toggle('has-errors',Boolean(queryErrors.length));
    $('#query-status').textContent=queryErrors.join(' ') ||
      (sort==='stars'&&!papers.some(p=>query.starCount(p)!==null)?'GitHub star counts are unavailable in this build.':
       sort==='stars'?'Stars use official implementations where identified, otherwise highest associated repository.':
       sort==='upvotes'&&!papers.some(p=>p.hf_upvotes)?'Hugging Face upvotes are unavailable in this build.':'');
    const coverageModules={dataset_access:'datasets',dataset_purpose:'datasets',dataset_release_access:'datasets',
      dataset_release_coverage:'datasets',dataset_release_purpose:'datasets',dataset_download:'datasets',
      condition_signal:'conditioning',condition_role:'conditioning',condition_stage:'conditioning',condition_required:'conditioning',
      training_access:'training',training_method:'training',model_role:'models',component_kind:'resources',
      component_access:'resources',component_release:'resources',component_download:'resources',
      evaluation_suite:'evaluations',evaluation_task:'evaluations',evaluation_version:'evaluations',evaluation_split:'evaluations',
      comparison:'evaluations',task:'classification',task_group:'classification',
      world_dynamics:'worlds',world_interaction:'worlds'};
    if (!queryErrors.length) {
      const modules=[...new Set(Object.entries(coverageModules).filter(([key])=>state[key]!=='all').map(([,module])=>module))];
      const note=modules.map(module=>{
        const count=papers.filter(p=>['partial','reviewed'].includes(p.module_coverage?.[module]?.status)).length;
        return `${module}: ${count}/${papers.length}`;
      }).join(' · ');
      if(note)$('#query-status').textContent+=` Module review coverage (${note}). Missing facts can limit matches.`;
    }
    document.body.dataset.density=display.density;
    $('#display-open').disabled=!['list','matrix','timeline'].includes(state.view);
    $('#filter-done').textContent=`Show ${items.length} results`;
    const active=Object.entries(state).filter(([key,value])=>value!==defaults[key]&&!['q','view'].includes(key));
    $('#active-filters').innerHTML=active.map(([key,value])=>{
      let label=value;
      if(key==='category')label=value.split(',').map(v=>cat(v)?.name||v).join(' / ');
      else if(key==='track')label=value.split(',').map(v=>taxonomy.tracks.find(t=>t.id===v)?.name||v).join(' / ');
      else if(key==='collection')label=value.split(',').map(v=>collection(v)?.name||v).join(' / ');
      else if(key==='scope')label=value.split(',').map(v=>taxonomy.scopes[v]||v).join(' / ');
      else if(dim(key))label=`${key}:${value}`;
      else if(key==='path')label=taxonomy.reading_paths.find(p=>p.id===value).title;
      else label=`${key}:${value}`;
      return `<button data-home-remove="${esc(key)}" aria-label="Remove ${esc(key)} filter: ${esc(label)}">${esc(label)} <span aria-hidden="true">&times;</span></button>`;
    }).join('')+(commandText||state.path!=='all'?'<button data-reset class="reset-query">Clear query</button>':'');
    const path=taxonomy.reading_paths.find(p=>p.id===state.path);
    $('#result-context').hidden=!path;
    $('#result-context').innerHTML=path?`<div><h2>${esc(path.title)}</h2><p>${esc(path.description)}</p></div><a href="readme.html#reading-guide">All reading paths ↗</a>`:'';
    if(!items.length)$('#paper-list').innerHTML=`<div class="empty-state"><h3>${queryErrors.length?'Finish or correct the command.':'No matching papers'}</h3><p>Use fewer words or remove a filter. Missing metadata can limit the results.</p><button data-reset class="button primary">Clear query</button></div>`;
    else if(state.view==='matrix')$('#paper-list').innerHTML=matrix(items);
    else if(state.view==='categories')$('#paper-list').innerHTML=categoryList(items);
    else if(state.view==='tasks')$('#paper-list').innerHTML=taskList(items);
    else if(state.view==='benchmarks')$('#paper-list').innerHTML=benchmarkAtlas(items);
    else if(state.view==='datasets')$('#paper-list').innerHTML=datasetTable(items);
    else if(state.view==='timeline') {
      const groups=new Map();
      items.forEach(p=>{const m=query.sortGroup(p,sort);if(!groups.has(m))groups.set(m,[]);groups.get(m).push(p);});
      $('#paper-list').innerHTML=[...groups].map(([month,list])=>`<section><h3 class="timeline-heading">${esc(month)} <span class="muted">${list.length} papers</span></h3>${list.map(worldCard).join('')}</section>`).join('');
    } else $('#paper-list').innerHTML=items.map(worldCard).join('');
    lastResultIds=new Set(items.map(p=>p.id));
    syncCompareTray();
    renderCommitLog(items);
  }
  function syncCompareTray() {
    const hidden=[...selected].filter(id=>!lastResultIds.has(id)).length;
    $('#compare-tray').hidden=selected.size===0;
    $('#compare-count').textContent=`${selected.size} / 4 selected${hidden?' · '+hidden+' hidden':''}`;
    $('#compare-open').disabled=selected.size<2;
  }
  function renderCommitLog(items) {
    const months=new Map();
    const sort=currentSort();
    const groupLabels={title:'Title',stars:'Stars',upvotes:'Upvotes',dataset_count:'Datasets per paper',path:'Reading path'};
    $('#distribution-label').textContent=groupLabels[sort]||'Published';
    items.forEach(p=>{const month=query.sortGroup(p,sort);if(!months.has(month))months.set(month,[]);months.get(month).push(p.id);});
    const ordered=[...months], max=Math.max(1,...ordered.map(([,ids])=>ids.length));
    homeMonthTargets=[];
    $('#month-nav').innerHTML=ordered.map(([month,ids],index)=>{
      let target=null;
      // All five renderers already expose detail IDs; annotate their first match.
      for(const id of ids) {
        target=$(`#paper-list [data-paper="${id}"]`)||$(`#paper-list [data-category-paper="${id}"]`)||$(`#paper-list [data-detail="${id}"]`)?.closest('tr');
        if(target)break;
      }
      if(!target)return '';
      target.id=['newest','oldest'].includes(sort)?`commit-${month==='Date TBC'?'unknown':month}`:`distribution-${index}`;
      homeMonthTargets.push({month,target});
      return `<a href="#${esc(target.id)}" data-month-link="${esc(month)}" style="--group-share:${ids.length/max*100}%"><span>${esc(month)}</span><span>${ids.length}</span></a>`;
    }).join('');
    $('#month-total').textContent=String(months.size).padStart(2,'0');
    homeMonthTargets.sort((a,b)=>a.target.getBoundingClientRect().top-b.target.getBoundingClientRect().top);
    const rows=[...document.querySelectorAll('#paper-list [data-paper], #paper-list [data-category-paper], #paper-list tr:not([data-paper])')];
    homeScrollRows=rows.flatMap(target=>{
      const id=target.dataset.paper||target.dataset.categoryPaper||target.querySelector('[data-detail]')?.dataset.detail;
      const p=byId.get(id);return p?[{month:query.sortGroup(p,sort),target}]:[];
    });
    updateCommitLog();
  }
  function updateCommitLog() {
    monthFrame=0;
    if(!homeMonthTargets.length||!matchMedia('(min-width:1100px)').matches)return;
    const threshold=$('.command-toolbar').getBoundingClientRect().bottom+50;
    const rows=homeScrollRows.length?homeScrollRows:homeMonthTargets;
    let active=rows[0];
    for(const entry of rows)if(entry.target.getBoundingClientRect().top<=threshold)active=entry;
    if(window.scrollY+innerHeight>=document.documentElement.scrollHeight-2)active=rows.at(-1);
    $('#month-nav').querySelectorAll('a').forEach(link=>{
      if(link.dataset.monthLink===active.month)link.setAttribute('aria-current','location');
      else link.removeAttribute('aria-current');
    });
    const current=$('#month-nav [aria-current]'), container=$('.commit-sticky');
    if(current&&(current.offsetTop<container.scrollTop||current.offsetTop+current.offsetHeight>container.scrollTop+container.clientHeight))container.scrollTop=current.offsetTop-container.clientHeight/2;
  }
  function jumpToGroup(id) {
    const target=document.getElementById(id);
    if(!target)return;
    const offset=$('.command-toolbar').offsetHeight+20;
    window.scrollTo({top:window.scrollY+target.getBoundingClientRect().top-offset,behavior:'instant'});
    updateCommitLog();
  }
  function initCommandHome() {
    $('#catalog-count').textContent=String(papers.length);
    $('#checked-date').textContent=`Updated ${curated_at}`;
    if(window.CWM_CATALOG.repository) {
      for(const link of document.querySelectorAll('#github-link, #github-home-link, #github-star-link, #github-end-link'))link.href=`https://github.com/${window.CWM_CATALOG.repository}`;
    }
    // Keep the curated track/category hierarchy; expose other facets in Filters.
    const groups=[
      {id:'resources',label:'Classic works and public resources',tags:[
        {key:'classic',value:'yes',label:'Representative',emoji:'\u2b50',description:'Representative works'},
        {key:'code',value:'yes',label:'Code link',emoji:'\ud83d\udcbb',description:'A code resource link is indexed; release, access and license are separate facts.'},
        {key:'public_data',value:'yes',label:'Public data',description:'A dataset with documented public access'}
      ]},
      {id:'tracks',label:'Direction',tags:[
        {key:'track',value:'all',label:'All',description:'All research directions'},
        {key:'track',value:'generate',label:'Generation',description:taxonomy.tracks.find(t=>t.id==='generation').question,className:'generate-chip'},
        {key:'track',value:'understand',label:'Understanding',description:taxonomy.tracks.find(t=>t.id==='understanding').question,className:'understand-chip'},
        {key:'track',value:'related',label:'Related',description:taxonomy.tracks.find(t=>t.id==='adjacent').question}
      ]}
    ];
    $('#browse-tags').innerHTML=groups.map(group=>`<div class="tag-group" data-tag-group="${esc(group.id)}" role="group" aria-labelledby="tag-group-${esc(group.id)}"><h3 id="tag-group-${esc(group.id)}"${group.id==='resources'?' class="sr-only"':''}>${esc(group.label)}</h3><div class="tag-group-options">${group.tags.map(t=>`<button type="button" class="${esc(t.className||'')}" data-command="${esc(t.key)}" data-value="${esc(t.value)}" aria-pressed="false" title="${esc(t.description)}">${t.emoji?`<span class="filter-emoji" aria-hidden="true">${esc(t.emoji)}</span>`:''}${esc(t.label)}</button>`).join('')}</div></div>`).join('');
    $('#reading-paths').innerHTML=taxonomy.reading_paths.map(path=>`<button type="button" data-command="path" data-value="${esc(path.id)}" aria-pressed="false" title="${esc(path.description)}">${esc(path.title)}</button>`).join('');
    $('#direction-topics').innerHTML='<span class="topic-label">Topics</span>'+taxonomy.categories.map(c=>`<button type="button" data-command="category" data-value="${esc(c.id)}" data-topic-track="${esc(c.track)}" aria-pressed="false" title="${esc(c.question)}" hidden>${esc(c.name)}</button>`).join('');
    const fields=query.fields(taxonomy,papers);
    $('[data-view="tasks"]').hidden=!papers.some(p=>p.tasks?.length);
    $('#quick-year').innerHTML='<option value="all">All years</option>'+fields.year.map(option=>`<option value="${esc(option.value)}">${esc(option.label)}</option>`).join('');
    const select=(key,label,options)=>`<label>${esc(label)}<select data-facet="${esc(key)}" id="${esc(key)}"><option value="all">Any / all</option>${options.map(o=>`<option value="${esc(o.value)}" data-label="${esc(o.label)}">${esc(o.label)}</option>`).join('')}</select></label>`;
    const section=(title,options)=>options.length?`<h3>${esc(title)}</h3>${options.map(([key,label,values])=>select(key,label,values||fields[key])).join('')}`:'';
    const available=(keys,predicate)=>papers.some(predicate)?keys:[];
    const mechanismOptions=taxonomy.dimensions.map(d=>[d.id,d.name,Object.entries(d.values).map(([value,label])=>({value,label}))]);
    const facets=[
      section('Research',[['track','Research track'],['cat','Category'],['scope','Collection scope'],['collection','Research index'],['classic','Representative works'],['year','Year'],['month','Published month'],...available([['task','Reviewed task'],['task_group','Task group']],p=>p.tasks?.length)]),
      section('Mechanisms',[...mechanismOptions,['delivery','Optional delivery'],...available([['world_dynamics','World dynamics authority'],['world_interaction','World interaction']],p=>p.worlds?.length),...available([['model_role','Model role']],p=>p.models?.length),...available([['condition_signal','Condition signal'],['condition_role','Signal role'],['condition_stage','Signal stage'],['condition_required','Required signal']],p=>p.conditioning?.length)]),
      section('Training',available([['training_access','Data access per stage'],['training_method','Training method']],p=>p.training?.stages?.length)),
      section('Data',[['data','Data resource link'],['public_data','Documented public data'],['dataset_access','Dataset access'],...available([['dataset_purpose','Dataset purpose']],p=>p.datasets?.some(d=>d.purpose?.length)),...available([['dataset_release_purpose','Release subset purpose'],['dataset_release_access','Release subset access'],['dataset_release_coverage','Release subset coverage'],['dataset_download','Verified dataset download']],p=>p.datasets?.some(d=>d.releases?.length))]),
      section('Resources',[['code','Code resource link'],['weights','Weights resource link'],['resource','Indexed resource links'],...available([['component_kind','Component'],['component_release','Release status'],['component_access','Release access'],['component_download','Verified download']],p=>p.components?.length)]),
      section('Evaluation',available([['evaluation_suite','Evaluation suite'],['evaluation_task','Evaluation task'],['evaluation_version','Benchmark version'],['evaluation_split','Evaluation split'],['comparison','Compared method']].filter(([key])=>fields[key].length),p=>p.evaluations?.length))
    ];
    $('#home-facets').innerHTML=facets.join('');
    $('#result-sort').innerHTML=fields.sort.map(s=>`<option value="${esc(s.value)}"${s.value==='stars'&&!papers.some(p=>query.starCount(p)!=null)||s.value==='upvotes'&&!papers.some(p=>p.hf_upvotes)?' disabled':''}>${esc(s.label)}</option>`).join('');
    const descriptions={arxiv:'Exact paper ID, e.g. 2612.06486. Paste an arXiv abstract, PDF or HTML link to match any version.',track:'generate | understand | related',cat:'Category IDs from the taxonomy',scope:'core | foundation | adjacent (peripheral scope; independent of direction)',dim:'dimension=value, e.g. feedback=training. Each dimension can also be a key.',collection:'Benchmark and infrastructure index IDs',month:'YYYY-MM | unknown',code:'yes | no (requires a code resource link)',data:'yes | no (requires a data resource link)',weights:'yes | no (requires a weights resource link)',public_data:'yes | no (confirmed public dataset metadata)',dataset_access:'Access of an individual dataset, or missing',dataset_purpose:'Declared purpose of that dataset',condition_signal:'Signal of one condition fact',condition_role:'Signal role within the same condition fact',condition_stage:'Stage of that condition fact',model_role:'Role of the bound model',training_access:'mixed | public_only | private_only (single stage, bound model; only requires complete disclosure)',training_method:'Method in that same stage',component_kind:'Kind of one released or planned component',component_access:'Access of that component',component_release:'released | not_released | planned | unknown | not_applicable',evaluation_suite:'Exact benchmark name in the reported evaluation',comparison:'Exact paper ID, DOI or arXiv ID in the same evaluation. Use label:Method for a verbatim method row.',delivery:'streaming | world_streaming | unknown',classic:'yes | no',resource:'available | not_found (includes projects, data and weights)',sort:'newest | oldest | title | stars | upvotes | dataset_count | path'};
    $('#syntax-reference').innerHTML=Object.entries(descriptions).map(([key,label])=>`<dt>${key}:</dt><dd>${esc(label)}</dd>`).join('');
    let suggestions={items:[]}, suggestionIndex=0, composing=false;
    const input=$('#search'), popup=$('#completions');
    function hideSuggestions() {popup.hidden=true;input.setAttribute('aria-expanded','false');input.removeAttribute('aria-activedescendant');}
    function showSuggestions() {
      suggestions=query.complete(input.value,input.selectionStart??input.value.length,taxonomy,papers);
      suggestionIndex=0;
      if(!suggestions.items.length)return hideSuggestions();
      popup.innerHTML=suggestions.items.map((item,i)=>`<div id="suggestion-${i}" role="option" aria-selected="${i===0}" data-suggestion="${i}"><code>${esc(item.text)}</code><span>${esc(item.label)}</span></div>`).join('');
      popup.hidden=false;input.setAttribute('aria-expanded','true');input.setAttribute('aria-activedescendant','suggestion-0');
    }
    function acceptSuggestion(index) {
      const item=suggestions.items[index];if(!item)return;
      const next=input.value.slice(0,suggestions.start)+item.text+(item.text.endsWith(':')?'':' ')+input.value.slice(suggestions.end).trimStart();
      const cursor=suggestions.start+item.text.length+(item.text.endsWith(':')?0:1);
      commitCommand(next);input.focus();input.setSelectionRange(cursor,cursor);
      if(item.text.endsWith(':'))showSuggestions();else hideSuggestions();
    }
    input.addEventListener('input',()=>{
      clearTimeout(commandTimer);
      if(composing)return;
      showSuggestions(); commandTimer=setTimeout(()=>commitCommand(input.value),150);
    });
    input.addEventListener('compositionstart',()=>{composing=true;clearTimeout(commandTimer);hideSuggestions();});
    input.addEventListener('compositionend',()=>{composing=false;showSuggestions();commandTimer=setTimeout(()=>commitCommand(input.value),150);});
    input.addEventListener('click',showSuggestions);
    input.addEventListener('focus',showSuggestions);
    input.addEventListener('blur',()=>{
      hideSuggestions();
      // Keep unchanged results in place so blur does not swallow a card click.
      if(!composing&&input.value!==commandText)commitCommand(input.value);
    });
    input.addEventListener('keydown',event=>{
      if(event.isComposing)return;
      if(!popup.hidden&&['ArrowDown','ArrowUp'].includes(event.key)) {
        event.preventDefault();suggestionIndex=(suggestionIndex+(event.key==='ArrowDown'?1:-1)+suggestions.items.length)%suggestions.items.length;
        popup.querySelectorAll('[role="option"]').forEach((option,i)=>option.setAttribute('aria-selected',String(i===suggestionIndex)));
        input.setAttribute('aria-activedescendant',`suggestion-${suggestionIndex}`);$(`#suggestion-${suggestionIndex}`).scrollIntoView({block:'nearest'});
      } else if(!popup.hidden&&['Enter','Tab'].includes(event.key)) {event.preventDefault();acceptSuggestion(suggestionIndex);}
      else if(event.key==='Enter') {event.preventDefault();commitCommand(input.value);hideSuggestions();}
    });
    popup.addEventListener('pointerdown',event=>{
      const option=event.target.closest('[data-suggestion]');if(!option)return;
      event.preventDefault();acceptSuggestion(Number(option.dataset.suggestion));
    });
    $('#search-clear').onclick=()=>{update({},true);input.focus();hideSuggestions();};
    function updateFacetCounts() {
      for(const select of document.querySelectorAll('#home-facets select')) {
        const key=select.dataset.facet, field=key==='cat'?'category':key==='resource'?'tag':key;
        for(const option of select.options) {
          const value=key==='track'?({generate:'generation',understand:'understanding',related:'adjacent'}[option.value]||option.value):option.value;
          const next={...parsedQuery,state:{...parsedQuery.state,[field]:value}};
          const count=query.filterPapers(papers,taxonomy,next,{path:state.path,view:state.view}).length;
          option.textContent=`${option.dataset.label||'Any / all'} (${count})`;
        }
      }
    }
    $('#filter-open').onclick=()=>{commitCommand(input.value);hideSuggestions();$('#filter-dialog').showModal();updateFacetCounts();};
    function download(content, name, type) {
      const url = URL.createObjectURL(new Blob([content], {type}));
      const link = document.createElement('a');
      link.href = url;
      link.download = name;
      link.click();
      setTimeout(()=>URL.revokeObjectURL(url), 1000);
    }
    $('#export-bib').onclick = event => {
      event.preventDefault();
      download(filtered().map(bibtex).join('\n\n')+'\n', 'papers.bib', 'application/x-bibtex');
    };
    $('#export-csv').onclick = event => {
      event.preventDefault();
      download(query.csv(filtered(),taxonomy), 'papers.csv', 'text/csv;charset=utf-8');
    };
    function exportJson(content,name) {
      download(JSON.stringify(content,null,2)+'\n',name,'application/json');
    }
    $('#export-json').onclick=()=>{$('#export-query').checked=false;$('#export-dialog').showModal();};
    $('#export-json-confirm').onclick=()=>{
      const records=filtered();
      const selection={count:records.length,sort:currentSort(),view:state.view==='matrix'?'table':state.view};
      if ($('#export-query').checked) {selection.query=commandText;selection.path=state.path;}
      exportJson({version:1,selection,missing:'Absent optional fields have not been collected.',papers:records},'papers.json');
      $('#export-dialog').close();
    };
    $('#save-search').onclick=()=>{
      const text=commandText+(parsedQuery.tokens.some(t=>t.field==='sort')?'':(commandText?' ':'')+'sort:'+currentSort());
      const url=new URL(location.href);
      url.search='';
      url.hash='';
      url.searchParams.set('q',text);
      url.searchParams.set('view',state.view==='matrix'?'table':state.view);
      if (state.path!=='all') url.searchParams.set('path',state.path);
      copy(url.href,'Search link copied.');
    };
    const drawDisplay=()=>{
      $('#display-fields').innerHTML=Object.entries(query.displayFields).map(([key,field])=>`<label><input type="checkbox" value="${esc(key)}"${hasField(key)?' checked':''}> ${esc(field.title)}</label>`).join('');
      $('#display-density').value=display.density;
    };
    function applyDisplay(config) {
      const validated=query.validateDisplay(config);
      display={...validated,...(validated.sort===undefined&&display.sort?{sort:display.sort}:{})};
      if (validated.sort!==undefined) {
        commandText=query.set(commandText,'sort',validated.sort,taxonomy,papers);
        if(validated.sort==='newest') commandText+=(commandText?' ':'')+'sort:newest';
      }
      state.view=validated.view==='table'?'matrix':'list';
      saveDisplay();
      commitCommand(commandText,true,false);
    }
    $('#view-preset').onchange=event=>{
      const preset=query.presets[event.target.value];
      if(preset) applyDisplay(preset);
      event.target.value='';
    };
    $('#display-open').onclick=()=>{drawDisplay();$('#display-status').textContent='';$('#display-dialog').showModal();};
    const readDisplay=()=>({...display,fields:[...document.querySelectorAll('#display-fields input:checked')].map(i=>i.value),density:$('#display-density').value});
    $('#display-done').onclick=()=>{
      applyDisplay({...readDisplay(),sort:undefined,view:state.view==='matrix'?'table':'list'});
      $('#display-dialog').close();
    };
    $('#display-reset').onclick=()=>{applyDisplay({...query.presets.reading,sort:'newest'});drawDisplay();$('#display-status').textContent='Default fields restored.';};
    $('#display-export').onclick=()=>exportJson(readDisplay(),'cwm-view.json');
    $('#display-import').onclick=()=>$('#display-file').click();
    $('#display-file').onchange=async event=>{
      const file=event.target.files[0];
      try {
        if(!file||file.size>32768)throw new Error('Invalid file');
        applyDisplay(JSON.parse(await file.text()));
        drawDisplay();
        $('#display-status').textContent='View loaded.';
      }catch{$('#display-status').textContent='Cannot load this view. Check the file, version and field names.';}
      event.target.value='';
    };
    const tips=[
      'Narrow papers by search, category or data.',
      'Choose a preset or Display to change fields.',
      'Export or load a view. Save search copies a query link.'
    ];
    let guideStep=0;
    function tour(index) {
      guideStep=index;
      $('#display-guide').hidden=index>=tips.length;
      $('#guide-tip').textContent=tips[index]||'';
      $('#guide-next').textContent=index===tips.length-1?'Done':'Next';
      if(index>=tips.length)try{localStorage.setItem('cwm-guide-v1','done');}catch{}
    }
    $('#tour-open').onclick=()=>tour(0);
    $('#guide-next').onclick=()=>tour(guideStep+1);
    $('#guide-skip').onclick=()=>tour(tips.length);
    try {if(!localStorage.getItem('cwm-guide-v1'))tour(0);} catch {tour(0);}
    $('#filter-done').onclick=()=>$('#filter-dialog').close();
    $('#syntax-open').onclick=()=>$('#syntax-dialog').showModal();
    $('#detail-dialog').addEventListener('close',()=>{
      const url=new URL(location.href);
      if(url.searchParams.has('paper')){url.searchParams.delete('paper');history.replaceState(history.state,'',url);}
    });
    $('#quick-category').addEventListener('change',event=>update({category:event.target.value,track:'all'}));
    $('#quick-year').addEventListener('change',event=>update({year:event.target.value}));
    $('#home-facets').addEventListener('change',event=>{if(event.target.matches('[data-facet]')) {update({[event.target.dataset.facet]:event.target.value});updateFacetCounts();}});
    $('#result-sort').addEventListener('change',event=>update({sort:event.target.value}));
    $('#compare-open').onclick=compare;
    $('#compare-clear').onclick=()=>{selected.clear();render();};
    $('#compare-differences').onchange=compare;
    $('#compare-hide-empty').onchange=compare;
    $('#compare-export').onclick=()=>{
      const items=[...selected].map(id=>byId.get(id));
      exportJson({version:1,fields:display.fields,papers:items.map(p=>({
        id:p.id,title:p.title,source:p.verification.source,
        fields:Object.fromEntries(display.fields.map(key=>[key,fieldValue(p,key)]))
      }))},'paper-comparison.json');
    };
    document.addEventListener('click',event=>{
      const b=event.target.closest('button');if(!b)return;
      if(b.hasAttribute('data-command')) {
        const field=b.dataset.command;const active=b.getAttribute('aria-pressed')==='true';
        update({...(field==='track'?{category:'all'}:{}),[field]:active?'all':b.dataset.value});hideSuggestions();
      }
      if(b.hasAttribute('data-signature')){update({[b.dataset.signature]:b.dataset.value});input.focus({preventScroll:true});hideSuggestions();}
      if(b.hasAttribute('data-view'))update({view:b.dataset.view});
      if(b.hasAttribute('data-home-remove'))update({[b.dataset.homeRemove]:defaults[b.dataset.homeRemove]});
      if(b.hasAttribute('data-reset'))update({},true);
      if(b.hasAttribute('data-detail'))detail(b.dataset.detail);
      if(b.hasAttribute('data-cite'))copy(bibtex(byId.get(b.dataset.cite)));
      if(b.hasAttribute('data-compare')) {
        const id=b.dataset.compare;
        if(selected.has(id))selected.delete(id);else if(selected.size<4)selected.add(id);else toast('Compare up to four records at a time.');
        // Keep the focused action in the DOM while updating selection and tray.
        document.querySelectorAll(`[data-compare="${id}"]`).forEach(button=>{
          button.setAttribute('aria-pressed',String(selected.has(id)));
          button.setAttribute('aria-label',`${selected.has(id)?'Remove':'Add'} ${byId.get(id).short_title} ${selected.has(id)?'from':'to'} comparison`);
          button.innerHTML=button.closest('.world-actions')?worldActionIcon('compare'):(selected.has(id)?'Selected':'+ Compare');
        });
        syncCompareTray();
      }
      if(b.classList.contains('close-dialog'))b.closest('dialog').close();
    });
    document.querySelectorAll('dialog').forEach(dialog=>dialog.addEventListener('click',event=>{
      if(event.target!==dialog)return;const rect=dialog.getBoundingClientRect();
      if(event.clientX<rect.left||event.clientX>rect.right||event.clientY<rect.top||event.clientY>rect.bottom)dialog.close();
    }));
    document.addEventListener('keydown',event=>{
      if(event.isComposing||document.querySelector('dialog[open]'))return;
      const editing=event.target.closest('input,textarea,select,[contenteditable="true"]');
      if((event.key==='/'&&!editing)||((event.ctrlKey||event.metaKey)&&event.key.toLowerCase()==='k')) {event.preventDefault();input.focus();}
      if(event.key==='Escape'&&(!editing||event.target===input)) {event.preventDefault();update({},true);hideSuggestions();input.focus();}
    });
    $('#month-nav').addEventListener('click',event=>{
      const link=event.target.closest('[data-month-link]');if(!link)return;event.preventDefault();
      jumpToGroup(link.getAttribute('href').slice(1));
    });
    window.addEventListener('scroll',()=>{if(!monthFrame)monthFrame=requestAnimationFrame(updateCommitLog);},{passive:true});
    new ResizeObserver(()=>{document.body.style.setProperty('--toolbar-height',`${$('.command-toolbar').offsetHeight}px`);updateCommitLog();}).observe($('.command-toolbar'));
    window.addEventListener('popstate',()=>{clearTimeout(commandTimer);hideSuggestions();loadState();syncCommandControls();render();if(location.hash.startsWith('#commit-'))requestAnimationFrame(()=>jumpToGroup(location.hash.slice(1)));});
    loadState();syncCommandControls();render();
    if(location.hash.startsWith('#commit-'))requestAnimationFrame(()=>jumpToGroup(location.hash.slice(1)));
    const paperId=new URLSearchParams(location.search).get('paper');if(paperId)detail(paperId);
  }
  initCommandHome();
})();
