const {test} = require('node:test');
const assert = require('node:assert/strict');
const {spawnSync} = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const query = require('../site/query.js');
const queryExports = require('../site/query-export.js');
const searchUI = require('../site/search-ui.js');
const load = name => JSON.parse(fs.readFileSync(path.join(__dirname,'../dist',name),'utf8'));
const vocabularies = load('vocabularies.json');
const {papers,curation} = JSON.parse(fs.readFileSync(path.join(__dirname,'../dist/papers.json'),'utf8'));
const parse = text => query.parse(text,vocabularies,papers,curation);
const set = (text,key,value) => query.set(text,key,value,vocabularies,papers,{curation});

test('free text and quoted phrases stay separate from structured commands', () => {
  const result = parse('"physical world" Newton scope:core code:yes weights:yes sort:title');
  assert.deepEqual(result.terms,['physical world','Newton']);
  assert.equal(result.state.scope,'core');
  assert.equal(result.state.code,'yes');
  assert.equal(result.state.weights,'yes');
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
  assert.equal(parse('2612.06486 arxiv:2612.02942').errors.length,1);
  assert.equal(parse('arxiv').state.arxiv,'all');
  for (const bad of ['arxiv:','arxiv:2612.06486x','https://example.com/abs/2612.06486']) {
    assert.equal(parse(bad).errors.length,1,bad);
  }
});

test('all curation nodes, scopes, months and dimension values are queryable', () => {
  for (const n of query.nodeEntries(curation)) assert.equal(parse(`node:${n.id}`).state.node,n.id);
  for (const key of Object.keys(vocabularies.scopes)) assert.equal(parse(`scope:${key}`).state.scope,key);
  for (const d of vocabularies.dimensions) {
    for (const v of Object.keys(d.values)) {
      for (const text of [`dim:${d.id}=${v}`,`${d.id}:${v}`]) {
        assert.equal(parse(text).state[d.id],v,text);
        assert.deepEqual(parse(text).errors,[]);
      }
    }
  }
  assert.equal(parse('month:unknown').state.month,'unknown');
  assert.equal(parse('code:no weights:no resource:not_found').state.tag,'not_found');
});

test('commands on different dimensions intersect; repeated fields fail closed', () => {
  const result = parse('scope:core scope:foundation dim:feedback=training delivery:streaming');
  assert.equal(result.errors.length,1);
  assert.equal(result.state.feedback,'training');
  assert.equal(result.state.delivery,'streaming');
  assert.deepEqual(query.filterPapers(papers,vocabularies,result),[]);

});

test('invalid/incomplete commands produce actionable errors, not silently broad results', () => {
  for (const text of ['track:','track:bad','cat:fake','dim:feedback=bad','unknown:foo','month:1900-99','sort:bad','classic:maybe']) {
    assert.equal(parse(text).errors.length,1,text);
  }
});

test('setting a field preserves quoted text, replaces repeated fields, and repairs incomplete fields', () => {
  const input = '"physical  world" scope:core code:yes';
  assert.equal(set(input,'scope','foundation'),'"physical  world" code:yes scope:foundation');
  assert.equal(set('scope:core scope:foundation code:yes','scope','all'),'code:yes');
  assert.equal(set('physics scope:','scope','core'),'physics scope:core');
  assert.equal(set('dim:feedback=training feedback:visual','feedback','execution'),'dim:feedback=execution');
  assert.equal(set('sort:oldest code:no','sort','newest'),'code:no');
});

test('completions replace the token at the caret without swallowing later commands', () => {
  const text = 'physics scope:cor code:yes';
  const result = searchUI.complete(text,17,vocabularies,papers);
  assert.equal(result.start,8);
  assert.equal(result.end,17);
  assert.deepEqual(result.items.map(i=>i.text),['scope:core']);
  const dims = searchUI.complete('dim:feedback=',13,vocabularies,papers);
  assert.ok(dims.items.length > 1);
  assert.ok(dims.items.every(i=>i.text.startsWith('dim:feedback=')));
  assert.ok(searchUI.complete('scop',4,vocabularies,papers).items.some(i=>i.text==='scope:'));
});

test('URL filters and shareable q URLs roundtrip', () => {
  const params = new URLSearchParams('q=physics&scope=core&weights=yes&delivery=streaming&sort=oldest');
  const text = searchUI.fromParams(params,vocabularies,papers);
  const state = parse(text).state;
  assert.equal(state.q,'physics');
  assert.equal(state.scope,'core');
  assert.equal(state.weights,'yes');
  assert.equal(state.delivery,'streaming');
  assert.equal(state.sort,'oldest');
  const roundtrip = searchUI.fromParams(new URLSearchParams({q:text}),vocabularies,papers);
  assert.equal(roundtrip,text);
  assert.equal(parse(searchUI.fromParams(new URLSearchParams('resource=not_found'),vocabularies,papers)).state.tag,'not_found');
});

test('data and weights use the same query grammar and completions as code', () => {
  for (const field of ['data','weights']) {
    for (const value of ['yes','no']) {
      assert.equal(parse(field+':'+value).state[field],value);
      assert.equal(set('code:yes',field,value),'code:yes '+field+':'+value);
    }
    assert.ok(searchUI.complete(field+':',field.length+1,vocabularies,papers).items.length===2);
    assert.equal(parse(field+':maybe').errors.length,1);
  }
});

