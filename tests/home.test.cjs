const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const query = require('../site/app.js');
const load = name => JSON.parse(fs.readFileSync(path.join(__dirname,'../data',name),'utf8'));
const taxonomy = load('taxonomy.json');
const {papers} = JSON.parse(fs.readFileSync(path.join(__dirname,'../dist/papers.json'),'utf8'));
const parse = text => query.parse(text,taxonomy,papers);
const set = (text,key,value) => query.set(text,key,value,taxonomy,papers);

test('free text and quoted phrases stay separate from structured commands', () => {
  const result = parse('"physical world" Newton track:understand code:yes classic:yes sort:title');
  assert.deepEqual(result.terms,['physical world','Newton']);
  assert.equal(result.state.track,'understanding');
  assert.equal(result.state.code,'yes');
  assert.equal(result.state.classic,'yes');
  assert.equal(result.state.sort,'title');
  assert.deepEqual(result.errors,[]);
});

test('arXiv identifiers and versioned links act as one removable exact filter', () => {
  for (const input of ['2612.06486','arXiv:2612.06486v2','https://arxiv.org/abs/2612.06486',
    'https://arxiv.org/pdf/2612.06486v3.pdf#page=2','https://arxiv.org/html/2612.06486v1?ref=home']) {
    const text = `memory ${input} code:yes`;
    const {state, terms, errors} = parse(text);
    assert.deepEqual(errors,[],input);
    assert.equal(state.arxiv,'2612.06486');
    assert.equal(state.code,'yes');
    assert.deepEqual(terms,['memory']);
    assert.equal(set(text,'arxiv','all'),'memory code:yes');
  }
  assert.equal(parse('0704.0001v1').state.arxiv,'0704.0001');
  assert.equal(parse('2612.06486 arxiv:2612.02942').state.arxiv,'2612.02942');
  assert.equal(parse('arxiv').state.arxiv,'all');
  for (const bad of ['arxiv:','arxiv:2612.06486x','https://example.com/abs/2612.06486']) {
    assert.equal(parse(bad).errors.length,1,bad);
  }
});

test('all taxonomy categories, scopes, collections, months and dimension values are queryable', () => {
  for (const c of taxonomy.categories) assert.equal(parse(`cat:${c.id}`).state.category,c.id);
  for (const key of Object.keys(taxonomy.scopes)) assert.equal(parse(`scope:${key}`).state.scope,key);
  for (const c of [...taxonomy.collection_sections,...taxonomy.collections]) assert.equal(parse(`collection:${c.id}`).state.collection,c.id);
  for (const d of taxonomy.dimensions) {
    for (const v of Object.keys(d.values)) {
      for (const text of [`dim:${d.id}=${v}`,`dim:${d.id}:${v}`,`${d.id}:${v}`]) {
        assert.equal(parse(text).state[d.id],v,text);
        assert.deepEqual(parse(text).errors,[]);
      }
    }
  }
  assert.equal(parse('month:unknown').state.month,'unknown');
  assert.equal(parse('code:no classic:no resource:not_found').state.tag,'not_found');
});

test('commands on different dimensions intersect; a repeated field uses its final value', () => {
  const result = parse('track:generate track:understand dim:feedback=training dim:delivery=streaming');
  assert.equal(result.state.track,'understanding');
  assert.equal(result.state.feedback,'training');
  assert.equal(result.state.delivery,'streaming');
  assert.equal(parse('track:related').state.track,'adjacent');
  assert.equal(parse('track:generation').state.track,'generation');
});

test('invalid/incomplete commands produce actionable errors, not silently broad results', () => {
  for (const text of ['track:','track:bad','cat:fake','dim:feedback=bad','unknown:foo','month:1900-99','sort:bad','classic:maybe']) {
    assert.equal(parse(text).errors.length,1,text);
  }
});

test('setting a field preserves quoted text, removes old aliases, and repairs incomplete fields', () => {
  const input = '"physical  world" category:g_rendering code:yes';
  assert.equal(set(input,'cat','u_reasoning'),'"physical  world" code:yes cat:u_reasoning');
  assert.equal(set('track:understand track:generate code:yes','track','all'),'code:yes');
  assert.equal(set('physics track:','track','generate'),'physics track:generate');
  assert.equal(set('dim:feedback=training feedback:visual','feedback','execution'),'dim:feedback=execution');
  assert.equal(set('sort:oldest code:no','sort','newest'),'code:no');
});

