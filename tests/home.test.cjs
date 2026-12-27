const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const query=require('../site/query.js');
const queryExports=require('../site/export-formats.js');
const {createSearchUI}=require('../site/search-ui.js');
const load=name=>JSON.parse(fs.readFileSync(path.join(__dirname,'../dist',name),'utf8'));
const vocabularies={...load('vocabularies.json'),fields:load('fields.json')};
const {papers,taxonomy:topicTree}=load('papers.json');
const searchUI=createSearchUI(vocabularies.fields);
const parse=text=>query.parse(text,vocabularies,papers);
const ids=(text,records=papers,options={})=>query.search(records,vocabularies,text,options).map(p=>p.id).sort();
const base={id:'base',title:'Fixture',short_title:'Fixture',authors:[],verification:{source:'https://example.org',checked:'2026-12-20'}};
const fixture=[
  {...base,id:'a',published:'2026-01-01',track:{primary:'method',secondary:['dataset']},technical_details:{models:[{id:'m',causal:true,streaming:true}],note:'Interactive cinematic direction'}},
  {...base,id:'b',published:'2025-01-01',track:{primary:'dataset'},technical_details:{models:[{id:'m',causal:true,streaming:false},{id:'n',causal:false,streaming:true}]}},
  {...base,id:'c',track:{primary:'method'},technical_details:{models:[]}},
  {...base,id:'d',published:null},
];

