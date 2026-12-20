#!/usr/bin/env node
// Run the same query engine as the published research library.
const fs = require('node:fs');
const path = require('node:path');
const {parseArgs} = require('node:util');
const query = require('../site/app.js');

function main() {
  const {values, positionals} = parseArgs({allowPositionals:true, options:{
    catalog:{type:'string', default:path.join(__dirname, '../dist/papers.json')},
    taxonomy:{type:'string'},
    path:{type:'string', default:'all'},
    view:{type:'string', default:'list'},
    format:{type:'string', default:'json'},
    ids:{type:'boolean', default:false},
    help:{type:'boolean', short:'h'}
  }});
  if (values.help) {
    console.log('Usage: node scripts/query.cjs [--catalog FILE] [--taxonomy FILE] [--path ID] [--view VIEW] [--format json|csv|bibtex] [--ids] "QUERY"');
    return;
  }
  const catalog = JSON.parse(fs.readFileSync(values.catalog, 'utf8'));
  const taxonomy = JSON.parse(fs.readFileSync(values.taxonomy || path.join(path.dirname(values.catalog), 'taxonomy.json'), 'utf8'));
  if (catalog.taxonomy_version && catalog.taxonomy_version !== taxonomy.version) throw Error('Catalog and taxonomy versions differ.');
  if (!['list','table','matrix','categories','timeline','benchmarks','datasets','tasks'].includes(values.view)) throw Error('Unknown view.');
  if (values.path !== 'all' && !taxonomy.reading_paths.some(p=>p.id===values.path)) throw Error('Unknown reading path.');
  if (!['json','csv','bibtex'].includes(values.format)) throw Error('Unknown export format.');
  if (catalog.papers.some(p=>p.verification.status!=='verified')) throw Error('Use a published catalog of human-reviewed records.');
  const parsed = query.parse(positionals.join(' '), taxonomy, catalog.papers);
  if (parsed.errors.length) throw Error(parsed.errors.join(' '));
  const papers = query.filterPapers(catalog.papers, taxonomy, parsed, {path:values.path, view:values.view});
  if (values.format === 'csv') process.stdout.write(query.csv(papers, taxonomy));
  else if (values.format === 'bibtex') process.stdout.write(papers.map(query.bibtex).join('\n\n')+'\n');
  else process.stdout.write(JSON.stringify({schema_version:catalog.schema_version, taxonomy_version:taxonomy.version,
    curated_at:catalog.curated_at, count:papers.length, catalog_count:catalog.papers.length,
    module_coverage:catalog.module_coverage || {},
    coverage_note:'Technical fields are optional. Zero matches may reflect missing or unreviewed information.',
    papers:values.ids ? papers.map(p=>p.id) : papers}, null, 2)+'\n');
}

try { main(); }
catch (error) { console.error(error.message); process.exitCode = 1; }