test('completions replace the token at the caret without swallowing later commands', () => {
  const text = 'physics track:und code:yes';
  const result = query.complete(text,17,taxonomy,papers);
  assert.equal(result.start,8);
  assert.equal(result.end,17);
  assert.deepEqual(result.items.map(i=>i.text),['track:understand']);
  const dims = query.complete('dim:feedback=',13,taxonomy,papers);
  assert.ok(dims.items.length > 1);
  assert.ok(dims.items.every(i=>i.text.startsWith('dim:feedback=')));
  assert.ok(query.complete('coll',4,taxonomy,papers).items.some(i=>i.text==='collection:'));
});

test('legacy URLs migrate to the same query grammar and shareable q URLs roundtrip', () => {
  const params = new URLSearchParams('q=physics&track=understanding&category=u_reasoning&tag=classic&delivery=streaming&sort=oldest');
  const text = query.fromParams(params,taxonomy,papers);
  const state = parse(text).state;
  assert.equal(state.q,'physics');
  assert.equal(state.track,'understanding');
  assert.equal(state.category,'u_reasoning');
  assert.equal(state.classic,'yes');
  assert.equal(state.delivery,'streaming');
  assert.equal(state.sort,'oldest');
  const roundtrip = query.fromParams(new URLSearchParams({q:text}),taxonomy,papers);
  assert.equal(roundtrip,text);
  assert.equal(parse(query.fromParams(new URLSearchParams('tag=not_found'),taxonomy,papers)).state.tag,'not_found');
});

test('data and weights use the same query grammar and completions as code', () => {
  for (const field of ['data','weights']) {
    for (const value of ['yes','no']) {
      assert.equal(parse(field+':'+value).state[field],value);
      assert.equal(set('code:yes',field,value),'code:yes '+field+':'+value);
    }
    assert.ok(query.complete(field+':',field.length+1,taxonomy,papers).items.length===2);
    assert.equal(parse(field+':maybe').errors.length,1);
  }
});

test('exports preserve citations and CSV escaping and benchmark protocols', () => {
  const p = papers.find(p=>p.id==='code2worlds-2');
  const bib = query.bibtex(p);
  assert.ok(bib.includes('@misc{code2worlds2,'));
  assert.ok(bib.includes('url = {https://'));
  assert.ok(!query.bibtex(papers.find(p=>p.id==='streaming-cwm')).includes('year ='));
  const csv = query.csv([{...p,title:'=SUM(1,2)',summary:'a "quote"'}],taxonomy);
  assert.ok(csv.includes('"\'=SUM(1,2)"'));
  assert.ok(csv.includes('"a ""quote"""'));
  assert.ok(csv.includes('SimCode4D'));
  assert.ok(csv.includes('benchmark_protocols'));
  assert.deepEqual(query.cardResources({resources:['project','weights','data','code','paper'].map(kind=>({kind}))}).map(r=>r.kind),['paper','code','data','weights','project']);
});

test('phase 2 optional filters and old delivery/category links remain queryable', () => {
  assert.equal(parse('public_data:yes sort:stars').state.public_data,'yes');
  assert.equal(parse('public_data:yes sort:stars').state.sort,'stars');
  assert.equal(parse('dim:delivery=streaming').state.delivery,'streaming');
  assert.equal(parse('cat:a_streaming').state.collection,'d_streaming');
  assert.equal(query.starCount({github_stars:[{stars:0},{stars:42}]}),42);
  assert.equal(query.starCount({}),null);
  const h3=papers.find(p=>p.id==='h3-streaming-vae');
  assert.deepEqual(query.deliveryModes(h3),['streaming']);
  assert.equal(query.publicData(papers.find(p=>p.id==='3dcodeverse')),true);
  assert.equal(query.publicData(papers.find(p=>p.id==='worldrender')),true);
  assert.equal(query.publicData({datasets:[{access:'partial'},{access:'unknown'}]}),false);
});


test('prototype names in query input return a normal validation error', () => {
  for (const text of ['constructor:yes','__proto__:yes','toString:no']) {
    assert.equal(parse(text).errors.length,1);
    assert.deepEqual(query.complete(text,text.length,taxonomy,papers).items,[]);
  }
});