test('Python precedence, parentheses, and literal lists',()=>{
  assert.deepEqual(ids('track.primary == "method" or track.primary == "dataset" and published >= "2026-01-01"',fixture),['a','c']);
  assert.deepEqual(ids('(track.primary == "method" or track.primary == "dataset") and published >= "2026-01-01"',fixture),['a']);
  assert.deepEqual(ids('track.primary in ["dataset", "method"]',fixture),['a','b','c']);
  assert.deepEqual(ids('not track.primary == "method"',fixture),['b']);
});
test('missing, explicit None, empty arrays, inequality and negation follow three values',()=>{
  assert.deepEqual(ids('missing(published)',fixture),['c']);
  assert.deepEqual(ids('published == None',fixture),['d']);
  assert.deepEqual(ids('exists(published)',fixture),['a','b','d']);
  assert.deepEqual(ids('not (published == None)',fixture),['a','b']);
  assert.deepEqual(ids('track.primary != "method"',fixture),['b']);
  assert.deepEqual(ids('track.primary not in ["method"]',fixture),['b']);
  assert.deepEqual(ids('not any(m.causal == True for m in technical_details.models)',fixture),['c']);
  assert.deepEqual(ids('missing(technical_details.models)',fixture),['d']);
});
test('one quantifier binds conditions to the same model',()=>{
  assert.deepEqual(ids('any(m.causal == True and m.streaming == True for m in technical_details.models)',fixture),['a']);
  assert.deepEqual(ids('any(m.causal == True for m in technical_details.models) and any(m.streaming == True for m in technical_details.models)',fixture),['a','b']);
  assert.equal(parse('technical_details.models.causal == True').errors.length,1);
});
test('reject nested quantifiers and derive multiple stages for the same model',()=>{
  const records=[
    {...fixture[0],technical_details:{...fixture[0].technical_details,conditioning:[{target:'m',signal:'depth',required:true}],training:{stages:[{models:['m'],id:'first',methods:['distillation']},{models:['m'],id:'second'}]}}},
    {...fixture[1],technical_details:{...fixture[1].technical_details,conditioning:[{target:'n',signal:'depth',required:true}],training:{stages:[{models:['m'],id:'first'},{models:['n'],id:'second'}]}}}
  ];
  assert.ok(parse('any(m.causal == True and any(c.target == m.id and c.required == True for c in technical_details.conditioning) for m in technical_details.models)').errors.length);
  assert.deepEqual(ids('technical_details.training.multi_stage == True',records),['a']);
});
test('notes are searchable without creating vocabulary terms',()=>{
  assert.deepEqual(ids('cinematic direction',fixture),['a']);
});
test('normal text, DOI, punctuation and explicit literal text are searchable',()=>{
  assert.deepEqual(ids('Fixture',fixture),['a','b','c','d']);
  assert.equal(parse('A study: understanding worlds (Part 2)').errors.length,0);
  assert.equal(parse('text: x == y').errors.length,0);
  for(const value of ['2612.11702v2','https://arxiv.org/pdf/2612.11702v3.pdf#page=2','id:worldrender'])
    assert.deepEqual(ids(value),['worldrender']);
});
test('reject malformed and unsafe structured input with a location',()=>{
  for(const text of ['track.primary ==','unknown_field == 1','constructor == 1','models.__proto__ == 1',
    'exists(technical_details.constructor)','any(m.constructor == True for m in technical_details.models)',
    'any(m.causal for m in technical_details.models) and __import__("os")','published = "2020"','import os',
    'any(m.causal for m in technical_details.models for z in models)','any(m.causal for m in track.primary)',
    'id == "x" or ('.repeat(60),'id == "'+'x'.repeat(9000)+'"']){
    assert.ok(parse(text).errors.length,text);
  }
});
test('print round trips order, negation, grouping and binding',()=>{
  const text='not (track.primary == "method" or any(m.causal == True and m.streaming == False for m in technical_details.models))';
  const ast=parse(text).ast, canonical=query.expression.print(ast);
  assert.deepEqual(parse(canonical).errors,[]);
  assert.deepEqual(ids(canonical,fixture),ids(text,fixture));
});
test('panel clauses use the query AST',()=>{
  const filtered = parse('track.primary == "method" and (title == "Fixture" or title == "Other")');
  const ast = query.withoutTrack(filtered.ast);
  assert.equal(ast.kind,'or');
  assert.equal(query.withoutTrack(ast),ast);
  assert.equal(query.withoutTrack(parse('track.primary == "method"').ast),null);
  assert.deepEqual(query.matchingPapers(fixture,{...filtered,ast}),fixture);
  const same=query.clause('dataset_access','public',vocabularies.fields);
  assert.equal(same,'any(x.access == "public" for x in technical_details.datasets)');
  const any=query.clause('track',['method','dataset'],vocabularies.fields);
  assert.deepEqual(ids(any,fixture),['a','b','c']);
});
test('saved URLs migrate safe conditions, report removed scopes, preserve valid expressions',()=>{
  const text=searchUI.fromParams(new URLSearchParams('q=code:yes&weights=yes'),vocabularies,papers);
  assert.deepEqual(ids(text),ids('code.linked == True and weights.linked == True'));
  assert.throws(()=>searchUI.fromParams(new URLSearchParams('q=scope:core'),vocabularies,papers));
  const expr='track.primary == "benchmark"';
  assert.equal(searchUI.fromParams(new URLSearchParams({q:expr}),vocabularies,papers),expr);
});
test('names are normalized symmetrically and versions use exact boundaries',()=>{
  const records=[
    {...base,id:'hyphen',technical_details:{evaluations:[{suite:'V-Bench',role:'used',version:'2.0'}]}},
    {...base,id:'space',technical_details:{evaluations:[{suite:'V Bench 2.0',role:'used'}]}},
    {...base,id:'underscore',technical_details:{evaluations:[{suite:'v_bench',role:'used'}]}},
    {...base,id:'different',technical_details:{evaluations:[{suite:'VBench 2.01',role:'used'}]}},
    {...base,id:'next',technical_details:{evaluations:[{suite:'VBench',version:'2.1',role:'used'}]}},
    {...base,id:'coding',technical_details:{evaluations:[{suite:'CodingVBench 2.0',role:'used'}]}},
    {...base,id:'uncertain',technical_details:{evaluations:[{suite:'VBench 2.0'}]}},
    {...base,id:'definition',technical_details:{benchmarks:[{name:'VBench 2.0'}],evaluations:[{suite:'VBench 2.0',role:'proposed'}]}},
    {...base,id:'symbol',technical_details:{evaluations:[{suite:'VBench 20',role:'used'}]}},
  ];
  assert.deepEqual(ids('"vbench" in evaluated_benchmarks',records),['different','hyphen','next','space','underscore']);
  assert.deepEqual(ids('"V_BENCH 2.0" in evaluated_benchmarks',records),['hyphen','space']);
  assert.deepEqual(ids('any(e.suite == "vbench" and e.version == "2.0" for e in technical_details.evaluations)',records),['hyphen']);
  assert.deepEqual(ids('"VBench 2.01" in evaluated_benchmarks',records),['different']);
});
test('candidate options are computed on demand from source or projected fields',()=>{
  let reads=0;
  const record={...base,get abstract(){reads++;return 'Fixture text';},technical_details:{evaluations:[{suite:'VBench',version:'2.0',role:'used'}]}};
  const fields=new Map(query.filterDefinitions(vocabularies,[record],topicTree).map(field=>[field.path,field]));
  assert.equal(reads,0);
  const source=fields.get('technical_details.evaluations.suite');
  assert.deepEqual(source.options,[{value:'VBench',label:'VBench'}]);
  assert.equal(reads,0);
  const derived=fields.get('evaluated_benchmarks');
  assert.deepEqual(derived.options,[{value:'VBench 2.0',label:'VBench 2.0'}]);
  const projectedReads=reads;
  assert.ok(projectedReads>0);
  assert.equal(derived.options,derived.options);
  assert.equal(reads,projectedReads);
});
test('baselines omit ablations and training data come from stage use',()=>{
  const work={...base,id:'e',technical_details:{datasets:[{id:'d',name:'WebVid',version:'2.0'},{id:'unbound',name:'Unused',purpose:['training']}],training:{stages:[{id:'adapt',models:['m'],data:[{dataset:'d'}]}]},evaluations:[{suite:'Orbia',role:'used',comparisons:[{label:'Wan 2.1'},{label:'Fake',kind:'ablation'}]}]}};
  assert.deepEqual(ids('"wan 2.1" in baselines and "webvid" in training_datasets',[work]),['e']);
  assert.deepEqual(ids('"fake" in baselines',[work]),[]);
  assert.deepEqual(ids('"unused" in training_datasets',[work]),[]);
  assert.deepEqual(ids('"orbia" in evaluated_benchmarks',[work]),['e']);
});
test('selection does not infer access from another dataset or different release subset',()=>{
  const work={...base,id:'x',technical_details:{datasets:[{id:'public',name:'Public',access:'public',purpose:['evaluation']},
    {id:'training',name:'Training',access:'private',purpose:['training'],releases:[{subset:'a',access:'public',released:true,purpose:['evaluation']},{subset:'b',released:false,purpose:['training']}]}]}};
  assert.deepEqual(ids('any(d.access == "public" and "training" in d.purpose for d in technical_details.datasets)',[work]),[]);
  assert.deepEqual(ids('any(r.released == True and "training" in r.purpose for r in dataset_releases)',[work]),[]);
  assert.deepEqual(ids('any(r.released == True and "evaluation" in r.purpose for r in dataset_releases)',[work]),['x']);
});
test('actual training subset access differs from parent dataset access',()=>{
  const work={...base,id:'x',technical_details:{datasets:[{id:'d',name:'Corpus',access:'private',releases:[{subset:'train',access:'public',released:true}]}],training:{stages:[{id:'s',models:['m'],data:[{dataset:'d',subset:'train'}],data_disclosure:'complete'}]}}};
  assert.deepEqual(ids('any(s.access == "public_only" for s in technical_details.training.stages)',[work]),['x']);
  assert.deepEqual(ids('any(u.access == "public" for u in training_data_uses)',[work]),['x']);
  assert.deepEqual(ids('any(u.access == "private" for u in training_data_uses)',[work]),[]);
});
test('primary, secondary and any tracks are independently searchable',()=>{
  assert.deepEqual(ids('track.primary == "dataset"',fixture),['b']);
  assert.deepEqual(ids('"dataset" in track.secondary',fixture),['a']);
  assert.deepEqual(ids('"dataset" in track.any',fixture),['a','b']);
  assert.deepEqual(ids('missing(track)',fixture),['d']);
});
test('all nodes have independently derived exact paper and object matches',()=>{
  for(const node of query.nodeEntries(topicTree)){
    const q=JSON.stringify(node.id)+' in taxonomy_nodes';
    assert.deepEqual(ids(q,papers,{topicTree}),[...new Set(node.all_members.map(m=>m.paper))].sort(),node.id);
    const entity=node.tab;
    if(!['benchmarks','datasets'].includes(entity))continue;
    const selected=query.select(papers,parse(q),{topicTree,entity});
    assert.deepEqual(new Set(selected.objects.map(o=>o.paper+'/'+o.id)),new Set(node.all_members.map(m=>m.paper+'/'+m[entity.slice(0,-1)])));
  }
});
test('exact object selection constrains sibling predicates and works in both views',()=>{
  const work={...base,id:'work',technical_details:{datasets:[{id:'one',name:'One',access:'private'},{id:'two',name:'Two',access:'public'}]}};
  const q='"work/dataset/one" in objects';
  for(const entity of ['papers','datasets']){
    assert.deepEqual(ids(q+' and any(d.access == "public" for d in technical_details.datasets)',[work],{entity}),[]);
    assert.deepEqual(ids(q+' and any(d.access == "private" for d in technical_details.datasets)',[work],{entity}),['work']);
  }
});
test('evaluation predicates select exact cross-work object references and evidence',()=>{
  const owner={...base,id:'owner',technical_details:{benchmarks:[{id:'one',name:'One'},{id:'two',name:'Two'}],datasets:[{id:'d',name:'Corpus',access:'public'}]}};
  const evaluation={suite:'Orbia',role:'used',protocol:{paper:'owner',benchmark:'one'},dataset_refs:[{paper:'owner',dataset:'d'}],evidence:{source:'https://example.org',location:'Table 1'}};
  const evaluator={...base,id:'evaluator',technical_details:{evaluations:[evaluation]}};
  const records=[owner,evaluator], text='"orbia" in evaluated_benchmarks';
  assert.deepEqual(ids(text,records),['evaluator']);
  for(const [entity,id] of [['benchmarks','one'],['datasets','d']]){
    const selection=query.select(records,query.parse(text,vocabularies,records),{entity,papers:records});
    assert.deepEqual(selection.objects.map(o=>o.id),[id]);
    assert.deepEqual(selection.objects[0].evaluations,[{paper:'evaluator',evaluation}]);
  }
});
test('independent evaluation quantifiers preserve both witnesses for objects and papers',()=>{
  const owner={...base,id:'owner',technical_details:{datasets:[{id:'d',name:'Corpus'},{id:'other',name:'Other'}],
    benchmarks:[{id:'b',name:'Benchmark'}]}};
  const make=(suite,task,dataset='d')=>({suite,task,role:'used',protocol:{paper:'owner',benchmark:'b'},
    dataset_refs:[{paper:'owner',dataset}],evidence:{source:'https://example.org',location:suite}});
  const alpha=make('Alpha','first'), beta=make('Beta','second'), unrelated=make('Gamma','third','other');
  const evaluator={...base,id:'runner',technical_details:{evaluations:[alpha,beta,unrelated]}};
  const records=[owner,evaluator];
  const separate='any(e.suite == "Alpha" for e in technical_details.evaluations) and any(e.suite == "Beta" for e in technical_details.evaluations)';
  const same='any(e.suite == "Alpha" and e.task == "second" for e in technical_details.evaluations)';
  assert.deepEqual(ids(separate,records),['runner']);
  assert.deepEqual(ids(same,records),[]);
  for(const entity of ['datasets','benchmarks']){
    const selection=query.select(records,query.parse(separate,vocabularies,records),{entity,papers:records});
    const object=selection.objects.find(o=>o.id===(entity==='datasets'?'d':'b'));
    assert.deepEqual(object.evaluations,[{paper:'runner',evaluation:alpha},{paper:'runner',evaluation:beta}]);
    assert.deepEqual(query.select(records,query.parse(same,vocabularies,records),{entity,papers:records}).objects,[]);
  }
  assert.deepEqual(query.paperWitnesses(records.find(p=>p.id==='runner'),query.parse(separate,vocabularies,records).state,{papers:records}).map(f=>f.row.suite),['Alpha','Beta']);
});
test('released code is independent of linked resources, with explicit negatives',()=>{
  const r=[{...base,id:'link',resources:[{kind:'code'}]},{...base,id:'yes',components:[{kind:'inference',release:{released:true}}]},
    {...base,id:'no',components:[{kind:'inference',release:{released:false}}]}];
  assert.deepEqual(ids('code.linked == True',r),['link']);
  assert.deepEqual(ids('code.released == True',r),['yes']);
  assert.deepEqual(ids('code.released == False',r),['no']);
  assert.deepEqual(ids('missing(code.released)',r),['link']);
});

