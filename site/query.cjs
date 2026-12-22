#!/usr/bin/env node
// Run the same query engine as the published research library.
const fs = require('node:fs');
const query = require('./query.js');
const queryExports = require('./query-export.js');

function main() {
  const {data, text, entity, format, ids} = JSON.parse(fs.readFileSync(0, 'utf8'));
  const {catalog, vocabularies, curation = catalog.curation || {}} = data;
  const catalogCount = catalog.catalog_count ?? catalog.papers.length;
  if (!Number.isInteger(catalogCount) || catalogCount < catalog.papers.length) throw Error('Invalid catalog count.');
  const parsed = query.parse(text, vocabularies, catalog.papers,curation);
  if (parsed.errors.length) throw Error(parsed.errors.join(' '));
  const options={entity,curation,papers:catalog.papers};
  const {papers,objects}=query.select(catalog.papers,vocabularies,parsed,options);
  const counts=queryExports.selectionCounts(papers,objects,entity);
  const sortNotice = query.sortNotice(catalog.papers, papers, parsed.state.sort);
  if (sortNotice) console.error(sortNotice);
  if (format === 'csv') process.stdout.write(entity==='papers'?queryExports.csv(papers,vocabularies):queryExports.objectCsv(objects));
  else if (format === 'bibtex') process.stdout.write(papers.map(queryExports.bibtex).join('\n\n')+'\n');
  else process.stdout.write(JSON.stringify({publication:catalog.publication || 'preview',curated_at:catalog.curated_at, entity,...counts,catalog_count:catalogCount,searched_count:catalog.papers.length,
    module_coverage:catalog.module_coverage || {},
    coverage_note:'Technical fields are optional. Zero matches may reflect missing or unreviewed information.' +
      (catalogCount!==catalog.papers.length ? ` The input contains ${catalog.papers.length} of ${catalogCount} catalog records.` : ''),
    ...(sortNotice ? {sort_notice:sortNotice} : {}),
    ...queryExports.authorMatches(papers,parsed.state),
    ...(entity==='papers'?{}:{objects:ids?objects.map(({paper,type,id,kind})=>({paper,type,id,kind})):objects}),
    papers:ids ? papers.map(p=>p.id) : papers}, null, 2)+'\n');
}

try { main(); }
catch (error) { console.error(error.message); process.exitCode = 1; }