test('display settings are versioned, bounded and independent of filters', () => {
  const config=query.validateDisplay({version:1,view:'table',fields:['scale','data','scale'],sort:'size'});
  assert.deepEqual(config,{version:1,view:'table',fields:['scale','data'],density:'comfortable',sort:'dataset_count'});
  for(const bad of [
    null,{version:2,view:'list',fields:[]},
    {version:1,view:'table',fields:['__proto__']},
    {version:1,view:'list',fields:'summary'},
    {version:1,view:'list',fields:['summary'],sort:'constructor'},
    {version:1,view:'list',fields:['summary'],density:'invalid'}
  ]) assert.throws(()=>query.validateDisplay(bad));
});

test('shared query engine preserves old filters and handles explicit multi-value any/all', () => {
  const matched=query.search(papers,taxonomy,'track:generate,understand code:yes');
  assert.deepEqual(new Set(matched.map(p=>p.id)),new Set(papers.filter(p=>
    ['generation','understanding'].includes(p.track)&&p.resources.some(r=>r.kind==='code')).map(p=>p.id)));
  const d=taxonomy.dimensions.find(d=>d.id==='evaluation'), values=Object.keys(d.values).slice(0,2);
  assert.deepEqual(new Set(query.search(papers,taxonomy,'dim:evaluation='+values.join('+')).map(p=>p.id)),
    new Set(papers.filter(p=>values.every(v=>p.dimensions.evaluation.includes(v))).map(p=>p.id)));
  assert.deepEqual(query.search(papers,taxonomy,'track:unknown'),[]);
});

test('association filters bind conditions, training, release and evaluation facts', () => {
  const source=papers[0], reference=papers[1];
  const mixed={
    ...source,id:'synthetic-mixed',
    models:[{id:'renderer',role:'renderer'},{id:'teacher',role:'teacher'}],
    datasets:[{id:'private',name:'A',access:'private',purpose:['training'],releases:[{subset:'evaluation',applicable:true,released:true,access:'public'}]},
      {id:'public',name:'B',access:'public',purpose:['training']}],
    conditioning:[{target:'renderer',signal:'depth',role:'input',stages:['inference']},{target:'teacher',signal:'rgb',role:'target',stages:['training']}],
    training:{stages:[{id:'adapt',model:'renderer',data_disclosure:'complete',methods:['step_distillation'],data:[{dataset:'private'},{dataset:'public'}]}]},
    components:[{id:'infer',kind:'inference',release:{applicable:true,released:true,access:'public'}},{id:'train',kind:'finetuning',release:{applicable:true,released:false}}],
    evaluations:[{suite:'World benchmark',comparisons:[{label:'Prior method (large)',reference:{arxiv:reference.arxiv}}]},
      {suite:'Other benchmark',comparisons:[{label:'Other method'}]}]
  };
  const split={...mixed,id:'synthetic-split',conditioning:[
    {target:'renderer',signal:'depth',role:'target',stages:['training']},
    {target:'teacher',signal:'rgb',role:'input',stages:['inference']}],
    training:{stages:[
      {id:'a',model:'renderer',methods:['distillation'],data:[{dataset:'private'}]},
      {id:'b',model:'teacher',methods:['distillation'],data:[{dataset:'public'}]}
    ]},
    components:[{id:'infer',kind:'inference',release:{applicable:true,released:false}},
      {id:'train',kind:'finetuning',release:{applicable:true,released:true,access:'public'}}],
    evaluations:[{suite:'World benchmark',comparisons:[{label:'Other method'}]},
      {suite:'Other benchmark',comparisons:[{label:'Prior method (large)',reference:{arxiv:reference.arxiv}}]}]
  };
  const fixture=[mixed,split,reference];
  const run=text=>query.search(fixture,taxonomy,text).map(p=>p.id);
  for(const text of [
    'condition_signal:depth condition_role:input condition_stage:inference',
    'model_role:renderer condition_signal:depth condition_stage:inference training_access:mixed',
    'training_access:mixed training_method:distillation',
    'training_access:mixed training_method:step_distillation',
    'component_kind:inference component_access:public',
    'evaluation_suite:"World benchmark" comparison:"Prior method (large)"',
    'evaluation_suite:"World benchmark" comparison:'+reference.id
  ]) assert.deepEqual(run(text),[mixed.id],text);
  for(const text of [
    'condition_signal:depth model_role:teacher',
    'condition_signal:depth condition_stage:inference model_role:teacher',
    'training_access:public_only',
    'dataset_access:missing dataset_purpose:training',
    'component_kind:inference component_release:unknown',
    'evaluation_suite:"World benchmark" comparison:nonexistent'
  ]) assert.deepEqual(run(text),[],text);
  const stage={data_disclosure:'complete',data:[{dataset:'private',subset:'evaluation'}]};
  assert.equal(query.stageAccess(stage,mixed.datasets),'public_only');
  assert.equal(query.stageAccess({...stage,data_disclosure:'partial'},mixed.datasets),undefined);
});

