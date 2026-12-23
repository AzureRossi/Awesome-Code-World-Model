#!/usr/bin/env node
// Run the same query engine as the published research library.
const fs = require('node:fs');
const query = require('./query.js');
const queryExports = require('./query-export.js');

function main() {
  const {data, text, entity, format, ids, node, direct, sort} = JSON.parse(fs.readFileSync(0, 'utf8'));
  const {catalog, vocabularies, curation = catalog.curation || {}} = data;
  const catalogCount = catalog.catalog_count ?? catalog.papers.length;
  if (!Number.isInteger(catalogCount) || catalogCount < catalog.papers.length) throw Error('Invalid catalog count.');
  const parsed = query.parse(text, vocabularies, catalog.papers,curation);
  if (parsed.errors.length) throw Error(parsed.errors.join(' '));
  if(node&&!query.nodeMembers(curation,node,direct))throw Error('Unknown taxonomy node: '+node);
  const options={entity,curation,papers:catalog.papers,node,direct,sort};
  const {papers,objects}=query.select(catalog.papers,vocabularies,parsed,options);
  const counts=queryExports.selectionCounts(papers,objects,entity);
  const matchedFacts=entity!=='papers'||format!=='json'?[]:papers.flatMap(paper=>
    query.paperWitnesses(paper,parsed.state,options).map(({row,index,field,object,condition})=>({
      paper:paper.id,collection:field.path,index,
      ...(row.id?{id:row.id}:{}),...(object?{object}:{}),
      ...Object.fromEntries(['world_state','stage','dataset','subset','model','observer','scope','target','proxy','source_model','signal','timing','configuration']
        .filter(key=>Object.hasOwn(row,key)).map(key=>[key,row[key]])),
      ...(!ids?{row,condition:query.expression.print(condition)}:{})
    })));
  const sortNotice = query.sortNotice(catalog.papers, papers, sort||parsed.state.sort);
  if (sortNotice) console.error(sortNotice);
  if (format === 'csv') process.stdout.write(entity==='papers'?queryExports.csv(papers,vocabularies):queryExports.objectCsv(objects));
  else if (format === 'bibtex') process.stdout.write(papers.map(queryExports.bibtex).join('\n\n')+'\n');
  else process.stdout.write(JSON.stringify({publication:catalog.publication || 'preview',curated_at:catalog.curated_at, entity,...counts,catalog_count:catalogCount,searched_count:catalog.papers.length,
    module_coverage:catalog.module_coverage || {},
    coverage_note:'Technical fields are optional. Zero matches may reflect missing or unreviewed information.' +
      (catalogCount!==catalog.papers.length ? ` The input contains ${catalog.papers.length} of ${catalogCount} catalog records.` : ''),
    ...(sortNotice ? {sort_notice:sortNotice} : {}),
    ...queryExports.authorMatches(papers,parsed.state),
    ...(matchedFacts.length?{matched_facts:matchedFacts}:{}),
    ...(entity==='papers'?{}:{objects:ids?objects.map(({paper,type,id,kind})=>({paper,type,id,kind})):objects}),
    papers:ids ? papers.map(p=>p.id) : papers}, null, 2)+'\n');
}

try { main(); }
catch (error) { console.error(error.message); process.exitCode = 1; }