test('exports preserve citations and CSV escaping and benchmark protocols', () => {
  const p = papers.find(p=>p.id==='code2worlds-2');
  const bib = queryExports.bibtex(p);
  assert.ok(bib.includes('@misc{code2worlds2,'));
  assert.ok(bib.includes('url = {https://'));
  const report = {...p,publications:[{type:'report',source:'https://code-video-model.github.io/tech_report.pdf'}]};
  assert.match(queryExports.bibtex(report),/url = \{https:\/\/code-video-model.github.io\/tech_report.pdf\}/);
  const doi={...p,publications:[{type:'journal',doi:'10.1234/report_part'}]};
  assert.match(queryExports.bibtex(doi),/doi = \{10\.1234\/report_part\}/);
  assert.match(queryExports.bibtex(doi),/url = \{https:\/\/doi.org\/10.1234\/report_part\}/);
  assert.ok(!queryExports.bibtex({...report,published:null}).includes('year ='));
  const csv = queryExports.csv([{...p,title:'=SUM(1,2)',tldr:'a "quote"'}]);
  assert.ok(csv.includes('"\'=SUM(1,2)"'));
  assert.ok(csv.includes('"a ""quote"""'));
  assert.ok(csv.includes('SimCode4D'));
  assert.ok(csv.includes('benchmark_protocols'));
  assert.ok(csv.split('\r\n')[0].endsWith(',record'));
  assert.ok(csv.includes('""verification"":'));
  assert.deepEqual(queryExports.cardResources({resources:['project','weights','data','code','paper'].map(kind=>({kind}))}).map(r=>r.kind),['paper','code','data','weights','project']);
});