test('star sorting prefers official code and excludes explicitly nonofficial repositories', () => {
  const rows=[{repository:'org/official',role:'official',stars:5},
    {repository:'org/upstream',role:'upstream',stars:100},{repository:'org/other',role:'unknown',stars:40}];
  assert.equal(query.starCount({github_stars:rows}),5);
  assert.equal(query.starCount({github_star_basis:'official',github_stars:rows.slice(1)}),null);
  assert.equal(query.starCount({github_stars:rows.slice(1)}),40);
  assert.equal(query.starCount({github_stars:rows.slice(1,2)}),null);
});

test('release and world predicates respect subset, model, source and task boundaries', () => {
  const base=papers[0], reference={...papers[1],doi:'10.1234/root',publication:{doi:'10.1234/version'}};
  const evidence={source:'https://example.org',location:'Table 2',checked:'2026-12-19'};
  const dataResource={id:'published-data',kind:'data',url:'https://example.com/data',role:'official',reachability:'reachable',checked:'2026-12-19'};
  const codeResource={id:'published-code',kind:'code',url:'https://example.com/code',role:'official',reachability:'reachable',checked:'2026-12-19'};
  const common={
    ...base,resources:[...base.resources,dataResource,codeResource],
    models:[{id:'renderer',role:'renderer'},{id:'teacher',role:'teacher'}],
    tasks:['rule_induction'],
    evaluations:[{task:'A task',evidence,comparisons:[{label:'Quoted baseline',reference:{doi:reference.publication.doi}}]}],
    conditioning:[{target:'renderer',signal:'depth',role:'input',stages:['inference'],required:true}]
  };
  const good={...common,id:'synthetic-good',datasets:[
    {id:'corpus',name:'Corpus',purpose:['training'],access:'private',releases:[
      {subset:'training prepared',purpose:['training'],released:true,access:'public',coverage:'partial',resource:dataResource.id}
    ]}
  ],components:[{id:'infer',model:'renderer',kind:'inference',release:{released:true,access:'public',resource:codeResource.id}}],
  worlds:[{id:'world',dynamics:['script'],interaction:['closed_loop']}]};
  const bad={...common,id:'synthetic-bad',datasets:[
    {id:'corpus',name:'Corpus',purpose:['training'],access:'private',releases:[
      {subset:'evaluation',purpose:['evaluation'],released:true,access:'public',coverage:'partial',resource:dataResource.id},
      {subset:'training prepared',purpose:['training'],released:false}
    ]}
  ],components:[{id:'infer',model:'teacher',kind:'inference',release:{released:true,access:'public',resource:codeResource.id}}],
  conditioning:[{target:'renderer',signal:'depth',role:'input',stages:['inference']}],
  worlds:[{id:'world1',dynamics:['script'],interaction:['offline']},{id:'world2',dynamics:['learned'],interaction:['closed_loop']}]};
  const fixture=[good,bad,reference];
  const run=text=>query.search(fixture,taxonomy,text).map(p=>p.id);
  for (const text of [
    'dataset_purpose:training dataset_release_access:public dataset_release_coverage:partial',
    'dataset_purpose:training dataset_download:public component_kind:inference component_download:public',
    'model_role:renderer component_kind:inference component_access:public',
    'condition_signal:depth condition_required:yes',
    'world_dynamics:script world_interaction:closed_loop'
  ]) assert.deepEqual(run(text),[good.id],text);
  assert.deepEqual(run('condition_signal:depth condition_required:no'),[]);
  assert.deepEqual(run('condition_signal:depth condition_required:unknown'),[]);
  assert.deepEqual(run('evaluation_suite:test comparison:'+reference.id),[]);
  assert.deepEqual(new Set(run('comparison:10.1234/root')),new Set([good.id,bad.id]));
  assert.deepEqual(new Set(run('comparison:https://doi.org/10.1234/version')),new Set([good.id,bad.id]));
  assert.deepEqual(new Set(run('task:rule_induction')),new Set([good.id,bad.id]));
  assert.equal(query.datasetRows(good).filter(d=>d.url===dataResource.url).length,0);
  assert.equal(query.datasetRows(good).filter(d=>d.id==='corpus').length,1);
  const unknown={...good,resources:good.resources.map(r=>r.id===dataResource.id?{...r,reachability:'unknown'}:r)};
  assert.deepEqual(query.search([unknown],taxonomy,'dataset_download:public'),[]);
});

