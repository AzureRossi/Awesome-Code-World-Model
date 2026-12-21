#!/usr/bin/env node
// Run the same query engine as the published research library.
const fs = require('node:fs');
const path = require('node:path');
const {parseArgs} = require('node:util');
const query = require('../site/query.js');

function main() {
  const {values, positionals} = parseArgs({allowPositionals:true, options:{
    catalog:{type:'string'}, stdin:{type:'boolean'}, vocabularies:{type:'string'},
    curation:{type:'string'}, node:{type:'string'}, direct:{type:'boolean'},
    entity:{type:'string', default:'papers'},
    format:{type:'string', default:'json'},
    ids:{type:'boolean', default:false},
    help:{type:'boolean', short:'h'}
  }});
  if (values.help) {
    console.log('Usage: node scripts/query.cjs [--stdin | --catalog FILE --vocabularies FILE [--curation FILE]] [--entity papers|benchmarks|datasets] [--node ID [--direct]] [--format json|csv|bibtex] [--ids] "QUERY"');
    return;
  }
  if (values.stdin && (values.catalog || values.vocabularies || values.curation)) throw Error('Use either --stdin or snapshot files.');
  const file = values.catalog || path.join(__dirname, '../dist/papers.json');
  const read=file=>JSON.parse(fs.readFileSync(file,'utf8'));
  const {catalog, vocabularies} = values.stdin ? JSON.parse(fs.readFileSync(0, 'utf8')) : {
    catalog:read(file), vocabularies:read(values.vocabularies || path.join(path.dirname(file), 'vocabularies.json'))
  };
  const curation=values.curation?read(values.curation):catalog.curation||{};
  if (!['papers','benchmarks','datasets'].includes(values.entity)) throw Error('Unknown entity.');
  if (values.direct&&!values.node) throw Error('--direct requires --node.');
  if (!['json','csv','bibtex'].includes(values.format)) throw Error('Unknown export format.');
  if (catalog.papers.some(p=>p.verification.status!=='verified')) throw Error('Use a published catalog of human-reviewed records.');
  const catalogCount = catalog.catalog_count ?? catalog.papers.length;
  if (!Number.isInteger(catalogCount) || catalogCount < catalog.papers.length) throw Error('Invalid catalog count.');
  const text=[positionals.join(' '),values.node?(values.direct?'node_direct:':'node:')+values.node:''].filter(Boolean).join(' ');
  const parsed = query.parse(text, vocabularies, catalog.papers,curation);
  if (parsed.errors.length) throw Error(parsed.errors.join(' '));
  const options={entity:values.entity,curation,papers:catalog.papers};
  const papers = query.filterPapers(catalog.papers, vocabularies, parsed, options);
  const objects=query.entityObjects(papers,vocabularies,parsed.state,options);
  const objectRows=objects.filter(o=>o.kind!=='resource'),resourceRows=objects.filter(o=>o.kind==='resource');
  const count=values.entity==='papers'?papers.length:objectRows.length;
  const paperCount=values.entity==='papers'?papers.length:new Set(objectRows.map(o=>o.paper)).size;
  const sortNotice = query.sortNotice(catalog.papers, papers, parsed.state.sort);
  if (sortNotice) console.error(sortNotice);
  if (values.format === 'csv') process.stdout.write(values.entity==='papers'?query.csv(papers,vocabularies):query.objectCsv(objects));
  else if (values.format === 'bibtex') process.stdout.write(papers.map(query.bibtex).join('\n\n')+'\n');
  else process.stdout.write(JSON.stringify({curated_at:catalog.curated_at, entity:values.entity,count,paper_count:paperCount,catalog_count:catalogCount,searched_count:catalog.papers.length,
    module_coverage:catalog.module_coverage || {},
    coverage_note:'Technical fields are optional. Zero matches may reflect missing or unreviewed information.' +
      (catalogCount!==catalog.papers.length ? ` The input contains ${catalog.papers.length} of ${catalogCount} catalog records.` : ''),
    ...(sortNotice ? {sort_notice:sortNotice} : {}),
    ...(query.active(parsed.state,'author_term')?{author_matches:papers.flatMap(p=>query.authorMatches(p,parsed.state.author_term).map(row=>({paper:p.id,...row})))}:{}),
    ...(values.entity==='papers'?{}:{linked_resources:resourceRows.length,linked_resource_papers:new Set(resourceRows.map(o=>o.paper)).size,matched_paper_count:papers.length,objects:values.ids?objects.map(({paper,type,id,kind})=>({paper,type,id,kind})):objects}),
    papers:values.ids ? papers.map(p=>p.id) : papers}, null, 2)+'\n');
}

try { main(); }
catch (error) { console.error(error.message); process.exitCode = 1; }