test('Filters and Customize share paper sections and retain each field once',()=>{
  const filters=Object.fromEntries(query.filterDefinitions(vocabularies,papers,topicTree).filter(f=>f.path).map(f=>[f.path,f]));
  const leaves=nodes=>nodes.flatMap(node=>node.id?[node.id]:leaves(node.children));
  for(const [ids,defs] of [[Object.keys(filters),filters],[searchUI.availableFields('fields'),searchUI.displayFields]]){
    const roots=searchUI.fieldTree(ids,defs);
    assert.deepEqual(roots.map(n=>n.label),['Identity & Publications','Overview','Classification','Technical Details','Resources','Verification']);
    assert.deepEqual(roots[2].children.map(n=>n.label),['Track','Tasks','Domains','Taxonomy']);
    const sections=roots[3].children.filter(n=>!n.id);
    assert.deepEqual(sections.map(n=>n.label),searchUI.technicalGroups(vocabularies.fields));
    assert.deepEqual(sections[0].children.filter(n=>!n.id).map(n=>n.label),['World states','Simulation','Reconstruction']);
    assert.deepEqual(leaves(roots).sort(),ids.slice().sort());
  }
});

test('display settings are bounded and independent of filters', () => {
  const config=searchUI.validateDisplay({fields:['scale','data','scale'],tags:[],compareFields:['tldr']});
  assert.deepEqual(config,{fields:['scale','data'],tags:[],compareFields:['tldr'],density:'comfortable'});
  assert.deepEqual(searchUI.defaultDisplay().fields,['date','track','venue','github_stars','hf_upvotes','links']);
  assert.deepEqual(searchUI.defaultDisplay().tags,['domain','code_role']);
  assert.deepEqual(searchUI.validateDisplay({fields:[]}).tags,['domain','code_role']);
  assert.throws(()=>searchUI.validateDisplay({tags:['tldr']}));
  const ids=searchUI.availableFields('fields');
  const leaves=nodes=>nodes.flatMap(node=>node.children.length?leaves(node.children):[node.id]);
  assert.deepEqual(leaves(searchUI.fieldTree(ids)).sort(),ids.slice().sort());

  for(const bad of [
    null,{unknown:'field',view:'list',fields:[]},
    {view:'list',fields:['summary'],sort:'size'},
    {view:'table',fields:['__proto__']},
    {view:'list',fields:'summary'},
    {view:'list',fields:['summary'],sort:'constructor'},
    {view:'list',fields:['summary'],density:'invalid'}
  ]) assert.throws(()=>searchUI.validateDisplay(bad));
});