test('known work IDs require comparison reference identity, with explicit label lookup', () => {
  const target={...papers[0],id:'solarrenderer',arxiv:'2610.28630'};
  const nameOnly={...papers[1],id:'name-only',evaluations:[{comparisons:[{label:'SolarRenderer'}]}]};
  const referenced={...papers[2],id:'referenced',evaluations:[{comparisons:[{label:'SolarRenderer (base)',reference:{arxiv:target.arxiv}}]}]};
  const fixture=[target,nameOnly,referenced];
  const run=text=>query.search(fixture,taxonomy,text).map(p=>p.id);
  assert.deepEqual(run('comparison:solarrenderer'),['referenced']);
  assert.deepEqual(run('comparison:2610.28630'),['referenced']);
  assert.deepEqual(run('comparison:label:SolarRenderer'),['name-only']);
  assert.deepEqual(run('comparison:"label:SolarRenderer (base)"'),['referenced']);
});

test('legacy public data combined with structured dataset filters shares one dataset across views', () => {
  const base=papers[0];
  const split={...base,id:'split-usage',datasets:[
    {id:'eval',name:'Evaluation public',access:'public',purpose:['evaluation']},
    {id:'training',name:'Training private',access:'private',purpose:['training']}
  ]};
  const combined={...base,id:'public-training',datasets:[
    {id:'training',name:'Training public',access:'public',purpose:['training']}
  ]};
  const fixture=[split,combined];
  const command='public_data:yes dataset_purpose:training';
  for(const view of ['list','table','datasets']) assert.deepEqual(query.search(fixture,taxonomy,command,{view}).map(p=>p.id),[combined.id]);
  assert.equal(query.search(fixture,taxonomy,'public_data:yes').length,2);
});

test('training filters use the access of the actual referenced subset', () => {
  const base=papers[0];
  const paper={...base,id:'subset-use',models:[{id:'renderer',role:'renderer'}],datasets:[
    {id:'private',name:'Parent',access:'private',purpose:['training'],releases:[
      {subset:'Training subset',purpose:['training'],released:true,access:'public'}
    ]}
  ],training:{stages:[{id:'adapt',model:'renderer',methods:['distillation'],data:[{dataset:'private',subset:'Training subset'}]}]}};
  assert.deepEqual(query.search([paper],taxonomy,'training_method:distillation dataset_access:private'),[]);
  assert.deepEqual(query.search([paper],taxonomy,'training_method:distillation dataset_access:public').map(p=>p.id),[paper.id]);
  assert.deepEqual(query.search([paper],taxonomy,'training_method:distillation dataset_access:public',{view:'datasets'}).map(p=>p.id),[paper.id]);
});

test('legacy explicit newest overrides curated path order', () => {
  const readingPath=taxonomy.reading_paths.find(path=>path.papers.length>1);
  const explicit=query.fromParams(new URLSearchParams({path:readingPath.id,sort:'newest'}),taxonomy,papers);
  assert.equal(explicit,'sort:newest');
  const records=query.search(papers,taxonomy,explicit,{path:readingPath.id});
  assert.deepEqual(records.map(p=>p.id),query.sortPapers(papers.filter(p=>readingPath.papers.includes(p.id)),'newest').map(p=>p.id));
  assert.deepEqual(query.search(papers,taxonomy,'',{path:readingPath.id}).map(p=>p.id),readingPath.papers);
});

test('component download may use compatible directly referenced resource, with documented reachability', () => {
  const base=papers[0];
  const paper={...base,resources:[{id:'repo',kind:'code',role:'official',reachability:'reachable',checked:'2026-12-19'}],
    components:[{id:'inference',kind:'inference',resource:'repo',release:{released:true,access:'public'}}]};
  assert.equal(query.search([paper],taxonomy,'component_kind:inference component_download:public').length,1);
  assert.equal(query.search([{...paper,resources:[{...paper.resources[0],kind:'project'}]}],taxonomy,'component_kind:inference component_download:public').length,0);
});
