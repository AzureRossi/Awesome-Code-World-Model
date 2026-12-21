/* Browser controls and state. */

(() => {
  'use strict';
  const {papers, vocabularies:taxonomy, curation={}, curated_at, module_coverage} = window.CWM_CATALOG;
  const $ = s => document.querySelector(s);
  const query = window.CWM_QUERY;
  const {esc} = window.CWM_VIEWS;
  const byId = new Map(papers.map(p => [p.id, p]));
  const dim = id => taxonomy.dimensions.find(d => d.id === id);
  const nodes=query.nodeEntries(curation);
  const tabs=(curation.tabs||[]).filter(tab=>tab.nodes.length);
  const selected = new Set();
  const openNodes=new Set();
  const treeContains=(list,id)=>list.some(node=>node.id===id||treeContains(node.children||[],id));
  const parse=text=>query.parse(text,taxonomy,papers,curation);
  const querySet=(text,key,value)=>query.set(text,key,value,taxonomy,papers,{explicitSort:true,curation});
  const defaults = {...parse('').state, view:'list', entity:'papers',mode:'discovery',tab:tabs[0]?.id||'',focusNode:''};
  const filterDefinitions = query.filterDefinitions(taxonomy,papers,curation);
  const displayKey='cwm-display';
  let displayParameterError='';
  let display={...query.presets.reading,fields:[...query.presets.reading.fields]};
  try { const saved=localStorage.getItem(displayKey); if(saved) display=query.validateDisplay(JSON.parse(saved)); } catch {}
  let state = {...defaults}, parsedQuery=parse('');
  let toastTimer;
  let commandText = '', distributionTargets = [], distributionRows = [], distributionFrame = 0, commandTimer;
  let lastResultIds=new Set();

  const specialKeys=['view','entity','mode','tab','focusNode'];
  function loadState() {
    const params = new URLSearchParams(location.search);
    displayParameterError='';
    if(params.has('fields')||params.has('density')){
      try {
        display=query.validateDisplay({...display,
          fields:params.has('fields')?(params.get('fields')?params.get('fields').split(','):[]):display.fields,
          density:params.get('density')||display.density});
      } catch {displayParameterError='Unsupported display fields or density in this URL.';}
    }
    // The URL's node names the selected Taxonomy pane. A node membership
    // constraint stays in q and never silently scopes a Discovery query.
    const inputs=new URLSearchParams(params);
    if (params.get('mode')==='taxonomy') inputs.delete('node');
    commandText = query.fromParams(inputs,taxonomy,papers,curation);
    parsedQuery=parse(commandText);
    const activeNode=params.get('mode')==='taxonomy'?params.get('node')||'':'';
    state = {...defaults,...parsedQuery.state,
      view:['list','table'].includes(params.get('layout'))?params.get('layout'):display.view,
      entity:['papers','benchmarks','datasets'].includes(params.get('entity'))?params.get('entity'):'papers',
      mode:params.get('mode')==='taxonomy'?'taxonomy':'discovery',
      tab:tabs.some(tab=>tab.id===params.get('tab'))?params.get('tab'):defaults.tab,
      focusNode:activeNode
    };
    if(state.focusNode){const moved=nodes.find(n=>n.id===state.focusNode);if(moved)state.tab=moved.tab;}
    if (!parsedQuery.tokens.some(t=>t.field==='sort')) state.sort=display.sort||'newest';
    if(history.state?.expanded) {openNodes.clear();for(const id of history.state.expanded)openNodes.add(id);}
    if(history.state?.selected) {
      selected.clear(); for(const id of history.state.selected)if(byId.has(id))selected.add(id);
    }
  }
  function saveDisplay() {
    try { localStorage.setItem(displayKey,JSON.stringify(display)); } catch {}
  }
  function remember() {
    history.replaceState({...history.state,expanded:[...openNodes],selected:[...selected],scroll:window.scrollY},'',location.href);
  }
  function update(patch, reset=false) {
    commandText = $('#search').value;
    if (reset) commandText='';
    for (const [key,value] of Object.entries(patch)) {
      if (specialKeys.includes(key)) state[key] = value;
      else commandText=querySet(commandText,key==='tag'?'resource':key,value);
    }
    const displayOnly=Object.hasOwn(patch,'view');
    if (displayOnly) {display.view=state.view;saveDisplay();}
    if (Object.hasOwn(patch,'sort')) {display.sort=patch.sort;saveDisplay();}
    commitCommand(commandText,true,!displayOnly);
  }
  function currentSort() {
    const members=query.membership(parsedQuery.state,curation);
    if(members&&!parsedQuery.tokens.some(t=>t.field==='sort'))return 'curation';
    return query.effectiveSort(parsedQuery,{sort:state.sort},members);
  }
  function queryOptions() {return {entity:state.entity,curation,sort:currentSort(),papers};}
  function filtered() {
    return query.filterPapers(papers,taxonomy,parsedQuery,queryOptions());
  }
  function render() {
    const taxonomyMode=state.mode==='taxonomy';
    $('#taxonomy-tabs').hidden=!taxonomyMode;
    $('#taxonomy-sidebar').hidden=!taxonomyMode;
    $('#taxonomy-content').hidden=!taxonomyMode;
    $('.command-toolbar').hidden=taxonomyMode;
    $('.commit-log').hidden=taxonomyMode;
    $('.command-results').hidden=taxonomyMode;
    document.body.dataset.mode=state.mode;
    document.querySelectorAll('.collection-links a').forEach(anchor=>{
      const href=anchor.getAttribute('href');
      if(href==='index.html'||href==='index.html?mode=taxonomy') {
        const target=href.includes('mode=taxonomy')?'taxonomy':'discovery';
        if(state.mode===target)anchor.setAttribute('aria-current','page');else anchor.removeAttribute('aria-current');
      }
    });
    if(taxonomyMode){lastResultIds=new Set(selected);renderTaxonomy();}
    else renderCommandResults(filtered());
  }
  function renderTaxonomy() {
    const tab=tabs.find(t=>t.id===state.tab)||tabs[0];
    const node=nodes.find(n=>n.id===state.focusNode&&n.tab===tab?.id);
    $('#taxonomy-tabs').innerHTML=tabs.map(t=>`<button class="${['benchmarks','datasets','surveys'].includes(t.id)?'topic-tab':''}" data-taxonomy-tab="${esc(t.id)}" aria-pressed="${tab?.id===t.id}">${esc(t.title)}</button>`).join('');
    if(!tab) {$('#taxonomy-content').textContent='No curated reading nodes are available.';return;}
    const sectionNodes=nodes.filter(n=>n.tab===tab.id);
    const tree=(list,level=0)=>list.map(item=>{
      const children=item.children||[];
      const button=`<button type="button" data-taxonomy-node="${esc(item.id)}" aria-current="${item.id===node?.id?'page':'false'}">${esc(item.title)} <span class="node-count">${esc(item.counts?.objects??0)}</span></button>`;
      const contains=treeContains(children,node?.id);
      return children.length?`<details data-tree-id="${esc(item.id)}"${contains||openNodes.has(item.id)||item.id===node?.id?' open':''}><summary>${button}</summary><div class="tree-children">${tree(children,level+1)}</div></details>`:`<div class="tree-leaf">${button}</div>`;
    }).join('');
    $('#taxonomy-tree').innerHTML=`<button type="button" data-taxonomy-node="" aria-current="${!node?'page':'false'}">Section overview</button>${tree(tab.nodes)}`;
    $('#taxonomy-mobile').innerHTML=`<option value="">${esc(tab.title)} · All questions</option>${sectionNodes.map(n=>`<option value="${esc(n.id)}">${esc(n.title)}</option>`).join('')}`;
    $('#taxonomy-mobile').value=node?.id||'';
    function memberItem(member) {
      const p=byId.get(member.paper);
      if(!p)return '';
      const object=member.dataset?p.datasets?.find(d=>d.id===member.dataset):member.benchmark?p.benchmarks?.find(b=>b.id===member.benchmark):null;
      return `<li><button class="node-paper" data-detail="${esc(p.id)}">${esc(object?.name||query.identity.preferredTitle(p))}</button>${object?`<span class="muted"> · ${esc(p.short_title)}</span>`:''}<p>${esc(member.reason)}</p>${object?`<button class="text-link" data-member-object="${esc(p.id+'/'+(member.dataset?'dataset':'benchmark')+'/'+object.id)}">View object ↗</button>`:''}</li>`;
    }
    function nodeCard(item,expanded=false) {
      const type=tab.id==='datasets'?'datasets':tab.id==='benchmarks'?'benchmarks':'papers';
      const directCount=item.members?.length||0;
      const reasons=(item.members||[]).map(memberItem);
      return `<article class="curation-node"><div class="node-heading"><p class="node-direction">${esc(item.direction||'')}</p><h3>${esc(item.title)}</h3><span class="node-count">${esc(item.counts?.objects??0)} members · ${esc(item.counts?.papers??0)} papers</span></div><p class="node-question">${esc(item.question)}</p><p class="muted">${esc(item.boundary)}</p>
      ${reasons.length?`<ul class="curation-members">${reasons.slice(0,expanded?reasons.length:3).join('')}</ul>`:''}
      ${!expanded&&reasons.length>3?`<button class="text-link" data-taxonomy-node="${esc(item.id)}">See all ${directCount} direct choices ↗</button>`:''}
      <div class="node-actions"><button class="button primary" data-node-members="${esc(item.id)}" data-node-entity="${type}">View members</button>
      ${item.children?.length&&directCount?`<button data-node-members="${esc(item.id)}" data-node-entity="${type}" data-direct="true">Direct members only</button>`:''}
      <button data-node-members="" data-node-entity="${type}">Explore all candidates</button></div>
      ${expanded&&item.children?.length?`<div class="node-children">${item.children.map(child=>nodeCard(child)).join('')}</div>`:!expanded&&item.children?.length?`<div class="node-children-links">${item.children.map(child=>`<button data-taxonomy-node="${esc(child.id)}">${esc(child.title)} ↗</button>`).join('')}</div>`:''}</article>`;
    }
    const cross=curation.cross_direction?.[tab.id]||[];
    const crossButton=cross.length?`<button data-cross-direction="${esc(tab.id)}" class="button">Cross-direction · ${cross.length} objects</button>`:'';
    const nodeMissing=state.focusNode&&!node?`<p class="query-status has-errors">This node has moved or was removed. Choose a current question.</p>`:'';
    $('#taxonomy-content').innerHTML=`<div class="taxonomy-heading"><div><p class="eyebrow">Curated reading</p><h2>${esc(tab.title)}</h2><p>Editorial selections illustrate research questions. Discovery includes every reviewed paper.</p></div>${crossButton}</div>${nodeMissing}${node?nodeCard(node,true):tab.nodes.map(item=>nodeCard(item)).join('')}`;
    $('#taxonomy-tree').querySelectorAll('details').forEach(details=>details.addEventListener('toggle',()=>{
      if(details.open)openNodes.add(details.dataset.treeId);else openNodes.delete(details.dataset.treeId);
    }));
    syncCompareTray();
  }
  function jumpToMembers(key,value,entity) {
    const returning=state.mode==='taxonomy';
    remember();
    state.mode='discovery';
    state.entity=entity;
    state.view=entity==='papers'?'list':'table';
    commitCommand(value?key+':'+value:'',true,true,returning);
    $('#search').focus({preventScroll:true});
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
  const bibtex = query.bibtex;
  function views() {
    return window.CWM_VIEWS.createViews(query, {papers, taxonomy, curation, state, display, selected, queryTerms:parsedQuery.terms});
  }
  function detail(id) {
    const paper = byId.get(id);
    if (!paper) return;
    $('#detail-content').innerHTML = views().paperDetail(paper);
    $('#copy-citation').onclick = () => copy(bibtex(paper));
    const url = new URL(location.href);
    url.searchParams.set('paper', id);
    history.replaceState(history.state, '', url);
    $('#detail-dialog').showModal();
  }
  function compare() {
    const items = [...selected].map(id => byId.get(id));
    $('#compare-content').innerHTML = views().comparison(items, $('#compare-differences').checked, $('#compare-hide-empty').checked);
    if (!$('#compare-dialog').open) $('#compare-dialog').showModal();
  }

  function syncCommandControls() {
    if ($('#search').value !== commandText) $('#search').value = commandText;
    $('#search-clear').hidden = !commandText;
    const active = Object.entries(parsedQuery.state).filter(([key,value])=>value!==defaults[key]&&!['q','sort'].includes(key));
    $('#filter-count').textContent = String(active.length+parsedQuery.invalidTokens.length);
    $('#filter-count').hidden = !active.length&&!parsedQuery.invalidTokens.length;
    $('#filter-open').classList.toggle('has-filters',active.length>0);
    document.querySelectorAll('[data-command]').forEach(button=>button.setAttribute('aria-pressed',String(state[button.dataset.command]===button.dataset.value)));
    document.querySelectorAll('button[data-mode]').forEach(button=>button.setAttribute('aria-pressed',String(button.dataset.mode===state.mode)));
    document.querySelectorAll('[data-entity]').forEach(button=>button.setAttribute('aria-pressed',String(button.dataset.entity===state.entity)));
    document.querySelectorAll('[data-view]').forEach(button=>button.setAttribute('aria-pressed',String(button.dataset.view===state.view)));
    document.querySelectorAll('[data-facet]').forEach(select=>{
      const key=select.dataset.facet;
      const field=query.stateKey(key);
      const value=key==='sort'?currentSort():state[field];
      select.value=value;
      if(select.selectedIndex<0) select.value='all';
    });
  }
  function commitCommand(text,push=true,scroll=true,returning=false) {
    clearTimeout(commandTimer);
    commandText=text;
    parsedQuery=parse(text);
    const context=Object.fromEntries(specialKeys.map(key=>[key,state[key]]));
    state={...defaults,...parsedQuery.state,...context};
    if(!parsedQuery.tokens.some(t=>t.field==='sort'))state.sort=display.sort||'newest';
    const params=new URLSearchParams();
    if(text.trim())params.set('q',text.trim());
    params.set('entity',state.entity);
    params.set('layout',state.view);
    params.set('fields',display.fields.join(','));
    params.set('density',display.density);
    if(state.mode==='taxonomy') {
      params.set('mode','taxonomy');params.set('tab',state.tab);
      if(state.focusNode)params.set('node',state.focusNode);
    }
    const next=location.pathname+(params.size?'?'+params:'');
    if(next!==location.pathname+location.search+location.hash) {
      const previousDepth=history.state?.returnDepth||0;
      remember();
      const returnDepth=returning?1:state.mode==='discovery'&&previousDepth?previousDepth+(push?1:0):0;
      history[push?'pushState':'replaceState']({selected:[...selected],expanded:[...openNodes],returnDepth},'',next);
    }
    syncCommandControls();render();
    const top=$('.command-header').offsetHeight;
    if(scroll&&window.scrollY>top)window.scrollTo(0,top);
  }
  function renderCommandResults(items) {
    const renderer = views();
    const objects=query.entityObjects(items,taxonomy,parsedQuery.state,queryOptions());
    const objectRows=objects.filter(o=>o.kind!=='resource'),linkRows=objects.filter(o=>o.kind==='resource');
    const objectPapers=new Set(objectRows.map(o=>o.paper)).size,linkPapers=new Set(linkRows.map(o=>o.paper)).size;
    $('#result-count').textContent=state.entity==='papers'?`${items.length} papers`:
      `${objectRows.length} ${state.entity} · ${objectPapers} papers${linkRows.length?' · '+linkRows.length+' data links from '+linkPapers+' papers':''}`;
    const sort=currentSort();
    $('#query-status').classList.toggle('has-errors',Boolean(parsedQuery.errors.length));
    $('#query-status').textContent=parsedQuery.errors.join(' ') || displayParameterError || query.sortNotice(papers,items,sort) ||
      (sort==='stars'?'Stars use official implementations where identified, otherwise highest associated repository.':'');
    if (!parsedQuery.errors.length) {
      const modules=[...new Set(filterDefinitions.filter(field=>field.module&&state[field.key]!=='all').map(field=>field.module))];
      const note=modules.map(module=>{
        const count=papers.filter(p=>['partial','reviewed'].includes(p.module_coverage?.[module]?.status)).length;
        return `${module}: ${count}/${papers.length}`;
      }).join(' · ');
      if(note)$('#query-status').textContent+=` Module review coverage (${note}). Missing facts can limit matches.`;
    }
    document.body.dataset.density=display.density;
    $('#display-open').disabled=state.entity!=='papers';
    $('#filter-done').textContent=`Show ${items.length} results`;
    const active=Object.entries(parsedQuery.state).filter(([key,value])=>value!==defaults[key]&&!['q','sort'].includes(key));
    $('#active-filters').innerHTML=active.map(([key,value])=>{
      const label=['node','node_direct'].includes(key)?nodes.find(n=>n.id===value)?.title||value:`${key}:${value}`;
      return `<button data-home-remove="${esc(key)}" aria-label="Remove ${esc(key)} filter: ${esc(label)}">${esc(label)} <span aria-hidden="true">&times;</span></button>`;
    }).join('')+parsedQuery.invalidTokens.map(token=>`<button data-remove-token="${esc(token.start)}" aria-label="Remove invalid filter">${esc(token.raw)} &times;</button>`).join('')+(commandText?'<button data-reset class="reset-query">Clear query</button>':'');
    const node=nodes.find(n=>n.id===parsedQuery.state.node||n.id===parsedQuery.state.node_direct);
    $('#result-context').hidden=!node;
    $('#result-context').innerHTML=node?`<div><h2>${esc(node.title)}</h2><p>${esc(node.question)} · ${parsedQuery.state.node_direct!=='all'?'Direct members':'Includes descendants'}</p></div><button data-return-node="${esc(node.id)}">Curated reading ↗</button>`:'';
    if(state.entity!=='datasets'&&query.active(parsedQuery.state,...query.datasetKeys))$('#query-status').textContent+=' Dataset conditions match paper-level data. Switch to Datasets to see matched objects.';
    if(state.entity!=='datasets'&&query.active(parsedQuery.state,'cross_direction')&&parsedQuery.state.cross_direction==='datasets')$('#query-status').textContent+=' Switch to Datasets for this object constraint.';
    $('#paper-list').innerHTML = renderer.results(items, sort, parsedQuery.errors.length > 0);
    lastResultIds=new Set(items.map(p=>p.id));
    syncCompareTray();
    renderDistribution(items);
  }
  function syncCompareTray() {
    const hidden=[...selected].filter(id=>!lastResultIds.has(id)).length;
    $('#compare-tray').hidden=selected.size===0;
    $('#compare-count').textContent=`${selected.size} / 4 selected${hidden?' · '+hidden+' hidden':''}`;
    $('#compare-open').disabled=selected.size<2;
  }
  function renderDistribution(items) {
    const months=new Map();
    const sort=currentSort();
    const groupLabels={title:'Title',stars:'Stars',upvotes:'Upvotes',dataset_count:'Datasets per paper',curation:'Curated order'};
    $('#distribution-label').textContent=groupLabels[sort]||'Published';
    items.forEach(p=>{const month=query.sortGroup(p,sort);if(!months.has(month))months.set(month,[]);months.get(month).push(p.id);});
    const ordered=[...months], max=Math.max(1,...ordered.map(([,ids])=>ids.length));
    distributionTargets=[];
    $('#month-nav').innerHTML=ordered.map(([month,ids],index)=>{
      let target=null;
      // All five renderers already expose detail IDs; annotate their first match.
      for(const id of ids) {
        target=$(`#paper-list [data-paper="${id}"]`)||$(`#paper-list [data-dataset="${id}"]`)||$(`#paper-list [data-benchmark="${id}"]`);
        if(target)break;
      }
      if(!target)return '';
      target.id=['newest','oldest'].includes(sort)?`commit-${month==='Date TBC'?'unknown':month}`:`distribution-${index}`;
      distributionTargets.push({month,target});
      return `<a href="#${esc(target.id)}" data-month-link="${esc(month)}" style="--group-share:${ids.length/max*100}%"><span>${esc(month)}</span><span>${ids.length}</span></a>`;
    }).join('');
    $('#month-total').textContent=String(months.size).padStart(2,'0');
    distributionTargets.sort((a,b)=>a.target.getBoundingClientRect().top-b.target.getBoundingClientRect().top);
    const rows=[...document.querySelectorAll('#paper-list [data-paper], #paper-list [data-dataset], #paper-list [data-benchmark]')];
    distributionRows=rows.flatMap(target=>{
      const id=target.dataset.paper||target.dataset.dataset||target.dataset.benchmark||target.querySelector('[data-detail]')?.dataset.detail;
      const p=byId.get(id);return p?[{month:query.sortGroup(p,sort),target}]:[];
    });
    updateDistribution();
  }
  function updateDistribution() {
    distributionFrame=0;
    if(!distributionTargets.length||!matchMedia('(min-width:1100px)').matches)return;
    const threshold=$('.command-toolbar').getBoundingClientRect().bottom+50;
    const rows=distributionRows.length?distributionRows:distributionTargets;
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
    updateDistribution();
  }
  function initializeControls() {
    $('#catalog-count').textContent=String(papers.length);
    $('#checked-date').textContent=`Updated ${curated_at}`;
    if(window.CWM_CATALOG.repository) {
      for(const link of document.querySelectorAll('#github-link, #github-home-link, #github-star-link, #github-end-link'))link.href=`https://github.com/${window.CWM_CATALOG.repository}`;
    }
    const tags=[{key:'code',value:'yes',label:'Code link'},{key:'public_data',value:'yes',label:'Public data'},{key:'weights',value:'yes',label:'Weights link'}];
    $('#browse-tags').innerHTML=tags.map(t=>`<button type="button" data-command="${t.key}" data-value="${t.value}" aria-pressed="false">${esc(t.label)}</button>`).join('');
    const fields=Object.fromEntries(filterDefinitions.map(field=>[field.key,field.options]));
    $('#quick-scope').innerHTML='<option value="all">All scopes</option>'+fields.scope.map(option=>`<option value="${esc(option.value)}">${esc(option.label)}</option>`).join('');
    $('#quick-year').innerHTML='<option value="all">All years</option>'+fields.year.map(option=>`<option value="${esc(option.value)}">${esc(option.label)}</option>`).join('');
    const select=({key,label,options})=>`<label>${esc(label)}<select data-facet="${esc(key)}" id="${esc(key)}"><option value="all">Any / all</option>${options.map(o=>`<option value="${esc(o.value)}" data-label="${esc(o.label)}">${esc(o.label)}</option>`).join('')}</select></label>`;
    const groupsByName=new Map();
    for(const field of filterDefinitions) {
      if(!field.group || field.visible===false || !field.options.length) continue;
      if(!groupsByName.has(field.group)) groupsByName.set(field.group,[]);
      groupsByName.get(field.group).push(field);
    }
    $('#home-facets').innerHTML=[...groupsByName].map(([title,fields])=>`<h3>${esc(title)}</h3>${fields.map(select).join('')}`).join('');
    $('#result-sort').innerHTML=fields.sort.map(s=>`<option value="${esc(s.value)}"${s.value==='stars'&&!papers.some(p=>query.starCount(p)!=null)||s.value==='upvotes'&&!papers.some(p=>p.hf_upvotes)?' disabled':''}>${esc(s.label)}</option>`).join('');
    $('#syntax-reference').innerHTML=filterDefinitions.filter(field=>field.help).map(({key,help})=>`<dt>${esc(key)}:</dt><dd>${esc(help)}</dd>`).join('');
  }

  function bindSearch() {
    let suggestions={items:[]}, suggestionIndex=0, composing=false;
    const input=$('#search'), popup=$('#completions');
    function hideSuggestions() {popup.hidden=true;input.setAttribute('aria-expanded','false');input.removeAttribute('aria-activedescendant');}
    function showSuggestions() {
      suggestions=query.complete(input.value,input.selectionStart??input.value.length,taxonomy,papers,curation);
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
    return hideSuggestions;
  }

  function bindFilters(hideSuggestions) {
    const input=$('#search');
    function updateFacetCounts() {
      for(const select of document.querySelectorAll('#home-facets select')) {
        const key=select.dataset.facet, field=query.stateKey(key);
        for(const option of select.options) {
          const value=option.value;
          const next={...parsedQuery,state:{...parsedQuery.state,[field]:value}};
          const count=query.matchingPapers(papers,taxonomy,next,queryOptions()).length;
          option.textContent=`${option.dataset.label||'Any / all'} (${count})`;
        }
      }
    }
    $('#filter-open').onclick=()=>{commitCommand(input.value);hideSuggestions();$('#filter-dialog').showModal();updateFacetCounts();};
    $('#filter-done').onclick=()=>$('#filter-dialog').close();
    $('#syntax-open').onclick=()=>$('#syntax-dialog').showModal();
    $('#quick-scope').addEventListener('change',event=>update({scope:event.target.value}));
    $('#quick-year').addEventListener('change',event=>update({year:event.target.value}));
    $('#home-facets').addEventListener('change',event=>{if(event.target.matches('[data-facet]')) {update({[event.target.dataset.facet]:event.target.value});updateFacetCounts();}});
    $('#result-sort').addEventListener('change',event=>update({sort:event.target.value}));
  }

  function download(content, name, type) {
    const url = URL.createObjectURL(new Blob([content], {type}));
    const link = document.createElement('a');
    link.href = url;
    link.download = name;
    link.click();
    setTimeout(()=>URL.revokeObjectURL(url), 1000);
  }
  function exportJson(content,name) {
    download(JSON.stringify(content,null,2)+'\n',name,'application/json');
  }

  function bindExports() {
    $('#export-bib').onclick = event => {
      event.preventDefault();
      download(filtered().map(bibtex).join('\n\n')+'\n', 'papers.bib', 'application/x-bibtex');
    };
    $('#export-csv').onclick = event => {
      event.preventDefault();
      const rows=filtered();download(state.entity==='papers'?query.csv(rows,taxonomy):query.objectCsv(query.entityObjects(rows,taxonomy,parsedQuery.state,queryOptions())), state.entity+'.csv', 'text/csv;charset=utf-8');
    };
    $('#export-json').onclick=()=>{$('#export-query').checked=false;$('#export-dialog').showModal();};
    $('#export-json-confirm').onclick=()=>{
      const records=filtered();
      const objects=query.entityObjects(records,taxonomy,parsedQuery.state,queryOptions());
      const selection={entity:state.entity,count:state.entity==='papers'?records.length:objects.filter(o=>o.kind!=='resource').length,paper_count:state.entity==='papers'?records.length:new Set(objects.filter(o=>o.kind!=='resource').map(o=>o.paper)).size,matched_paper_count:records.length,sort:currentSort(),layout:state.view};
      if ($('#export-query').checked) {selection.query=commandText;}
      exportJson({curated_at,catalog_count:papers.length,module_coverage,
        ...(query.active(parsedQuery.state,'author_term')?{author_matches:records.flatMap(p=>query.authorMatches(p,parsedQuery.state.author_term).map(row=>({paper:p.id,...row})))}:{}),selection,missing:'Absent optional fields have not been collected.',papers:records,...(state.entity==='papers'?{}:{objects})},'papers.json');
      $('#export-dialog').close();
    };
    $('#save-search').onclick=()=>{
      const text=commandText+(parsedQuery.tokens.some(t=>t.field==='sort')?'':(commandText?' ':'')+'sort:'+currentSort());
      const url=new URL(location.href);
      url.search='';
      url.hash='';
      url.searchParams.set('q',text);
      url.searchParams.set('layout',state.view);
      url.searchParams.set('entity',state.entity);
      url.searchParams.set('fields',display.fields.join(','));
      url.searchParams.set('density',display.density);
      copy(url.href,'Search link copied.');
    };
  }

  function bindSearchPresets() {
    $('#search-presets-open').onclick=()=>{$('#search-preset-status').textContent='';$('#search-presets-dialog').showModal();};
    $('#search-preset-export').onclick=()=>exportJson({query:commandText,entity:state.entity,layout:state.view,sort:currentSort(),mode:state.mode,display},'cwm-search.json');
    $('#search-preset-import').onclick=()=>$('#search-preset-file').click();
    $('#search-preset-file').onchange=async event=>{
      try {
        const file=event.target.files[0];
        if(!file||file.size>65536)throw Error('Invalid file.');
        const config=query.validateSearchPreset(JSON.parse(await file.text()),taxonomy,papers,curation);
        display={...config.display,sort:config.sort,view:config.layout};
        saveDisplay();
        Object.assign(state,{entity:config.entity,view:config.layout,mode:config.mode,tab:config.tab||defaults.tab,focusNode:config.focusNode||''});
        commitCommand(config.query,true,false);
        $('#search-preset-status').textContent='Search loaded.';
        $('#search-presets-dialog').close();
      } catch(error) {$('#search-preset-status').textContent=`Cannot load search. ${error.message}`;}
      event.target.value='';
    };
  }
  function bindDisplay() {
    const drawDisplay=()=>{
      $('#display-fields').innerHTML=Object.entries(query.displayFields).map(([key,field])=>`<label><input type="checkbox" value="${esc(key)}"${display.fields.includes(key)?' checked':''}> ${esc(field.title)}</label>`).join('');
      $('#display-density').value=display.density;
    };
    function applyDisplay(config) {
      const validated=query.validateDisplay(config);
      display={...validated,...(validated.sort===undefined&&display.sort?{sort:display.sort}:{})};
      if (validated.sort!==undefined) {
        commandText=querySet(commandText,'sort',validated.sort);
      }
      state.view=validated.view;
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
      applyDisplay({...readDisplay(),sort:undefined,view:state.view==='table'?'table':'list'});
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
      }catch{$('#display-status').textContent='Cannot load this view. Check the file and field names.';}
      event.target.value='';
    };
  }

  function bindGuide() {
    const tips=[
      'Narrow papers by topic, scope or documented facts.',
      'Choose a preset or Display to change fields.',
      'Export or load a view. Save search copies a query link.'
    ];
    let guideStep=0;
    function tour(index) {
      guideStep=index;
      $('#display-guide').hidden=index>=tips.length;
      $('#guide-tip').textContent=tips[index]||'';
      $('#guide-next').textContent=index===tips.length-1?'Done':'Next';
      if(index>=tips.length)try{localStorage.setItem('cwm-guide','done');}catch{}
    }
    $('#tour-open').onclick=()=>tour(0);
    $('#guide-next').onclick=()=>tour(guideStep+1);
    $('#guide-skip').onclick=()=>tour(tips.length);
    try {if(!localStorage.getItem('cwm-guide'))tour(0);} catch {tour(0);}
  }

  function bindInteractions(hideSuggestions) {
    const input=$('#search');
    $('#detail-dialog').addEventListener('close',()=>{
      const url=new URL(location.href);
      if(url.searchParams.has('paper')){url.searchParams.delete('paper');history.replaceState(history.state,'',url);}
    });
    $('#taxonomy-mobile').onchange=event=>update({focusNode:event.target.value});
    $('#compare-open').onclick=compare;
    $('#compare-clear').onclick=()=>{selected.clear();render();remember();};
    $('#compare-differences').onchange=compare;
    $('#compare-hide-empty').onchange=compare;
    $('#compare-export').onclick=()=>{
      const items=[...selected].map(id=>byId.get(id));
      const renderer=views();
      exportJson({fields:display.fields,papers:items.map(p=>({
        id:p.id,title:p.title,source:p.verification.source,
        fields:Object.fromEntries(display.fields.map(key=>[key,renderer.fieldValue(p,key)]))
      }))},'paper-comparison.json');
    };
    document.addEventListener('click',event=>{
      const b=event.target.closest('button');if(!b)return;
      if(b.hasAttribute('data-command')) {
        const field=b.dataset.command;const active=b.getAttribute('aria-pressed')==='true';
        update({[field]:active?'all':b.dataset.value});hideSuggestions();
      }
      if(b.hasAttribute('data-signature')){update({[b.dataset.signature]:b.dataset.value});input.focus({preventScroll:true});hideSuggestions();}
      if(b.hasAttribute('data-view'))update({view:b.dataset.view});
      if(b.hasAttribute('data-entity'))update({entity:b.dataset.entity});
      if(b.hasAttribute('data-mode'))update({mode:b.dataset.mode});
      if(b.hasAttribute('data-taxonomy-tab'))update({tab:b.dataset.taxonomyTab,focusNode:''});
      if(b.hasAttribute('data-taxonomy-node')){event.preventDefault();update({focusNode:b.dataset.taxonomyNode});}
      if(b.hasAttribute('data-node-members'))jumpToMembers(b.dataset.direct?'node_direct':'node',b.dataset.nodeMembers,b.dataset.nodeEntity);
      if(b.hasAttribute('data-cross-direction'))jumpToMembers('cross_direction',b.dataset.crossDirection,b.dataset.crossDirection);
      if(b.hasAttribute('data-member-object'))jumpToMembers('object',b.dataset.memberObject,b.dataset.memberObject.includes('/dataset/')?'datasets':'benchmarks');
      if(b.hasAttribute('data-return-node')){
        const depth=history.state?.returnDepth;
        if(Number.isInteger(depth)&&depth>0)history.go(-depth);
        else {const n=nodes.find(n=>n.id===b.dataset.returnNode);if(n)update({mode:'taxonomy',tab:n.tab,focusNode:n.id});}
      }
      if(b.hasAttribute('data-home-remove'))update({[b.dataset.homeRemove]:'all'});
      if(b.hasAttribute('data-remove-token')){
        const start=Number(b.dataset.removeToken);
        commitCommand(query.tokenize(commandText).filter(token=>token.start!==start).map(token=>token.raw).join(' '));
      }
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
          button.innerHTML=button.closest('.world-actions')?views().worldActionIcon('compare'):(selected.has(id)?'Selected':'+ Compare');
        });
        syncCompareTray();remember();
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
      if((event.key==='/'&&!editing)||((event.ctrlKey||event.metaKey)&&event.key.toLowerCase()==='k')) {event.preventDefault();if(state.mode==='taxonomy')update({mode:'discovery'});input.focus();}
      if(event.key==='Escape'&&(!editing||event.target===input)) {event.preventDefault();update({},true);hideSuggestions();input.focus();}
    });
    $('#month-nav').addEventListener('click',event=>{
      const link=event.target.closest('[data-month-link]');if(!link)return;event.preventDefault();
      jumpToGroup(link.getAttribute('href').slice(1));
    });
    window.addEventListener('scroll',()=>{if(!distributionFrame)distributionFrame=requestAnimationFrame(updateDistribution);},{passive:true});
    new ResizeObserver(()=>{document.body.style.setProperty('--toolbar-height',`${$('.command-toolbar').offsetHeight}px`);updateDistribution();}).observe($('.command-toolbar'));
    window.addEventListener('popstate',()=>{clearTimeout(commandTimer);hideSuggestions();loadState();syncCommandControls();render();requestAnimationFrame(()=>{if(location.hash.startsWith('#commit-'))jumpToGroup(location.hash.slice(1));else window.scrollTo(0,history.state?.scroll||0);});});
  }

  function init() {
    initializeControls();
    const hideSuggestions=bindSearch();
    bindFilters(hideSuggestions);
    bindExports();
    bindSearchPresets();
    bindDisplay();
    bindGuide();
    bindInteractions(hideSuggestions);
    loadState();syncCommandControls();render();
    if(location.hash.startsWith('#commit-'))requestAnimationFrame(()=>jumpToGroup(location.hash.slice(1)));
    const paperId=new URLSearchParams(location.search).get('paper');if(paperId)detail(paperId);
  }
  init();
})();