test('exports preserve citations and CSV escaping and benchmark protocols', () => {
  const p = papers.find(p=>p.id==='code2worlds-2');
  const bib = queryExports.bibtex(p);
  assert.ok(bib.includes('@misc{code2worlds2,'));
  assert.ok(bib.includes('url = {https://'));
  const report = papers.find(p=>p.id==='code-video-model');
  assert.match(queryExports.bibtex(report),/url = \{https:\/\/code-video-model.github.io\/tech_report.pdf\}/);
  const doi={...p,publications:[{type:'journal',doi:'10.1234/report_part'}]};
  assert.match(queryExports.bibtex(doi),/doi = \{10\.1234\/report_part\}/);
  assert.match(queryExports.bibtex(doi),/url = \{https:\/\/doi.org\/10.1234\/report_part\}/);
  assert.ok(!queryExports.bibtex(papers.find(p=>p.id==='streaming-cwm')).includes('year ='));
  const csv = queryExports.csv([{...p,title:'=SUM(1,2)',summary:'a "quote"'}],vocabularies);
  assert.ok(csv.includes('"\'=SUM(1,2)"'));
  assert.ok(csv.includes('"a ""quote"""'));
  assert.ok(csv.includes('SimCode4D'));
  assert.ok(csv.includes('benchmark_protocols'));
  assert.ok(csv.split('\r\n')[0].endsWith(',record'));
  assert.ok(csv.includes('""verification"":'));
  assert.deepEqual(queryExports.cardResources({resources:['project','weights','data','code','paper'].map(kind=>({kind}))}).map(r=>r.kind),['paper','code','data','weights','project']);
});

test('delivery and public-data filters use reviewed facts and reject retired category IDs', () => {
  assert.equal(parse('public_data:yes sort:stars').state.public_data,'yes');
  assert.equal(parse('public_data:yes sort:stars').state.sort,'stars');
  assert.equal(parse('delivery:streaming').state.delivery,'streaming');
  assert.equal(parse('collection:d_streaming').errors.length,1);
  for(const text of ['cat:a_streaming','scope:peripheral','dim:delivery=streaming','dim:feedback:training','category:g_rendering','track:generate','track:understand','track:related','delivery:world_streaming']) assert.equal(parse(text).errors.length,1);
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
    assert.deepEqual(searchUI.complete(text,text.length,vocabularies,papers).items,[]);
  }
});

test('display settings are bounded and independent of filters', () => {
  const config=searchUI.validateDisplay({view:'table',fields:['scale','data','scale'],sort:'dataset_count'});
  assert.deepEqual(config,{view:'table',fields:['scale','data'],density:'comfortable',sort:'dataset_count'});
  for(const bad of [
    null,{unknown:'field',view:'list',fields:[]},
    {view:'list',fields:['summary'],sort:'size'},
    {view:'table',fields:['__proto__']},
    {view:'list',fields:'summary'},
    {view:'list',fields:['summary'],sort:'constructor'},
    {view:'list',fields:['summary'],density:'invalid'}
  ]) assert.throws(()=>searchUI.validateDisplay(bad));
});

test('shared query engine handles explicit multi-value any/all', () => {
  const matched=query.search(papers,vocabularies,'scope:core,foundation code:yes');
  assert.deepEqual(new Set(matched.map(p=>p.id)),new Set(papers.filter(p=>
    ['core','foundation'].includes(p.scope)&&(p.resources||[]).some(r=>r.kind==='code')).map(p=>p.id)));
  const d=vocabularies.dimensions.find(d=>d.id==='evaluation'), values=Object.keys(d.values).slice(0,2);
  assert.deepEqual(new Set(query.search(papers,vocabularies,'dim:evaluation='+values.join('+')).map(p=>p.id)),
    new Set(papers.filter(p=>values.every(v=>p.dimensions?.evaluation?.includes(v))).map(p=>p.id)));
  assert.deepEqual(query.search(papers,vocabularies,'track:unknown'),[]);
});

