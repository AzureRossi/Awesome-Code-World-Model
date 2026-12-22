/* Consistent citation, resource link and tabular projections. */
(function (root, factory) {
  const api = factory(typeof module === 'object' && module.exports ? require('./query.js') : root.CWM_QUERY);
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.CWM_EXPORTS = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function (query) {
  'use strict';
  const {identity, deliveryModes} = query;

  function bibtex(p) {
    const tex=s=>String(s).replace(/[\\{}%&#_$]/g,c=>({'\\':'\\textbackslash{}','{':'\\{','}':'\\}','%':'\\%','&':'\\&','#':'\\#','_':'\\_','$':'\\$'}[c]));
    const record = identity.preferredPublication(p);
    const keys = identity.recordKeys(record);
    const value = kind => keys.find(key=>key.startsWith(kind+':'))?.slice(kind.length+1);
    const arxiv = value('arxiv'), doi = value('doi');
    const type = ({conference:'inproceedings',workshop:'inproceedings',journal:'article'}[record?.type] || 'misc');
    const year = record ? record.year || record.date?.slice(0,4) : p.published?.slice(0,4);
    const soleReport = record?.type==='report' && p.publications.length===1;
    const link = identity.publicationUrl(record,p) || ((!record || soleReport) ? identity.primaryUrl(p) : '');
    const authors = identity.preferredAuthors(p);
    const fields = [['title', identity.preferredTitle(p)], ['author', authors.length ? authors.map(tex).join(' and ') : null], ['year', year]];
    if (record?.venue) fields.push([type==='article'?'journal':type==='inproceedings'?'booktitle':'howpublished',record.venue]);
    if (doi) fields.push(['doi',doi]);
    if (arxiv) fields.push(['eprint',arxiv],['archivePrefix','arXiv']);
    if (link) fields.push(['url',link]);
    function fieldValue(name,value) {
      if (name==='author') return value;
      if (name==='url') return value.replace(/[{}\\]/g,c=>encodeURIComponent(c));
      if (name==='doi' || name==='eprint') return value.replace(/[{}\\]/g,c=>tex(c));
      return tex(value);
    }
    return `@${type}{${p.id.replace(/-/g,'')},\n${fields.filter(([,value])=>value).map(([name,value])=>`  ${name} = {${fieldValue(name,value)}}`).join(',\n')}\n}`;
  }

  function cardResources(p) {
    const kinds = ['paper','code','data','weights','project','hf_paper','demo','blog','docs','source'];
    const resources = p.resources || [];
    const urls = new Set(resources.map(resource=>resource.url));
    const publicationLinks = [];
    for (const publication of p.publications || []) {
      const url = identity.publicationUrl(publication,p);
      if (url && !urls.has(url)) {
        publicationLinks.push({kind:'paper',url});
        urls.add(url);
      }
    }
    if (!publicationLinks.length && !resources.length && p.verification?.source) return [{kind:'source',url:p.verification.source}];
    return [...publicationLinks,...resources].sort((a,b)=>kinds.indexOf(a.kind)-kinds.indexOf(b.kind));
  }

  function csvCell(value) {
    const text = String(value ?? '');
    const safe = /^[=+\-@\t\r\n]/.test(text) ? "'" + text : text;
    return /[",\r\n]/.test(safe) ? '"' + safe.replace(/"/g,'""') + '"' : safe;
  }

  function csv(papers, vocabularies) {
    const dimensions = vocabularies.dimensions.map(d=>d.id);
    const structured=['tasks','track','contributions','worlds','code_usage','proxies','model_overview','models','conditioning','training','components','evaluations','module_coverage','hf_upvotes','resources','identifiers','publications','relations','author_statements'];
    const header = ['id','title','published','date_basis','scope','benchmark_names','benchmark_protocols',...dimensions,'delivery','datasets','github_stars','source','summary',...structured,'identifier_keys','preferred_publication','preferred_title','preferred_authors','record'];
    const rows = papers.map(p=>({
      ...p,
      benchmark_names:(p.benchmarks||[]).map(b=>b.name).join('; '),
      benchmark_protocols:p.benchmarks?.length?JSON.stringify(p.benchmarks):'',
      ...Object.fromEntries(dimensions.map(d=>[d,(p.dimensions?.[d]||[]).join('; ')])),
      delivery:deliveryModes(p).join('; '),
      datasets:p.datasets?.length?JSON.stringify(p.datasets):'',
      github_stars:p.github_stars?.length?JSON.stringify(p.github_stars):'',
      source:p.verification.source,
      identifier_keys:JSON.stringify(identity.paperKeys(p)),
      preferred_publication:identity.preferredPublication(p)?JSON.stringify(identity.preferredPublication(p)):'',
      preferred_title:identity.preferredTitle(p),
      preferred_authors:identity.preferredAuthors(p).join('; '),
      record:JSON.stringify(p),
      ...Object.fromEntries(structured.map(key=>[key,p[key]===undefined?'':JSON.stringify(p[key])]))
    }));
    return [header,...rows.map(row=>header.map(key=>row[key]))].map(row=>row.map(csvCell).join(',')).join('\r\n')+'\r\n';
  }
  function objectCsv(objects) {
    const header=['paper','type','id','kind','record','evaluations'];
    return [header,...objects.map(object=>header.map(key=>['record','evaluations'].includes(key)?JSON.stringify(object[key]):object[key]))].map(row=>row.map(csvCell).join(',')).join('\r\n')+'\r\n';
  }

  function selectionCounts(papers,objects,entity) {
    if(entity==='papers')return {count:papers.length,paper_count:papers.length};
    const records=objects.filter(o=>o.kind!=='resource');
    const links=objects.filter(o=>o.kind==='resource');
    return {count:records.length,paper_count:new Set(records.map(o=>o.paper)).size,
      linked_resources:links.length,linked_resource_papers:new Set(links.map(o=>o.paper)).size,matched_paper_count:papers.length};
  }

  function authorMatches(papers,state) {
    if(!query.active(state,'author_term'))return {};
    return {author_matches:papers.flatMap(p=>query.authorMatches(p,state.author_term).map(row=>({paper:p.id,...row})))};
  }

  return {bibtex, cardResources, csv, objectCsv, selectionCounts, authorMatches};
});