test('star sorting prefers official code and excludes explicitly nonofficial repositories', () => {
  const rows=[{repository:'org/official',role:'official',stars:5},
    {repository:'org/upstream',role:'upstream',stars:100},{repository:'org/other',role:'unknown',stars:40}];
  assert.equal(query.starCount({github_stars:rows}),5);
  assert.equal(query.starCount({github_star_basis:'official',github_stars:rows.slice(1)}),null);
  assert.equal(query.starCount({github_stars:rows.slice(1)}),40);
  assert.equal(query.starCount({github_stars:rows.slice(1,2)}),null);
});


test('agent comparisons separate links, public datasets and unknown release information', () => {
  const a={...papers[0],resources:[],technical_details:{datasets:[{name:'Public subset',access:'public'}]}};
  const b={...papers[1],resources:[{kind:'data',url:'https://example.org/data'}],technical_details:{datasets:[]}};
  const options={vocabularies,topicTree,siteUrl:'https://example.org/library/'};
  const comparison=queryExports.agentContext([a,b],options);
  assert.ok(comparison.includes('| Data link | not recorded | yes |'));
  assert.ok(comparison.includes('| Public dataset documented | yes | not recorded |'));
  assert.ok(comparison.includes(a.verification.source));
  assert.ok(queryExports.agentList([a],options).includes(options.siteUrl+'papers/'+a.id+'.json'));
});


