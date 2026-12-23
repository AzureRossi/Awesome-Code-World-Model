/* Browser controls and state. */

(() => {
  'use strict';
  const {papers, vocabularies, curation={}, taxonomy_html:taxonomyHtml={tabs:{},nodes:{}}, curated_at, module_coverage} = window.CWM_CATALOG;
  const $ = s => document.querySelector(s);
  const siteUrl=location.protocol==='file:'?document.body.dataset.siteUrl:new URL('./',location.href).href;
  const query = window.CWM_QUERY;
  const searchUI = window.CWM_SEARCH_UI;
  const queryExports = window.CWM_EXPORTS;
  searchUI.configure(vocabularies.fields);
  const {esc} = window.CWM_VIEWS;
  const byId = new Map(papers.map(p => [p.id, p]));
  const nodes=query.nodeEntries(curation);
  const tabs=(curation.tabs||[]).filter(tab=>tab.nodes.length);
  const selected = new Set();
  const parse=text=>query.parse(text,vocabularies,papers,curation);
  const querySet=(text,key,value)=>query.set(text,key,value,vocabularies,papers,{explicitSort:true,curation});
  const defaults = {...parse('').state, view:'list',mode:'paper-index',tab:tabs[0]?.id||'',focusNode:''};
  const filterDefinitions = query.filterDefinitions(vocabularies,papers,curation);
  const facetDefinitions=new Map(filterDefinitions.filter(field=>field.path&&!['search_text','author_text'].includes(field.path)).map(field=>[field.path,field]));
  const facetOptionValue=(field,value)=>JSON.stringify(field.type==='boolean'?({yes:true,no:false,unknown:null}[value]):['integer','number'].includes(field.type)?Number(value):value);
  const facetFieldLabel=field=>/^(technical_details|dataset_scales|dataset_releases|training_data_uses|evaluation_comparisons|world_observability|world_persistence|world_feedback|training_model_updates)\./.test(field.path)?field.path:field.label;
  const topicTitles=new Map(nodes.map(node=>[node.id,node.title]));
  function facetCaption(field,value){
    if(value==='missing')return 'Not recorded';
    if(value==='exists')return 'Recorded';
    const raw=JSON.parse(value);
    if(raw===null)return 'Unknown';
    if(typeof raw==='boolean')return raw?'Yes':'No';
    if(field.path==='taxonomy')return topicTitles.get(raw)||String(raw);
    return field.options?.find(option=>facetOptionValue(field,option.value)===value)?.label||String(raw);
  }
  const displayKey='cwm-display', widthKey='cwm-column-widths';
  let columnWidths={};
  try { columnWidths=JSON.parse(localStorage.getItem(widthKey)||'{}')||{}; } catch {}
  let displayParameterError='';
  let display;
  let state = {...defaults}, parsedQuery=parse(''), validQuery=parsedQuery, queryErrors=[];
  let toastTimer;
  let commandText = '', attemptedText = '', commandTimer, queryEditor, closeQueryHelp, distributionRows = [], distributionFrame = 0;
  const yearExpansion=new Map();
  let groupJump;
  let lastResultIds=new Set();

  const specialKeys=['view','mode','tab','focusNode','sort'];
  function loadState() {
    const params = new URLSearchParams(location.search);
    displayParameterError='';
    display=searchUI.defaultDisplay();
    try{
      const saved=JSON.parse(localStorage.getItem(displayKey));
      if(saved)display=searchUI.validateDisplay(saved);
    }catch{displayParameterError='Stored display preferences could not be loaded.';}
    for(const [param,kind] of [['fields','fields'],['tags','tags'],['cfields','compareFields']]){
      if(!params.has(param))continue;
      try{display=searchUI.validateDisplay({...display,[kind]:params.get(param)?params.get(param).split(','):[]});}
      catch{displayParameterError='Unsupported display fields in this URL.';}
    }
    readView(params);
    const taxonomy=params.get('mode')==='taxonomy'||params.has('tab');
    // The URL's node names the current reading position. A node membership
    // constraint stays in q and never silently scopes a Paper Index query.
    const inputs=new URLSearchParams(params);
    if (taxonomy) for(const key of ['node','tab','mode'])inputs.delete(key);
    // View-only parameters are not query terms.
    for(const key of ['trend','widths','select','compare','cfields','cwidths','density','paper'])inputs.delete(key);
    let requested;
    try{requested=searchUI.fromParams(inputs,vocabularies,papers,curation);}catch(error){requested=params.get('q')||[...inputs.entries()].map(([k,v])=>k+':'+v).join(' ');displayParameterError=error.message;}
    const candidate=parse(requested);
    queryErrors=candidate.errors;
    if(!queryErrors.length){commandText=requested;validQuery=candidate;}
    parsedQuery=validQuery;
    attemptedText=requested;
    queryEditor.setText(requested,false);
    queryEditor.diagnostics(candidate.diagnostics||[]);
    const activeNode=taxonomy?params.get('node')||'':'';
    state = {...defaults,...parsedQuery.state,
      view:params.get('layout')==='table'?'table':'list',
      mode:taxonomy?'taxonomy':'paper-index',
      tab:tabs.some(tab=>tab.id===params.get('tab'))?params.get('tab'):defaults.tab,
      focusNode:activeNode
    };
    if(state.focusNode){const moved=nodes.find(n=>n.id===state.focusNode);if(moved)state.tab=moved.tab;else state.focusNode='';}
    state.sort=query.sortOptions.some(o=>o.value===params.get('sort'))?params.get('sort'):'curation';
    if(!params.has('select')&&!params.has('compare')){selected.clear();try{for(const id of JSON.parse(sessionStorage.getItem('cwm-selection')||'[]'))if(byId.has(id))selected.add(id);}catch{}}
  }
  function saveDisplay() {
    try { localStorage.setItem(displayKey,JSON.stringify(display)); } catch {}
  }
  function remember() {
    history.replaceState({...history.state,selected:[...selected],scroll:window.scrollY},'',location.href);
  }
  function update(patch, reset=false) {
    const modifiesQuery=reset||Object.keys(patch).some(key=>!specialKeys.includes(key));
    if(!reset)commitDraft();
    if(modifiesQuery&&!reset&&queryErrors.length){toast('Correct the query before changing filters, or clear it.');syncCommandControls();return;}
    let next=reset?'':commandText;
    for (const [key,value] of Object.entries(patch)) {
      if (specialKeys.includes(key)) state[key] = value;
      else {try{next=querySet(next,key,value);}catch(error){toast(error.message);return;}}
    }
    const displayOnly=Object.hasOwn(patch,'view');
    commitCommand(next,true,!displayOnly,false,!modifiesQuery&&queryErrors.length>0);
  }
  function currentSort(parsed=parsedQuery) {
    const members=query.membership(parsed.state,curation);
    return query.effectiveSort(parsed,{sort:state.sort},members);
  }
  function queryOptions(parsed=parsedQuery) {return {curation,sort:currentSort(parsed),papers};}
  function selection() {
    return query.select(papers,vocabularies,parsedQuery,queryOptions());
  }
  function render(result) {
    const taxonomyMode=state.mode==='taxonomy';
    $('#taxonomy-sidebar').hidden=!taxonomyMode;
    $('#taxonomy-content').hidden=!taxonomyMode;
    $('.command-toolbar').hidden=taxonomyMode;
    $('.command-results').hidden=taxonomyMode;
    $('.commit-log').hidden=taxonomyMode;
    $('#index-heading').hidden=taxonomyMode;
    if(!taxonomyMode){
      if(!$('#news').childElementCount)renderNews();
      if(renderedTrend!==trendParam()||(!trend.open&&$('#trend-popover')))renderHighlights();
    }
    $('#news').hidden=taxonomyMode||!$('#news').childElementCount;
    $('#highlights').hidden=taxonomyMode||!$('#highlights').childElementCount;
    document.body.dataset.mode=state.mode;
    document.querySelectorAll('.view-tabs a[data-mode-link]').forEach(anchor=>{
      if(state.mode===anchor.dataset.modeLink)anchor.setAttribute('aria-current','page');else anchor.removeAttribute('aria-current');
    });
    if(taxonomyMode){lastResultIds=new Set(selected);renderTaxonomy();}
    else renderCommandResults(result||selection());
  }
  // Keep one article in the DOM. Only the active chapter expands in the contents.
  function renderTaxonomy() {
    const count=n=>`<span class="node-count" aria-label="${esc(n)} ${n===1?'paper':'papers'}">${esc(n)}</span>`;
    const tabPapers=t=>new Set(t.nodes.flatMap(n=>(n.all_members||[]).map(m=>m.paper))).size;
    if(!tabs.length) {$('#taxonomy-content').textContent='No taxonomy sections are available.';return;}
    const tree=list=>list.map(item=>{
      const children=item.children||[];
      return `<div class="tree-item"><button type="button" data-taxonomy-node="${esc(item.id)}" aria-current="false"><span>${esc(item.title)}</span>${count(item.counts?.papers??0)}</button>${children.length?`<div class="tree-children">${tree(children)}</div>`:''}</div>`;
    }).join('');
    $('#taxonomy-tree').innerHTML=tabs.map(t=>`<div class="toc-section">
      <button type="button" class="toc-section-head" data-taxonomy-tab="${esc(t.id)}" aria-current="false"><span>${esc(t.title)}</span>${count(tabPapers(t))}</button>
      <div class="toc-nodes" hidden>${tree(t.nodes)}</div></div>`).join('');
    $('#taxonomy-mobile').innerHTML=tabs.map(t=>`<optgroup label="${esc(t.title)}"><option value="tab:${esc(t.id)}">${esc(t.title)} · overview</option>${nodes.filter(n=>n.tab===t.id).map(n=>`<option value="${esc(n.id)}">${esc(n.title)}</option>`).join('')}</optgroup>`).join('');
    const renderer=views();
    function member(m) {
      const p=byId.get(m.paper);
      if(!p)return '';
      const object=m.dataset?query.technical(p).datasets?.find(d=>d.id===m.dataset):m.benchmark?query.technical(p).benchmarks?.find(b=>b.id===m.benchmark):null;
      return renderer.memberCard(p,m,object);
    }
    function section(item,depth=0) {
      const members=(item.members||[]).map(member).join('');
      const total=item.counts?.papers??0;
      const papers=total===1?'1 paper':`${total} papers`;
      const link=total?`<button type="button" class="node-count" data-node-members="${esc(item.id)}" title="View in Paper Index" aria-label="View ${papers} on ${esc(item.title)} in Paper Index">${papers} <span aria-hidden="true">→</span></button>`:'';
      const tag=depth?'h4':'h3';
      const heading=`<header class="topic-heading"><${tag}>${esc(item.title)}</${tag}>${link}</header>`;
      const text=taxonomyHtml.nodes[item.id]||'';
      return `<section class="taxonomy-node depth-${depth}" id="node-${esc(item.id)}" data-node="${esc(item.id)}">${heading}
        ${text?`<div class="node-prose">${text}</div>`: ''}
        ${members?`<ul class="member-list">${members}</ul>`:''}${(item.children||[]).map(child=>section(child,depth+1)).join('')}</section>`;
    }
    $('#taxonomy-content').innerHTML=tabs.map(tab=>`<section class="taxonomy-chapter" data-chapter="${esc(tab.id)}">
      <header class="taxonomy-intro"><h2 class="taxonomy-title" id="chapter-${esc(tab.id)}">${esc(tab.title)}</h2>
      ${taxonomyHtml.tabs[tab.id]?`<div class="node-prose">${taxonomyHtml.tabs[tab.id]}</div>`:''}</header>
      ${tab.nodes.map(item=>section(item)).join('')}</section>`).join('');
    syncTaxonomyToc();
    scheduleDistribution();
    syncCompareTray();
  }
  // Trending ranks papers by community metric gains within a period, read from daily snapshots
  // (metrics.js). Week (Mon–Sun) and Month are calendar periods; Any is an inclusive custom range.
  const shiftDate=(iso,days)=>new Date(Date.parse(iso+'T00:00:00Z')+days*864e5).toISOString().slice(0,10);
  const spanDays=(from,to)=>Math.round((Date.parse(to)-Date.parse(from))/864e5)+1;
  const monthEnd=month=>new Date(Date.UTC(+month.slice(0,4),+month.slice(5,7),0)).toISOString().slice(0,10);
  const shiftMonth=(month,n)=>new Date(Date.UTC(+month.slice(0,4),+month.slice(5,7)-1+n,1)).toISOString().slice(0,7);
  function period(mode,iso) {
    if(mode==='week'){const start=shiftDate(iso,-((new Date(iso+'T00:00:00Z').getUTCDay()+6)%7));return [start,shiftDate(start,6)];}
    if(mode==='month')return [iso.slice(0,7)+'-01',monthEnd(iso.slice(0,7))];
    return [iso,iso];
  }
  const trendModes=[['week','Week'],['month','Month'],['any','Any']];
  const TREND_TOP=10, TREND_WEIGHTS={hf:0.6,stars:0.4};
  const trend={open:false,draft:null};
  let renderedTrend;
  const metrics=window.CWM_METRICS;
  const metricDays=new Set(), metricMonths=new Set();
  if(metrics?.last) {
    for(const entry of Object.values(metrics.papers)) {
      for(const key of Object.keys(TREND_WEIGHTS)) {
        for(const day of entry[key]?.observed_days||[]) {
          metricDays.add(day);
          metricMonths.add(day.slice(0,7));
        }
      }
    }
  }
  // A compressed change point is valid on a day only when it was observed on that day.
  function valueAt(series,day) {
    if(!series)return null;
    if(series.observed_days.includes(day)) {
      const point=series.changes.findLast(([d])=>d<=day);
      if(point)return {day,value:point[1],estimated:false};
    }
    const estimated=series.estimate?.daily.find(([d])=>d===day);
    return estimated?{day,value:estimated[1],estimated:true}:null;
  }
  function gain(series,from,to,paper) {
    const end=valueAt(series,to);
    if(!end)return null;
    let start=valueAt(series,shiftDate(from,-1)), partial=false;
    if(!start) {
      const created=series.estimate?.created_at.slice(0,10);
      if(created&&created>=from&&created<=to&&series.estimate.daily[0][0]===created) {
        // The repository did not exist before its verified creation date.
        start={day:created,value:0,estimated:true};
      } else if(paper.published&&paper.published>=from&&paper.published<=to) {
        const first=series.observed_days[0];
        if(first>=from&&first<=to) {
          start=valueAt(series,first);
          partial=true;
        }
      }
    }
    if(!start)return null;
    return {value:Math.max(0,end.value-start.value),from:start.day,to:end.day,estimated:start.estimated||end.estimated,partial};
  }
  // Only valid endpoint pairs enter a metric's percentile distribution. Zero gain contributes zero.
  function percentiles(rows,key) {
    const values=rows.filter(r=>r[key]!=null).map(r=>r[key].value).sort((a,b)=>a-b);
    return gain=>{
      if(!gain?.value)return 0;
      const x=gain.value, below=values.filter(y=>y<x).length, equal=values.filter(y=>y===x).length;
      return values.length<2?1:(below+(equal-1)/2)/(values.length-1);
    };
  }
  function trendRanking(from,to) {
    const end=to>metrics.last?metrics.last:to;
    const rows=Object.entries(metrics.papers||{}).filter(([id])=>byId.has(id)).map(([id,entry])=>({
      id,hf:gain(entry.hf,from,end,byId.get(id)),stars:gain(entry.stars,from,end,byId.get(id))
    })).filter(r=>(r.hf?.value||0)+(r.stars?.value||0)>0);
    const pct={hf:percentiles(rows,'hf'),stars:percentiles(rows,'stars')};
    for(const r of rows){
      r.score=Object.entries(TREND_WEIGHTS).reduce((n,[key,w])=>n+w*pct[key](r[key]),0);
    }
    return rows.sort((a,b)=>b.score-a.score||(b.hf?.value||0)-(a.hf?.value||0)||(b.stars?.value||0)-(a.stars?.value||0)||a.id.localeCompare(b.id));
  }
  function renderHighlights() {
    if(!metrics?.last)return;
    renderedTrend=trendParam();
    if(new URLSearchParams(location.search).get('trend')!==(trendParam()||null))replaceView();
    const renderer=views();
    const {from,to}=trend;
    const list=trendRanking(from,to).slice(0,TREND_TOP);
    const format=(iso,year)=>formatDate(iso,year?'dayYear':'day');
    const describe=(mode,a,b)=>mode==='month'?formatDate(a,'monthYear'):
      a===b?format(b,true):`${format(a,a.slice(0,4)!==b.slice(0,4))} – ${format(b,true)}`;
    const title=p=>query.identity.preferredTitle(p);
    const row=(r,i)=>{
      const p=byId.get(r.id);
      const repository=metrics.papers[r.id].stars?.repository;
      const star=(p.github_stars||[]).find(row=>row.repository===repository);
      const totals=[p.hf_upvotes?`${p.hf_upvotes.upvotes} HF upvotes`:'',star?`${star.stars} GitHub stars · ${repository}`:''].filter(Boolean).join(' · ');
      const cell=(gain,mark,label)=>{
        if(!gain?.value)return '<span class="trend-gain"></span>';
        return `<span class="trend-gain" title="${esc(label)}">+${esc(gain.value)} ${mark}</span>`;
      };
      return `<li><button type="button" data-detail="${esc(p.id)}" title="${esc(title(p)+(totals?' — total '+totals:''))}"><span class="trend-rank">${i+1}</span><time>${esc(p.published||'')}</time><span class="shelf-title">${esc(title(p))}</span><span class="badge-line">${renderer.trackChip(p,false)}${renderer.rankBadge(renderer.bestRanking(p))}</span>${cell(r.hf,'▲','Hugging Face upvotes')}${cell(r.stars,'★',repository?'GitHub stars · '+repository:'GitHub stars')}</button></li>`;
    };
    const modes=`<div class="trend-spans" role="group" aria-label="Trending period">${trendModes.map(([id,text])=>`<button type="button" data-trend-mode="${id}" aria-pressed="${trend.mode===id}">${text}</button>`).join('')}</div>`;
    const picker=`<div class="trend-picker"><div class="trend-step"><button type="button" data-trend-step="-1" aria-label="Previous period"${from<=metrics.first?' disabled':''}>‹</button><button type="button" class="trend-label" data-trend-open aria-haspopup="dialog" aria-expanded="${trend.open}">${esc(describe(trend.mode,from,to))}<span aria-hidden="true">▾</span></button><button type="button" data-trend-step="1" aria-label="Next period"${to>=metrics.last?' disabled':''}>›</button></div>${trend.open?popover():''}</div>`;
    $('#highlights').innerHTML=`<section class="shelf-rail"><header><h2 title="Growth in Hugging Face upvotes and GitHub stars over the selected period">Trending</h2>
      <div class="trend-controls">${modes}${picker}</div></header>
      ${list.length?`<ol>${list.map(row).join('')}</ol>`:'<p class="trend-empty">No gains recorded in this period.</p>'}</section>`;
    // The popover edits a draft in the current mode; only Apply changes the list.
    function popover() {
      const draft=trend.draft;
      const year=draft.mode==='month';
      const atStart=year?trend.view.slice(0,4)<=metrics.first.slice(0,4):trend.view<=metrics.first.slice(0,7);
      const atEnd=year?trend.view.slice(0,4)>=metrics.last.slice(0,4):trend.view>=metrics.last.slice(0,7);
      const head=(label,step)=>`<div class="cal-head"><button type="button" data-cal-nav="-${step}" aria-label="Previous"${atStart?' disabled':''}>‹</button><strong>${label}</strong><button type="button" data-cal-nav="${step}" aria-label="Next"${atEnd?' disabled':''}>›</button></div>`;
      let body;
      if(draft.mode==='month') {
        const year=trend.view.slice(0,4);
        body=head(year,12)+`<div class="cal-months">${Array.from({length:12},(_,i)=>{
          const month=`${year}-${String(i+1).padStart(2,'0')}`;
          const disabled=month<metrics.first.slice(0,7)||month>metrics.last.slice(0,7);
          const cls=[draft.from.slice(0,7)===month?'start end':'',metricMonths.has(month)?'has-data':''].join(' ');
          return `<button type="button" class="${cls}" data-cal-day="${month}-01"${disabled?' disabled':''}>${monthName(month)}</button>`;
        }).join('')}</div>`;
      } else {
        const first=trend.view+'-01', offset=(new Date(first+'T00:00:00Z').getUTCDay()+6)%7, days=spanDays(first,monthEnd(trend.view));
        const cells=[...Array(offset).fill(''),...Array.from({length:days},(_,i)=>shiftDate(first,i))];
        while(cells.length%7)cells.push('');
        const weeks=[];
        for(let i=0;i<cells.length;i+=7)weeks.push(cells.slice(i,i+7));
        const cell=iso=>{
          if(!iso)return '<span></span>';
          const cls=[iso>=draft.from&&iso<=draft.to?'in-range':'',iso===draft.from?'start':'',iso===draft.to?'end':'',metricDays.has(iso)?'has-data':''].filter(Boolean).join(' ');
          return `<button type="button" class="${cls}" data-cal-day="${iso}"${iso<period(draft.mode,metrics.first)[0]||iso>metrics.last&&!(draft.mode==='week'&&iso<=period('week',metrics.last)[1])?' disabled':''}>${+iso.slice(8)}</button>`;
        };
        body=head(formatDate(first,'monthYear'),1)+
          `<div class="cal-dows">${['Mo','Tu','We','Th','Fr','Sa','Su'].map(d=>`<span>${d}</span>`).join('')}</div>`+
          weeks.map(week=>`<div class="cal-week">${week.map(cell).join('')}</div>`).join('');
      }
      const hint={week:'Pick any day of a week',month:'Pick a month',any:'Pick a start and an end'}[draft.mode];
      const summary=draft.pending?'Pick the end date':`${describe(draft.mode,draft.from,draft.to)} <span>· ${spanDays(draft.from,draft.to)} day${spanDays(draft.from,draft.to)===1?'':'s'}</span>`;
      return `<div class="trend-popover mode-${draft.mode}" id="trend-popover" role="dialog" aria-label="${hint}"><div class="trend-calendar">${body}</div>
        <div class="trend-footer"><span class="trend-draft">${summary}</span><button type="button" class="text-link" data-trend-cancel>Cancel</button><button type="button" class="button primary" data-trend-apply${draft.pending?' disabled':''}>Apply</button></div></div>`;
    }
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
  const bibtex = queryExports.bibtex;
  function views() {
    return window.CWM_VIEWS.createViews(query, queryExports, searchUI, {papers, vocabularies, curation, state, display, selected, queryTerms:parsedQuery.terms,columnWidths});
  }
  // Focus the dialog, not its first button, so nothing is highlighted on open.
  function openDialog(dialog) {
    dialog.showModal();
    dialog.focus({preventScroll:true});
  }
  let historyClosingDetail=false;
  function detail(id,fromHistory=false) {
    const paper = byId.get(id);
    if (!paper) return;
    $('#detail-content').innerHTML = views().paperDetail(paper);
    $('#copy-citation').onclick = () => copy(bibtex(paper));
    const url = new URL(location.href);
    if(url.searchParams.get('paper')!==id){
      if(!fromHistory)remember();
      url.searchParams.set('paper', id);
      history[fromHistory?'replaceState':'pushState']({...history.state,...(!fromHistory?{detailEntry:true}:{})},'',url);
    }
    if(!$('#detail-dialog').open)openDialog($('#detail-dialog'));
    $('#detail-dialog').scrollTop=0;
  }
  function compare() {
    const items = [...selected].map(id => byId.get(id));
    if(items.length<2){if($('#compare-dialog').open)$('#compare-dialog').close();return;}
    $('#compare-content').innerHTML = views().comparison(items, display.compareFields, $('#compare-differences').checked, compareWidths, collapsedCompare, $('#compare-hide-empty').checked);
    $('#compare-auto-widths').hidden=!['_label',...selected].some(key=>compareWidths[key]);
    if (!$('#compare-dialog').open) openDialog($('#compare-dialog'));
    replaceView();
  }

  function syncCommandControls() {
    $('#search-clear').hidden = !queryEditor.text();
    const active = parsedQuery.tokens;
    $('#filter-count').textContent = String(active.length+queryErrors.length);
    $('#filter-count').hidden = !active.length&&!queryErrors.length;
    $('#filter-open').classList.toggle('has-filters',active.length>0);
    document.querySelectorAll('[data-view]').forEach(button=>button.setAttribute('aria-pressed',String(button.dataset.view===state.view)));
    const sort=$('#result-sort');
    sort.querySelector('[value="curation"]').hidden=!query.membership(parsedQuery.state,curation);
    sort.value=currentSort();
  }
  // Everything that shapes the view lives in the URL; defaults are omitted.
  function trendParam() {
    if(!metrics?.last)return '';
    if(trend.mode==='any')return `any:${trend.from}..${trend.to}`;
    return trend.mode==='week'&&trend.from===period('week',metrics.last)[0]?'':`${trend.mode}:${trend.from}`;
  }
  function applyTrendParam(value) {
    const valid=day=>/^\d{4}-\d{2}-\d{2}$/.test(day)&&Number.isFinite(Date.parse(day))&&shiftDate(day,0)===day;
    let [mode,rest='']=value.split(':');
    let [from,to]=rest.split('..');
    if(!['week','month','any'].includes(mode)||!valid(from)||(mode==='any'&&(!valid(to)||from>to))) {
      mode='week';from=metrics.last;
    }
    if(mode!=='any')[from,to]=period(mode,from);
    if(to<metrics.first||from>metrics.last){
      mode='week';[from,to]=period(mode,metrics.last);
    }
    Object.assign(trend,{mode,from,to,open:false,draft:null,view:to.slice(0,7)});
  }

  function viewParams(params) {
    const value=state.mode==='taxonomy'?'':trendParam();
    if(value)params.set('trend',value);else params.delete('trend');
    const comparing=selected.size>1&&$('#compare-dialog')?.open;
    if(comparing)params.set('compare',[...selected].join(','));else params.delete('compare');
    if(display.compareFields.join(',')!==searchUI.defaultDisplay().compareFields.join(',')||new URLSearchParams(location.search).has('cfields'))params.set('cfields',display.compareFields.join(','));else params.delete('cfields');
    for(const key of ['select','widths','cwidths','density','mode'])params.delete(key);
    return params;
  }
  function replaceView() {
    const url=new URL(location.href);
    viewParams(url.searchParams);
    history.replaceState(history.state,'',url);
  }
  function readView(params) {
    if(metrics?.last)applyTrendParam(params.get('trend')||'');
    // compare=a,b,c names an open comparison; select= is the older form of the same list.
    const ids=(params.get('compare')&&params.get('compare')!=='1'?params.get('compare'):params.get('select')||'').split(',').filter(id=>byId.has(id));
    if(ids.length){selected.clear();ids.forEach(id=>selected.add(id));}
  }
  function commitDraft() {
    if(queryEditor.composing()||queryEditor.text()===attemptedText)return;
    commitCommand(queryEditor.text());
  }
  function commitCommand(text,push=true,scroll=true,returning=false,keepDraft=false) {
    clearTimeout(commandTimer);
    let result;
    if(!keepDraft){
      attemptedText=text;
      queryEditor.setText(text);
      const candidate=parse(text);
      queryErrors=candidate.errors;
      let diagnostics=candidate.diagnostics||[];
      if(!queryErrors.length){
        try{if(candidate.ast)result=query.select(papers,vocabularies,candidate,queryOptions(candidate));}
        catch(error){queryErrors=[error.message];diagnostics=[{start:0,end:text.length,message:error.message}];}
      }
      queryEditor.diagnostics(diagnostics);
      if(queryErrors.length){
        syncCommandControls();
        const status=$('#query-status');
        status.classList.add('has-errors');
        status.textContent=queryErrors.join(' ')+' Showing last valid results.';
        return false;
      }
      commandText=text;
      validQuery=candidate;
      parsedQuery=candidate;
      displayParameterError='';
    }
    const context=Object.fromEntries(specialKeys.map(key=>[key,state[key]]));
    state={...defaults,...parsedQuery.state,...context};
    const params=new URLSearchParams();
    // Only shareable, non-default state goes into the URL; a tab implies the Taxonomy view.
    if(state.mode==='taxonomy') {
      params.set('tab',state.tab);
      if(state.focusNode)params.set('node',state.focusNode);
    } else {
      if(commandText.trim())params.set('q',commandText.trim());
      if(state.sort!=='curation'&&(state.sort!=='newest'||query.membership(parsedQuery.state,curation)))params.set('sort',state.sort);
      if(state.view==='table')params.set('layout','table');
      const previous=new URLSearchParams(location.search);
      if(display.fields.join(',')!==searchUI.tableDefaults.join(',')||previous.has('fields'))params.set('fields',display.fields.join(','));
      if(display.tags.join(',')!==searchUI.tagDefaults.join(',')||previous.has('tags'))params.set('tags',display.tags.join(','));
    }
    viewParams(params);
    const next=location.pathname+(params.size?'?'+params:'');
    if(next!==location.pathname+location.search+location.hash) {
      const previousDepth=history.state?.returnDepth||0;
      remember();
      const returnDepth=returning?1:state.mode==='paper-index'&&previousDepth?previousDepth+(push?1:0):0;
      history[push?'pushState':'replaceState']({selected:[...selected],returnDepth},'',next);
    }
    syncCommandControls();render(result);
    // After a change, bring the start of the results back into view only when the reader
    // had scrolled past it; never jump up to the page header.
    if(state.mode==='taxonomy'){if(scroll)scrollToTopic();return true;}
    const anchor=$('#index-heading');
    if(scroll&&window.scrollY){
      const top=anchor.getBoundingClientRect().top+window.scrollY;
      if(window.scrollY>top)window.scrollTo(0,top);
    }
    return true;
  }
  // Measure only the three candidate tags and the expansion button per card.
  // Batch DOM writes and reads so the whole list fits in one layout pass.
  let tagFitFrame=0;
  function scheduleTagFit(){
    if(!tagFitFrame)tagFitFrame=requestAnimationFrame(()=>{tagFitFrame=0;fitCardTags();});
  }
  function fitCardTags() {
    const groups=[...document.querySelectorAll('#paper-list .card-tags:not([data-expanded=true])')].map(group=>({
      group,tags:[...group.querySelectorAll('.card-tag')],more:group.querySelector('.tag-more')
    }));
    for(const {tags,more} of groups){
      tags.forEach((tag,i)=>{if(tag.hidden!==(i>=3))tag.hidden=i>=3;});
      const hidden=tags.length<=3,label='+'+Math.max(1,tags.length-3);
      if(more.hidden!==hidden)more.hidden=hidden;
      if(more.textContent!==label)more.textContent=label;
    }
    // The normal layout already fits most cards. Measure individual chips only on overflow.
    const overflowing=groups.filter(({group})=>group.scrollWidth>group.clientWidth);
    for(const {tags,more} of overflowing){more.hidden=false;more.textContent='+'+tags.length;}
    const sizes=overflowing.map(({group,tags,more})=>({
      width:group.clientWidth, widths:tags.slice(0,3).map(tag=>tag.getBoundingClientRect().width),
      reserve:more.getBoundingClientRect().width,gap:parseFloat(getComputedStyle(group).columnGap)||0
    }));
    overflowing.forEach(({tags,more},i)=>{
      const {width,widths,reserve,gap}=sizes[i];
      let visible=Math.min(tags.length,3);
      const total=n=>widths.slice(0,n).reduce((sum,w)=>sum+w,0)+Math.max(0,n-1)*gap;
      if(tags.length>3||total(visible)>width)while(visible>0&&total(visible)+reserve+gap>width)visible--;
      tags.forEach((tag,i)=>tag.hidden=i>=visible);
      more.hidden=visible===tags.length;
      more.textContent='+'+(tags.length-visible);
    });
  }
  let tableScrollObserver;
  function connectTableScroll(previousLeft) {
    tableScrollObserver?.disconnect();
    const scroller=$('.research-table-scroll'), rail=$('.research-table-xscroll');
    if(!scroller||!rail)return;
    function syncRail() {
      rail.value=scroller.scrollLeft;
      rail.setAttribute('aria-valuetext',Math.round(scroller.scrollLeft/Math.max(1,Number(rail.max))*100)+'% across table');
    }
    function updateRail() {
      const width=scroller.clientWidth, max=scroller.scrollWidth-width;
      rail.hidden=max<=1;
      if(rail.hidden)return;
      rail.max=max;
      rail.style.width=width+'px';
      rail.style.setProperty('--scroll-thumb-width',Math.max(24,width*width/scroller.scrollWidth)+'px');
      syncRail();
    }
    rail.addEventListener('input',()=>{scroller.scrollLeft=Number(rail.value);});
    scroller.addEventListener('scroll',syncRail);
    scroller.addEventListener('scroll',scheduleDistribution);
    tableScrollObserver=new ResizeObserver(updateRail);
    tableScrollObserver.observe(scroller);
    tableScrollObserver.observe(scroller.querySelector('table'));
    scroller.scrollLeft=previousLeft;
    updateRail();
  }
  function revealTableColumn(field) {
    const scroller=$('.research-table-scroll'),header=scroller?.querySelector(`th[data-field="${CSS.escape(field)}"]`);
    if(!header)return;
    const rect=header.getBoundingClientRect(),left=scroller.querySelector('thead th').getBoundingClientRect().right;
    const right=scroller.getBoundingClientRect().left+scroller.clientWidth;
    if(rect.left<left||rect.right>right){
      const shift=rect.width>right-left||rect.left<left?rect.left-left:rect.right-right;
      scroller.scrollLeft+=shift;
      const rail=$('.research-table-xscroll');if(rail&&!rail.hidden)rail.value=scroller.scrollLeft;
    }
  }
  function countLabel(count,plural){
    return count.toLocaleString()+' '+(count===1?plural.slice(0,-1):plural);
  }
  function renderCommandResults({papers:items}) {
    const renderer=views();
    $('#results-agent').textContent=`Copy list (${items.length})`;
    $('#result-count').classList.toggle('sr-only',!commandText.trim());
    $('#result-count').textContent=countLabel(items.length,'papers');
    const sort=currentSort();
    $('#query-status').classList.toggle('has-errors',Boolean(queryErrors.length));
    $('#query-status').textContent=(queryErrors.length?queryErrors.join(' ')+' Showing last valid results.':'') || displayParameterError || query.sortNotice(papers,items,sort);
    document.body.dataset.density=display.density;
    $('#filter-done').textContent='Show '+countLabel(items.length,'papers');
    $('#active-filters').innerHTML=parsedQuery.tokens.map((token,index)=>{
      const {choices,remainder}=query.facetDraft(token.ast,facetDefinitions);
      if(remainder||!choices.size||choices.size===1&&choices.has('track.primary'))return '';
      const labels=[...choices].map(([path,choice])=>{
        const field=facetDefinitions.get(path);
        const values=[...choice.values].map(value=>facetCaption(field,value));
        if(choice.min!==undefined||choice.max!==undefined)values.push([choice.min??'Any',choice.max??'Any'].join(' – '));
        return facetFieldLabel(field)+' · '+values.join(' / ');
      });
      const label=labels.join(' · ');
      return `<button data-home-remove="${index}" title="${esc(token.raw)}" aria-label="Remove ${esc(label)}">${esc(label)} <span aria-hidden="true">&times;</span></button>`;
    }).join('');
    const node=nodes.find(n=>n.id===parsedQuery.state.node||n.id===parsedQuery.state.node_direct);
    $('#result-context').hidden=!node;
    $('#result-context').innerHTML=node?`<div><h2>${esc(node.title)}</h2><p>${parsedQuery.state.node_direct!=='all'?'Direct members':'Includes descendants'}</p></div><button data-return-node="${esc(node.id)}">Taxonomy ↗</button>`:'';
    const previousLeft=$('.research-table-scroll')?.scrollLeft||0;
    $('#paper-list').innerHTML = renderer.results(items, sort, false);
    connectTableScroll(previousLeft);
    scheduleTagFit();
    lastResultIds=new Set(items.map(p=>p.id));
    syncCompareTray();
    renderSegments(items);
    renderDistribution(renderer.groupId);
  }
  // Type counts keep the other active conditions, like status counts in a task queue.
  // Primary tracks partition the catalog, so the counts add up to All.
  function renderSegments(items) {
    const hasTrack=query.topClauses(parsedQuery.ast).some(node=>query.clausePath(node)==='track.primary');
    const pool=hasTrack?query.matchingPapers(papers,vocabularies,parse(query.remove(query.expression.print(parsedQuery.ast),'track',vocabularies,papers,curation)),queryOptions()):items;
    const ids=Object.keys(vocabularies.vocabularies?.track?.values||{});
    const trackCounts=new Map();
    for(const paper of pool){const track=paper.track?.primary||'missing';trackCounts.set(track,(trackCounts.get(track)||0)+1);}
    const count=id=>trackCounts.get(id)||0;
    const kinds=[['all','All',pool.length],...ids.map(id=>[id,vocabularies.vocabularies.track.values[id],count(id)]),['missing','Unclassified',count('missing')]];
    const current=parsedQuery.state.track||'all';
    $('#type-segments').innerHTML=kinds.filter(([id,,n])=>n||id===current).map(([id,label,n])=>`<button type="button" data-segment="${id}" aria-pressed="${current===id}"${id!=='all'&&id!=='missing'?` data-track="${id}"`:''}><strong>${n}</strong> ${esc(label)}</button>`).join('');
  }

  let compareWidths={};
  try { compareWidths=JSON.parse(localStorage.getItem('cwm-compare-widths')||'{}')||{}; } catch {}
  const collapsedCompare=new Set();
  // Fields with no record anywhere in the catalog stay out of the pickers until data exists.
  function syncCompareTray() {
    try{sessionStorage.setItem('cwm-selection',JSON.stringify([...selected]));}catch{}
    $('#compare-tray').hidden=selected.size===0;
    $('#compare-chips').innerHTML=[...selected].map(id=>{
      const p=byId.get(id);
      return `<span class="compare-chip${lastResultIds.has(id)?'':' outside'}" title="${esc(query.identity.preferredTitle(p))}${lastResultIds.has(id)?'':' · not in current results'}">${esc(p.short_title)}<button type="button" data-compare="${esc(id)}" aria-label="Remove ${esc(p.short_title)} from comparison">×</button></span>`;
    }).join('')+`<span class="compare-count">${selected.size}</span>`;
    $('#compare-open').disabled=selected.size<2;
  }


  // Timeline: yearly histograms share a square-root scale. Detail bars are linear.
  const resultRows=()=>$('#paper-list').querySelectorAll('[data-paper]');
  function renderDistribution(groupId) {
    const sort=currentSort();
    const labels={title:'Title',stars:'Stars',upvotes:'Upvotes',curation:'Topic order'};
    $('#distribution-label').textContent=labels[sort]||'Published';
    groupJump=null;
    const groups=new Map();
    for(const row of resultRows()){
      const paper=byId.get(row.dataset.paper);
      if(!paper)continue;
      const key=searchUI.sortGroup(paper,sort);
      if(!groups.has(key)){
        const el=row.closest('.month-group')?.previousElementSibling||row;
        el.id ||= groupId(key,sort);
        groups.set(key,{key,count:0,el});
      }
      groups.get(key).count++;
    }
    const entries=[...groups.values()];
    distributionRows=entries;
    const dated=['newest','oldest'].includes(sort);
    const isMonth=e=>dated&&/^\d{4}-\d{2}$/.test(e.key);
    const max=Math.max(1,...entries.filter(e=>!dated||isMonth(e)).map(e=>e.count));
    const month=e=>{
      const name=isMonth(e)?monthName(e.key):e.key==='Date TBC'?'TBC':e.key;
      return `<a href="#${esc(e.el.id)}" data-month-link="${esc(e.key)}"><span class="tl-label">${esc(name)}</span><span class="tl-bar"><i style="width:${Math.min(100,e.count/max*100)}%"></i></span><span class="tl-count">${e.count}</span></a>`;
    };
    if(!dated){$('#month-nav').innerHTML=entries.map(month).join('');}
    else {
      const years=new Map();
      for(const e of entries){const y=isMonth(e)?e.key.slice(0,4):e.key;if(!years.has(y))years.set(y,[]);years.get(y).push(e);}
      const firstYear=[...years.keys()].find(y=>/^\d{4}$/.test(y));
      $('#month-nav').innerHTML=[...years].map(([year,list])=>{
        if(!/^\d{4}$/.test(year))return list.map(month).join('');
        const total=list.reduce((n,e)=>n+e.count,0);
        const byMonth=new Map(list.map(e=>[Number(e.key.slice(5)),e]));
        const peak=Math.sqrt(Math.max(...list.map(e=>e.count))/max);
        const bars=Array.from({length:12},(_,i)=>{
          const entry=byMonth.get(i+1);
          if(!entry)return '<span aria-hidden="true"></span>';
          const label=`${formatDate(entry.key+'-01','monthYear')} · ${entry.count}`;
          return `<a href="#${esc(entry.el.id)}" data-month-bar="${esc(entry.key)}" aria-label="${esc(label)}" style="--ratio:${Math.sqrt(entry.count/max)}"></a>`;
        });
        const open=yearExpansion.get(year)??(year===firstYear);
        return `<div class="tl-year${open?' open':''}" data-year="${year}">
          <button type="button" class="tl-year-head" data-year-toggle aria-controls="months-${year}" aria-expanded="${open}"><span class="tl-label">${year}</span><span class="tl-count">${total}</span></button>
          <div class="tl-histogram" style="--peak:${peak}">${bars.join('')}</div>
          <div class="tl-months" id="months-${year}">${list.map(month).join('')}</div></div>`;
      }).join('');
    }
    scheduleDistribution();
  }
  const dateFormats={day:{month:'short',day:'numeric'},dayYear:{month:'short',day:'numeric',year:'numeric'},month:{month:'short'},monthYear:{month:'long',year:'numeric'}};
  const dateFormatters={};
  function formatDate(iso,type){
    dateFormatters[type]??=new Intl.DateTimeFormat('en',{...dateFormats[type],timeZone:'UTC'});
    return dateFormatters[type].format(new Date(iso+'T00:00:00Z'));
  }
  const monthName=key=>formatDate(key+'-01','month');
  function scheduleDistribution(){
    if(!distributionFrame)distributionFrame=requestAnimationFrame(()=>{distributionFrame=0;updateDistribution();updateTaxonomyToc();});
  }
  function updateDistribution(reveal=true) {
    if(state.mode==='taxonomy'||!distributionRows.length||!matchMedia('(min-width:1100px)').matches)return;
    const table=$('.research-table-scroll');
    const threshold=table?table.querySelector('thead th').getBoundingClientRect().bottom+2:$('.command-toolbar').getBoundingClientRect().bottom+12;
    const atEnd=table?table.scrollTop>0&&table.scrollTop+table.clientHeight>=table.scrollHeight-1:
      window.scrollY>0&&window.scrollY+innerHeight>=document.documentElement.scrollHeight-2;
    // Near the end several links can land at the same scroll limit.
    if(groupJump&&(groupJump.y!==window.scrollY||groupJump.top!==table?.scrollTop))groupJump=null;
    const active=groupJump?.entry||(atEnd?distributionRows.at(-1):
      distributionRows.findLast(entry=>entry.el.getBoundingClientRect().top<=threshold)||distributionRows[0]);
    const key=CSS.escape(active.key);
    const row=$(`#month-nav [data-month-link="${key}"]`);
    const bar=$(`#month-nav [data-month-bar="${key}"]`);
    const current=row?.getClientRects().length?row:bar;
    if(!current||current.hasAttribute('aria-current'))return;
    $('#month-nav [aria-current]')?.removeAttribute('aria-current');
    $('#month-nav .is-current')?.classList.remove('is-current');
    current.setAttribute('aria-current','location');
    bar?.classList.add('is-current');
    if(!reveal)return;
    const container=$('.commit-log .commit-sticky');
    const offset=current.getBoundingClientRect().top-container.getBoundingClientRect().top;
    if(offset<0||offset+current.offsetHeight>container.clientHeight)container.scrollTop+=offset-container.clientHeight/2;
  }
  function syncTaxonomyToc() {
    const tree=$('#taxonomy-tree');
    for(const button of tree.querySelectorAll('[data-taxonomy-tab]')){
      const active=button.dataset.taxonomyTab===state.tab;
      button.setAttribute('aria-current',active?'page':'false');
      button.nextElementSibling.hidden=!active;
    }
    for(const button of tree.querySelectorAll('[data-taxonomy-node]')){
      button.setAttribute('aria-current',button.dataset.taxonomyNode===state.focusNode?'location':'false');
    }
    $('#taxonomy-mobile').value=state.focusNode||'tab:'+state.tab;
    const current=tree.querySelector('[aria-current=location]')||tree.querySelector('[aria-current=page]');
    const box=tree.parentElement;
    if(current&&box.clientHeight){
      const delta=current.getBoundingClientRect().top-box.getBoundingClientRect().top;
      if(delta<0||delta+current.offsetHeight>box.clientHeight)box.scrollTop+=delta-24;
    }
  }
  let pendingTopic;
  function scrollToTopic(){
    const id=state.focusNode?'node-'+state.focusNode:'chapter-'+state.tab;
    const target=document.getElementById(id);
    if(!target)return;
    // Text reflow above a deep link can move it by several lines on first load.
    target.scrollIntoView({block:'start',behavior:'instant'});
    if(document.fonts.status==='loading'){
      pendingTopic=target;
      document.fonts.ready.then(()=>{
        if(pendingTopic!==target)return;
        pendingTopic=null;
        if(target.isConnected&&state.mode==='taxonomy')target.scrollIntoView({block:'start',behavior:'instant'});
        scheduleDistribution();
      });
    }
  }
  function setReadingPosition(tab,node,push){
    if(tab===state.tab&&node===state.focusNode)return;
    const url=new URL(location.href);
    url.searchParams.set('tab',tab);
    if(node)url.searchParams.set('node',node);else url.searchParams.delete('node');
    if(push){
      remember();
      history.pushState({selected:[...selected]},'',url);
    }else history.replaceState(history.state,'',url);
    state.tab=tab;state.focusNode=node;
    syncTaxonomyToc();
  }
  function goToTopic(tab,node=''){
    if(state.mode!=='taxonomy'){update({mode:'taxonomy',tab,focusNode:node});return;}
    setReadingPosition(tab,node,true);
    scrollToTopic();
  }
  function updateTaxonomyToc() {
    if(state.mode!=='taxonomy'||!tabs.length||pendingTopic||$('#detail-dialog').open)return;
    const headings=$('#taxonomy-content').querySelectorAll('.taxonomy-title,.taxonomy-node');
    let current=headings[0];
    for(const heading of headings){
      if(heading.getBoundingClientRect().top>110)break;
      current=heading;
    }
    if(window.scrollY+innerHeight>=document.documentElement.scrollHeight-2){
      const chosen=state.focusNode&&document.getElementById('node-'+state.focusNode);
      current=chosen&&chosen.getBoundingClientRect().top>=0?chosen:headings[headings.length-1];
    }
    setReadingPosition(current.closest('[data-chapter]').dataset.chapter,current.dataset.node||'',false);
  }
  function jumpToGroup(id) {
    const entry=distributionRows.find(item=>item.el.id===id);
    if(!entry)return;
    scrollToResult(entry.el);
    groupJump={entry,y:window.scrollY,top:$('.research-table-scroll')?.scrollTop};
    updateDistribution();
  }
  function scrollToResult(el) {
    const table=el.closest('.research-table-scroll');
    if(table){
      table.scrollTop+=el.getBoundingClientRect().top-table.querySelector('thead th').getBoundingClientRect().bottom;
    }
    const top=(table||el).getBoundingClientRect().top;
    window.scrollTo({top:window.scrollY+top-$('.command-toolbar').offsetHeight-8,behavior:'instant'});
  }
  function switchView(view) {
    if(view===state.view)return;
    commitDraft();
    // Both layouts use the same record order.
    const edge=($('.research-table thead th')||$('.command-toolbar')).getBoundingClientRect().bottom;
    const index=$('#paper-list').getBoundingClientRect().top<=edge+12
      ?Array.from(resultRows()).findIndex(row=>row.getBoundingClientRect().bottom>edge+10):-1;
    update({view});
    if(index>=0){
      const row=resultRows()[index];
      if(row)scrollToResult(row);
    }
  }
  function initializeControls() {
    if(window.CWM_CATALOG.repository){
      for(const link of document.querySelectorAll('#github-link, #github-home-link'))link.href='https://github.com/'+window.CWM_CATALOG.repository;
    }
    $('#result-sort').innerHTML=query.sortOptions.map(s=>`<option value="${esc(s.value)}"${s.value==='curation'?' hidden':''}>${esc(s.label)}</option>`).join('');
  }

  let exampleCache;
  function paperExamples(){
    return exampleCache??=searchUI.queryExamples.map(example=>{
      const parsed=parse(example.query);
      const count=parsed.errors.length?0:query.select(papers,vocabularies,parsed,{curation,papers}).papers.length;
      return {...example,count};
    }).filter(example=>example.count);
  }
  function bindSearch() {
    const help=$('#query-help'), trigger=$('#syntax-open'), row=$('.command-query-row');
    closeQueryHelp=(focus=false)=>{
      if(help.hidden)return false;
      help.hidden=true;trigger.setAttribute('aria-expanded','false');
      if(focus)trigger.focus();
      return true;
    };
    function hideSuggestions() {queryEditor.hideSuggestions();closeQueryHelp();}
    function schedule() {
      clearTimeout(commandTimer);
      $('#search-clear').hidden=!queryEditor.text();
      closeQueryHelp();
      commandTimer=setTimeout(commitDraft,150);
    }
    queryEditor=CWM_QUERY_EDITOR.create($('#query-editor'),{
      expression:query.expression,vocabularies,definitions:filterDefinitions,isStructured:query.structured,
      onChange:schedule,onCommit:commitDraft,onComplete:()=>closeQueryHelp(),
      onComposition:active=>{if(active)clearTimeout(commandTimer);else schedule();},
      onEscape:()=>{if(!closeQueryHelp(true)){update({},true);queryEditor.focus();}},
    });
    function positionHelp(){
      if(help.hidden)return;
      const rect=row.getBoundingClientRect();
      const below=window.innerHeight-rect.bottom-16,above=rect.top-16;
      const flip=below<320&&above>below;
      help.classList.toggle('above',flip);
      help.style.maxHeight=Math.max(80,Math.min(480,flip?above:below))+'px';
    }
    trigger.onclick=()=>{
      if(closeQueryHelp())return;
      queryEditor.hideSuggestions();
      const renderExample=(example,index)=>`<button type="button" data-query-example="${index}"><strong>${esc(example.title)}<span>${example.count??''}</span></strong><code>${esc(example.query||'All results')}</code></button>`;
      const examples=paperExamples();
      $('#query-examples').innerHTML=examples.map(renderExample).join('');
      let saved=null;
      try{saved=searchUI.validateSearchPreset(JSON.parse(localStorage.getItem('cwm-search-preset')),vocabularies,papers,curation);}catch{}
      $('#query-saved').hidden=!saved;
      $('#query-saved').innerHTML=saved?renderExample({title:'Saved query',query:saved.query},examples.length):'';
      help.hidden=false;trigger.setAttribute('aria-expanded','true');
      positionHelp();
      ($('#query-examples button')||$('#query-browse')).focus({preventScroll:true});
      help.onclick=event=>{
        const button=event.target.closest('[data-query-example]');
        if(!button)return;
        const index=Number(button.dataset.queryExample);
        const restore=index===examples.length;
        const text=restore?saved.query:examples[index].query;
        closeQueryHelp();
        commitCommand(text,true,false);queryEditor.focus();
      };
    };
    $('#query-browse').onclick=()=>{closeQueryHelp();$('#filter-open').click();};
    document.addEventListener('pointerdown',event=>{if(!row.contains(event.target))closeQueryHelp();});
    row.addEventListener('focusout',event=>{if(!help.hidden&&!row.contains(event.relatedTarget))closeQueryHelp();});
    $('#query-editor').addEventListener('focusin',()=>closeQueryHelp());
    window.addEventListener('resize',positionHelp);
    window.addEventListener('scroll',positionHelp,{passive:true});
    $('#search-clear').addEventListener('pointerdown',event=>event.preventDefault());
    $('#search-clear').onclick=()=>{update({},true);queryEditor.focus();hideSuggestions();};
    return hideSuggestions;
  }

  // Familiar labels for common controls. Technical controls are generated
  // from the field catalog, including single-binding derived collections.
  const browseFields={
    'code.linked':['Code','The paper links to code.'],
    'data.linked':['Data link','The paper links to a dataset or data download.'],
    'weights.linked':['Weights','The paper links to model weights.'],
    public_data:['Public dataset','At least one dataset in the paper is publicly accessible.'],
    domains:['Domains','Where the work applies, such as robotics, games or video generation.'],
    'track.primary':['Primary track','The main contribution of the paper, such as a method, dataset or benchmark.'],
    year:['Year','The year the work first became public.'],
    published:['First public date','First public release, including preprints.'],
    tasks:['Tasks','Tasks such as scene reconstruction or video generation.'],
    taxonomy_nodes:['Research topics','Papers in the selected topic or any of its subtopics.'],
    reported_code_roles:['Code roles','What the code does, such as building a scene, updating state or checking a result.'],
    'technical_details.world_representation.representations':['World representation','How the work describes a world, for example as a scene program or explicit state and rules.'],
    'technical_details.world_representation.dynamics':['Dynamics','How the world changes over time, for example through rules, physics or a learned model.'],
    'technical_details.interaction':['Interaction','How a user or agent can change the world during generation or playback.'],
    'technical_details.refinement_signals':['Refinement signals','What guides revisions to the program, such as execution results or visual feedback.'],
    'technical_details.evaluation_targets':['Evaluation targets','What the experiments measure, such as visual fidelity, latency or task success.'],
    delivery:['Delivery','How a model delivers output, such as streaming frames or expanding a world on demand.'],
    'github.stars':['GitHub stars','Stars on the highest-starred official repository, or an eligible associated repository when no official count is available.'],
    'huggingface.upvotes':['Hugging Face upvotes','Votes on the Hugging Face paper page at the latest recorded check.'],
    'verification.basis':['Source reviewed','The source used to check the paper record, such as the abstract or full text.']
  };
  const tagHelp={
    'technical_details.models.generates':'What the model produces, such as video or depth maps.',
    'technical_details.benchmarks.outputs':'What the benchmark expects a system to produce.',
    'technical_details.datasets.modalities':'What the dataset contains, such as images or text.',
    'technical_details.proxies.modalities':'What the intermediate representation contains, such as depth or motion.',
    'track.secondary':'Other contributions of the paper beyond its primary track.',
    'track.any':'The primary track and any additional tracks assigned to the paper.',
    base_models:'The pretrained models that the authors build on.',
    'code.released':'Whether the authors released code for a component of the work.',
    'weights.released':'Whether the authors released trained model weights.',
    'technical_details.datasets.access':'Who can obtain the dataset itself.',
    'technical_details.datasets.purpose':'Intended use of the dataset. Training stages list the data actually used.',
    'technical_details.training.stages.methods':'How the model is trained at a particular stage.',
    'technical_details.evaluations.role':'Whether the paper proposes a protocol or runs it in experiments.',
    'technical_details.world_states.interaction':'How actions or edits affect this particular world state.',
    'technical_details.models.delivery':'How this model makes its output available during generation.',
    'technical_details.video_generation.configurations.delivery':'How video is delivered in this configuration.',
    'technical_details.training.stages.data_accesses':'Who can obtain the data used in this training stage.',
    'components.release.plan':'What the authors plan to release for this component.',
    'dataset_releases.plan':'What the authors plan to release for this dataset.'
  };
  const vocabularyHelp={
    reconstruction_method:'How observations are turned into a world model.',
    proxy_source:'Where the intermediate scene or control input comes from.',
    condition_role:'What the input controls in the generated output.',
    condition_timing:'When the control signal is produced relative to the consuming run.',
    injection_method:'How the model incorporates a control signal.',
    code_role:'What this piece of code does in the system.',
    code_stage:'When the system uses code.',
    code_origin:'Who wrote or generated the code.',
    agent_strategy:'How the agent builds or revises the world.',
    feedback_signal:'What the system observes to guide its next step.',
    training_status:'Whether the authors trained or adapted a model.',
    training_kind:'The type of training performed at this stage.',
    component_kind:'Which part of the system the release covers.',
    dataset_access:'Who can obtain the dataset.',
    dataset_purpose:'How the authors use the dataset.',
    scale_unit:'What the dataset size counts, such as frames or episodes.',
    scale_qualifier:'Whether the reported size is exact, approximate or a bound.',
    ratio_basis:'What the data proportion is measured against.',
    training_method:'How the model learns from this data.',
    stochasticity:'Whether repeating the same steps can produce different states.',
    modality:'What form the observations take, such as images or depth maps.',
    video_paradigm:'The generation method used by the video model.',
    parameter_update:'Which model parameters change during training.',
    observer:'The component that reads the world state.',
    evaluation_stage:'Which part of the system the benchmark tests.',
    condition_signal:'The input that guides generation, such as depth or motion.',
    proxy_rendering:'How the intermediate scene is rendered.',
    release_coverage:'How much of the original material has been released.',
    release_access:'Who can access the released material.'
  };
  function fieldHelp(path){
    const field=vocabularies.fields[path];
    const explanation=browseFields[path]?.[1]||tagHelp[path]||field?.description||vocabularyHelp[field?.vocabulary];
    if(explanation)return explanation;
    const examples=Object.values(vocabularies.vocabularies?.[field?.vocabulary]?.values||{}).slice(0,3);
    return examples.length?examples.join(' · '):field?.label||path;
  }
  const infoButton=(path,title,example=path)=>`<button type="button" class="field-info" data-example="${esc(example)}" data-info="${esc(path)}" aria-label="About ${esc(title)}"><svg viewBox="0 0 20 20" width="16" height="16" aria-hidden="true"><circle cx="10" cy="10" r="8" stroke="currentColor" fill="none" stroke-width="1.5"/><path stroke="currentColor" stroke-width="1.8" stroke-linecap="round" d="M10 9v5M10 6v.2"/></svg></button>`;
  function bindFieldHelp(dialog){
    const tip=document.createElement('div');
    tip.className='field-tip';tip.id=dialog.id+'-help';tip.setAttribute('role','tooltip');tip.hidden=true;
    dialog.append(tip);
    let active=null,pinned=false,timer;
    function hide(){
      clearTimeout(timer);
      active?.removeAttribute('aria-describedby');
      active=null;pinned=false;tip.hidden=true;
    }
    function show(anchor,pin=false){
      hide();
      active=anchor.control||anchor;pinned=pin;
      const path=anchor.dataset.info;
      tip.textContent=fieldHelp(path);
      if(anchor.dataset.example){
        const code=document.createElement('code');
        code.textContent=anchor.dataset.example;
        tip.append(code);
      }
      tip.hidden=false;
      active.setAttribute('aria-describedby',tip.id);
      const box=anchor.getBoundingClientRect(),bounds=dialog.getBoundingClientRect();
      const left=Math.min(box.left,bounds.right-tip.offsetWidth-10);
      const top=box.bottom+tip.offsetHeight+10<bounds.bottom?box.bottom+5:box.top-tip.offsetHeight-5;
      tip.style.left=Math.max(bounds.left+10,left)+'px';
      tip.style.top=Math.max(bounds.top+6,top)+'px';
    }
    dialog.addEventListener('pointerover',event=>{
      const anchor=event.target.closest('[data-info]');
      if(!anchor||event.pointerType==='touch'||pinned||anchor.contains(event.relatedTarget))return;
      clearTimeout(timer);timer=setTimeout(()=>show(anchor),250);
    });
    dialog.addEventListener('pointerout',event=>{
      const anchor=event.target.closest('[data-info]');
      if(pinned||(!anchor&&event.target!==tip)||anchor?.contains(event.relatedTarget))return;
      clearTimeout(timer);timer=setTimeout(hide,140);
    });
    tip.onpointerenter=()=>clearTimeout(timer);
    tip.onpointerleave=()=>{if(!pinned)hide();};
    dialog.addEventListener('focusin',event=>{
      const anchor=event.target.closest('[data-info]');
      if(anchor&&event.target.matches(':focus-visible'))show(anchor);
      else if(!anchor)hide();
    });
    dialog.addEventListener('click',event=>{
      const button=event.target.closest('button.field-info');
      if(button&&!(active===button&&pinned))show(button,true);
      else if(!tip.contains(event.target))hide();
    });
    dialog.addEventListener('keydown',event=>{
      if(event.key==='Escape'&&!tip.hidden){event.preventDefault();hide();}
    });
    dialog.addEventListener('scroll',hide,true);
    dialog.addEventListener('close',hide);
    window.addEventListener('resize',hide);
  }
  const treePaths=node=>node.id?[node.id]:node.children.flatMap(treePaths);
  // Search the same field names and paths in both panels, including display shortcuts.
  const fieldTitles=new Map(Object.values(searchUI.displayFields).filter(f=>f.path).map(f=>[f.path,f.title]));
  function matchesField(needle,path,label,group){
    const text=[path,searchUI.sourcePath(path),label,group,fieldTitles.get(path),browseFields[path]?.[0],vocabularies.fields[path]?.label].join(' ').toLowerCase().replaceAll('_',' ');
    return needle.replaceAll('_',' ').split(/\s+/).every(word=>text.includes(word));
  }
  function categoryButtons(groups,current,kind){
    const technical=searchUI.technicalGroups(vocabularies.fields);
    let started=false;
    return [...groups].map(([id,entry])=>{
      const nested=technical.includes(id);
      const section=nested&&!started?'<strong class="facet-section">Technical Details</strong>':'';
      if(nested)started=true;
      return section+`<button type="button" class="facet-nav${nested?' facet-subgroup':''}" data-${kind}-category="${esc(id)}" aria-pressed="${id===current}">${esc(entry.label)}<span class="nav-count" aria-hidden="true"></span></button>`;
    }).join('');
  }
  function bindFilters(hideSuggestions) {
    const dialog=$('#filter-dialog'), panel=$('#home-facets');
    const fields=vocabularies.fields;
    const definitions=new Map([...facetDefinitions].filter(([path])=>{
      // The code role facet combines per-component roles with the paper summary.
      if(path==='technical_details.code_roles')return false;
      const field=fields[path];
      return field?.queryable&&(Object.hasOwn(browseFields,path)||field.vocabulary||field.options||
        field.reference_name||field.format==='date'||['boolean','number','integer'].includes(field.type));
    }));
    const resources=['code.linked','data.linked','weights.linked','public_data'].filter(path=>definitions.has(path));
    const common=[...resources,'domains','track.primary','year'].filter(path=>definitions.has(path));
    const groups=new Map([['common',{label:'Common',paths:common}]]);
    for(const label of searchUI.fieldGroups()){
      const paths=[...definitions.keys()].filter(path=>fields[path].group===label);
      if(paths.length)groups.set(label,{label,paths});
    }
    const title=path=>{
      if(browseFields[path])return browseFields[path][0];
      const field=fields[path], parent=field.collections.at(-1)||path.split('.').slice(0,-1).join('.');
      return parent&&fields[parent]?fields[parent].label+' · '+field.label:field.label;
    };
    let choices=new Map(), base='', original='', dirty=false, category='common', filterText='', generation=0;
    const blank=()=>({values:new Set()});
    const choice=path=>choices.get(path)||blank();
    const quoteValue=facetOptionValue, caption=facetCaption;
    const text=(draft=choices)=>{
      const conditions=query.facetText(draft,fields);
      return base&&conditions?'('+base+') and '+conditions:base||conditions;
    };
    function draftText(){return dirty?text():original;}
    function counts(command){
      const parsed=parse(command);
      if(parsed.errors.length)throw Error(parsed.errors[0]);
      const result=query.select(papers,vocabularies,parsed,queryOptions());
      return result.papers.length;
    }
    function setInitial(command){
      original=command;const parsed=parse(command);
      if(parsed.errors.length)throw Error(parsed.errors[0]);
      // Keep predicates without a matching control together in the query bar.
      const editable=new Map(definitions);
      let reconstructed=query.facetDraft(parsed.ast,editable);
      for(const [path,entry] of reconstructed.choices){
        const field=editable.get(path);
        const range=field.format==='date'||(['number','integer'].includes(field.type)&&path!=='year');
        if(range?entry.values.size:entry.min!==undefined||entry.max!==undefined||
          [...entry.values].some(value=>!fieldOptions(field).some(row=>row.value===value)))editable.delete(path);
      }
      if(editable.size!==definitions.size)reconstructed=query.facetDraft(parsed.ast,editable);
      choices=reconstructed.choices;
      base=reconstructed.remainder?query.expression.print(reconstructed.remainder):'';
      dirty=false;
    }
    function updateChoice(path,change){
      const previous=choice(path), next={...previous,values:new Set(previous.values)};
      change(next);
      if(next.values.size||next.min!==undefined||next.max!==undefined)choices.set(path,next);else choices.delete(path);
      dirty=true;refresh();
    }
    const cachedOptions=new Map();
    const reviewLabels={primary_metadata:'Publication metadata',primary_abstract:'Abstract',official_project:'Project page',full_text:'Full text'};
    const single=(path,value)=>new Map([[path,{values:new Set([value])}]]);
    // Count real matches once per field, including derived values and nested collections.
    function fieldOptions(field){
      const path=field.path;
      if(!cachedOptions.has(path)){
        const rows=resources.includes(path)?[{value:'yes',label:title(path)}]:
          field.type==='boolean'?[...field.options,...(field.nullable?[{value:'unknown',label:'Unknown'}]:[])]:field.options;
        const available=[];
        for(const row of rows){
          if(row.value==='missing')continue;
          const value=quoteValue(field,row.value);
          const example=query.facetText(single(path,value),fields);
          if(browseFields[path]){
            // Keep the compact common-browsing options ordered by observed
            // frequency. Larger technical groups count visible options lazily.
            const count=query.select(papers,vocabularies,parse(example),{entity:'papers',curation,papers}).papers.length;
            if(count)available.push({value,label:reviewLabels[row.value]||row.label,count,example});
          }else available.push({value,label:reviewLabels[row.value]||row.label,count:'—',example});
        }
        if(browseFields[path]&&path!=='year')available.sort((a,b)=>b.count-a.count);
        cachedOptions.set(path,available);
      }
      return cachedOptions.get(path);
    }
    function option(path,row){
      const checked=choice(path).values.has(row.value);
      return `<label class="facet-option"><input type="checkbox" data-facet-path="${esc(path)}" data-facet-value="${esc(row.value)}" aria-label="${esc(title(path)+': '+row.label)}"${checked?' checked':''}><span>${esc(row.label)}</span><span class="facet-count" aria-hidden="true">${row.count}</span></label>`;
    }
    function heading(path,example,root){
      const name=root&&path.slice(0,path.lastIndexOf('.'))===root?fields[path].label:title(path);
      return `<h4><span data-info="${esc(path)}" data-example="${esc(example)}">${esc(name)}</span>${infoButton(path,name,example)}</h4>`;
    }
    function renderField(path,search,root){
      const field=definitions.get(path);
      const match=matchesField(search,path,title(path),field.group);
      const date=field.format==='date',numeric=['number','integer'].includes(field.type)&&path!=='year';
      let body;
      if(date||numeric){
        if(!match)return '';
        const input=date?'date':'number',current=choice(path);
        const example=query.facetText(new Map([[path,{values:new Set(),min:date?new Date().getFullYear()+'-01-01':100}]]),fields);
        const step=field.type==='number'?' step="any"':'';
        body=heading(path,example,root)+`<div class="facet-range"><label>From<input type="${input}"${step} data-facet-range="min" data-facet-path="${esc(path)}" value="${esc(current.min??'')}"></label><label>To<input type="${input}"${step} data-facet-range="max" data-facet-path="${esc(path)}" value="${esc(current.max??'')}"></label></div>`;
        if(date)body+=`<div class="facet-quick"><button type="button" data-facet-period="year" data-facet-path="${esc(path)}">This year</button><button type="button" data-facet-period="past" data-facet-path="${esc(path)}">Past year</button></div>`;
      }else{
        if(!match&&!field.options.some(row=>row.label.toLowerCase().includes(search)))return '';
        const rows=fieldOptions(field).filter(row=>match||row.label.toLowerCase().includes(search));
        if(!rows.length)return '';
        const selected=choice(path).values;
        const limit=search&&!match?rows.length:6;
        const visible=rows.filter((row,i)=>i<limit||selected.has(row.value));
        const extra=rows.filter((row,i)=>i>=limit&&!selected.has(row.value));
        body=heading(path,rows[0].example,root)+`<div class="facet-options">${visible.map(row=>option(path,row)).join('')}</div>`;
        if(extra.length)body+=`<div class="facet-options" hidden>${extra.map(row=>option(path,row)).join('')}</div><button type="button" class="text-link facet-more" data-more-options="${extra.length}" aria-expanded="false">Show ${extra.length} more</button>`;
      }
      return `<section class="facet-field" data-field-path="${esc(path)}">${body}</section>`;
    }
    function renderModules(paths){
      const modules=new Map();
      let summary='';
      for(const path of paths){
        if(fields[path].reported){summary+=renderField(path,'');continue;}
        const root=searchUI.moduleRoot(path);
        if(!modules.has(root))modules.set(root,[]);
        modules.get(root).push(path);
      }
      return summary+[...modules].map(([root,items])=>{
        const content=items.map(path=>renderField(path,'',root)).join('');
        if(!content)return '';
        if(items.length===1&&items[0]===root)return content;
        return `<section class="facet-module" data-module="${esc(root)}"><h4>${esc(fields[root]?.label||root.replaceAll('_',' '))}</h4>${content}</section>`;
      }).join('');
    }
    function renderCategory(){
      const search=filterText.trim().toLowerCase();
      const group=groups.get(category)||groups.get('common');
      const paths=search?[...definitions.keys()]:group.paths;
      const technical=searchUI.technicalGroups(fields);
      $('#filter-navigation').innerHTML=categoryButtons(groups,search?'':category,'filter');
      const links=resources.filter(path=>paths.includes(path)&&matchesField(search,path,title(path),'Resources')).map(path=>{
        const row=fieldOptions(definitions.get(path))[0];
        return row?`<div class="facet-link" data-field-path="${esc(path)}">${option(path,row)}${infoButton(path,row.label,row.example)}</div>`:'';
      }).join('');
      const quick=links?`<section class="facet-field facet-shortcuts"><h4>Available links & data</h4>${links}</section>`:'';
      const content=!search&&technical.includes(category)?renderModules(paths):paths.filter(path=>!resources.includes(path)).map(path=>renderField(path,search)).join('');
      $('#facet-body').innerHTML=`<h3>${search?'Search results':esc(group.label)}</h3>${quick+content||'<p class="muted">No matching filters.</p>'}`;
      $('#facet-body').scrollTop=0;refresh();
    }
    function renderChips(){
      const chips=[...choices].map(([path,entry])=>{
        const field=definitions.get(path);if(!field)return '';
        const values=[...entry.values].map(value=>caption(field,value));
        if(entry.min!==undefined&&entry.max!==undefined)values.push(entry.min+' – '+entry.max);
        else if(entry.min!==undefined)values.push('≥ '+entry.min);
        else if(entry.max!==undefined)values.push('≤ '+entry.max);
        const name=title(path);
        const label=resources.includes(path)&&entry.values.size===1&&entry.values.has('true')?name:name+' · '+values.join(' / ');
        return `<span class="facet-chip"><button type="button" data-facet-edit="${esc(path)}" title="${esc(label)}" aria-label="Edit ${esc(label)}">${esc(label)}</button><button type="button" data-facet-remove="${esc(path)}" aria-label="Remove ${esc(field.label)} filter">×</button></span>`;
      });
      if(base)chips.unshift('<button type="button" class="facet-chip" data-facet-base aria-label="Remove custom query">Query expression <span aria-hidden="true">×</span></button><button type="button" class="text-link" id="facet-edit-query">Edit in Query Bar</button>');
      $('#facet-chips').innerHTML=chips.join('');
      $('#facet-chips').hidden=!chips.length;
      $('#filter-clear').disabled=!chips.length;
      for(const button of panel.querySelectorAll('[data-filter-category]')){
        const count=groups.get(button.dataset.filterCategory).paths.filter(path=>choices.has(path)).length;
        button.querySelector('.nav-count').textContent=count||'';
      }
    }
    function refresh(){
      generation++;
      const frame=generation;
      for(const input of panel.querySelectorAll('[data-facet-value]'))input.checked=choice(input.dataset.facetPath).values.has(input.dataset.facetValue);
      for(const input of panel.querySelectorAll('[data-facet-range]')){
        const value=choice(input.dataset.facetPath)[input.dataset.facetRange]??'';
        if(input!==document.activeElement)input.value=String(value);
      }
      renderChips();
      let total;
      try{
        for(const [path,{min,max}] of choices){
          if(min!==undefined&&max!==undefined&&min>max)throw Error(definitions.get(path).label+' · The start must come before or equal the end.');
        }
        total=counts(draftText());
        $('#filter-done').disabled=false;
        $('#filter-done').textContent='Show '+countLabel(total,'papers');
        $('#facet-status').textContent=queryErrors.length&&!dirty?'Last valid query.':'';
      }catch(error){
        $('#facet-status').textContent=error.message;$('#filter-done').disabled=true;$('#filter-done').textContent='Show results';return;
      }
      const options=[...panel.querySelectorAll('.facet-option')].filter(row=>!row.hidden&&row.getClientRects().length);

      // Count choices in small batches so typing, scrolling and clicking stay responsive.
      function batch(){
        if(frame!==generation||!dialog.open)return;
        const start=performance.now();
        while(options.length&&performance.now()-start<10){
          const row=options.shift(), input=row.querySelector('input'), path=input.dataset.facetPath, value=input.dataset.facetValue;
          const displayed=row.querySelector('.facet-count');
          try{
            // Each option counts just that value with the other fields applied.
            if(input.checked&&choice(path).values.size===1)displayed.textContent=total.toLocaleString();
            else {
              const next=new Map(choices);
              next.set(path,{values:new Set([value])});
              displayed.textContent=counts(text(next)).toLocaleString();
            }
            input.disabled=!input.checked&&displayed.textContent==='0';
          }catch{displayed.textContent='—';}
        }
        if(options.length)requestAnimationFrame(batch);
      }
      requestAnimationFrame(batch);
    }
    $('#filter-open').onclick=()=>{
      commitDraft();hideSuggestions();
      setInitial(commandText);category='common';filterText='';$('#filter-field-search').value='';
      openDialog(dialog);renderCategory();
      if(!matchMedia('(pointer:coarse)').matches)$('#filter-field-search').focus();
    };
    $('#filter-cancel').onclick=()=>dialog.close();
    $('#filter-clear').onclick=()=>{choices.clear();base='';dirty=true;refresh();};
    $('#filter-done').onclick=()=>{
      const command=draftText();
      dialog.close();commitCommand(command,true,false,false,!dirty&&command===commandText&&queryErrors.length>0);
    };
    $('#result-sort').addEventListener('change',event=>update({sort:event.target.value}));
    dialog.addEventListener('close',()=>{generation++;});
    dialog.addEventListener('input',event=>{
      const el=event.target;
      if(el.id==='filter-field-search'){filterText=el.value;renderCategory();}
      if(el.hasAttribute('data-facet-range')){
        updateChoice(el.dataset.facetPath,next=>{
          const key=el.dataset.facetRange;
          if(el.value){next[key]=el.type==='number'?Number(el.value):el.value;next.values.delete('missing');}
          else delete next[key];
        });
      }
    });
    dialog.addEventListener('change',event=>{
      const el=event.target,path=el.dataset.facetPath;
      if(el.hasAttribute('data-facet-value')){
        updateChoice(path,next=>{
          if(el.checked){next.values.add(el.dataset.facetValue);if(el.dataset.facetValue==='missing'){delete next.min;delete next.max;}}
          else next.values.delete(el.dataset.facetValue);
        });return;
      }
    });
    dialog.addEventListener('click',event=>{
      const button=event.target.closest('button');if(!button)return;
      if(button.hasAttribute('data-info'))return;
      if(button.dataset.moreOptions){
        const more=button.previousElementSibling;
        if(!more.hidden){
          for(const input of more.querySelectorAll('input:checked'))more.previousElementSibling.append(input.closest('label'));
          button.dataset.moreOptions=more.childElementCount;
          button.hidden=!more.childElementCount;
        }
        more.hidden=!more.hidden;
        button.setAttribute('aria-expanded',String(!more.hidden));
        button.textContent=more.hidden?'Show '+button.dataset.moreOptions+' more':'Show less';
        if(more.hidden)button.scrollIntoView({block:'nearest'});
        refresh();return;
      }
      if(button.dataset.filterCategory||button.dataset.facetEdit){
        const path=button.dataset.facetEdit;
        category=button.dataset.filterCategory||(common.includes(path)?'common':fields[path].group);
        filterText=groups.has(category)?'':path;
        $('#filter-field-search').value=filterText;
        renderCategory();
        const nav=panel.querySelector('[aria-pressed=true]');
        nav?.scrollIntoView({block:'nearest',inline:'nearest'});
        if(!path){nav?.focus({preventScroll:true});return;}
        const field=panel.querySelector(`[data-field-path="${CSS.escape(path)}"]`);
        if(field){
          const target=field.querySelector('input:checked')||field.querySelector('input');
          field.scrollIntoView({block:'start'});
          if(target){
            target.focus({preventScroll:true});
            target.scrollIntoView({block:'nearest'});
          }
        }
        return;
      }
      if(button.dataset.facetRemove){choices.delete(button.dataset.facetRemove);dirty=true;refresh();return;}
      if(button.hasAttribute('data-facet-base')){base='';dirty=true;refresh();return;}
      if(button.id==='facet-edit-query'){dialog.close();queryEditor.focus();return;}
      if(button.dataset.facetPeriod){
        const now=new Date(), from=new Date(now);
        if(button.dataset.facetPeriod==='year')from.setUTCMonth(0,1);else from.setUTCFullYear(from.getUTCFullYear()-1);
        updateChoice(button.dataset.facetPath,next=>{next.min=from.toISOString().slice(0,10);next.max=now.toISOString().slice(0,10);next.values.clear();});return;
      }
    });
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
    const menu=$('.export-menu'), summary=menu.querySelector('summary');
    menu.addEventListener('click',event=>{
      if(event.target.closest('.export-panel button, .export-panel a')){
        menu.open=false;
        summary.focus({preventScroll:true});
      }
    });
    document.addEventListener('pointerdown',event=>{
      if(menu.open&&!menu.contains(event.target))menu.open=false;
    });
    menu.addEventListener('focusout',event=>{
      if(menu.open&&!menu.contains(event.relatedTarget))menu.open=false;
    });
    menu.addEventListener('keydown',event=>{
      if(event.key==='Escape'&&menu.open){
        event.preventDefault();
        menu.open=false;
        summary.focus({preventScroll:true});
      }
    });
    $('#results-share').onclick=()=>{
      const link=new URL(location.href);
      for(const [key,list] of [['fields',display.fields],['tags',display.tags],['cfields',display.compareFields]])link.searchParams.set(key,list.join(','));
      copy(link.href,'Link copied.');
    };
    $('#export-bib').onclick = event => {
      event.preventDefault();
      download(selection().papers.map(bibtex).join('\n\n')+'\n', 'papers.bib', 'application/x-bibtex');
    };
    $('#export-csv').onclick = event => {
      event.preventDefault();
      download(queryExports.csv(selection().papers,vocabularies),'papers.csv','text/csv;charset=utf-8');
    };
    $('#export-json').onclick=()=>{
      const records=selection().papers;
      const metadata={entity:'papers',...queryExports.selectionCounts(records,[],'papers'),matched_paper_count:records.length,sort:currentSort(),layout:state.view};
      if (commandText) metadata.query=commandText;
      exportJson({curated_at,catalog_count:papers.length,module_coverage,
        ...queryExports.authorMatches(records,parsedQuery.state),selection:metadata,missing:'Absent optional fields have not been collected.',papers:records},'papers.json');
    };
  }


  function makeResizable(container,tableSelector,widths,save) {
    let resizing=null;
    const colFor=field=>container.querySelector(`col[data-col="${CSS.escape(field)}"]`);
    const setWidth=(field,width)=>{
      const col=colFor(field), table=container.querySelector(tableSelector);
      if(!col||!table)return;
      widths[field]=Math.round(width);
      col.style.width=['paper','_label'].includes(field)?`min(${widths[field]}px,45vw)`:widths[field]+'px';
      table.style.minWidth='calc('+[...table.querySelectorAll('col')].map(c=>c.style.width||c.dataset.minWidth||'0px').join(' + ')+')';
      if(tableSelector==='.cmp-table')$('#compare-auto-widths').hidden=false;
    };
    container.addEventListener('pointerdown',event=>{
      const handle=event.target.closest('[data-resize]');
      if(!handle)return;
      event.preventDefault();
      handle.setPointerCapture(event.pointerId);
      resizing={field:handle.dataset.resize,x:event.clientX,width:colFor(handle.dataset.resize).getBoundingClientRect().width};
    });
    container.addEventListener('pointermove',event=>{
      if(resizing)setWidth(resizing.field,Math.max(72,resizing.width+event.clientX-resizing.x));
    });
    for(const type of ['pointerup','pointercancel'])container.addEventListener(type,()=>{if(resizing){resizing=null;save();}});
    container.addEventListener('dblclick',event=>{
      const handle=event.target.closest('[data-resize]');
      if(!handle)return;
      const field=handle.dataset.resize, table=container.querySelector(tableSelector);
      const cols=[...table.querySelectorAll('col')], index=cols.findIndex(col=>col.dataset.col===field);
      // Measure every cell of the column on one line, then cap very long text.
      table.classList.add('measuring');
      let widest=0;
      for(const row of table.rows){
        if(row.cells.length!==cols.length)continue;
        const cell=row.cells[index];
        const range=document.createRange();range.selectNodeContents(cell);
        const style=getComputedStyle(cell);
        widest=Math.max(widest,range.getBoundingClientRect().width+parseFloat(style.paddingLeft)+parseFloat(style.paddingRight)+12);
      }
      table.classList.remove('measuring');
      setWidth(field,Math.min(560,Math.max(80,Math.ceil(widest))));
      save();
    });
  }
  function bindColumns() {
    const fields=searchUI.displayFields;
    const mainKind=()=>state.view==='table'?'fields':'tags';
    function applyFields(next,kind=mainKind(),reset=false) {
      const added=kind==='fields'?next.find(field=>!display.fields.includes(field)):null;
      display={...display,[kind]:next};
      if(reset&&kind==='fields'){Object.keys(columnWidths).forEach(key=>delete columnWidths[key]);saveWidths();}
      if(reset&&kind==='compareFields'){Object.keys(compareWidths).forEach(key=>delete compareWidths[key]);try{localStorage.removeItem('cwm-compare-widths');}catch{}}
      saveDisplay();
      if(kind==='compareFields'){collapsedCompare.clear();compare();}
      else{commitCommand(commandText,false,false,false,true);if(added)revealTableColumn(added);}
    }
    const move=(list,field,before)=>{
      const next=list.filter(f=>f!==field);
      const index=before?next.indexOf(before):-1;
      next.splice(index<0?next.length:index,0,field);
      return next;
    };
    const dialog=$('#customize-dialog'), tree=$('#customize-tree'), search=$('#customize-search'),
      selectedList=$('#customize-selected'), selectedScroll=$('#customize-selected-scroll');
    const navigation=$('#customize-navigation');
    let category;
    let kind, draft=[], trigger, reset=false, branches=[], leaves=[], coverage=new Map(), matched=new Set(), dragging=null, presets=new Map();
    const {fieldName}=searchUI;
    // Create the tree once per open. Search and selection modify its
    // existing controls, preserving the reader's scroll position and focus.
    function openPicker(nextKind,button){
      kind=nextKind;trigger=button;draft=[...display[kind]];reset=false;coverage=new Map();
      const title={fields:'Columns',tags:'Tags',compareFields:'Fields'}[kind];
      $('#customize-title').textContent='Customize '+title.toLowerCase();
      const pool=kind==='compareFields'?[...selected].map(id=>byId.get(id)):selection().papers;
      const renderer=views(),available=searchUI.availableFields(kind);
      for(const id of available){
        const field=fields[id];
        coverage.set(id,pool.filter(p=>kind==='tags'?renderer.tagValues(p,id).length:
          field.path&&vocabularies.fields[field.path]?query.recordedAt(query.project(p,curation,null,papers),field.path):renderer.fieldHtml(p,id)).length);
      }
      presets=new Map();
      if(kind!=='tags')for(const [name,ids] of Object.entries(searchUI.fieldPresets)){
        if(name==='Interactive Worlds'&&!coverage.get('world_states'))continue;
        const present=ids.filter(id=>coverage.get(id));
        if(present.length)presets.set(name,[...new Set(['date','track',...present])]);
      }
      const preset=$('#customize-preset');
      preset.innerHTML='<option value="">Field preset</option>'+[...presets.keys()].map(name=>`<option value="${esc(name)}">${esc(name)}</option>`).join('');
      preset.hidden=!presets.size;
      branches=[];leaves=[];
      const order=new Map(Object.keys(vocabularies.fields).map((path,i)=>[path,i]));
      function options(nodes,prefix=''){
        return nodes.flatMap(node=>{
          if(!node.id)return options(node.children,prefix+node.label+' · ');
          const id=node.id,path=fields[id].path;
          const label=prefix+(prefix&&vocabularies.fields[path]?.label||node.label);
          return [{id,path,label}];
        });
      }
      function renderOption({id,path,label}){
        const help=kind==='tags'&&path;
        leaves.push(id);
        return `<div class="facet-link picker-leaf" data-picker-leaf="${esc(id)}"><label class="facet-option"${help?` data-info="${esc(path)}"`:''}><input type="checkbox" data-field-toggle="${esc(id)}"><span>${esc(label)}</span><span class="facet-count picker-count" title="${coverage.get(id)} of ${countLabel(pool.length,'papers')}">${coverage.get(id)}/${pool.length}</span></label>${help?infoButton(path,label,''):''}</div>`;
      }
      function section(node,root=true){
        const index=branches.length;
        branches.push({ids:treePaths(node),name:node.label,root});
        const items=options(root?node.children.filter(child=>child.id):node.children);
        const groups=root?node.children.filter(child=>!child.id).map(child=>section(child,false)).join(''):'';
        const heading=root?'h3':'h4';
        if(!root)items.sort((a,b)=>(order.get(a.path)??Infinity)-(order.get(b.path)??Infinity));
        const list=items.length?`<div class="facet-options">${items.map(renderOption).join('')}</div>`:'';
        const action=items.length?`<label><span data-picker-scope="${index}"></span><input type="checkbox" data-picker-group="${index}"></label>`:'';
        return `<section class="picker-branch${root?'':' facet-module'}" data-picker-branch="${index}"><${heading} class="picker-group-row">${esc(node.label)}${action}</${heading}>${list}${groups}</section>`;
      }
      const nodes=searchUI.fieldTree(available).flatMap(node=>{
        if(node.label!=='Technical Details')return [node];
        const modules=node.children.filter(child=>!child.id);
        const direct=node.children.filter(child=>child.id);
        return direct.length?[...modules,{...node,label:'Other technical fields',children:direct}]:modules;
      });
      category=nodes[0].label;
      navigation.innerHTML=categoryButtons(nodes.map(node=>[node.label,node]),category,'picker');
      tree.innerHTML=nodes.map(node=>section(node)).join('')+'<p class="picker-empty muted" role="status" hidden>No matching fields.</p>';
      for(const [i,branch] of branches.entries()){
        branch.element=tree.querySelector(`[data-picker-branch="${i}"]`);
        branch.scope=branch.element.querySelector(':scope > .picker-group-row [data-picker-scope]');
        branch.checkbox=branch.element.querySelector(':scope > .picker-group-row [data-picker-group]');
      }
      search.value='';setPane('fields');filterTree();drawSelected();
      selectedScroll.scrollTop=0;navigation.scrollTop=0;navigation.scrollLeft=0;
      openDialog(dialog);
      if(!matchMedia('(pointer:coarse)').matches)search.focus();
    }
    function refreshChecks(){
      const chosen=new Set(draft), searching=Boolean(search.value.trim());
      for(const input of tree.querySelectorAll('[data-field-toggle]'))input.checked=chosen.has(input.dataset.fieldToggle);
      for(const branch of branches){
        if(!branch.checkbox)continue;
        const ids=branch.ids.filter(id=>matched.has(id)),count=ids.filter(id=>chosen.has(id)).length;
        branch.checkbox.checked=ids.length>0&&count===ids.length;
        branch.checkbox.indeterminate=count>0&&count<ids.length;
        branch.checkbox.setAttribute('aria-label',(searching?'Select matching fields in ':'Select all ')+branch.name);
        branch.scope.textContent=count===ids.length?'Clear all':count?count+' selected':'Select all';
      }
    }
    navigation.onclick=event=>{
      const button=event.target.closest('[data-picker-category]');
      if(!button)return;
      category=button.dataset.pickerCategory;
      search.value='';
      filterTree();
      button.scrollIntoView({block:'nearest',inline:'nearest'});
    };
    function filterTree(){
      const needle=search.value.trim().toLowerCase();
      matched=new Set(leaves.filter(id=>!needle||matchesField(needle,fields[id].path||id,fieldName(id),fields[id].group)));
      for(const button of navigation.querySelectorAll('button'))button.setAttribute('aria-pressed',String(!needle&&button.dataset.pickerCategory===category));
      tree.querySelector('.picker-empty').hidden=matched.size>0;
      tree.scrollTop=0;
      for(const row of tree.querySelectorAll('[data-picker-leaf]'))row.hidden=!matched.has(row.dataset.pickerLeaf);
      for(const branch of branches){
        const visible=needle?branch.ids.some(id=>matched.has(id)):!branch.root||branch.name===category;
        branch.element.hidden=!visible;
      }
      refreshChecks();
    }
    function drawSelected(focus){
      const top=selectedScroll.scrollTop;
      selectedList.innerHTML=draft.map((id,index)=>{
        const title=esc(fieldName(id)),path=fields[id].path,attribution=kind==='tags'?null:searchUI.attributedPath(id);
        const visible=attribution?attribution.split('.').map(esc).join('.<wbr>'):title;
        return `<li draggable="true" data-field-id="${esc(id)}"><span class="drag-handle" aria-hidden="true">⋮⋮</span><span class="picker-name${attribution?' picker-path':''}" ${kind==='tags'&&path?`data-info="${esc(path)}"`:`title="${esc(path||fieldName(id))}"`}>${visible}</span><button type="button" data-field-up="${esc(id)}" aria-label="Move ${title} up"${index===0?' disabled':''}>↑</button><button type="button" data-field-down="${esc(id)}" aria-label="Move ${title} down"${index===draft.length-1?' disabled':''}>↓</button><button type="button" data-field-hide="${esc(id)}" aria-label="Remove ${title}">×</button></li>`;
      }).join('')||'<li class="picker-none">No fields selected</li>';
      $('#customize-clear').disabled=!draft.length;
      $('#customize-count').textContent=draft.length;
      $('#customize-selected-title').textContent='Selected '+({fields:'columns',tags:'tags',compareFields:'fields'})[kind]+' ('+draft.length+')';
      selectedScroll.scrollTop=top;
      if(focus){
        const target=selectedList.querySelector(focus);
        const next=target?.disabled?target.closest('li').querySelector('button:enabled'):target;
        if(next){
          next.focus({preventScroll:true});
          next.closest('li').scrollIntoView({block:'nearest'});
        }else $('#customize-reset').focus();
      }
    }
    function changeSelection(ids,on){
      draft=on?[...new Set([...draft,...ids])]:draft.filter(id=>!ids.includes(id));
      refreshChecks();drawSelected();
      if(on&&ids.length===1)selectedScroll.scrollTop=selectedScroll.scrollHeight;
    }
    function setPane(pane){
      const panes=dialog.querySelector('.customize-panes');
      panes.dataset.pane=pane;
      for(const button of dialog.querySelectorAll('[data-customize-pane]'))button.setAttribute('aria-pressed',String(button.dataset.customizePane===pane));
    }
    $('#customize-open').onclick=event=>openPicker(mainKind(),event.currentTarget);
    $('#compare-customize-open').onclick=event=>openPicker('compareFields',event.currentTarget);
    search.oninput=filterTree;
    $('#customize-preset').onchange=event=>{
      const fields=presets.get(event.target.value);
      if(fields){draft=[...fields];reset=false;refreshChecks();drawSelected();}
      event.target.value='';
    };
    tree.addEventListener('change',event=>{
      const input=event.target;
      const ids=input.hasAttribute('data-picker-group')?branches[Number(input.dataset.pickerGroup)].ids.filter(id=>matched.has(id)):[input.dataset.fieldToggle];
      changeSelection(ids,input.checked);
    });
    selectedList.addEventListener('click',event=>{
      const button=event.target.closest('button');
      if(!button)return;
      if(button.dataset.fieldHide){
        const id=button.dataset.fieldHide,index=draft.indexOf(id);
        draft=draft.filter(value=>value!==id);
        refreshChecks();drawSelected(`[data-field-hide="${CSS.escape(draft[Math.min(index,draft.length-1)]||'')}"]`);
      }else{
        const id=button.dataset.fieldUp||button.dataset.fieldDown,direction=button.dataset.fieldUp?-1:1,index=draft.indexOf(id),other=index+direction;
        if(other<0||other>=draft.length)return;
        [draft[index],draft[other]]=[draft[other],draft[index]];
        drawSelected(`[data-field-${direction===-1?'up':'down'}="${CSS.escape(id)}"]`);
      }
    });
    selectedList.addEventListener('dragstart',event=>{dragging=event.target.closest('[data-field-id]')?.dataset.fieldId;});
    function clearDrop(){
      selectedList.querySelectorAll('.drop-before,.drop-after').forEach(row=>row.classList.remove('drop-before','drop-after'));
    }
    function afterMidpoint(event,row){
      const rect=row.getBoundingClientRect();
      return matchMedia('(min-width:601px)').matches?event.clientX>rect.left+rect.width/2:event.clientY>rect.top+rect.height/2;
    }
    selectedList.addEventListener('dragover',event=>{
      const row=event.target.closest('[data-field-id]');
      clearDrop();
      if(!dragging||!row||row.dataset.fieldId===dragging)return;
      event.preventDefault();
      row.classList.add(afterMidpoint(event,row)?'drop-after':'drop-before');
    });
    selectedList.addEventListener('drop',event=>{
      const row=event.target.closest('[data-field-id]');
      if(!row||!dragging||dragging===row.dataset.fieldId)return;
      event.preventDefault();
      const before=afterMidpoint(event,row)?draft[draft.indexOf(row.dataset.fieldId)+1]:row.dataset.fieldId;
      if(before!==dragging)draft=move(draft,dragging,before);
      dragging=null;drawSelected();
    });
    selectedList.addEventListener('dragend',()=>{dragging=null;clearDrop();});
    dialog.querySelector('.customize-tabs').addEventListener('click',event=>{const b=event.target.closest('[data-customize-pane]');if(b)setPane(b.dataset.customizePane);});
    $('#customize-clear').onclick=()=>changeSelection([...draft],false);
    $('#customize-reset').onclick=()=>{draft=searchUI.defaultDisplay()[kind];reset=true;search.value='';filterTree();drawSelected();selectedScroll.scrollTop=0;};
    $('#customize-cancel').onclick=()=>dialog.close();
    $('#customize-apply').onclick=()=>{const current=kind,next=[...draft],restore=reset;dialog.close();applyFields(next,current,restore);};
    dialog.addEventListener('close',()=>{trigger?.focus({preventScroll:true});});
    const saveWidths=()=>{try{localStorage.setItem(widthKey,JSON.stringify(columnWidths));}catch{}};
    makeResizable($('#paper-list'),'.research-table',columnWidths,saveWidths);
  }



  // Contributors paste one agent prompt; the add-paper skill drives the remaining steps.
  function bindContribute() {
    const output=$('#contribute-prompt'), template=output.textContent;
    const draw=()=>{output.textContent=template.replace('[paper URL]',()=>$('#contribute-link').value.trim()||'[paper URL]');};
    $('#contribute-open').onclick=()=>{draw();openDialog($('#contribute-dialog'));$('#contribute-link').focus();};
    $('#contribute-link').addEventListener('input',draw);
    $('#contribute-copy').onclick=()=>copy($('#contribute-prompt').textContent,'Prompt copied.');
  }
  // News: our own work and collection releases, from data/news.yaml.
  const newsKinds={
    paper:['Paper','paper'], code:['Code','code'], weights:['Weights','weights'],
    data:['Dataset','data'], benchmark:['Benchmark','benchmark'],
    feature:['Feature','spark'], announcement:['Announcement','megaphone']
  };
  // Inline Markdown only: **bold**, *italic*, `code` and [text](url); paper:<id> opens the record here.
  function inlineMarkdown(text) {
    return esc(text||'')
      .replace(/`([^`]+)`/g,'<code>$1</code>')
      .replace(/\*\*([^*]+)\*\*/g,'<strong>$1</strong>')
      .replace(/(^|[^*])\*([^*\s][^*]*)\*/g,'$1<em>$2</em>')
      .replace(/\[([^\]]+)\]\(([^)\s]+)\)/g,(_,label,target)=>{
        const paper=target.match(/^paper:([a-z0-9-]+)$/);
        if(paper)return `<a href="index.html?paper=${paper[1]}" data-detail="${paper[1]}">${label}</a>`;
        return /^(https?:\/\/|[\w./?=&-]+$)/.test(target)?`<a href="${target}"${/^https?:/.test(target)?' target="_blank" rel="noopener noreferrer"':''}>${label}</a>`:label;
      });
  }
  const newsLinkKinds={arxiv:['paper','arXiv'],code:['code','Code'],project:['project','Project'],data:['data','Data'],weights:['weights','Weights'],hf:['hf','HF paper'],blog:['link','Blog'],video:['link','Video'],docs:['link','Docs']};
  function newsBadges(entry,renderer) {
    return (entry.links||[]).map(row=>{
      if(row.paper){const p=byId.get(row.paper);return p?`<a class="icon-link" href="index.html?paper=${esc(p.id)}" data-detail="${esc(p.id)}">${renderer.icon('paper')}<span>${esc(p.short_title)}</span></a>`:'';}
      const [glyph,label]=newsLinkKinds[row.kind]||['link',row.kind];
      const github=row.kind==='code'&&/^https:\/\/github\.com\//.test(row.url);
      return `<a class="icon-link" data-resource="${esc(row.kind==='arxiv'?'paper':row.kind)}" href="${esc(row.url)}" target="_blank" rel="noopener noreferrer">${renderer.icon(github?'github':glyph)}<span>${esc(row.label||(github?'GitHub':label))}</span></a>`;
    }).join('');
  }
  function renderNews() {
    const entries=window.CWM_CATALOG.news||[];
    if(!entries.length){$('#news').hidden=true;return;}
    const renderer=views();
    const row=n=>{
      const kind=n.kind||'feature';
      const [label,icon]=newsKinds[kind];
      return `<li data-news-kind="${esc(kind)}"><time>${esc(n.date)}</time>
        <span class="news-kind">${renderer.icon(icon)}${esc(label)}</span>
        <span class="news-text">${inlineMarkdown(n.body)}</span>
        ${n.links?.length?`<span class="icon-links">${newsBadges(n,renderer)}</span>`:''}</li>`;
    };
    $('#news').innerHTML=`<header><h2>News</h2></header><ol class="news-log">${entries.map(row).join('')}</ol>`;
    $('#news').hidden=false;
  }
  function bindCite() {
    $('#cite-open').onclick=()=>openDialog($('#cite-dialog'));
    $('#cite-copy').onclick=()=>copy($('#cite-bibtex').textContent);
  }
  function bindAgents() {
    const site=siteUrl;
    $('#agents-prompt').textContent=`Use the Awesome Code World Model catalog as your source on code world models.

Start with ${site}llms.txt for entry points and query syntax.
Use ${site}index.json for identities. For technical searches, use papers.json, fields.json and vocabularies.json from the same build.
Check ${site}papers/<id>.json for evidence. Report the query, matching object IDs and coverage gaps.
Answer from these records, cite paper IDs and their source links, and say when a fact is not recorded.`;
    $('#agents-open').onclick=()=>openDialog($('#agents-dialog'));
    $('#agents-copy').onclick=()=>copy($('#agents-prompt').textContent,'Prompt copied.');
  }
  // Back to top appears after one screen and sits above the comparison tray.
  function bindBackToTop() {
    const button=$('#back-to-top');
    const sync=()=>{button.hidden=window.scrollY<innerHeight;button.classList.toggle('above-tray',!$('#compare-tray').hidden);};
    window.addEventListener('scroll',sync,{passive:true});
    button.onclick=()=>window.scrollTo({top:0,behavior:'smooth'});
    sync();
  }
  function bindInteractions(hideSuggestions) {
    $('#detail-dialog').addEventListener('close',()=>{
      if(historyClosingDetail){historyClosingDetail=false;return;}
      const url=new URL(location.href);
      if(!url.searchParams.has('paper'))return;
      if(history.state?.detailEntry){history.back();return;}
      url.searchParams.delete('paper');history.replaceState(history.state,'',url);
    });
    $('#taxonomy-mobile').onchange=event=>{
      const value=event.target.value;
      if(value.startsWith('tab:'))goToTopic(value.slice(4));
      else {const n=nodes.find(n=>n.id===value);goToTopic(n?.tab||state.tab,value);}
    };
    $('#compare-open').onclick=compare;
    $('#compare-clear').onclick=()=>{selected.clear();render();remember();};
    $('#compare-differences').onchange=compare;
    $('#compare-hide-empty').onchange=compare;
    const agentText=items=>queryExports.agentContext(items,{vocabularies,curation,siteUrl,curatedAt:curated_at});
    const copyComparison=()=>{const items=[...selected].map(id=>byId.get(id));copy(agentText(items),`Comparison copied.`);};
    $('#compare-agent').onclick=copyComparison;
    $('#compare-agent-dialog').onclick=copyComparison;
    $('#results-agent').onclick=()=>{
      const items=selection().papers;
      copy(queryExports.agentList(items,{vocabularies,siteUrl,curatedAt:curated_at,query:commandText.trim()}),'List copied.');
    };
    $('#compare-dialog').addEventListener('close',replaceView);
    makeResizable($('#compare-content'),'.cmp-table',compareWidths,()=>{try{localStorage.setItem('cwm-compare-widths',JSON.stringify(compareWidths));}catch{}});
    $('#compare-auto-widths').onclick=()=>{Object.keys(compareWidths).forEach(key=>delete compareWidths[key]);try{localStorage.removeItem('cwm-compare-widths');}catch{}compare();};
    document.addEventListener('click',event=>{
      // Detached nodes (a re-rendered calendar) are inside the picker, not outside it.
      if(trend.open&&event.target.isConnected&&!event.target.closest('.trend-picker')){trend.open=false;trend.draft=null;renderHighlights();}
      const link=event.target.closest('a[data-detail]');
      const ordinaryClick=!event.metaKey&&!event.ctrlKey&&!event.shiftKey&&!event.altKey&&event.button===0;
      if(link&&ordinaryClick){event.preventDefault();detail(link.dataset.detail);return;}
      const topicLink=event.target.closest('a[data-goto-node]');
      if(topicLink&&ordinaryClick){
        event.preventDefault();goToTopic(topicLink.dataset.gotoTab,topicLink.dataset.gotoNode);return;
      }
      const b=event.target.closest('button');if(!b)return;
      if(b.hasAttribute('data-tag-query')){
        commitDraft();
        if(queryErrors.length){toast('Correct the query before adding a tag filter.');return;}
        const clause=b.dataset.tagQuery;
        const previous=parsedQuery.ast?query.expression.print(parsedQuery.ast):'';
        if(!query.topClauses(parsedQuery.ast).some(node=>query.expression.print(node)===clause))commitCommand(previous?'('+previous+') and ('+clause+')':clause);
        queryEditor.focus();hideSuggestions();
      }
      if(b.hasAttribute('data-expand-tags')){
        const group=b.closest('.card-tags'),open=group.dataset.expanded!=='true';
        group.dataset.expanded=String(open);
        b.setAttribute('aria-expanded',String(open));
        b.setAttribute('aria-label',open?'Show fewer tags':'Show all '+group.querySelectorAll('.card-tag').length+' tags');
        if(open){group.querySelectorAll('.card-tag').forEach(tag=>tag.hidden=false);b.textContent='−';}
        else fitCardTags();
      }
      if(b.hasAttribute('data-view'))switchView(b.dataset.view);
      if(b.hasAttribute('data-node-members')){
        Object.assign(state,{mode:'paper-index',view:'list'});
        state.sort='curation';commitCommand(JSON.stringify(b.dataset.nodeMembers)+' in taxonomy_nodes',true,false,true);
        $('#index-heading').scrollIntoView();
      }
      if(b.hasAttribute('data-taxonomy-tab'))goToTopic(b.dataset.taxonomyTab);
      if(b.hasAttribute('data-taxonomy-node')){event.preventDefault();goToTopic(state.tab,b.dataset.taxonomyNode);}
      if(b.hasAttribute('data-segment'))update({track:b.dataset.segment});
      if(b.hasAttribute('data-return-node')){
        const depth=history.state?.returnDepth;
        if(Number.isInteger(depth)&&depth>0)history.go(-depth);
        else {const n=nodes.find(n=>n.id===b.dataset.returnNode);if(n)update({mode:'taxonomy',tab:n.tab,focusNode:n.id});}
      }
      if(b.hasAttribute('data-home-remove')){
        commitDraft();if(queryErrors.length){toast('Correct the query before changing filters, or clear it.');return;}
        const token=parsedQuery.tokens[Number(b.dataset.homeRemove)];
        if(token)commitCommand(query.topClauses(parsedQuery.ast).filter(node=>node!==token.ast).map(query.expression.print).map(value=>'('+value+')').join(' and '));
      }
      if(b.hasAttribute('data-compare-collapse')){
        const key=b.dataset.compareCollapse;
        if(collapsedCompare.has(key))collapsedCompare.delete(key);else collapsedCompare.add(key);
        compare();document.querySelector(`[data-compare-collapse="${CSS.escape(key)}"]`)?.focus();
      }
      if(b.hasAttribute('data-track-more')||b.classList.contains('track-more'))b.setAttribute('aria-expanded',String(b.getAttribute('aria-expanded')!=='true'));
      if(b.hasAttribute('data-reset'))update({},true);
      if(b.hasAttribute('data-detail'))detail(b.dataset.detail);
      if(b.hasAttribute('data-trend-mode')){
        const mode=b.dataset.trendMode;
        if(mode==='any'){trend.open=true;trend.draft={mode,from:trend.from,to:trend.to,pending:false};trend.view=trend.to.slice(0,7);}
        else {[trend.from,trend.to]=period(mode,metrics.last);Object.assign(trend,{mode,open:false,draft:null});}
        renderHighlights();
      }
      if(b.hasAttribute('data-trend-open')){
        trend.open=!trend.open;
        trend.draft=trend.open?{mode:trend.mode,from:trend.from,to:trend.to,pending:false}:null;
        trend.view=trend.to>metrics.last?metrics.last.slice(0,7):trend.to.slice(0,7);
        renderHighlights();
      }
      if(b.hasAttribute('data-cal-nav')){
        const step=Number(b.dataset.calNav);
        trend.view=shiftMonth(trend.view,step);renderHighlights();
      }
      if(b.hasAttribute('data-cal-day')){
        const day=b.dataset.calDay, draft=trend.draft;
        if(draft.mode!=='any'){const [from,to]=period(draft.mode,day);trend.draft={...draft,from,to};}
        else if(draft.pending){const [from,to]=[draft.from,day].sort();trend.draft={...draft,from,to,pending:false};}
        else trend.draft={...draft,from:day,to:day,pending:true};
        renderHighlights();
      }
      if(b.hasAttribute('data-trend-apply')){
        const {mode,from,to}=trend.draft;
        Object.assign(trend,{mode,from,to,open:false,draft:null});
        renderHighlights();
      }
      if(b.hasAttribute('data-trend-cancel')){trend.open=false;trend.draft=null;renderHighlights();}
      if(b.hasAttribute('data-trend-step')){
        const dir=Number(b.dataset.trendStep);
        let range;
        if(trend.mode==='month')range=period('month',shiftMonth(trend.from.slice(0,7),dir)+'-01');
        else if(trend.mode==='any'){const n=spanDays(trend.from,trend.to)*dir;range=[shiftDate(trend.from,n),shiftDate(trend.to,n)];}
        else range=period(trend.mode,shiftDate(trend.from,dir*(trend.mode==='week'?7:1)));
        [trend.from,trend.to]=range;Object.assign(trend,{open:false,draft:null});
        renderHighlights();
      }
      if(b.hasAttribute('data-goto-node'))goToTopic(b.dataset.gotoTab,b.dataset.gotoNode);
      if(b.hasAttribute('data-cite'))copy(bibtex(byId.get(b.dataset.cite)));
      if(b.hasAttribute('data-agent-copy'))copy(queryExports.agentContext([byId.get(b.dataset.agentCopy)],{vocabularies,curation,siteUrl,curatedAt:curated_at}),'Markdown copied.');
      if(b.hasAttribute('data-compare')) {
        const id=b.dataset.compare;
        if(selected.has(id))selected.delete(id);else selected.add(id);
        // Keep the focused action in the DOM while updating selection and tray.
        document.querySelectorAll(`[data-compare="${id}"]`).forEach(button=>{
          button.setAttribute('aria-pressed',String(selected.has(id)));
          button.setAttribute('aria-label',`${selected.has(id)?'Remove':'Add'} ${byId.get(id).short_title} ${selected.has(id)?'from':'to'} comparison`);
          if(button.closest('.world-actions'))button.innerHTML=views().worldActionIcon(selected.has(id)?'selected':'compare');
        });
        syncCompareTray();remember();replaceView();
        if($('#compare-dialog').open)compare();
      }
      if(b.classList.contains('close-dialog'))b.closest('dialog').close();
    });
    document.querySelectorAll('dialog').forEach(dialog=>dialog.addEventListener('click',event=>{
      if(event.target!==dialog)return;const rect=dialog.getBoundingClientRect();
      if(event.clientX<rect.left||event.clientX>rect.right||event.clientY<rect.top||event.clientY>rect.bottom)dialog.close();
    }));
    document.addEventListener('keydown',event=>{
      if(event.defaultPrevented||event.isComposing||queryEditor.composing()||document.querySelector('dialog[open]'))return;
      if(event.key==='Escape'&&closeQueryHelp(true)){event.preventDefault();return;}
      if(event.key==='Escape'&&trend.open){event.preventDefault();trend.open=false;trend.draft=null;renderHighlights();$('[data-trend-open]')?.focus();return;}
      const editing=event.target.closest('input,textarea,select,[contenteditable="true"]');
      if((event.key==='/'&&!editing)||((event.ctrlKey||event.metaKey)&&event.key.toLowerCase()==='k')) {event.preventDefault();if(state.mode==='taxonomy')update({mode:'paper-index'});queryEditor.focus();}
      if(event.key==='Escape'&&!editing) {event.preventDefault();update({},true);hideSuggestions();queryEditor.focus();}
    });
    document.querySelectorAll('[data-mode-link]').forEach(anchor=>anchor.addEventListener('click',event=>{
      if(event.metaKey||event.ctrlKey||event.shiftKey)return;
      event.preventDefault();update({mode:anchor.dataset.modeLink,focusNode:''});
    }));
    $('#month-nav').addEventListener('click',event=>{
      const toggle=event.target.closest('[data-year-toggle]');
      const link=event.target.closest('a');
      if(!toggle&&!link)return;
      const group=event.target.closest('.tl-year');
      if(toggle||link.hasAttribute('data-month-bar')){
        const open=!toggle||!group.classList.contains('open');
        group.classList.toggle('open',open);
        group.querySelector('[data-year-toggle]').setAttribute('aria-expanded',String(open));
        yearExpansion.set(group.dataset.year,open);
      }
      if(toggle){updateDistribution(false);return;}
      event.preventDefault();
      jumpToGroup(link.getAttribute('href').slice(1));
    });
    window.addEventListener('scroll',scheduleDistribution,{passive:true});
    let resultWidth=0;
    new ResizeObserver(entries=>{const width=entries[0].contentRect.width;if(width!==resultWidth){resultWidth=width;scheduleTagFit();}}).observe($('#paper-list'));
    window.addEventListener('resize',scheduleDistribution);
    document.fonts.ready.then(scheduleTagFit);
    new ResizeObserver(()=>{document.body.style.setProperty('--toolbar-height',`${$('.command-toolbar').offsetHeight}px`);scheduleDistribution();}).observe($('.command-toolbar'));
    window.addEventListener('popstate',()=>{
      clearTimeout(commandTimer);hideSuggestions();loadState();syncCommandControls();render();
      const paper=new URLSearchParams(location.search).get('paper');
      if(paper&&byId.has(paper))detail(paper,true);
      else if($('#detail-dialog').open){historyClosingDetail=true;$('#detail-dialog').close();}
      if(location.hash.startsWith('#commit-'))jumpToGroup(location.hash.slice(1));
      else if(state.mode==='taxonomy'&&history.state?.scroll==null)scrollToTopic();
      else window.scrollTo({top:history.state?.scroll||0,behavior:'instant'});
    });
  }

  function init() {
    // Read open-dialog flags before the first render rewrites the URL.
    const initial=new URLSearchParams(location.search);
    const node=location.hash.match(/^#node-([a-z0-9-]+)$/);
    const work=location.hash.match(/^#paper-([a-z0-9-]+)$/);
    if(node){const entry=nodes.find(n=>n.id===node[1]);if(entry){initial.set('tab',entry.tab);initial.set('node',entry.id);}}
    if(work&&byId.has(work[1]))initial.set('paper',work[1]);
    if(node||work)history.replaceState(history.state,'',location.pathname+'?'+initial);
    initializeControls();
    const hideSuggestions=bindSearch();
    bindFieldHelp($('#filter-dialog'));
    bindFieldHelp($('#customize-dialog'));
    bindFilters(hideSuggestions);
    bindExports();
    bindColumns();
    bindContribute();
    $('#feed-copy').onclick=()=>copy(new URL('feed.xml',siteUrl).href,'RSS feed URL copied.');
    bindAgents();
    bindCite();
    bindBackToTop();
    bindInteractions(hideSuggestions);
    loadState();
    // Rewrite older or verbose URLs to their canonical form without adding history.
    commitCommand(commandText,false,false,false,Boolean(queryErrors.length));
    if(location.hash.startsWith('#commit-'))requestAnimationFrame(()=>jumpToGroup(location.hash.slice(1)));
    if(state.mode==='taxonomy'&&(state.focusNode||initial.has('tab')))scrollToTopic();
    if(initial.get('compare'))compare();
    else if(initial.get('paper'))detail(initial.get('paper'),true);
  }
  init();
})();
