/* Query grammar shared by the command UI and regression tests. */
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.CWM_QUERY = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';
  const aliases = {generate:'generation', understand:'understanding', related:'adjacent'};
  const trackValue = value => ({generation:'generate', understanding:'understand', adjacent:'related'}[value] || value);
  const tokenize = text => [...text.matchAll(/(?:[^\s"']+|"[^"\n]*"|'[^'\n]*')+/g)].map(match => ({raw:match[0], start:match.index, end:match.index + match[0].length}));
  const unquote = value => value.replace(/^(["'])(.*)\1$/, '$2');

  // 目录按论文收录，同一论文的不同 arXiv 版本共用一个编号。
  function arxivId(text) {
    const url = text.match(/^https?:\/\/(?:www\.)?arxiv\.org\/(?:abs|pdf|html)\/([^/?#]+)\/?(?:[?#].*)?$/i);
    const value = url ? url[1].replace(/\.pdf$/i, '') : text.replace(/^arxiv:/i, '');
    return value.match(/^(\d{4}\.\d{4,5})(?:v[1-9]\d*)?$/i)?.[1];
  }

  function fields(taxonomy, papers) {
    return {
      track: [{value:'generate', label:taxonomy.tracks.find(t => t.id === 'generation').name}, {value:'understand', label:taxonomy.tracks.find(t => t.id === 'understanding').name}, {value:'related', label:taxonomy.tracks.find(t => t.id === 'adjacent').name}],
      cat: taxonomy.categories.map(c => ({value:c.id, label:c.name})),
      scope: Object.entries(taxonomy.scopes).map(([value,label]) => ({value,label})),
      dim: taxonomy.dimensions.flatMap(d => Object.entries(d.values).map(([v,label]) => ({value:`${d.id}=${v}`, label:`${d.name} / ${label}`}))),
      collection: [...taxonomy.collection_sections, ...taxonomy.collections].map(c => ({value:c.id, label:c.name})),
      month: [...new Set(papers.filter(p => p.published).map(p => p.published.slice(0,7)))].sort().reverse().map(value => ({value,label:value})).concat({value:'unknown',label:'Date unconfirmed'}),
      code: [{value:'yes',label:'Code resource available'}, {value:'no',label:'No code resource found'}],
      data: [{value:'yes',label:'Data resource available'}, {value:'no',label:'No data resource found'}],
      weights: [{value:'yes',label:'Weights available'}, {value:'no',label:'No weights found'}],
      public_data: [{value:'yes',label:'Public dataset documented'}, {value:'no',label:'No public dataset documented'}],
      delivery: [{value:'streaming',label:'Causal observation streaming'}, {value:'world_streaming',label:'On-demand world expansion'}, {value:'unknown',label:'Delivery unconfirmed'}],
      classic: [{value:'yes',label:'Representative works'}, {value:'no',label:'Other works'}],
      resource: [{value:'available',label:'Any public resource'}, {value:'not_found',label:'No public resources found'}],
      sort: [{value:'newest',label:'Newest first'}, {value:'oldest',label:'Oldest first'}, {value:'title',label:'Title A-Z'}, {value:'stars',label:'Most starred'}]
    };
  }

  function parse(text, taxonomy, papers) {
    const allowed = fields(taxonomy, papers);
    const state = {q:'', arxiv:'all', track:'all', category:'all', scope:'all', collection:'all', month:'all', code:'all', data:'all', weights:'all', public_data:'all', delivery:'all', classic:'all', tag:'all', sort:'newest'};
    taxonomy.dimensions.forEach(d => { state[d.id] = 'all'; });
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
      if (key === 'cat' && value === 'a_streaming') { key='collection'; value='d_streaming'; }
      if (key === 'dim') {
        const parts = value.match(/^([a-z_]+)[=:](.+)$/);
        if (parts && (parts[1] === 'delivery' || taxonomy.dimensions.some(d => d.id === parts[1]))) { key = parts[1]; value = parts[2]; }
      }
      const dimension = taxonomy.dimensions.find(d => d.id === key);
      let valid = false, field = key;
      if (dimension) valid = Object.hasOwn(dimension.values, value);
      else if (key === 'track') { value = aliases[value] || value; valid = taxonomy.tracks.some(t => t.id === value); }
      else if (key === 'cat') { field = 'category'; valid = allowed.cat.some(c => c.value === value); }
      else if (key === 'resource') { field = 'tag'; valid = allowed.resource.some(c => c.value === value); }
      else if (allowed[key] && key !== 'dim') valid = allowed[key].some(c => c.value === value);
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
      const command = dimension ? `dim:${key}=${value}` : `${key}:${key === 'track' ? trackValue(value) : value}`;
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
      if (list) items = list.filter(item => item.value.startsWith(match[2]) || item.label.toLowerCase().includes(match[2])).map(item => ({text:`${key}:${item.value}`, label:item.label}));
    } else if (fragment && /^[a-z_]+$/.test(fragment)) {
      items = Object.keys(options).filter(key => key.startsWith(fragment)).map(key => ({text:`${key}:`, label:`Filter by ${key}`}));
    }
    return {start,end,items};
  }

  function fromParams(params, taxonomy, papers) {
    let query = params.get('q') || '';
    for (const key of ['arxiv','track','category','cat','scope','collection','month','code','data','weights','public_data','delivery','classic','sort',...taxonomy.dimensions.map(d => d.id)]) {
      if (params.has(key)) query = set(query, key === 'category' ? 'cat' : key, params.get(key), taxonomy, papers);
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
    const header = ['id','title','published','date_basis','type','track','category','scope','collections','benchmark_names','benchmark_protocols',...dimensions,'delivery','datasets','github_stars','source','summary'];
    const rows = papers.map(p=>({
      ...p,
      collections:p.collections.join('; '),
      benchmark_names:p.benchmarks.map(b=>b.name).join('; '),
      benchmark_protocols:p.benchmarks.length?JSON.stringify(p.benchmarks):'',
      ...Object.fromEntries(dimensions.map(d=>[d,p.dimensions[d].join('; ')])),
      delivery:deliveryModes(p).join('; '),
      datasets:p.datasets?.length?JSON.stringify(p.datasets):'',
      github_stars:p.github_stars?.length?JSON.stringify(p.github_stars):'',
      source:p.verification.source
    }));
    return [header,...rows.map(row=>header.map(key=>row[key]))].map(row=>row.map(csvCell).join(',')).join('\r\n')+'\r\n';
  }
  function deliveryModes(p) {
    return (p.model?.inference_acceleration?.techniques || []).filter(v=>['streaming','world_streaming'].includes(v));
  }
  function publicData(p) {
    return (p.datasets || []).some(d=>d.access==='public');
  }
  function starCount(p) {
    return p.github_stars?.length ? Math.max(...p.github_stars.map(r=>r.stars)) : null;
  }
  function datasetRows(p) {
    const datasets = p.datasets || [];
    const urls = new Set(datasets.map(d=>d.url));
    return [...datasets, ...p.resources.filter(r=>r.kind==='data'&&!urls.has(r.url)).map(r=>({
      name:'Indexed data resource',origin:'unknown',access:'unknown',scale:null,url:r.url
    }))];
  }
  return {parse, set, complete, fields, fromParams, tokenize, bibtex, csv, cardResources, deliveryModes, publicData, starCount, datasetRows};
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
  const inCollection = (p,id) => id==='all' || p.collections.includes(id) || p.collections.some(c=>collection(c).section===id);
  const labels = (p, id) => p.dimensions[id].map(v => dim(id).values[v]);
  const selected = new Set();
  const defaults = {q:'', arxiv:'all', track:'all', category:'all', collection:'all', scope:'all', month:'all', tag:'all', code:'all', data:'all', weights:'all', public_data:'all', delivery:'all', classic:'all', sort:'newest', view:'list', path:'all'};
  taxonomy.dimensions.forEach(d => { defaults[d.id] = 'all'; });
  let state = {...defaults};
  let toastTimer;
  let commandText = '', queryErrors = [], queryTerms = [], homeMonthTargets = [], homeScrollRows = [], monthFrame = 0, commandTimer;

  function loadState() {
    const params = new URLSearchParams(location.search);
    commandText = query.fromParams(params, taxonomy, papers);
    const parsed = query.parse(commandText, taxonomy, papers);
    state = {...defaults, ...parsed.state};
    queryErrors = parsed.errors;
    queryTerms = parsed.terms;
    if (['list','categories','benchmarks','datasets','matrix','timeline'].includes(params.get('view'))) state.view = params.get('view');
    if (taxonomy.reading_paths.some(p => p.id === params.get('path'))) state.path = params.get('path');
    if (location.hash === '#benchmark-entry') state.view = 'benchmarks';
  }

  function update(patch, reset=false) {
    commandText = $('#search').value;
    if (reset) { commandText = ''; state = {...defaults,view:state.view}; }
    for (const [key,value] of Object.entries(patch)) {
      if (key === 'view' || key === 'path') state[key] = value;
      else commandText = query.set(commandText, key === 'category' ? 'cat' : key === 'tag' ? 'resource' : key, value, taxonomy, papers);
    }
    commitCommand(commandText);
  }
  function filtered() {
    if (queryErrors.length) return [];
    const terms = queryTerms.map(t=>t.toLocaleLowerCase());
    const path = taxonomy.reading_paths.find(p=>p.id===state.path);
    const result = papers.filter(p=>{
      if (state.arxiv !== 'all' && p.arxiv !== state.arxiv) return false;
      const haystack = [p.title,p.short_title,...p.authors,p.summary,p.abstract,...(p.datasets||[]).flatMap(d=>[d.name,d.scale]),...p.collections.map(c=>collection(c).name),...p.benchmarks.flatMap(b=>[b.name,b.input,b.artifact,b.checks]),...p.cross_categories.map(c=>cat(c).name),cat(p.category).name,...taxonomy.dimensions.flatMap(d=>labels(p,d.id))].join(' ').toLocaleLowerCase();
      return terms.every(t=>haystack.includes(t)) &&
        (state.track==='all'||p.track===state.track) &&
        (state.category==='all'||p.category===state.category||p.cross_categories.includes(state.category)) &&
        inCollection(p,state.collection) &&
        (state.view!=='benchmarks'||p.benchmarks.length>0) &&
        (state.view!=='datasets'||query.datasetRows(p).length>0) &&
        (state.public_data==='all'||query.publicData(p)===(state.public_data==='yes')) &&
        (state.delivery==='all'||(state.delivery==='unknown'?query.deliveryModes(p).length===0:query.deliveryModes(p).includes(state.delivery))) &&
        (state.scope==='all'||p.scope===state.scope) &&
        ['code','data','weights'].every(kind=>state[kind]==='all'||p.resources.some(r=>r.kind===kind)===(state[kind]==='yes')) &&
        (state.classic==='all'||p.classic===(state.classic==='yes')) &&
        (state.tag==='all'||(state.tag==='classic'?p.classic:p.resource_status.status===state.tag)) &&
        (state.month==='all'||(p.published?p.published.slice(0,7):'unknown')===state.month) &&
        (!path||path.papers.includes(p.id)) &&
        taxonomy.dimensions.every(d=>state[d.id]==='all'||p.dimensions[d.id].includes(state[d.id]));
    });
    result.sort((a,b)=>{
      if(path && state.sort==='newest') return path.papers.indexOf(a.id)-path.papers.indexOf(b.id);
      if(state.sort==='stars') {
        const difference=(query.starCount(b)??-1)-(query.starCount(a)??-1);
        if(difference) return difference;
      }
      if(state.sort==='title') return a.title.localeCompare(b.title);
      if(!a.published && !b.published) return a.title.localeCompare(b.title);
      if(!a.published)return 1;if(!b.published)return -1;
      return (state.sort==='oldest'?1:-1)*a.published.localeCompare(b.published)||a.title.localeCompare(b.title);
    });
    return result;
  }
  function date(p) { return p.published || 'Date unconfirmed'; }
  function trackName(p) { return p.track==='generation'?'GENERATION':p.track==='understanding'?'UNDERSTANDING':'RELATED'; }
  function badge(p) {return `<span class="track-label ${esc(p.track)}">${trackName(p)}</span>`;}
  function icon(kind) {return `<svg class="status-icon" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><path d="${{available:'m5 12 4 4L19 6',not_found:'m6 6 12 12M6 18 18 6',classic:'m12 3 3 6 7 1-5 5 1 7-6-3-6 3 1-7-5-5 7-1Z'}[kind]}"/></svg>`;}
  function resourceBadge(p) {return `<span class="resource-badge ${p.resource_status.status}" title="${esc(p.resource_status.basis)}">${icon(p.resource_status.status)} ${p.resource_status.status==='available'?'Public resources':'Resources not found'}</span>${p.classic?`<span class="classic-badge" title="${esc(p.classic_note)}">${icon('classic')} Representative</span>`:''}`;}
  function resourceLabel(r) {if(r.kind==='paper' && /^https:\/\/(www\.)?arxiv\.org\//.test(r.url)) return 'arXiv'; return {paper:'Paper',code:'Code',project:'Project',data:'Data',weights:'Weights'}[r.kind]||r.kind;}
  function links(p, all=false, cardLinks=false) {
    const ordered=cardLinks?query.cardResources(p):p.resources;
    const list = all?ordered:ordered.slice(0,cardLinks?4:2);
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
  function matrix(items) {
    const columns=['code_role','dynamics','interaction','evaluation'];
    return `<div class="table-scroll" tabindex="0" aria-label="Paper mechanism matrix"><table><thead><tr><th>Research record</th>${columns.map(k=>`<th>${esc(dim(k).name)}</th>`).join('')}</tr></thead><tbody>${items.map(p=>`<tr><td><button class="matrix-title" data-detail="${esc(p.id)}">${esc(p.short_title)}</button><br><span class="muted">${esc(date(p))}</span><br>${compareButton(p)}</td>${columns.map(k=>`<td>${labels(p,k).map(v=>`<span class="tag">${esc(v)}</span>`).join(' ')}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
  }
  function benchmarkAtlas(items) {
    return `<p class="atlas-intro">Compare the task and evidence of success. Each row is a named suite within a research record. <a href="benchmarks.html">Reading guide ↗</a></p><div class="table-scroll" tabindex="0" aria-label="Benchmark protocol comparison"><table class="benchmark-table"><thead><tr><th>Benchmark / paper</th><th>Input → artifact</th><th>Evaluation evidence</th><th>Boundary / version</th></tr></thead><tbody>${items.flatMap(p=>p.benchmarks.map(b=>`<tr data-benchmark="${esc(p.id)}"><td><button class="matrix-title" data-detail="${esc(p.id)}">${esc(b.name)}</button><p class="muted">${esc(date(p))}</p>${compareButton(p)}</td><td><p>${esc(b.input)}</p><p class="artifact-arrow">↓ ${esc(b.artifact)}</p></td><td>${esc(b.checks)}</td><td>${esc(b.caveat)}<p><a href="${esc(b.source)}" target="_blank" rel="noopener noreferrer">Protocol ↗</a></p></td></tr>`)).join('')}</tbody></table></div>`;
  }
  function render() {
    renderCommandResults(filtered());
  }
  const bibtex = query.bibtex;
  function detail(id) {
    const p=byId.get(id);if(!p)return;
    $('#detail-content').innerHTML=`<div class="paper-meta">${badge(p)}<span>${esc(date(p))} · ${esc(p.type)}</span></div><h2 id="dialog-title">${esc(p.title)}</h2><p class="authors">${esc(p.authors.join(', ')||'See the official project for attribution.')}</p><div class="link-group">${links(p,true)}</div><h3>Why this work belongs here</h3><p class="detail-summary">${esc(p.summary)}</p><p class="muted">Primary: ${esc(cat(p.category).name)}${p.cross_categories.length?' · Also relevant to: '+p.cross_categories.map(c=>esc(cat(c).name)).join(', '):''}</p>${p.performance_note?`<p class="detail-note">${esc(p.performance_note)}</p>`:''}<dl class="dimensions-grid">${taxonomy.dimensions.map(d=>`<div><dt>${esc(d.name)}</dt><dd>${esc(labels(p,d.id).join(' · '))}</dd></div>`).join('')}</dl>${p.abstract?`<details><summary>Read the source abstract</summary><p class="abstract">${esc(p.abstract)}</p></details>`:''}<h3>Citation <button class="text-link" id="copy-citation">Copy BibTeX ↗</button></h3><pre class="bibtex" id="citation-text">${esc(bibtex(p))}</pre><p class="provenance">Source checked ${esc(p.verification.checked)} · ${p.verification.basis==='primary_abstract'?'arXiv metadata + abstract reviewed':'Official project reviewed'}. Classification is an editorial reading, not an independent reproduction. ${p.published?'Date = first arXiv submission.':'Publication date is unconfirmed; repository creation is not used as a publication date.'}<br><a href="${esc(p.verification.source)}" target="_blank" rel="noopener noreferrer">Source: ${esc(p.verification.source)}</a><br>Resource links are distinguished by type. A linked project or repository does not certify a runnable or open-source release.</p>`;
    $('#copy-citation').onclick=()=>copy(bibtex(p));
    const anchor=$('#detail-content .dimensions-grid');
    if (p.publication?.venue || p.github_stars?.length || p.publication?.badges?.length)
      anchor.insertAdjacentHTML('beforebegin',`<div class="world-resources"><span>${esc(p.publication?.venue||'')}</span>${impactBadges(p,true)}</div>`);
    if (p.datasets?.length) anchor.insertAdjacentHTML('beforebegin',`<section class="detail-datasets"><h3>Datasets</h3>${p.datasets.map(d=>`<p><strong>${esc(d.name)}</strong> · <span class="dataset-access ${esc(d.access)}">${esc(d.access)}</span> · ${esc(d.origin)}${d.scale?' · '+esc(d.scale):''}${d.url?` · <a href="${esc(d.url)}" target="_blank" rel="noopener noreferrer">Data ↗</a>`:''}</p>`).join('')}</section>`);
    if (p.model?.inference_acceleration) {
      const info=p.model.inference_acceleration;
      const modes=query.deliveryModes(p).map(v=>v==='streaming'?'Causal observation streaming':'On-demand world expansion');
      if (modes.length || info.note) anchor.insertAdjacentHTML('beforebegin',`<p class="detail-note"><strong>Delivery / inference:</strong> ${esc([...modes,info.note].filter(Boolean).join(' · '))}</p>`);
    }
    if(p.collections.length)anchor.insertAdjacentHTML('beforebegin',`<p class="muted">Indexes: ${p.collections.map(c=>esc(collection(c).name)).join(' · ')}</p>`);
    if(p.benchmarks.length)anchor.insertAdjacentHTML('beforebegin',`<section class="detail-benchmarks"><h3>Benchmark protocol</h3>${p.benchmarks.map(b=>`<h4>${esc(b.name)}</h4><dl><dt>Input</dt><dd>${esc(b.input)}</dd><dt>Submitted artifact</dt><dd>${esc(b.artifact)}</dd><dt>Evaluation evidence</dt><dd>${esc(b.checks)}</dd><dt>Boundary / version</dt><dd>${esc(b.caveat)}</dd></dl><a href="${esc(b.source)}" target="_blank" rel="noopener noreferrer">Protocol source ↗</a>`).join('')}</section>`);
    const basis={primary_abstract:'arXiv metadata + abstract reviewed',official_project:'Official project + available metadata reviewed',full_text:'Relevant full-text sections + metadata reviewed'};
    const provenance=$('#detail-content .provenance');
    provenance.innerHTML=`Source checked ${esc(p.verification.checked)} · ${esc(basis[p.verification.basis])}. Classification is an editorial reading, not an independent reproduction. ${p.published?'Date = first arXiv submission.':'Publication date is unconfirmed at day precision; repository creation is not used as a publication date.'}<br><a href="${esc(p.verification.source)}" target="_blank" rel="noopener noreferrer">Source: ${esc(p.verification.source)}</a><br>Resource links are distinguished by type. A linked project or repository does not certify a runnable or open-source release.`;
    $('#detail-dialog').showModal();
  }
  async function copy(text) {
    let fallback;
    try {
      if(navigator.clipboard && window.isSecureContext) await navigator.clipboard.writeText(text);
      else {fallback=document.createElement('textarea');fallback.value=text;(document.querySelector('dialog[open]')||document.body).append(fallback);fallback.select();if(!document.execCommand('copy'))throw new Error('copy');}
      toast('BibTeX copied.');
    } catch {toast('Select and copy the citation below.');}
    finally {fallback?.remove();}
  }
  function toast(message) {
    clearTimeout(toastTimer);
    (document.querySelector('dialog[open]')||document.body).append($('#toast'));
    $('#toast').textContent=message;$('#toast').hidden=false;
    toastTimer=setTimeout(()=>{$('#toast').hidden=true;},3000);
  }
  function compare() {
    const items=[...selected].map(id=>byId.get(id));
    const rows=[['Research direction',p=>taxonomy.tracks.find(t=>t.id===p.track).name],['Collection scope',p=>taxonomy.scopes[p.scope]],['Primary question',p=>cat(p.category).question],['Datasets',p=>query.datasetRows(p).map(datasetLabel).join(' | ')||'No dataset metadata indexed.'],...taxonomy.dimensions.map(d=>[d.name,p=>labels(p,d.id).join(' · ')]),...['name','input','artifact','checks','caveat'].map(k=>[{name:'Benchmark',input:'Benchmark input',artifact:'Submitted artifact',checks:'Evaluation evidence',caveat:'Evaluation boundary'}[k],p=>p.benchmarks.map(b=>b[k]).join(' · ')||'No named benchmark protocol indexed.']),['Reported runtime context',p=>p.performance_note||'No runtime comparison recorded.'],['Editorial insight',p=>p.summary]];
    $('#compare-content').innerHTML=`<p class="muted">Evaluation targets describe what the source measures. They are not pass/fail certifications. Timing claims require matching hardware, resolution and latency definitions.</p><div class="table-scroll" tabindex="0"><table><thead><tr><th>Dimension</th>${items.map(p=>`<th>${esc(p.short_title)}</th>`).join('')}</tr></thead><tbody>${rows.map(([name,fn])=>`<tr><th>${esc(name)}</th>${items.map(p=>`<td>${esc(fn(p))}</td>`).join('')}</tr>`).join('')}<tr><th>Source</th>${items.map(p=>`<td><div class="link-group">${links(p)}</div></td>`).join('')}</tr></tbody></table></div>`;
    $('#compare-dialog').showModal();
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
  function impactBadges(p, all=false) {
    const stars = p.github_stars || [];
    const visible = all ? stars : stars.slice(0,1);
    return visible.map(r=>`<a class="impact-badge star-badge" href="${esc(r.url)}" target="_blank" rel="noopener noreferrer" title="${esc(r.repository)}: ${r.stars.toLocaleString()} GitHub stars">★ ${r.stars.toLocaleString()}${all?' · '+esc(r.repository):''}</a>`).join('')
      + (p.publication?.badges || []).map(b=>`<a class="impact-badge" href="${esc(b.url)}" target="_blank" rel="noopener noreferrer">${esc(b.label)}</a>`).join('');
  }

  function datasetLabel(d) {
    return [d.name,d.access==='unknown'?'Access unconfirmed':d.access[0].toUpperCase()+d.access.slice(1),d.scale].filter(Boolean).join(' · ');
  }

  function datasetTable(items) {
    return `<div class="table-scroll" tabindex="0" aria-label="Dataset comparison"><table class="dataset-table"><thead><tr><th>Dataset / record</th><th>Origin</th><th>Access</th><th>Scale</th><th>Source</th></tr></thead><tbody>${items.flatMap(p=>query.datasetRows(p).map(d=>`<tr data-dataset="${esc(p.id)}"><td><button class="matrix-title" data-detail="${esc(p.id)}">${esc(d.name)}</button><p class="muted">${esc(p.short_title)}</p>${compareButton(p)}</td><td>${esc(d.origin)}</td><td><span class="dataset-access ${esc(d.access)}">${esc(d.access==='unknown'?'Unconfirmed':d.access)}</span></td><td>${esc(d.scale||'Not recorded')}</td><td>${d.url?`<a href="${esc(d.url)}" target="_blank" rel="noopener noreferrer">Data ↗</a>`:`<a href="${esc(p.verification.source)}" target="_blank" rel="noopener noreferrer">Paper ↗</a>`}</td></tr>`)).join('')}</tbody></table></div>`;
  }

  function worldCard(p) {
    const primary = p.resources.find(r=>r.kind==='paper') || p.resources[0];
    const resources = query.cardResources(p);
    const hasCode=p.resources.some(r=>r.kind==='code');
    const signature = (key,value,label=value) => `<button data-signature="${esc(key)}" data-value="${esc(value)}" aria-pressed="${state[key]===value}" aria-label="Filter ${esc(dim(key).name)}: ${esc(dim(key).values[value])}">${esc(label)}</button>`;
    return `<article class="paper-card${p.classic?' is-classic':''}" data-paper="${esc(p.id)}" data-track="${esc(p.track)}" data-month="${p.published?p.published.slice(0,7):'unknown'}">
      <div class="record-topline"><div class="record-flags"><span class="track-label ${esc(p.track)}">${esc(trackName(p))}</span><span class="scope-badge" title="Collection scope">${esc(taxonomy.scopes[p.scope])}</span>${p.classic?`<span class="classic-badge" title="${esc(p.classic_note)}">★ Representative</span>`:''}<span class="code-status ${hasCode?'has-code':'no-code'}" data-code-status="${hasCode?'available':'not_found'}" title="${hasCode?'Public code link indexed; license has not been verified.':'No public code link recorded. Other resources may be available.'}">${hasCode?'Code available':'No code link'}</span></div><time${p.published?` datetime="${esc(p.published)}"`:''}>${esc(p.published||'Date TBC')}</time></div>
      <div class="world-heading"><div class="world-heading-line"><h3><a href="${esc(primary.url)}" target="_blank" rel="noopener noreferrer">${highlighted(p.title)}</a></h3></div></div>
      <p class="paper-summary">${highlighted(p.summary)}</p>
      ${p.datasets?.length?`<div class="dataset-summary">${p.datasets.map(d=>`<span class="dataset-line">${esc(datasetLabel(d))}</span>`).join('')}</div>`:''}
      <div class="world-signature" role="group" aria-label="Filter by paper tags"><button data-command="category" data-value="${esc(p.category)}" aria-pressed="${state.category===p.category}">${esc(cat(p.category).name)}</button>${p.dimensions.representation.slice(0,1).map(v=>signature('representation',v,dim('representation').values[v])).join('')}</div>
      <div class="world-card-bottom"><div class="world-resources">${impactBadges(p)}${resources.map(r=>`<a href="${esc(r.url)}" data-resource="${esc(r.kind)}" target="_blank" rel="noopener noreferrer" aria-label="${esc(resourceLabel(r))} for ${esc(p.short_title)} (opens in a new tab)">${esc(resourceLabel(r))}<span aria-hidden="true">↗</span></a>`).join('')}</div><div class="world-actions"><button data-detail="${esc(p.id)}" title="Paper details" aria-label="Details for ${esc(p.short_title)}">${worldActionIcon('detail')}</button><button class="compare-toggle" data-compare="${esc(p.id)}" aria-pressed="${selected.has(p.id)}" title="Compare paper" aria-label="${selected.has(p.id)?'Remove':'Add'} ${esc(p.short_title)} ${selected.has(p.id)?'from':'to'} comparison">${worldActionIcon('compare')}</button><button data-cite="${esc(p.id)}" title="Copy BibTeX" aria-label="Copy BibTeX for ${esc(p.short_title)}">${worldActionIcon('cite')}</button></div></div></article>`;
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
    const topicTrack=state.track!=='all'?state.track:(taxonomy.categories.find(c=>c.id===state.category)?.track||'all');
    $('#direction-topics').hidden=topicTrack==='all';
    document.querySelectorAll('[data-topic-track]').forEach(button=>{button.hidden=button.dataset.topicTrack!==topicTrack;});
    document.querySelectorAll('[data-view]').forEach(button=>button.setAttribute('aria-pressed',String(button.dataset.view===state.view)));
    document.querySelectorAll('[data-facet]').forEach(select=>{
      const key=select.dataset.facet;
      select.value=state[key==='cat'?'category':key==='resource'?'tag':key];
    });
  }
  function commitCommand(text, push=true) {
    clearTimeout(commandTimer);
    commandText = text;
    const parsed = query.parse(text,taxonomy,papers);
    const {view,path} = state;
    state = {...defaults,...parsed.state,view,path};
    queryErrors=parsed.errors; queryTerms=parsed.terms;
    const params=new URLSearchParams();
    if(text.trim())params.set('q',text.trim());
    if(view!=='list')params.set('view',view);
    if(path!=='all')params.set('path',path);
    const next=location.pathname+(params.size?'?'+params:'');
    if(next!==location.pathname+location.search+location.hash)history[push?'pushState':'replaceState'](null,'',next);
    syncCommandControls(); render();
    const top=$('.command-header').offsetHeight;
    if(window.scrollY>top)window.scrollTo(0,top);
  }
  function renderCommandResults(items) {
    $('#result-count').textContent=`${items.length} papers`;
    $('#query-status').textContent=queryErrors.join(' ') || (state.sort==='stars'&&!papers.some(p=>query.starCount(p)!==null)?'Repository star counts are unavailable in this build.':'');
    $('#filter-done').textContent=`Show ${items.length} results`;
    const active=Object.entries(state).filter(([key,value])=>value!==defaults[key]&&!['q','view'].includes(key));
    $('#active-filters').innerHTML=active.map(([key,value])=>{
      let label=value;
      if(key==='category')label=cat(value)?.name||value;
      else if(key==='track')label=taxonomy.tracks.find(t=>t.id===value).name;
      else if(key==='collection')label=collection(value).name;
      else if(key==='scope')label=taxonomy.scopes[value];
      else if(dim(key))label=`${key}:${value}`;
      else if(key==='path')label=taxonomy.reading_paths.find(p=>p.id===value).title;
      else label=`${key}:${value}`;
      return `<button data-home-remove="${esc(key)}" aria-label="Remove ${esc(key)} filter: ${esc(label)}">${esc(label)} <span aria-hidden="true">&times;</span></button>`;
    }).join('')+(commandText||state.path!=='all'?'<button data-reset class="reset-query">Clear query</button>':'');
    const path=taxonomy.reading_paths.find(p=>p.id===state.path);
    $('#result-context').hidden=!path;
    $('#result-context').innerHTML=path?`<div><h2>${esc(path.title)}</h2><p>${esc(path.description)}</p></div><a href="readme.html#reading-guide">All reading paths ↗</a>`:'';
    if(!items.length)$('#paper-list').innerHTML=`<div class="empty-state"><span class="eyebrow">NO MATCHING WORLDS</span><h3>${queryErrors.length?'Finish or correct the command.':'Try another way into the world.'}</h3><p>Use fewer words, remove a filter, or try <code>track:generate</code>.</p><button data-reset class="button primary">Clear query</button></div>`;
    else if(state.view==='matrix')$('#paper-list').innerHTML=matrix(items);
    else if(state.view==='categories')$('#paper-list').innerHTML=categoryList(items);
    else if(state.view==='benchmarks')$('#paper-list').innerHTML=benchmarkAtlas(items);
    else if(state.view==='datasets')$('#paper-list').innerHTML=datasetTable(items);
    else if(state.view==='timeline') {
      const groups=new Map();
      [...items].sort((a,b)=>state.sort==='oldest'?(a.published||'9999').localeCompare(b.published||'9999'):(b.published||'').localeCompare(a.published||'')).forEach(p=>{const m=p.published?.slice(0,7)||'unknown';if(!groups.has(m))groups.set(m,[]);groups.get(m).push(p);});
      $('#paper-list').innerHTML=[...groups].map(([month,list])=>`<section><h3 class="timeline-heading">${esc(month==='unknown'?'Date unconfirmed':month)} <span class="muted">${list.length} papers</span></h3>${list.map(worldCard).join('')}</section>`).join('');
    } else $('#paper-list').innerHTML=items.map(worldCard).join('');
    $('#compare-tray').hidden=selected.size===0;
    $('#compare-count').textContent=`${selected.size} / 4 selected`;
    $('#compare-open').disabled=selected.size<2;
    renderCommitLog(items);
  }
  function renderCommitLog(items) {
    const months=new Map();
    items.forEach(p=>{const month=p.published?.slice(0,7)||'unknown';if(!months.has(month))months.set(month,[]);months.get(month).push(p.id);});
    const ordered=[...months].sort(([a],[b])=>a==='unknown'?1:b==='unknown'?-1:state.sort==='oldest'?a.localeCompare(b):b.localeCompare(a));
    homeMonthTargets=[];
    $('#month-nav').innerHTML=ordered.map(([month,ids])=>{
      let target=null;
      // All five renderers already expose detail IDs; annotate their first match.
      for(const id of ids) {
        target=$(`#paper-list [data-paper="${id}"]`)||$(`#paper-list [data-category-paper="${id}"]`)||$(`#paper-list [data-detail="${id}"]`)?.closest('tr');
        if(target)break;
      }
      if(!target)return '';
      target.id=`commit-${month}`;
      homeMonthTargets.push({month,target});
      return `<a href="#commit-${month}" data-month-link="${month}"><span>${month==='unknown'?'DATE TBC':month}</span><span>${ids.length.toString().padStart(2,'0')}</span></a>`;
    }).join('');
    $('#month-total').textContent=String(months.size).padStart(2,'0');
    homeMonthTargets.sort((a,b)=>a.target.getBoundingClientRect().top-b.target.getBoundingClientRect().top);
    const rows=[...document.querySelectorAll('#paper-list [data-paper], #paper-list [data-category-paper], #paper-list tr')];
    homeScrollRows=rows.flatMap(target=>{
      const id=target.dataset.paper||target.dataset.categoryPaper||target.querySelector('[data-detail]')?.dataset.detail;
      const p=byId.get(id);return p?[{month:p.published?.slice(0,7)||'unknown',target}]:[];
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
        {key:'code',value:'yes',label:'Public code',emoji:'\ud83d\udcbb',description:'Public code link available; license has not been verified'},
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
    const names={track:'Research track',cat:'Category',scope:'Collection scope',collection:'Research index',month:'Published month',code:'Code resources',data:'Data resources',weights:'Model weights',public_data:'Documented public data',delivery:'Optional delivery',classic:'Classic works',resource:'Public resources',sort:'Sort results'};
    const select=(key,label,options)=>`<label>${esc(label)}<select data-facet="${esc(key)}" id="${esc(key)}"><option value="${key==='sort'?'newest':'all'}">${key==='sort'?'Newest first':'Any / all'}</option>${options.filter(o=>key!=='sort'||o.value!=='newest').map(o=>`<option value="${esc(o.value)}">${esc(o.label)}</option>`).join('')}</select></label>`;
    $('#home-facets').innerHTML=Object.keys(names).map(key=>select(key,names[key],fields[key])).join('')+'<h3>COMPARE MECHANISMS / DIMENSIONS</h3>'+taxonomy.dimensions.map(d=>select(d.id,d.name,Object.entries(d.values).map(([value,label])=>({value,label})))).join('');
    const descriptions={arxiv:'Exact paper ID, e.g. 2612.06486. Paste an arXiv abstract, PDF or HTML link to match any version.',track:'generate | understand | related',cat:'Category IDs from the taxonomy',scope:'core | foundation | adjacent (peripheral scope; independent of direction)',dim:'dimension=value, e.g. feedback=training. Each dimension can also be a key.',collection:'Benchmark and infrastructure index IDs',month:'YYYY-MM | unknown',code:'yes | no (requires an actual code resource)',data:'yes | no (requires a data resource)',weights:'yes | no (requires a weights resource)',public_data:'yes | no (confirmed public dataset metadata)',delivery:'streaming | world_streaming | unknown',classic:'yes | no',resource:'available | not_found (includes projects, data and weights)',sort:'newest | oldest | title | stars'};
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
    $('#filter-open').onclick=()=>{commitCommand(input.value);hideSuggestions();$('#filter-dialog').showModal();};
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
    $('#filter-done').onclick=()=>$('#filter-dialog').close();
    $('#syntax-open').onclick=()=>$('#syntax-dialog').showModal();
    $('#detail-dialog').addEventListener('close',()=>{
      const url=new URL(location.href);
      if(url.searchParams.has('paper')){url.searchParams.delete('paper');history.replaceState(history.state,'',url);}
    });
    $('#quick-category').addEventListener('change',event=>update({category:event.target.value,track:'all'}));
    $('#home-facets').addEventListener('change',event=>{if(event.target.matches('[data-facet]'))update({[event.target.dataset.facet]:event.target.value});});
    $('#result-sort').addEventListener('change',event=>update({sort:event.target.value}));
    $('#compare-open').onclick=compare;
    $('#compare-clear').onclick=()=>{selected.clear();render();};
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
        $('#compare-tray').hidden=selected.size===0;$('#compare-count').textContent=`${selected.size} / 4 selected`;$('#compare-open').disabled=selected.size<2;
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
      const target=document.getElementById(`commit-${link.dataset.monthLink}`);
      const offset=$('.command-toolbar').offsetHeight+20;
      if(target)window.scrollTo({top:window.scrollY+target.getBoundingClientRect().top-offset,behavior:'instant'});
      updateCommitLog();
    });
    window.addEventListener('scroll',()=>{if(!monthFrame)monthFrame=requestAnimationFrame(updateCommitLog);},{passive:true});
    new ResizeObserver(()=>{document.body.style.setProperty('--toolbar-height',`${$('.command-toolbar').offsetHeight}px`);updateCommitLog();}).observe($('.command-toolbar'));
    window.addEventListener('popstate',()=>{clearTimeout(commandTimer);hideSuggestions();loadState();syncCommandControls();render();});
    loadState();syncCommandControls();render();
    const paperId=new URLSearchParams(location.search).get('paper');if(paperId)detail(paperId);
  }
  initCommandHome();
})();