test('Search presets load only the query, including from older display snapshots',()=>{
  const preset={query:'"generation-paired-data" in taxonomy_nodes'};
  const legacy={...preset,entity:'datasets',layout:'table',sort:'taxonomy',mode:'paper-index',display:searchUI.defaultDisplay()};
  for(const config of [preset,legacy,{...legacy,mode:'discovery',display:{fields:['retired']}}])
    assert.deepEqual(searchUI.validateSearchPreset(config,vocabularies,papers),preset);
  for(const bad of [{query:'unknown_field == True'},{query:42},null])
    assert.throws(()=>searchUI.validateSearchPreset(bad,vocabularies,papers));
});

test('unreported component status cannot prove a negative',()=>{
  const paper={...base,components:[{kind:'training',release:{released:false}},{kind:'inference'}]};
  assert.equal(query.project(paper).code.released,undefined);
  assert.equal(query.project({...base,technical_details:{datasets:[{access:'not_applicable'}]}}).public_data,undefined);
});

test('basic acceptance expressions execute against the current catalog',()=>{
  const examples=[
    '"orbia" in evaluated_benchmarks',
    '"vbench 2.0" in evaluated_benchmarks',
    '"wan 2.1" in baselines and "webvid" in training_datasets',
    'track.primary in ["method", "system"] and published >= "2026-01-01"',
    'github.stars >= 100 and (code.released == True or weights.released == True)',
    'exists(technical_details.memory)',
    'missing(technical_details.training)',
    'technical_details.training.status == "training_free"',
    '"MiniMax-H3" in base_models and "Qwen 3.5" in base_models',
    'any("sft" in s.methods for s in technical_details.training.stages)',
    'any(e.suite == "Orbia" and e.version == "1.0" for e in technical_details.evaluations)',
    'any(m.causal == True and m.streaming == True for m in technical_details.models)',
  ];
  for(const text of examples){
    const parsed=parse(text);
    assert.deepEqual(parsed.errors,[],text);
    assert.ok(parsed.ast&&!parsed.terms.length,text);
    const expected=query.select(papers,parsed,{topicTree,papers}).papers.map(p=>p.id);
    assert.deepEqual(ids(text),expected.sort(),text);
  }
});

test('a configuration or a training use must satisfy all its bound predicates',()=>{
  const records=[
    {...base,id:'a',technical_details:{
      video_generation:{configurations:[{resolution:'480p',frame_rate:24},{resolution:'720p',frame_rate:16}]},
      models:[{id:'m',roles:['planner','generator'],base_models:['MiniMax-H3','Qwen 3.5']}],
      datasets:[{id:'d',name:'WebVid',access:'private'},{id:'e',name:'Corpus',access:'public'}],
      training:{status:'trained',stages:[
        {id:'sft',models:['m'],methods:['sft'],data:[{dataset:'d'}]},
        {id:'rl',models:['m'],methods:['reinforcement_learning'],data:[{dataset:'e'}]}
      ]}
    }},
    {...base,id:'b',technical_details:{training:{status:'training_free'},video_generation:{configurations:[{resolution:'480p',frame_rate:16}]}}},
    {...base,id:'c',technical_details:{}}
  ];
  assert.deepEqual(ids('any(c.resolution == "480p" and c.frame_rate == 16 for c in technical_details.video_generation.configurations)',records),['b']);
  assert.deepEqual(ids('any("sft" in u.methods and u.access == "public" for u in training_data_uses)',records),[]);
  assert.deepEqual(ids('any("reinforcement_learning" in u.methods and u.access == "public" for u in training_data_uses)',records),['a']);
  assert.deepEqual(ids('"MiniMax H3" in base_models and "Qwen 3.5" in base_models',records),['a']);
  assert.deepEqual(ids('technical_details.training.status == "training_free"',records),['b']);
  assert.deepEqual(ids('missing(technical_details.training)',records),['c']);
  for(const text of ['code.lin','technical_details.models ?', 'github.stars != "100"', 'track.primary in [True]', 'published == ["2026-01-01"]','1 in evaluated_benchmarks','1 < github.stars < 10']){
    assert.ok(parse(text).diagnostics.length,text);
  }
});

test('multiple exact object alternatives cannot select a different sibling',()=>{
  const work={...base,id:'shared',technical_details:{datasets:[
    {id:'one',access:'private'},{id:'two',access:'private'},{id:'three',access:'public'}
  ]}};
  const q='("shared/dataset/one" in objects or "shared/dataset/two" in objects) and any(d.access == "public" for d in technical_details.datasets)';
  assert.deepEqual(ids(q,[work]),[]);
  assert.deepEqual(ids(q,[work],{entity:'datasets'}),[]);
});