test('association filters bind conditions, training, release and evaluation facts', () => {
  const source=papers[0], reference=papers.find(p=>p.id!==source.id && query.identity.paperKeys(p).some(key=>key.startsWith('arxiv:')));
  const referenceArxiv=query.identity.paperKeys(reference).find(key=>key.startsWith('arxiv:')).slice(6);
  const mixed={
    ...source,id:'synthetic-mixed',
    models:[{id:'renderer',role:'renderer'},{id:'teacher',role:'teacher'}],
    datasets:[{id:'private',name:'A',access:'private',purpose:['training'],releases:[{subset:'evaluation',applicable:true,released:true,access:'public'}]},
      {id:'public',name:'B',access:'public',purpose:['training']}],
    conditioning:[{target:'renderer',signal:'depth',role:'input',stages:['inference']},{target:'teacher',signal:'rgb',role:'target',stages:['training']}],
    training:{stages:[{id:'adapt',model:'renderer',data_disclosure:'complete',methods:['step_distillation'],data:[{dataset:'private'},{dataset:'public'}]}]},
    components:[{id:'infer',kind:'inference',release:{applicable:true,released:true,access:'public'}},{id:'train',kind:'finetuning',release:{applicable:true,released:false}}],
    evaluations:[{suite:'World benchmark',comparisons:[{label:'Prior method (large)',reference:{arxiv:referenceArxiv}}]},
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
      {suite:'Other benchmark',comparisons:[{label:'Prior method (large)',reference:{arxiv:referenceArxiv}}]}]
  };
  const fixture=[mixed,split,reference];
  const run=text=>query.search(fixture,vocabularies,text).map(p=>p.id);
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
  const base=papers[0], reference={...papers[1],identifiers:{doi:['10.1234/root']},publications:[{type:'conference',doi:'10.1234/version'}]};
  const evidence={source:'https://example.org',location:'Table 2',checked:'2026-12-19'};
  const dataResource={id:'published-data',kind:'data',url:'https://example.com/data',role:'official',reachability:'reachable',checked:'2026-12-19'};
  const codeResource={id:'published-code',kind:'code',url:'https://example.com/code',role:'official',reachability:'reachable',checked:'2026-12-19'};
  const common={
    ...base,resources:[...(base.resources||[]),dataResource,codeResource],
    models:[{id:'renderer',role:'renderer'},{id:'teacher',role:'teacher'}],
    tasks:['rule_induction'],
    evaluations:[{task:'A task',evidence,comparisons:[{label:'Quoted baseline',reference:{doi:reference.publications[0].doi}}]}],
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
  const run=text=>query.search(fixture,vocabularies,text).map(p=>p.id);
  for (const text of [
    'dataset_purpose:training dataset_release_access:public dataset_release_coverage:partial',
    'dataset_release_access:public dataset_release_purpose:training',
    'dataset_purpose:training dataset_download:public component_kind:inference component_download:public',
    'model_role:renderer component_kind:inference component_access:public',
    'condition_signal:depth condition_required:yes',
    'world_dynamics:script world_interaction:closed_loop'
  ]) assert.deepEqual(run(text),[good.id],text);
  assert.deepEqual(run('dataset_access:public dataset_purpose:training'),[]);
  assert.equal(query.publicData(good),false);
  assert.deepEqual(run('condition_signal:depth condition_required:no'),[]);
  assert.deepEqual(run('condition_signal:depth condition_required:unknown'),[]);
  assert.deepEqual(run('evaluation_suite:test comparison:'+reference.id),[]);
  assert.deepEqual(new Set(run('comparison:10.1234/root')),new Set([good.id,bad.id]));
  assert.deepEqual(new Set(run('comparison:https://doi.org/10.1234/version')),new Set([good.id,bad.id]));
  assert.deepEqual(new Set(run('task:rule_induction')),new Set([good.id,bad.id]));
  assert.equal(query.datasetRows(good).filter(d=>d.indexed_resource&&d.resource===dataResource.id).length,0);
  assert.equal(query.datasetRows(good).filter(d=>d.id==='corpus').length,1);
  const unknown={...good,resources:good.resources.map(r=>r.id===dataResource.id?{...r,reachability:'unknown'}:r)};
  assert.deepEqual(query.search([unknown],vocabularies,'dataset_download:public'),[]);
  const wrongKind={...good,resources:good.resources.map(r=>r.id===dataResource.id?{...r,kind:'code'}:r)};
  assert.deepEqual(query.search([wrongKind],vocabularies,'dataset_download:public'),[]);
});

test('known work IDs require comparison reference identity, with explicit label lookup', () => {
  const target={...papers[0],id:'solarrenderer',publications:[{type:'preprint',arxiv:'2610.28630'}]};
  const nameOnly={...papers[1],id:'name-only',evaluations:[{comparisons:[{label:'SolarRenderer'}]}]};
  const referenced={...papers[2],id:'referenced',evaluations:[{comparisons:[{label:'SolarRenderer (base)',reference:{arxiv:target.publications[0].arxiv}}]}]};
  const fixture=[target,nameOnly,referenced];
  const run=text=>query.search(fixture,vocabularies,text).map(p=>p.id);
  assert.deepEqual(run('comparison:solarrenderer'),['referenced']);
  assert.deepEqual(run('comparison:2610.28630'),['referenced']);
  assert.deepEqual(run('comparison:label:SolarRenderer'),['name-only']);
  assert.deepEqual(run('comparison:"label:SolarRenderer (base)"'),['referenced']);
});

test('Public data combined with structured dataset filters shares one dataset across views', () => {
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
  for(const entity of ['papers','datasets']) assert.deepEqual(query.search(fixture,vocabularies,command,{entity}).map(p=>p.id),[combined.id]);
  assert.equal(query.search(fixture,vocabularies,'public_data:yes').length,2);
});

test('training filters use the access of the actual referenced subset', () => {
  const base=papers[0];
  const paper={...base,id:'subset-use',models:[{id:'renderer',role:'renderer'}],datasets:[
    {id:'private',name:'Parent',access:'private',purpose:['training'],releases:[
      {subset:'Training subset',purpose:['training'],released:true,access:'public'}
    ]}
  ],training:{stages:[{id:'adapt',model:'renderer',methods:['distillation'],data:[{dataset:'private',subset:'Training subset'}]}]}};
  assert.deepEqual(query.search([paper],vocabularies,'training_method:distillation dataset_access:private'),[]);
  assert.deepEqual(query.search([paper],vocabularies,'training_method:distillation dataset_access:public').map(p=>p.id),[paper.id]);
  assert.deepEqual(query.search([paper],vocabularies,'training_method:distillation dataset_access:public',{entity:'datasets'}).map(p=>p.id),[paper.id]);
  const unrelated={...paper,datasets:[...paper.datasets,{id:'other',name:'Public evaluation data',access:'public'}]};
  assert.deepEqual(query.search([unrelated],vocabularies,'training_method:distillation public_data:yes'),[]);
});

test('Explicit newest overrides curated node order without changing members', () => {
  const node=query.nodeEntries(curation).find(n=>new Set(n.all_members.map(m=>m.paper)).size>1);
  const order=[...new Set(node.all_members.map(m=>m.paper))];
  const explicit=`node:${node.id} sort:newest`;
  assert.deepEqual(query.search(papers,vocabularies,explicit,{curation}).map(p=>p.id),query.sortPapers(papers.filter(p=>order.includes(p.id)),'newest').map(p=>p.id));
  assert.deepEqual(query.search(papers,vocabularies,`node:${node.id}`,{curation}).map(p=>p.id),order);
});


test('component download may use compatible directly referenced resource, with documented reachability', () => {
  const base=papers[0];
  const paper={...base,resources:[{id:'repo',kind:'code',role:'official',reachability:'reachable',checked:'2026-12-19'}],
    components:[{id:'inference',kind:'inference',resource:'repo',release:{released:true,access:'public'}}]};
  assert.equal(query.search([paper],vocabularies,'component_kind:inference component_download:public').length,1);
  assert.equal(query.search([{...paper,resources:[{...paper.resources[0],kind:'project'}]}],vocabularies,'component_kind:inference component_download:public').length,0);
});

test('publication priority and namespaced identifiers are shared across queries and citations', () => {
  const base = papers[0];
  const target = {...base, id:'fixture-target', published:'2026-01-01', publications:[
    {type:'conference',venue:'ExampleConf',year:2027,title:'Formal version title',authors:['Formal Author'],doi:'https://doi.org/10.1234/Formal',openreview:'AbCd_99',recognition:['oral']},
    {type:'preprint',venue:'arXiv',arxiv:'2601.99999v2',date:'2026-01-01'}
  ]};
  const source = {...papers[1],id:'fixture-source',evaluations:[
    {suite:'Example',task:'A',version:'v1',split:'test', comparisons:[
      {label:'Prior',reference:{arxiv:'2601.99999'}},{kind:'ablation',label:'Ablated',reference:{arxiv:'2601.99999'}}]},
    {suite:'Different',task:'B',comparisons:[{label:'Other',reference:{doi:'10.1234/unknown'}}]}
  ]};
  const doiOnly = {...papers[2],id:'fixture-doi',publications:[{type:'report',doi:'10.1234/ONLY'}]};
  const fixture = [source,target,doiOnly];
  const run = text=>query.search(fixture,vocabularies,text).map(p=>p.id);
  for (const command of ['2601.99999v1','https://arxiv.org/pdf/2601.99999v3.pdf','doi:10.1234/FORMAL',
    'https://doi.org/10.1234/Formal','openreview:AbCd_99','https://openreview.net/forum?id=AbCd_99','AbCd_99','id:fixture-target']) {
    assert.deepEqual(run(command),[target.id],command);
    assert.deepEqual(run('comparison:'+command),[source.id],command);
  }
  assert.deepEqual(run('openreview:abcd_99'),[]);
  assert.deepEqual(run('doi:10.1234/only'),[doiOnly.id]);
  assert.deepEqual(run('evaluation_suite:Different comparison:doi:10.1234/formal'),[]);
  assert.deepEqual(run('evaluation_suite:Example comparison:label:Ablated'),[]);
  assert.deepEqual(run('arxiv:2601.99999 doi:10.1234/only'),[]);
  const preferred = queryExports.bibtex(target);
  assert.match(preferred, /@inproceedings\{/);
  assert.match(preferred, /booktitle = \{ExampleConf\}/);
  assert.match(preferred, /year = \{2027\}/);
  assert.match(preferred, /title = \{Formal version title\}/);
  assert.match(preferred, /author = \{Formal Author\}/);
  assert.deepEqual(run('"Formal version title"'),[target.id]);
  assert.match(preferred, /doi = \{10\.1234\/formal\}/);
  assert.doesNotMatch(preferred, /eprint/);
  const changed = {...target,publications:[...target.publications].reverse()};
  const preprint = queryExports.bibtex(changed);
  assert.match(preprint,/year = \{2026\}/);
  assert.match(preprint,/eprint = \{2601\.99999\}/);
  assert.doesNotMatch(preprint,/10\.1234\/formal/);
  assert.equal(changed.published,target.published);
  const partial = {...target,publications:[{type:'conference',venue:'ExampleConf'},target.publications[1]]};
  assert.doesNotMatch(queryExports.bibtex(partial),/year =|eprint =|doi =/);
  assert.match(queryExports.csv([target],vocabularies),/preferred_publication/);
});

test('quoted and punctuation-bearing exact identifiers roundtrip without losing case', () => {
  const fixture = [{...papers[0],id:'punctuation-fixture',publications:[{type:'conference',doi:"10.1234/owner's-work",openreview:'AbCd'}]}];
  const identifiers = ['openreview:"AbCd"', 'doi:"10.1234/owner\'s-work"', "https://doi.org/10.1234/owner's-work"];
  for (const text of identifiers) {
    assert.deepEqual(query.search(fixture,vocabularies,text).map(p=>p.id),['punctuation-fixture']);
  }
  const link = searchUI.fromParams(new URLSearchParams({doi:"10.1234/owner's-work",openreview:'AbCd'}),vocabularies,fixture);
  assert.deepEqual(query.search(fixture,vocabularies,link).map(p=>p.id),['punctuation-fixture']);
});

test('publication-derived links and optional extra resources retain distinct semantics', () => {
  const base = papers.find(p=>p.id==='worldrender');
  const work = {...base,id:'identity-only',publications:[
    {type:'conference',venue:'ExampleConf',year:2027,resource:'project'},
    {type:'preprint',arxiv:'2601.99999',date:'2026-01-01',updated:'2026-01-02'}
  ],identifiers:{doi:['10.1234/work-alias']},resources:[
    {id:'project',kind:'project',url:'https://example.org/project'},
    {id:'hf-paper',kind:'hf_paper',url:'https://huggingface.co/papers/2601.99999'},
    {id:'demo',kind:'demo',url:'https://example.org/demo'}
  ], datasets:[]};
  const links = queryExports.cardResources(work);
  assert.equal(query.identity.primaryUrl(work),'https://example.org/project');
  assert.deepEqual(links.map(r=>r.kind),['paper','project','hf_paper','demo']);
  assert.equal(links.filter(r=>r.url==='https://example.org/project').length,1);
  assert.match(queryExports.bibtex(work),/url = \{https:\/\/example.org\/project\}/);
  assert.doesNotMatch(queryExports.bibtex(work),/doi =|eprint =/);
  assert.deepEqual(query.search([work],vocabularies,'doi:10.1234/work-alias').map(p=>p.id),[work.id]);
  assert.deepEqual(query.search([work],vocabularies,'code:yes'),[]);
  assert.deepEqual(query.search([work],vocabularies,'data:yes'),[]);
  assert.deepEqual(query.search([work],vocabularies,'weights:yes'),[]);
  const noExtras = {...work,id:'paper-only',publications:[work.publications[1]]};
  delete noExtras.resources;
  assert.deepEqual(queryExports.cardResources(noExtras),[{kind:'paper',url:'https://arxiv.org/abs/2601.99999'}]);
  assert.equal(query.datasetRows(noExtras).length,0);
  assert.deepEqual(query.search([noExtras],vocabularies,'code:no').map(p=>p.id),[noExtras.id]);
  assert.doesNotMatch(queryExports.csv([noExtras],vocabularies).split('\r\n')[0],/\btype\b/);
});

test('dataset release coverage does not establish access to the dataset', () => {
  const partial = query.search(papers,vocabularies,'dataset_coverage:partial');
  assert.deepEqual(new Set(partial.map(p=>p.id)),new Set(['davinci-tool','3dscenebench']));
  assert.deepEqual(query.search(papers,vocabularies,'dataset_coverage:partial dataset_access:public'),[]);
  assert.deepEqual(query.search(papers,vocabularies,'dataset_coverage:partial dataset_access:unknown'),[]);
  assert.ok(partial.every(p=>p.datasets.filter(d=>d.coverage==='partial').every(d=>d.access===undefined)));
  assert.equal(parse('dataset_access:partial').errors.length,1);
  const report = {...papers[0],id:'bare-report',publications:[{type:'report'}]};
  delete report.resources;
  assert.deepEqual(queryExports.cardResources(report),[{kind:'source',url:report.verification.source}]);
  assert.ok(queryExports.bibtex(report).includes('url ='));
});

test('delivery distinguishes absent and uncertain facts and follows vocabulary parents', () => {
  const base = papers[0];
  const streaming={...base,id:'streaming-delivery',models:[{id:'renderer',role:'renderer',delivery:['streaming_decoding']}]};
  const unknown={...base,id:'unknown-delivery',model_overview:{delivery:['unknown']},models:[]};
  const missing={...base,id:'missing-delivery',models:[]};
  delete missing.model_overview;
  delete streaming.model_overview;
  const fixture=[streaming,unknown,missing];
  const search=command=>query.search(fixture,vocabularies,command).map(p=>p.id);
  assert.deepEqual(search('delivery:streaming'),[streaming.id]);
  assert.deepEqual(search('delivery:streaming_decoding'),[streaming.id]);
  assert.deepEqual(search('delivery:world_expansion'),[]);
  assert.deepEqual(search('delivery:unknown'),[unknown.id]);
  assert.deepEqual(search('delivery:missing'),[missing.id]);
});

test('attributed statements are not used as technical evidence by filters or CSV facts', () => {
  const base=papers[0];
  const paper={...base,id:'attributed-claims',resources:[],datasets:[],components:[],author_statements:[{
    kind:'author_statement',speaker:'Example author',scope:'Training release',
    claim:'Uncorroborated claim: training code and private training data were released publicly.',
    evidence:{source:'https://example.org/pull/1#issuecomment-2',location:'Comment 2',checked:'2026-12-19'}
  }]};
  for(const command of ['code:yes','public_data:yes','dataset_release_access:public dataset_release_purpose:training','component_release:released']) {
    assert.deepEqual(query.search([paper],vocabularies,command),[],command);
  }
  assert.deepEqual(query.search([paper],vocabularies,'author_term:"Uncorroborated claim"').map(p=>p.id),[paper.id]);
  assert.match(queryExports.csv([paper],vocabularies),/author_statements/);
});

test('query CLI retains full catalog coverage when reading an exported subset', () => {
  const {curated_at,module_coverage} = load('papers.json');
  const subset={curated_at,module_coverage,catalog_count:papers.length,papers:[papers[0]]};
  const cli = path.join(__dirname,'../site/query.cjs');
  const run = source => spawnSync(process.execPath,[cli],{
    input:JSON.stringify({data:{catalog:source,vocabularies},text:'',entity:'papers',ids:true,format:'json'}),encoding:'utf8'
  });
  const result=run(subset);
  assert.equal(result.status,0,result.stderr);
  const response=JSON.parse(result.stdout);
  assert.deepEqual(response.papers,[papers[0].id]);
  assert.equal(response.count,1);
  assert.equal(response.catalog_count,papers.length);
  assert.equal(response.searched_count,1);
  assert.match(response.coverage_note,new RegExp(`input contains 1 of ${papers.length}`));
  assert.deepEqual(response.module_coverage,module_coverage);
  assert.equal(response.curated_at,curated_at);
  assert.equal(run({...subset,catalog_count:0}).status,1);
});

test('community sorting makes its fallback explicit when metrics are absent', () => {
  const base={...papers[0],github_stars:undefined,hf_upvotes:undefined};
  const counted={...papers[1],github_stars:[{role:'official',stars:5}]};
  assert.match(query.sortNotice([base],[base],'stars'),/counts are unavailable.*Date order/);
  assert.match(query.sortNotice([base,counted],[base],'stars'),/matching papers.*Date order/);
  assert.equal(query.sortNotice([base,counted],[counted],'stars'),'');
  const cli = path.join(__dirname,'../site/query.cjs');
  const result=spawnSync(process.execPath,[cli],{
    input:JSON.stringify({data:{catalog:{papers:[base]},vocabularies},text:'sort:upvotes',entity:'papers',ids:true,format:'json'}),encoding:'utf8'
  });
  assert.equal(result.status,0,result.stderr);
  assert.match(result.stderr,/Hugging Face upvote counts are unavailable.*Date order/);
  assert.match(JSON.parse(result.stdout).sort_notice,/Date order/);
});

test('Discovery ignores curation unless an exact node constraint is supplied', () => {
  const uncategorized=papers.find(p=>!curation.reverse[p.id]);
  assert.ok(uncategorized);
  const ids=(text,options={})=>query.search(papers,vocabularies,text,options).map(p=>p.id);
  assert.deepEqual(ids('scope:core',{curation}),ids('scope:core',{curation:{tabs:[]}}));
  assert.ok(ids('id:'+uncategorized.id,{curation}).includes(uncategorized.id));
  assert.deepEqual(ids('node:unknown-node',{curation}),[]);
  const node=query.nodeEntries(curation).find(n=>n.id==='worldrender-main-training-data');
  const state=query.parse('node:'+node.id,vocabularies,papers,curation).state;
  const selected=query.search(papers,vocabularies,'node:'+node.id,{curation,entity:'datasets'});
  assert.deepEqual(selected.map(p=>p.id),['worldrender']);
  assert.deepEqual(query.entityObjects(selected,vocabularies,state,{curation,entity:'datasets'}).map(o=>[o.paper,o.id]),
    [['worldrender','dataset-worldrender-main-training-dataset']]);
});
test('Object constraints distinguish sibling objects and paper-only references', () => {
  const p={...papers[0],id:'fixture-paper',datasets:[{id:'d1',name:'One'},{id:'d2',name:'Two'}],resources:[{id:'link',kind:'data',url:'https://example.org/data'}]};
  const fixture={tabs:[{id:'datasets',nodes:[{id:'generation',members:[{paper:p.id,dataset:'d1'}],all_members:[{paper:p.id,dataset:'d1'}]},
    {id:'understanding',members:[{paper:p.id,dataset:'d2'}],all_members:[{paper:p.id,dataset:'d2'}]},
    {id:'paper-link',members:[{paper:p.id}],all_members:[{paper:p.id}]}]}],cross_direction:{datasets:[]}};
  const results=text=>{
    const parsed=query.parse(text,vocabularies,[p],fixture), opts={curation:fixture,entity:'datasets'};
    const rows=query.filterPapers([p],vocabularies,parsed,opts);
    return query.entityObjects(rows,vocabularies,parsed.state,opts).map(o=>o.id);
  };
  assert.deepEqual(results('node:generation'),['d1']);
  assert.deepEqual(results('node:understanding'),['d2']);
  assert.deepEqual(results('node:paper-link'),[]);
  assert.deepEqual(results('cross_direction:datasets'),[]);
  fixture.cross_direction.datasets=[{paper:p.id,dataset:'d1'}];
  assert.deepEqual(results('cross_direction:datasets'),['d1']);
  assert.deepEqual(results('object:fixture-paper/dataset/d2'),['d2']);
});
test('multiple explicitly numbered components and same-world association', () => {
  const common={...papers[0],id:'one-system',worlds:[{id:'world',model:'renderer',dynamics:['script'],interaction:['closed_loop']}],
    models:[{id:'renderer',role:'renderer'},{id:'other',role:'teacher'}],
    components:[{id:'run',kind:'inference',model:'renderer',release:{released:true}},{id:'learn',kind:'finetuning',model:'renderer',release:{released:false}}]};
  const bad={...common,id:'different-systems',worlds:[{...common.worlds[0],model:'other'}],
    components:[common.components[0],{...common.components[1],model:'other'}]};
  const inputs=[common,bad];
  assert.deepEqual(query.search(inputs,vocabularies,'world_dynamics:script world_interaction:closed_loop model_role:renderer').map(p=>p.id),[common.id]);
  assert.deepEqual(query.search(inputs,vocabularies,'model_role:renderer component_kind:inference component_release:released component2_kind:finetuning component2_release:not_released').map(p=>p.id),[common.id]);
  assert.equal(query.parse('component_kind:inference component_kind:finetuning',vocabularies,inputs).errors.length,1);
  const sibling={...common,worlds:[...common.worlds,{id:'other-world',model:'other',dynamics:['script'],interaction:['closed_loop']}],
    models:[{...common.models[0],role:'renderer'},{...common.models[1],role:'renderer'}]};
  const state=query.parse('world_dynamics:script model_role:renderer component_kind:inference',vocabularies,[sibling]).state;
  const models=query.matchingModels(sibling,state,vocabularies);
  assert.deepEqual(models.map(m=>m.id),['renderer']);
  assert.deepEqual(query.matchingWorlds(sibling,state,new Set(models.map(m=>m.id))).map(w=>w.id),['world']);
  const withCode={...common,worlds:[...common.worlds,{id:'second_world',model:'other',dynamics:['learned']}],
    code_usage:[{id:'wrong_code',world:'second_world',role:'proxy',stages:['inference']}]};
  const codeQuery='code_usage:proxy code_stage:inference';
  assert.deepEqual(query.search([withCode],vocabularies,'world_dynamics:script '+codeQuery),[]);
  assert.deepEqual(query.search([withCode],vocabularies,'model_role:renderer '+codeQuery),[]);
  const linked={...withCode,code_usage:[{...withCode.code_usage[0],world:'world'}]};
  assert.deepEqual(query.search([linked],vocabularies,'world_dynamics:script model_role:renderer '+codeQuery).map(p=>p.id),[linked.id]);
});
test('CLI reports actual dataset objects and data links separately', () => {
  const base={...papers[0],id:'dataset-fixture',datasets:[{id:'one',name:'One'}],resources:[]};
  const link={...papers[1],id:'link-fixture',datasets:[],resources:[{id:'link',kind:'data',url:'https://example.org/data'}]};
  const cli = path.join(__dirname,'../site/query.cjs');
  const result=spawnSync(process.execPath,[cli],{input:JSON.stringify({data:{catalog:{papers:[base,link]},vocabularies},text:'',entity:'datasets',ids:true,format:'json'}),encoding:'utf8'});
  assert.equal(result.status,0,result.stderr);
  const response=JSON.parse(result.stdout);
  assert.equal(response.count,1);
  assert.equal(response.paper_count,1);
  assert.equal(response.linked_resources,1);
  assert.equal(response.linked_resource_papers,1);
  assert.equal(response.matched_paper_count,2);
});

test('URL filters preserve repeated and unsupported conditions for actionable errors', () => {
  const text=searchUI.fromParams(new URLSearchParams('q=scope:core&scope=foundation&track=generation&entity=papers'),vocabularies,papers,curation);
  const parsed=parse(text);
  assert.equal(parsed.errors.length,2);
  assert.equal(parsed.invalidTokens.length,2);
  assert.deepEqual(query.filterPapers(papers,vocabularies,parsed,{curation}),[]);
});
test('Scoped objects bind sibling data filters even while browsing papers', () => {
  const p={...papers[0],id:'fixture',datasets:[{id:'private_data',name:'Private',access:'private'},{id:'public_data',name:'Public',access:'public'}]};
  const cur={tabs:[{id:'datasets',nodes:[{id:'private-node',title:'Private',members:[{paper:p.id,dataset:'private_data'}],all_members:[{paper:p.id,dataset:'private_data'}]}]}]};
  assert.deepEqual(query.search([p],vocabularies,'node:private-node dataset_access:public',{curation:cur}),[]);
  assert.deepEqual(query.search([p],vocabularies,'node:private-node public_data:yes',{curation:cur}),[]);
  assert.deepEqual(query.search([p],vocabularies,'object:fixture/dataset/private_data public_data:yes'),[]);
  assert.deepEqual(query.search([p],vocabularies,'node:private-node dataset_access:private',{curation:cur}).map(p=>p.id),[p.id]);
  assert.deepEqual(query.search([p],vocabularies,'object:fixture/dataset/private_data',{entity:'datasets'}).map(p=>p.id),[p.id]);
  assert.deepEqual(query.search([{...p,datasets:[]}],vocabularies,'dataset_access:missing dataset_name:DoesNotExist'),[]);
});
test('Explicit cross-paper protocol and dataset references preserve exact entities across CLI', () => {
  const owner={...papers[0],id:'objects-owner',benchmarks:[{id:'protocol_one',name:'One'},{id:'protocol_two',name:'Two'}],datasets:[{id:'corpus_one',name:'One',access:'public'},{id:'corpus_two',name:'Two',access:'private'}],evaluations:[]};
  const evidence={source:'https://example.org/paper',location:'Table 1',checked:'2026-12-21'};
  const evaluation={suite:'Test suite',protocol:{paper:owner.id,benchmark:'protocol_one'},datasets:['local_public','local_private'],
    dataset_refs:[{paper:owner.id,dataset:'corpus_one'},{paper:owner.id,dataset:'corpus_two'}],evidence};
  const evaluator={...papers[1],id:'evaluator',benchmarks:[],datasets:[
    {id:'local_public',name:'Local public',access:'public'},{id:'local_private',name:'Local private',access:'private'}
  ],evaluations:[evaluation]};
  const fixture=[owner,evaluator], text='evaluation_suite:"Test suite" evaluation_data:public';
  const parsed=query.parse(text,vocabularies,fixture);
  for(const [entity,ids] of [['benchmarks',['protocol_one']],['datasets',['corpus_one','local_public']]]) {
    const opts={entity,papers:fixture};
    const selection=query.select(fixture,vocabularies,parsed,opts);
    assert.deepEqual(selection.objects.map(o=>o.id).sort(),ids);
    for(const object of selection.objects) assert.deepEqual(object.evaluations,[{paper:evaluator.id,evaluation}]);
    assert.match(queryExports.objectCsv(selection.objects),/""location"":""Table 1""/);
    const cli=spawnSync(process.execPath,[path.join(__dirname,'../site/query.cjs')],{
      input:JSON.stringify({data:{catalog:{papers:fixture},vocabularies},text,entity,ids:false,format:'json'}),encoding:'utf8'});
    assert.equal(cli.status,0,cli.stderr);
    assert.deepEqual(JSON.parse(cli.stdout).objects,selection.objects);
  }
  const subset=query.select([owner],vocabularies,parsed,{entity:'datasets',papers:fixture});
  assert.deepEqual(subset.objects.map(o=>o.id),['corpus_one']);
  assert.deepEqual(query.search(fixture,vocabularies,text+' object:objects-owner/dataset/corpus_two'),[]);
  assert.deepEqual(query.search(fixture,vocabularies,text+' object:objects-owner/dataset/corpus_one').map(p=>p.id),[owner.id]);
});

test('Search presets retain exact entity, node scope and display independently',()=>{
  const config={query:'node:worldrender-main-training-data',entity:'datasets',layout:'table',sort:'curation',mode:'discovery',display:searchUI.presets.reading};
  assert.deepEqual(searchUI.validateSearchPreset(config,vocabularies,papers,curation),config);
  for(const bad of [{...config,query:'node:unknown'},{...config,entity:'unknown'},{...config,mode:'taxonomy',tab:'unknown'}])
    assert.throws(()=>searchUI.validateSearchPreset(bad,vocabularies,papers,curation));
});


test('evaluation role separates an explicitly proposed protocol from data use', () => {
  const base=papers[0];
  const shared={...base,datasets:[{id:'public-corpus',name:'Corpus',access:'public'}]};
  const proposed={...shared,id:'fixture-proposed',evaluations:[{suite:'Example',role:'proposed',datasets:['public-corpus']}]};
  const used={...shared,id:'fixture-used',evaluations:[{suite:'Example',role:'used',datasets:['public-corpus']}]};
  const fixture=[proposed,used];
  const search=text=>query.search(fixture,vocabularies,text).map(p=>p.id);
  assert.deepEqual(search('evaluation_role:proposed'),[proposed.id]);
  assert.deepEqual(search('evaluation_data:public'),[used.id]);
  assert.deepEqual(search('evaluation_role:proposed evaluation_data:public'),[]);
  assert.deepEqual(search('evaluation_role:used evaluation_data:public'),[used.id]);
});

test('Track filters distinguish primary, secondary and unclassified papers from contribution text', () => {
  const sample = [
    {...papers[0],id:'one',track:{primary:'method',secondary:['dataset']},contributions:['A novel fixture corpus']},
    {...papers[0],id:'two',track:{primary:'dataset'}},
    {...papers[0],id:'three',track:undefined,contributions:['benchmark']}
  ];
  const ids = text=>query.search(sample,vocabularies,text).map(p=>p.id).sort();
  assert.deepEqual(ids('track:dataset'),['two']);
  assert.deepEqual(ids('secondary_track:dataset track:method'),['one']);
  assert.deepEqual(ids('any_track:dataset'),['one','two']);
  assert.deepEqual(ids('track:missing'),['three']);
  assert.deepEqual(ids('track:benchmark'),[]);
  assert.deepEqual(ids('"novel fixture corpus"'),['one']);
  assert.equal(parse('contribution:benchmark').errors.length,1);
  assert.ok(queryExports.csv(sample,vocabularies).split('\n')[0].includes('track,contributions'));
});