test('flat scale and comparison rows preserve the original measured object and experimental source',()=>{
  const work={...base,id:'x',technical_details:{
    datasets:[{id:'d',name:'Corpus',scale:[{qualifier:'exact',unit:'hours',value:100}],releases:[
      {subset:'small',scale:[{qualifier:'exact',unit:'clips',value:5}]},
      {subset:'large',scale:[{qualifier:'exact',unit:'clips',value:50}]}
    ]}],
    evaluations:[{suite:'Orbia',role:'used',comparisons:[{label:'Wan 2.1',result_source:'quoted'},{label:'Other',result_source:'rerun'}]},
      {suite:'Orbia',role:'proposed',comparisons:[{label:'Wan 2.1',result_source:'rerun'}]}]
  }};
  assert.deepEqual(ids('any(s.unit == "clips" and s.value >= 50 for s in dataset_scales)',[work]),['x']);
  assert.deepEqual(ids('any(s.subset == "small" and s.value >= 50 for s in dataset_scales)',[work]),[]);
  assert.deepEqual(ids('any(c.role == "used" and c.label == "Wan 2.1" and c.result_source == "rerun" for c in evaluation_comparisons)',[work]),[]);
  assert.deepEqual(ids('any(c.role == "used" and c.label == "Wan 2.1" and c.result_source == "quoted" for c in evaluation_comparisons)',[work]),['x']);
});

test('facet draft round trips simple constraints and preserves independent complex expressions',()=>{
  const fields=vocabularies.fields;
  const eligible=new Map(query.filterDefinitions(vocabularies,papers,topicTree).filter(field=>field.path&&!['search_text','author_text'].includes(field.path)).map(field=>[field.path,field]));
  const simple='track.primary in ["method","dataset"] and any(m.causal == True and m.streaming == True for m in technical_details.models) and published >= "2026-01-01"';
  const draft=query.facetDraft(parse(simple).ast,eligible);
  assert.equal(draft.remainder,null);
  assert.deepEqual(ids(query.facetText(draft.choices,fields),fixture),ids(simple,fixture));
  assert.deepEqual([...draft.choices.get('track.primary').values],['"method"','"dataset"']);
  const custom='"Fixture" in search_text and any(m.causal == True for m in technical_details.models) and any(m.streaming == True for m in technical_details.models) and track.primary == "method"';
  const mixed=query.facetDraft(parse(custom).ast,eligible);
  assert.ok(mixed.remainder);
  assert.deepEqual([...mixed.choices.keys()],['track.primary']);
  const combined='('+query.expression.print(mixed.remainder)+') and '+query.facetText(mixed.choices,fields);
  assert.deepEqual(ids(combined,fixture),ids(custom,fixture));
});

test('legacy reading display migrates safely and custom old fields retain their meaning',()=>{
  const old={view:'list',fields:['date','track','summary','representation','impact','links']};
  assert.deepEqual(searchUI.validateDisplay(old).fields,searchUI.tableDefaults);
  assert.deepEqual(searchUI.validateDisplay({fields:['summary','impact']}).fields,['tldr','venue','github_stars','hf_upvotes']);
  assert.throws(()=>searchUI.validateDisplay({fields:['scope_full']}));
});

test('expanded release edition retains its scale without becoming an actual training input',()=>{
  const corpus={id:'corpus',name:'Paper corpus',access:'unknown',scale:[{unit:'scenes',qualifier:'exact',value:20}]};
  const edition={id:'edition',name:'Current edition',access:'public',releases:[
    {subset:'published assets',released:true,access:'public',scale:[{unit:'scenes',qualifier:'exact',value:22}]}
  ]};
  const work={...base,id:'edition-test',technical_details:{datasets:[corpus,edition],training:{stages:[
    {id:'train',models:['renderer'],data:[{dataset:'corpus'}]}
  ]}}};
  const records=[work];
  assert.deepEqual(ids('any(u.access == "public" for u in training_data_uses)',records),[]);
  assert.deepEqual(ids('any(u.dataset == "edition" for u in training_data_uses)',records),[]);
  const command='any(s.dataset == "edition" and s.subset == "published assets" and s.value == 22 for s in dataset_scales)';
  assert.deepEqual(ids(command,records),['edition-test']);
  const parsed=query.parse(command,vocabularies,records);
  const result=query.select(records,parsed,{entity:'datasets',topicTree});
  assert.deepEqual(result.objects.map(o=>o.id),['edition']);
  assert.deepEqual(query.matchedReleases(work,edition,parsed,topicTree,records),edition.releases);
});

test('query projections share one display field with their source',()=>{
  for(const kind of ['fields','compareFields']){
    const available=searchUI.availableFields(kind);
    for(const [alias,field] of Object.entries(vocabularies.fields)){
      if(!field.source_path||field.item_type==='object'||!available.includes(field.source_path))continue;
      assert.ok(!available.includes(alias),alias);
      assert.deepEqual(searchUI.validateDisplay({[kind]:[alias,field.source_path]})[kind],[field.source_path]);
    }
    assert.ok(available.includes('technical_details.world_states.feedback.signal'));
    assert.ok(available.includes('world_feedback.world_state'));
  }
  assert.ok(searchUI.availableFields('tags').includes('world_feedback.signal'));
});

test('news preserves asterisks in code and links', () => {
  const {inlineMarkdown} = require('../site/news.js');
  assert.equal(inlineMarkdown('[view](index.html?a=1&b=2)'), '<a href="index.html?a=1&amp;b=2">view</a>');
  const html = inlineMarkdown('`*literal*` [docs](https://example.org/*doc*) **bold** *italic*');
  assert.match(html, /<code>\*literal\*<\/code>/);
  assert.ok(html.includes('href="https://example.org/*doc*"'));
  assert.ok(html.endsWith('<strong>bold</strong> <em>italic</em>'));
});

test('invalid numeric filters cannot turn into null queries',()=>{
  assert.throws(()=>query.clause('github.stars','abc',vocabularies.fields), /finite number/);
});

test('unknown news kinds use the feature presentation', (t)=>{
  const {renderNews}=require('../site/news.js');
  const news={};
  t.after(()=>{delete global.document;});
  global.document={querySelector:()=>news};
  renderNews([{kind:'unregistered',body:'New',date:'2026-12-01'}],new Map());
  assert.match(news.innerHTML,/data-news-kind="feature"/);
  assert.match(news.innerHTML,/data-icon="spark">Feature/);
});

test('metric sorting keeps missing observations last in both directions',()=>{
  const rows=[0,20,null,1].map((value,i)=>({
    ...base,id:String(i),
    ...(value==null?{}:{github_stars:[{stars:value}],hf_upvotes:{upvotes:value}}),
  }));
  for(const metric of ['stars','upvotes']){
    const order=sort=>query.select(rows,parse(''),{sort}).papers.map(row=>row.id);
    assert.deepEqual(order(metric),['1','3','0','2']);
    assert.deepEqual(order(metric+'-asc'),['0','3','1','2']);
  }
});

test('paper reader retains the source, location and verification tooltip of every citation',()=>{
  const {createViews}=require('../site/views.js');
  const {esc}=require('../site/dom.js');
  const reader=createViews({
    papers, vocabularies, topicTree, searchUI,
    topicsById:new Map(query.nodeEntries(topicTree).map(node=>[node.id,node])),
    identities:query.identity.index(papers), state:{}, selected:new Set(), queryTerms:[],
  });
  for(const paper of papers){
    const html=reader.paperDetail(paper);
    function check(value){
      if(!value || typeof value!=='object')return;
      if(value.source && value.location && value.checked){
        const citation=`href="${esc(value.source)}" title="Checked ${esc(value.checked)}" target="_blank" rel="noopener noreferrer">${esc(value.location)} ↗</a>`;
        assert.ok(html.includes(citation),paper.id+' · '+value.location);
      }
      for(const child of Object.values(value))check(child);
    }
    check(paper);
    assert.ok(!html.includes('[object Object]'),paper.id);
  }
});

test('venue badges preserve track labels and distinguish award qualifiers from winners',()=>{
  const {createViews}=require('../site/views.js');
  const {fieldHtml}=createViews({papers, vocabularies, topicTree, searchUI});
  for(const [label,icon] of [
    ['Spotlight','orbit'], ['Highlight','spark'], ['Oral presentation','diamond'],
    ['Award Candidate','medal'], ['Best Paper Award Candidate','medal'],
    ['Best Paper Honorable Mention','laurel'], ['Best Paper','trophy'],
    ['Best Paper Award · Research Track','trophy'],
  ]){
    const html=fieldHtml({publications:[{venue:'Example',recognition:[label]}]},'venue');
    assert.ok(html.includes(`data-icon="${icon}">${label}</span>`),html);
  }
});
