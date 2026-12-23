/* Render the research library from a snapshot of query and display state. */
(function (root) {
  'use strict';
  const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

  function createViews(query, queryExports, searchUI, {papers, vocabularies, curation, state, display, selected, queryTerms, columnWidths={}}) {
    const fieldCatalog=vocabularies.fields;
    const workPaths={code_role:'reported_code_roles',representation:'technical_details.world_representation.representations',
      dynamics:'technical_details.world_representation.dynamics',feedback:'technical_details.refinement_signals',
      interaction:'technical_details.interaction',evaluation:'technical_details.evaluation_targets',domain:'domains'};
    const labels=(p,id)=>query.valuesAt(fieldCatalog[workPaths[id]].derived?query.project(p,curation,null,papers):p,workPaths[id]).map(v=>vocabLabel(fieldCatalog[workPaths[id]].vocabulary,v));
    function date(p) { return p.published || 'Date unconfirmed'; }
    function resourceLabel(r) {if(r.kind==='paper' && /^https:\/\/(www\.)?arxiv\.org\//.test(r.url)) return 'arXiv'; return {paper:'Paper',code:'Code',project:'Project',data:'Data',weights:'Weights',hf_paper:'HF Paper',demo:'Demo',blog:'Blog',docs:'Docs',source:'Source'}[r.kind]||r.kind;}
    function compareButton(p) {return `<button class="compare-toggle" data-compare="${esc(p.id)}" aria-pressed="${selected.has(p.id)}" aria-label="${selected.has(p.id)?'Remove':'Add'} ${esc(p.short_title)} ${selected.has(p.id)?'from':'to'} comparison">${selected.has(p.id)?'✓ Selected':'+ Compare'}</button>`;}
    function fieldTitle(field) {
      const definition=searchUI.displayFields[field];
      return ({track:'Track',links:'Links'})[field]||searchUI.attributedPath(field)||definition.title;
    }
    const defaultWidths={date:104,track:110,venue:120,github_stars:110,hf_upvotes:104,links:146,tldr:320,abstract:320,data:300,model_roles:220};
    const columnWidth=field=>columnWidths[field]||defaultWidths[field]||170;
    const missing='<span class="cmp-empty" aria-label="Not recorded">—</span>';
    function matrix(items) {
      const columns=display.fields;
      const head=(field,label)=>{
        const path=searchUI.attributedPath(field);
        const text=path?`<span class="th-label table-field-path">${label.split('.').map(esc).join('.<wbr>')}</span>`:`<span class="th-label">${esc(label)}</span>`;
        return `<th scope="col" data-field="${esc(field)}"${path?` title="${esc(path)}" aria-label="${esc(path)}"`:''}>${text}<span class="col-resize" data-resize="${esc(field)}" title="Drag to resize · double-click to fit" aria-hidden="true"></span></th>`;
      };
      const remaining=columns.reduce((n,f)=>n+columnWidth(f),0);
      const paperWidth=columnWidths.paper?`min(${columnWidths.paper}px,45vw)`:'clamp(150px,45vw,250px)';
      const minWidth=`calc(${paperWidth} + ${remaining}px)`;
      const cols=`<col data-col="paper" data-min-width="clamp(150px,45vw,250px)"${columnWidths.paper?` style="width:${paperWidth}"`:''}>${columns.map(f=>`<col data-col="${esc(f)}" data-min-width="${columnWidth(f)}px" style="width:${columnWidth(f)}px">`).join('')}`;
      function cell(p,field){
        const html=field==='track'?trackChip(p):field==='links'?iconLinks(p):
          field==='data'||field==='scale'?datasetEntries(p,field):fieldHtml(p,field);
        if(!html)return missing;
        if(field==='links')return `<div class="icon-links table-links">${html}</div>`;
        if(!searchUI.tableDefaults.includes(field)){
          const text=html.replace(/<[^>]+>/g,' ').replace(/&(amp|lt|gt|quot|#39);/g,(_,entity)=>({amp:'&',lt:'<',gt:'>',quot:'"','#39':"'"}[entity])).replace(/\s+/g,' ').trim();
          const limit=Math.max(24,Math.floor((columnWidth(field)-30)/7)*2);
          if(text.length>limit||html.includes('<details')||(html.match(/<div/g)||[]).length>1){
            const rich=html.includes('<');
            const count=(html.match(/<div class="bound-fact">/g)||[]).length;
            const prefix=count>1?count+' associated facts · ':'';
            const preview=rich?esc(prefix+text.slice(0,110)+(text.length>110?'…':'')):html;
            return `<details class="matrix-cell-more${rich?' matrix-cell-rich':''}"><summary${rich?' aria-label="'+esc(fieldTitle(field))+'"':''}><span class="tree-chevron" aria-hidden="true"></span><span class="matrix-cell-preview">${preview}</span></summary>${rich?'<div>'+html+'</div>':''}</details>`;
          }
        }
        return html;
      }
      return `<div class="research-table-wrap"><input type="range" class="research-table-xscroll" min="0" max="0" step="any" value="0" aria-label="Scroll paper columns" hidden><div class="table-scroll research-table-scroll" tabindex="0" role="region" aria-label="Paper table"><table class="research-table resizable" style="width:100%;min-width:${minWidth}"><colgroup>${cols}</colgroup><thead><tr>${head('paper','Paper')}${columns.map(k=>head(k,fieldTitle(k))).join('')}</tr></thead><tbody>${items.map(p=>{
        const short=p.short_title||query.identity.preferredTitle(p);
        const title=`<a class="detail-link" href="index.html?paper=${esc(p.id)}" data-detail="${esc(p.id)}" title="${esc(query.identity.preferredTitle(p))}">${esc(short)}</a>`;
        return `<tr data-paper="${esc(p.id)}"><th scope="row"><div class="matrix-head">${title}${paperActions(p)}</div>${matchedFactPanel(p,true)}${authorMatches(p,true)}</th>${columns.map(k=>`<td data-field="${esc(k)}"><div class="cell">${cell(p,k)}</div></td>`).join('')}</tr>`;
      }).join('')}</tbody></table></div></div>`;
    }
    const bibtex = queryExports.bibtex;
    function evidenceLink(e) {
      if(Array.isArray(e))return e.map(evidenceLink).join('');
      return e?` <a class="fact-evidence" href="${esc(e.source)}" target="_blank" rel="noopener noreferrer">${esc(e.location)} ↗</a><span class="muted"> · Checked ${esc(e.checked)}</span>${e.note?` · ${esc(e.note)}`:''}`:'';
    }
    function releaseLabel(r) {
      if (!r) return 'Release not recorded';
      if (r.applicable===false) return 'Not applicable';
      const fact=r.released===true?`${vocabLabel('release_access',r.access)} · ${vocabLabel('release_coverage',r.coverage)} release`:
        r.released===false?'Not released':r.released===null?'Release unknown':'Release not recorded';
      return [fact,r.plan?vocabLabel('release_plan',r.plan):null].filter(Boolean).join(' · ');
    }
    function releaseBadge(r) {
      const className=r?.released===true?(r.coverage==='partial'?'partial':r.access):r?.plan==='announced'?'planned':'unknown';
      return `<span class="release-badge ${esc(className||'unknown')}">${esc(releaseLabel(r))}</span>`;
    }
    let identities;
    function referenceLink(fact) {
      const keys = query.identity.recordKeys(fact.reference);
      const {target, conflict} = query.identity.resolve(fact.reference, identities??=query.identity.index(papers));
      const links = [...new Set(keys)].map(key=>`<a href="${esc(query.identity.url(key))}" target="_blank" rel="noopener noreferrer">${esc(key)} ↗</a>`);
      if (target) links.unshift(`<a href="index.html?paper=${esc(target.id)}">${esc(target.short_title)} ↗</a>`);
      if (conflict) links.unshift('Conflicting reference identifiers');
      return links.length ? ' · '+links.join(' · ') : '';
    }
    function identifierDetails(p) {
      const keys = query.identity.recordKeys({identifiers:p.identifiers});
      if (!keys.length) return '';
      return `<section class="detail-facts"><h3>Other identifiers</h3>
        ${keys.map(key=>`<p><a href="${esc(query.identity.url(key))}" target="_blank" rel="noopener noreferrer">${esc(key)} ↗</a></p>`).join('')}</section>`;
    }
    function publicationHistory(p) {
      const records = p.publications || [];
      if (!records.length) return '';
      const rows = records.map((record,i)=>{
        const year = record.year || record.date?.slice(0,4);
        const title = [record.venue,year && !record.venue?.includes(String(year)) ? year : null,record.type].filter(Boolean).join(' · ');
        const urls = new Map(query.identity.recordKeys(record).map(key=>[query.identity.url(key),key]));
        const source = record.source || query.identity.resourceUrl(p,record.resource);
        if (source && !urls.has(source)) urls.set(source,'Publication source');
        if (record.provenance && !urls.has(record.provenance)) urls.set(record.provenance,'Publication provenance');
        const links = [...urls].map(([url,label])=>
          `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(label)} ↗</a>`);
        const facts = [record.title,record.authors?.join(', '),record.date,record.updated&&record.updated!==record.date?'Updated '+record.updated:null,record.version,...(record.recognition||[])].filter(Boolean);
        return `<div class="fact-group"><strong>${esc(title||'Publication')}${records.length>1&&i===0?' · Preferred':''}</strong>
          ${facts.length?`<p>${esc(facts.join(' · '))}</p>`:''}
          ${links.length?`<p>${links.join(' · ')}</p>`:''}${evidenceLink(record.evidence)}</div>`;
      });
      return `<section class="detail-facts publication-history"><h3>Publications</h3>${rows.join('')}</section>`;
    }
    function structuredDetails(p) {
      const section=(title,rows)=>rows.length?`<section class="detail-facts"><h3>${esc(title)}</h3>${rows.join('')}</section>`:'';
      const releases=(p.components||[]).map(c=>`<p><strong>${esc(vocabLabel('component_kind',c.kind))}</strong> · ${releaseBadge(c.release)}${evidenceLink(c.release?.evidence||c.evidence)}${resourceReference(p,c.release?.resource||c.resource)}</p>`);
      const relations=(p.relations||[]).map(fact=>`<p>${esc(fact.label)} · ${esc(fact.kind)}${referenceLink(fact)}${evidenceLink(fact.evidence)}</p>`);
      const coverage=Object.entries(p.module_coverage||{}).map(([key,m])=>`<p><strong>${esc(key.replaceAll('_',' '))}</strong> · ${esc(vocabLabel('module_status',m.status))}${m.scope?' · '+esc(Array.isArray(m.scope)?m.scope.join(', '):m.scope):''}${evidenceLink(m.evidence)}</p>`);
      return {
        classification:section('Domains',(p.domains||[]).map(domain=>`<p>${esc(vocabLabel('work_domain',domain))}</p>`))+section('Research tasks',(p.tasks||[]).map(task=>`<p>${esc(vocabLabel('task',task))}${evidenceLink(p.module_coverage?.classification?.evidence)}</p>`))+
          (p.taxonomy?.length?additionalFacts({taxonomy:p.taxonomy},'',[],'Taxonomy details'):''),
        relations:section('Citations & dependencies',relations),
        resources:section('Component availability',releases),
        verification:section('Author statements',(p.author_statements||[]).map(a=>
          `<p><strong>${esc(a.speaker)}</strong> · ${esc(a.scope)} — ${esc(a.claim)}${evidenceLink(a.evidence)}</p>`))+
          section('Module coverage',coverage)
      };
    }
    function resourceReference(p,id) {
      if (!id) return '';
      const resource=p.resources?.find(r=>r.id===id);
      return resource?` · <a href="${esc(resource.url)}" target="_blank" rel="noopener noreferrer">${esc(resourceLabel(resource))} ↗</a> (${esc(vocabLabel('resource_role',resource.role))}, ${esc(vocabLabel('reachability',resource.reachability))}${resource.checked?', checked '+esc(resource.checked):''})`:'';
    }
    function resourceDetails(p) {
      const rows = (p.resources||[]).map(r=>`<p><a href="${esc(r.url)}" target="_blank" rel="noopener noreferrer">${esc(resourceLabel(r))} ↗</a>
        ${esc([r.role?vocabLabel('resource_role',r.role):null,r.reachability?vocabLabel('reachability',r.reachability):null,r.checked?'Checked '+r.checked:null,r.note].filter(Boolean).join(' · '))}
        ${r.provenance&&r.provenance!==r.url?` <a class="fact-evidence" href="${esc(r.provenance)}" target="_blank" rel="noopener noreferrer">Provenance ↗</a>`:''}${evidenceLink(r.evidence)}</p>`);
      if (!rows.length&&!p.resources_note&&!p.resources_checked) return '';
      return `<section class="detail-facts"><h3>Resources</h3>${rows.join('')}${p.resources_checked?`<p class="muted">Resources checked ${esc(p.resources_checked)}</p>`:''}${p.resources_note?`<p class="muted">${esc(p.resources_note)}</p>`:''}</section>`;
    }
    function paperDetail(p) {
      const basis = {
        primary_metadata: 'Primary bibliography reviewed',
        primary_abstract: 'Primary metadata + abstract reviewed',
        official_project: 'Official project + available metadata reviewed',
        full_text: 'Relevant full-text sections + metadata reviewed'
      };
      const memberships=(curation.reverse?.[p.id]||[]).map(m=>{
        const node=query.nodeEntries(curation).find(n=>n.id===m.node);
        if(!node)return '';
        const object=m.dataset?query.technical(p).datasets?.find(d=>d.id===m.dataset)?.name:m.benchmark?query.technical(p).benchmarks?.find(b=>b.id===m.benchmark)?.name:null;
        return `<a href="index.html?mode=taxonomy&amp;tab=${esc(m.tab)}&amp;node=${esc(m.node)}">${esc(node.title)}</a>${object?` (${esc(object)})`:''}`;
      }).filter(Boolean);
      const preferred = query.identity.preferredPublication(p);
      const repositoryBadges = (p.github_stars||[]).length>1 ? repositoryStars(p) : '';
      // At a glance already shows the top repository; list every repository only when there are several.
      const impact = repositoryBadges ? `<div class="world-resources">${repositoryBadges}</div>` : '';
      const details=query.technical(p),sections=structuredDetails(p);
      const datasets=details.datasets?.length?`<div class="detail-datasets"><h4>Datasets</h4>${details.datasets.map(d=>{
        const scaleFacts=d.scale?.some(measure=>measure.evidence||measure.purpose);
        const extra=additionalFacts(d,'technical_details.datasets',['name','access','coverage','origin','purpose','scale_note','evidence','releases',...(!scaleFacts?['scale']:[])],'Dataset details');
        const releases=(d.releases||[]).map(r=>{
          const scaleFacts=r.scale?.some(measure=>measure.evidence||measure.purpose);
          return `<p>${esc(r.subset)} · ${releaseBadge(r)}${r.scale?' · '+esc(scaleLabel(r.scale)):''}${resourceReference(p,r.resource)}${evidenceLink(r.evidence)}</p>`+
            additionalFacts(r,'technical_details.datasets.releases',['subset','released','access','coverage','plan','evidence',...(!scaleFacts?['scale']:[])],r.subset+' details');
        }).join('');
        const facts=[datasetParent(p,d),datasetCoverage(d),d.origin,d.purpose?.map(v=>vocabLabel('dataset_purpose',v)).join(', '),
          d.scale||d.scale_note!==undefined?datasetScale(d):null].filter(Boolean);
        return `<div class="fact-group"><p><strong>${esc(d.name)}</strong> · ${accessBadge(d.access)}${facts.map(value=>' · '+esc(value)).join('')}${datasetUrl(p,d)?` · <a href="${esc(datasetUrl(p,d))}" target="_blank" rel="noopener noreferrer">Data ↗</a>`:''}${evidenceLink(d.evidence)}</p>${extra}${releases}</div>`;
      }).join('')}</div>`:'';
      const grouped=new Map();
      for(const [key,value] of Object.entries(details)){
        if(['datasets','benchmarks','performance_note'].includes(key))continue;
        const group=fieldCatalog['technical_details.'+key]?.group||'Technical Details';
        if(!grouped.has(group))grouped.set(group,{});
        grouped.get(group)[key]=value;
      }
      const benchmarks=details.benchmarks?.length?`<div class="detail-benchmarks"><h4>Benchmark protocol</h4>${details.benchmarks.map(b=>`<div class="fact-group"><h4>${esc(b.name)}</h4><dl><dt>Input</dt><dd>${esc(b.input)}</dd><dt>Submitted artifact</dt><dd>${esc(b.artifact)}</dd><dt>Evaluation evidence</dt><dd>${esc(b.checks)}</dd><dt>Boundary / version</dt><dd>${esc(b.caveat)}</dd></dl><a href="${esc(b.source)}" target="_blank" rel="noopener noreferrer">Protocol source ↗</a>${additionalFacts(b,'technical_details.benchmarks',['name','input','artifact','checks','caveat','source'],'Protocol details')}</div>`).join('')}</div>`:'';
      const extras=new Map();
      for(const [module,html] of [['datasets',datasets],['benchmarks',benchmarks]]){
        if(!html)continue;
        const group=fieldCatalog['technical_details.'+module].group;
        extras.set(group,(extras.get(group)||'')+html);
      }
      if(details.performance_note){
        const group=fieldCatalog['technical_details.performance_note'].group;
        extras.set(group,(extras.get(group)||'')+`<p class="detail-note">${esc(details.performance_note)}</p>`);
      }
      const order=[...searchUI.technicalGroups(fieldCatalog),'Technical Details'];
      const technical=order.filter(group=>grouped.has(group)||extras.has(group)).map(group=>
        `<div class="fact-group">${group==='Technical Details'?'':`<h4>${esc(group)}</h4>`}${grouped.has(group)?renderTree(grouped.get(group),'technical_details'):''}${extras.get(group)||''}</div>`).join('');
      const authors=query.identity.preferredAuthors(p).join(', ');
      const venue=venueBadge(p)||esc(preferred?preferred.type.replace(/^./,c=>c.toUpperCase()):'Project');
      const disclosure='<span class="tree-chevron" aria-hidden="true"></span>';
      return `
        <div class="dialog-top">
          <div class="record-topline"><span title="${esc(dateBasis(p))}">${esc(date(p))}</span><span aria-hidden="true">·</span>${venue} ${metricBadges(p)}</div>
          <button class="close-dialog" aria-label="Close paper details">&times;</button>
        </div>
        <h2 id="dialog-title">${esc(query.identity.preferredTitle(p))}</h2>
        ${authors?`<p class="authors">${esc(authors)}</p>`:''}
        ${p.institutions?.length?`<p class="authors">${esc(p.institutions.join(' · '))}</p>`:''}
        <div class="at-a-glance">
          <div class="icon-links">${iconLinks(p)}</div>
          <div class="detail-actions">
            <button type="button" class="agent-copy" id="copy-citation">${icon('copy')}Copy BibTeX</button>
            <button type="button" class="agent-copy" data-agent-copy="${esc(p.id)}" title="Paper details, abstract and BibTeX">${icon('copy')}Copy Markdown</button>
          </div>
        </div>
        <p class="detail-summary">${esc(p.tldr)}</p>
        ${p.abstract ? `<details class="detail-abstract"><summary>${disclosure}Abstract</summary><p class="abstract">${esc(p.abstract)}</p></details>` : ''}
        ${memberships.length?`<p class="glance-curated">${icon('pin')} ${memberships.join(' · ')}</p>`:''}
        ${p.contributions?.length?`<section class="detail-facts"><h3>Contributions</h3><ol>${p.contributions.map(item=>`<li>${esc(item)}</li>`).join('')}</ol></section>`:''}
        ${p.track?`<p class="detail-tracks">Primary track ${fieldHtml(p,'track')}${p.track.secondary?.length?` · Secondary: ${fieldHtml(p,'secondary_track')}`:''}</p>`:''}
        ${sections.classification}
        ${technical?`<section class="detail-facts"><h3>Technical Details</h3>${technical}</section>`:''}
        ${impact}${resourceDetails(p)}${sections.resources}
        ${publicationHistory(p)}${identifierDetails(p)}${sections.relations}
        <details class="detail-citation"><summary>${disclosure}BibTeX</summary>
          <pre class="bibtex" id="citation-text">${esc(bibtex(p))}</pre>
        </details>
        ${sections.verification}
        <footer class="provenance">
          <a href="${esc(p.verification.source)}" target="_blank" rel="noopener noreferrer">Source ↗</a> · ${esc(basis[p.verification.basis])} · ${esc(p.verification.checked)}
          <br>Catalog ID · ${esc(p.id)} · Added ${esc(p.added)}
        </footer>`;
    }
    // Comparison rows follow the chosen field order; a group heading marks each change of group.
    function comparison(items, fields, differences, widths={}, collapsed=new Set(),hideEmpty=true) {
      const text=html=>String(html||'').replace(/<[^>]+>/g,' ').replace(/\s+/g,' ').trim();
      const differs=r=>items.length<2||new Set(r.cells.map(c=>c.text||c.html)).size>1;
      const rows=fields.map(id=>({id,field:searchUI.displayFields[id],cells:items.map(p=>{
        const html=fieldHtml(p,id);
        return {html,text:text(html)};
      })}));
      const visible=rows.filter(r=>(!hideEmpty||r.cells.some(c=>c.html))&&(!differences||differs(r)));
      const empty=!fields.length?'Choose fields in Customize.':
        !rows.some(r=>r.cells.some(c=>c.html))?'No data recorded for these fields.':'No differences in the selected fields.';
      // Only adjacent rows share a heading. A later run of the same group is independent.
      const groups=[];
      for(const row of visible){
        const name=row.field.group;
        if(groups.at(-1)?.name!==name)groups.push({name,rows:[]});
        groups.at(-1).rows.push(row);
      }
      const body=groups.map(({name,rows})=>{
        const key=rows[0].id;
        const grouped=rows.length>1;
        const open=!grouped||!collapsed.has(key);
        const heading=grouped?`<tr class="cmp-group"><th colspan="${items.length+1}" scope="rowgroup"><button type="button" class="cmp-collapse" data-compare-collapse="${esc(key)}" aria-expanded="${open}"><span class="tree-chevron" aria-hidden="true"></span>${esc(name)}</button></th></tr>`:'';
        if(!open)return heading;
        return heading+rows.map(row=>`<tr class="${differs(row)?'':'cmp-same'}"><th scope="row" title="${esc(row.field.path||row.field.title)}">${esc(searchUI.fieldName(row.id))}</th>${row.cells.map(c=>`<td>${c.html||missing}</td>`).join('')}</tr>`).join('');
      }).join('');
      // Auto paper columns share the space left by the field column and
      // manually resized columns. Only minimum readable widths force scrolling.
      const handle=key=>`<span class="col-resize" data-resize="${esc(key)}" title="Drag to resize · double-click to fit" aria-hidden="true"></span>`;
      const labelDefault='min(180px,38vw)', paperMinimum='230px';
      const labelWidth=widths._label?`min(${widths._label}px,45vw)`:labelDefault;
      const colgroup=`<colgroup><col data-col="_label" data-min-width="${labelDefault}" style="width:${labelWidth}">${items.map(p=>`<col data-col="${esc(p.id)}" data-min-width="${paperMinimum}"${widths[p.id]?` style="width:${widths[p.id]}px"`:''}>`).join('')}</colgroup>`;
      const minWidth=`calc(${labelWidth} + ${items.reduce((n,p)=>n+(widths[p.id]||230),0)}px)`;
      const head=`<tr><th class="cmp-corner" scope="col">${handle('_label')}</th>${items.map(p=>`<th scope="col" data-cmp-paper="${esc(p.id)}">${detailTitle(p,esc(p.short_title))}<button class="cmp-remove" data-compare="${esc(p.id)}" aria-label="Remove ${esc(p.short_title)} from comparison">×</button>${handle(p.id)}</th>`).join('')}</tr>`;
      return `<div class="table-scroll cmp-scroll" tabindex="0" aria-label="Selected paper comparison"><table class="cmp-table" style="width:100%;min-width:${minWidth}">${colgroup}<thead>${head}</thead><tbody>${body||`<tr><td colspan="${items.length+1}" class="cmp-empty">${empty}</td></tr>`}</tbody></table></div>`;
    }
    function highlighted(value) {
      const text = String(value || '');
      const terms = queryTerms.filter(Boolean).sort((a,b)=>b.length-a.length);
      if (!terms.length) return esc(text);
      const pattern = terms.map(t=>t.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')).join('|');
      return text.split(new RegExp(`(${pattern})`,'gi')).map((part,i)=>i%2?`<mark>${esc(part)}</mark>`:esc(part)).join('');
    }
    function worldActionIcon(kind) {
      const paths={
        compare:'<path d="m16 3 4 4-4 4M20 7H4M8 21l-4-4 4-4M4 17h16"/>',
        selected:'<rect x="3.5" y="3.5" width="17" height="17" rx="4"/><path d="m8 12.5 3 3 5.5-6"/>',
        cite:'<path fill="currentColor" stroke="none" d="M4.5 18.5c-.8-1-1.2-2.3-1.2-3.8 0-3.6 2.2-6.6 5.6-8.4l.9 1.4c-2.3 1.4-3.4 3-3.6 4.7.3-.1.6-.1.9-.1 1.8 0 3.1 1.3 3.1 3.1 0 1.9-1.4 3.3-3.3 3.3-1 0-1.8-.1-2.4-.2Zm10 0c-.8-1-1.2-2.3-1.2-3.8 0-3.6 2.2-6.6 5.6-8.4l.9 1.4c-2.3 1.4-3.4 3-3.6 4.7.3-.1.6-.1.9-.1 1.8 0 3.1 1.3 3.1 3.1 0 1.9-1.4 3.3-3.3 3.3-1 0-1.8-.1-2.4-.2Z"/>'
      };
      return `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${paths[kind]}</svg>`;
    }
    // The same two actions on every paper surface; titles open the detail view.
    function paperActions(p) {
      const on=selected.has(p.id),title=esc(p.short_title||query.identity.preferredTitle(p));
      return `<div class="world-actions"><button data-cite="${esc(p.id)}" title="Copy BibTeX" aria-label="Copy BibTeX for ${title}">${worldActionIcon('cite')}</button><button class="compare-toggle" data-compare="${esc(p.id)}" aria-pressed="${on}" title="${on?'Remove from comparison':'Add to comparison'}" aria-label="${on?'Remove':'Add'} ${title} ${on?'from':'to'} comparison">${worldActionIcon(on?'selected':'compare')}</button></div>`;
    }
    const detailTitle=(p,text)=>`<a class="detail-link" href="index.html?paper=${esc(p.id)}" data-detail="${esc(p.id)}">${text}</a>`;
    function primaryUrl(p) {
      return query.identity.primaryUrl(p);
    }
    function repositoryStars(p) {
      return p.github_stars.map(r=>{
        const basis=r.role==='official'?'Official GitHub implementation': ['third_party','upstream'].includes(r.role)?r.role.replace('_',' ')+' repository':'Associated GitHub repository';
        const checked=r.checked_at?' · checked '+r.checked_at:' · snapshot date unrecorded';
        return `<a class="impact-badge star-badge" href="${esc(r.url)}" target="_blank" rel="noopener noreferrer" title="${esc(basis+' · '+r.repository+checked)}" aria-label="${esc(basis+' '+r.repository+': '+r.stars+' stars'+checked)}">★ ${r.stars.toLocaleString()} · ${esc(r.repository)}</a>`;
      }).join('');
    }

    const RANK_LIMIT=10, RANK_STRONG=3;
    const compact=n=>n>=1000?(n/1000).toFixed(n>=10000?0:1).replace(/\.0$/,'')+'k':String(n);
    const icons={
      paper:'<path d="M6 3h9l4 4v14H6z"/><path d="M14 3v5h5M9 12h7M9 16h7"/>',
      github:'<path fill="currentColor" stroke="none" d="M12 .3a12 12 0 0 0-3.8 23.4c.6.1.8-.3.8-.6v-2c-3.3.7-4-1.6-4-1.6-.6-1.4-1.4-1.8-1.4-1.8-1-.7.1-.7.1-.7 1.2.1 1.8 1.2 1.8 1.2 1 1.8 2.8 1.3 3.5 1 0-.8.4-1.3.7-1.6-2.7-.3-5.5-1.3-5.5-5.9 0-1.3.5-2.4 1.2-3.2 0-.3-.5-1.5.2-3.2 0 0 1-.3 3.3 1.2a11.5 11.5 0 0 1 6 0C17.3 4.7 18.3 5 18.3 5c.7 1.7.2 2.9.1 3.2.8.8 1.2 1.9 1.2 3.2 0 4.6-2.8 5.6-5.5 5.9.5.4.9 1.1.9 2.2v3.3c0 .3.1.7.8.6A12 12 0 0 0 12 .3"/>',
      code:'<path d="m8 7-5 5 5 5m8-10 5 5-5 5"/>',
      project:'<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.6 3.8 5.6 3.8 9s-1.3 6.4-3.8 9c-2.5-2.6-3.8-5.6-3.8-9S9.5 5.6 12 3"/>',
      data:'<ellipse cx="12" cy="5.5" rx="7.5" ry="2.8"/><path d="M4.5 5.5v13c0 1.5 3.4 2.8 7.5 2.8s7.5-1.3 7.5-2.8v-13M4.5 12c0 1.5 3.4 2.8 7.5 2.8s7.5-1.3 7.5-2.8"/>',
      weights:'<path d="m12 3 8 4.5v9L12 21l-8-4.5v-9z"/><path d="m4 7.5 8 4.5 8-4.5M12 12v9"/>',
      link:'<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
      pin:'<path d="M9 3h6l-1 6 3 3H7l3-3zM12 12v9"/>',
      benchmark:'<path d="M3 3v18h18M8 16v-5m5 5V5m5 11V8"/>',
      megaphone:'<path d="M3 8h5l12-5v16L8 14H3zM8 8v6m-3 0 2 7h4l-2-6.5"/>',
      spark:'<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/><path d="M19 16l.7 1.8 1.8.7-1.8.7L19 21l-.7-1.8-1.8-.7 1.8-.7z"/>',
      copy:'<rect x="8" y="8" width="13" height="13" rx="2"/><path d="M15 5V4a1 1 0 0 0-1-1H4a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h1"/>',
      agent:'<rect x="4" y="7" width="16" height="12" rx="3"/><path d="M12 3v4M9 12h.01M15 12h.01M9 16h6"/>',
      hf:'<g stroke="none"><circle cx="12" cy="10.6" r="8.6" fill="#FFD21E"/><ellipse cx="8.9" cy="8.7" rx="1.05" ry="1.25" fill="#3A3B45"/><ellipse cx="15.1" cy="8.7" rx="1.05" ry="1.25" fill="#3A3B45"/><path d="M7.6 11.6c.9 2.6 2.6 3.9 4.4 3.9s3.5-1.3 4.4-3.9c-1.4.6-2.9.9-4.4.9s-3-.3-4.4-.9Z" fill="#3A3B45"/><path d="M10.3 14.6c.5.6 1.1.9 1.7.9s1.2-.3 1.7-.9c-.5-.5-1.1-.7-1.7-.7s-1.2.2-1.7.7Z" fill="#FF323D"/><ellipse cx="5.2" cy="17.4" rx="2.9" ry="2.1" transform="rotate(-28 5.2 17.4)" fill="#FF9D0B"/><ellipse cx="18.8" cy="17.4" rx="2.9" ry="2.1" transform="rotate(28 18.8 17.4)" fill="#FF9D0B"/></g>'
    };
    const icon=(name,cls='')=>`<svg class="icon ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${icons[name]||icons.link}</svg>`;
    function trackChip(p,interactive=true) {
      if(!p.track?.primary)return '';
      const main=vocabLabel('track',p.track.primary), secondary=(p.track.secondary||[]).map(id=>vocabLabel('track',id));
      if(!secondary.length)return `<span class="track-chips"><span class="track-chip primary" data-track="${esc(p.track.primary)}">${esc(main)}</span></span>`;
      if(!interactive)return `<span class="track-chips"><span class="track-chip primary" data-track="${esc(p.track.primary)}" title="Primary: ${esc(main)}; Secondary: ${esc(secondary.join(', '))}">${esc(main)}</span></span>`;
      return `<span class="track-chips"><button type="button" class="track-chip primary track-more" data-track="${esc(p.track.primary)}" aria-expanded="false" aria-label="${esc(main)}; secondary tracks: ${esc(secondary.join(', '))}">${esc(main)} +${secondary.length}</button><span class="track-tooltip" role="tooltip">Primary: ${esc(main)}<br>Secondary: ${esc(secondary.join(', '))}</span></span>`;
    }
    // The strongest qualifying placement: lower rank wins, weekly wins a tie.
    function bestRanking(p) {
      return (p.hf_rankings||[]).filter(r=>r.rank<=RANK_LIMIT)
        .sort((a,b)=>a.rank-b.rank||(a.period==='weekly'?-1:1))[0]||null;
    }
    function rankBadge(r) {
      if(!r)return '';
      const period=r.period==='weekly'?'Weekly':'Daily';
      const basis=`Ranked by Hugging Face upvotes among ${period} Papers of ${r.date} · snapshot ${r.snapshot}`;
      return `<span class="rank-badge ${r.rank<=RANK_STRONG?'strong':'listed'}" title="${esc(basis)}" aria-label="${esc(`#${r.rank} in Hugging Face ${period} Papers. ${basis}`)}">${icon('hf')} #${r.rank} ${period}</span>`;
    }
    function metricBadges(p,compactView=false) {
      const hf=p.hf_upvotes, star=query.starRows(p)[0];
      const parts=[rankBadge(bestRanking(p))];
      if(compactView){
        if(hf)parts.push(`<span aria-label="${esc(hf.upvotes)} Hugging Face upvotes">▲ ${esc(compact(hf.upvotes))}</span>`);
        if(star)parts.push(`<span aria-label="${esc(star.stars)} GitHub stars">★ ${esc(compact(star.stars))}</span>`);
        return parts.join('');
      }
      if(hf)parts.push(`<a class="metric-badge hf" href="${esc(hf.url)}" target="_blank" rel="noopener noreferrer" title="${esc('Hugging Face upvotes · snapshot '+hf.checked_at)}">${icon('hf')} ↑ ${esc(compact(hf.upvotes))}</a>`);
      if(star)parts.push(`<a class="metric-badge stars" href="${esc(star.url)}" target="_blank" rel="noopener noreferrer" title="${esc((star.role==='official'?'Official implementation':'Associated repository')+' · '+star.repository+' · GitHub stars · '+(star.checked_at?'snapshot '+star.checked_at:'snapshot date unrecorded'))}">${icon('github')} ★ ${esc(compact(star.stars))}</a>`);
      return parts.join('');
    }
    function venueBadge(p) {
      const preferred=query.identity.preferredPublication(p);
      if(!preferred)return '';
      const year=preferred.year||preferred.date?.slice(0,4);
      const venue=preferred.venue||({conference:'Conference',journal:'Journal',workshop:'Workshop'}[preferred.type]);
      const label=venue&&year&&!venue.includes(String(year))?venue+' '+year:venue;
      const awards=(preferred.recognition||[]).filter(v=>!label?.toLowerCase().includes(v.toLowerCase()));
      return (label?`<span class="venue-tag">${esc(label)}</span>`:'')+awards.map(v=>`<span class="venue-tag award">${esc(v)}</span>`).join('');
    }
    // One badge order everywhere: type, venue/award, HF rank, HF upvotes, GitHub stars.
    function badges(p,compactView=false) {
      return trackChip(p)+venueBadge(p)+metricBadges(p,compactView);
    }
    let topicsById;
    function curatedMark(p) {
      const memberships=curation.reverse?.[p.id]||[];
      if(!memberships.length)return '';
      topicsById??=new Map(query.nodeEntries(curation).map(node=>[node.id,node]));
      const list=[...new Set(memberships.map(m=>m.node))].map(id=>topicsById.get(id)).filter(Boolean);
      if(!list.length)return '';
      const [first,...more]=list;
      const topicButton=(node,primary=false)=>`<button type="button" class="curated-mark" data-goto-node="${esc(node.id)}" data-goto-tab="${esc(node.tab)}" aria-label="${esc('Open '+node.title+' in Taxonomy')}">${primary?icon('pin'):''}<span>${esc(node.title)}</span></button>`;
      return `<div class="curated-topics">${topicButton(first,true)}${more.length?`<details class="curated-more"><summary aria-label="Show or hide ${more.length} more topics"><span class="curated-more-count">+${more.length}</span><span class="curated-more-close" aria-hidden="true">−</span></summary><div class="curated-topic-list">${more.map(node=>topicButton(node)).join('')}</div></details>`:''}</div>`;
    }
    function iconLinks(p) {
      const seen=new Map();
      return queryExports.cardResources(p).map(r=>{
        const github=/^https:\/\/github\.com\//.test(r.url);
        const base=r.kind==='hf_paper'?'HF':github&&r.kind==='code'?'GitHub':resourceLabel(r);
        seen.set(base,(seen.get(base)||0)+1);
        const label=seen.get(base)>1?`${base} ${seen.get(base)}`:base;
        const glyph=icon(r.kind==='hf_paper'?'hf':github&&r.kind==='code'?'github':['paper','source'].includes(r.kind)?'paper':r.kind);
        return `<a class="icon-link" href="${esc(r.url)}" data-resource="${esc(r.kind)}" target="_blank" rel="noopener noreferrer" title="${esc(label)}" aria-label="${esc(label)} for ${esc(p.short_title||query.identity.preferredTitle(p))} (opens in a new tab)">${glyph}<span>${esc(label)}</span></a>`;
      }).join('');
    }

    const vocabLabel=(key,value)=>value&&typeof value==='object'?JSON.stringify(value):vocabularies.vocabularies?.[key]?.values?.[value]||String(value??'Not recorded').replaceAll('_',' ');
    function valueHtml(value,field){
      if(value===undefined)return '';
      if(value===null)return 'Unknown';
      if(value===true)return 'Yes';
      if(value===false)return 'No';
      if(Array.isArray(value))return value.length?value.map(v=>valueHtml(v,field)).join(' · '):'None recorded';
      if(typeof value==='object'){
        if(value.reference===true)return esc(query.expression.nameLabel(value));
        return renderTree(value,field?.path||'');
      }
      return esc(field?.vocabulary?vocabLabel(field.vocabulary,value):value)+(field?.unit?' '+esc(field.unit):'');
    }
    function additionalFacts(record,path,excluded,label){
      const extra=Object.fromEntries(Object.entries(record).filter(([key])=>!excluded.includes(key)));
      return Object.keys(extra).length?`<details class="fact-tree"><summary><span class="tree-chevron" aria-hidden="true"></span>${esc(label)}</summary>${renderTree(extra,path)}</details>`:'';
    }
    function rowLabel(row,path,fallback){
      const join=parts=>[...new Set(parts.filter(Boolean))].join(' · ');
      const terms=(key,values)=>(values||[]).map(value=>vocabLabel(key,value)).join(', ');
      if(path==='technical_details.conditioning'){
        return join([
          row.target,row.signal&&vocabLabel('condition_signal',row.signal),
          row.role&&vocabLabel('condition_role',row.role),terms('condition_stage',row.stages),
          row.timing&&vocabLabel('condition_timing',row.timing),
          row.proxy&&'Proxy '+row.proxy,row.source_model&&'Source '+row.source_model,
          row.configuration&&'Configuration '+row.configuration
        ]);
      }
      if(path==='world_persistence'||path==='technical_details.world_states.persistence'){
        return join([row.world_state,row.scope&&vocabLabel('persistence_scope',row.scope),row.boundary]);
      }
      if(path==='world_observability'||path==='technical_details.world_states.observability'){
        return join([row.world_state,row.observer&&vocabLabel('observer',row.observer),row.model,row.scope]);
      }
      if(path==='training_data_uses'||path==='technical_details.training.stages.data'){
        return join([row.stage,row.name,row.dataset,row.version,row.subset,...(row.models||[])]);
      }
      if(path==='dataset_releases'||path==='dataset_scales'){
        return join([row.dataset_name,row.dataset,row.subset,row.scope,row.unit&&vocabLabel('scale_unit',row.unit)]);
      }
      if(path==='evaluation_comparisons'){
        return join([row.suite,row.version,row.task,row.split,row.label]);
      }
      if(path==='technical_details.code_usage'){
        return join([row.id,row.role&&vocabLabel('code_role',row.role),terms('code_stage',row.stages),
          row.model,row.world_state,row.proxy,row.component]);
      }
      return join([
        row.name,row.id,row.label,row.suite,row.subset,row.content,row.target,
        row.world_state,row.stage,row.model,row.observer,row.scope,
        ...(row.models||[]),...(row.world_states||[])
      ])||fallback;
    }
    function renderTree(value,path){
      return Object.entries(value).map(([key,item])=>{
        const next=path?path+'.'+key:key, field=fieldCatalog[next], label=field?.label||key.replaceAll('_',' ');
        if(key==='evidence')return '<p>'+evidenceLink(item)+'</p>';
        if(key==='reference')return `<p><strong>Reference</strong>${referenceLink({reference:item})}</p>`;
        if(Array.isArray(item)&&item.some(row=>row&&typeof row==='object')){
          return `<details class="fact-tree"><summary><span class="tree-chevron" aria-hidden="true"></span>${esc(label)} (${item.length})</summary>${item.map((row,index)=>row&&typeof row==='object'?`<div class="fact-group"><strong>${esc(rowLabel(row,next,label+' '+(index+1)))}</strong>${renderTree(row,next)}</div>`:`<p>${valueHtml(row,field)}</p>`).join('')}</details>`;
        }
        if(item&&typeof item==='object'&&!Array.isArray(item))return `<details class="fact-tree"><summary><span class="tree-chevron" aria-hidden="true"></span>${esc(label)}</summary>${renderTree(item,next)}</details>`;
        return `<p><strong>${esc(label)}</strong> · ${valueHtml(item,field)}</p>`;
      }).join('');
    }
    function boundEntries(p,path){
      const field=fieldCatalog[path];
      if(!field)return [];
      const projection=field.derived?query.project(p,curation,null,papers):p;
      let entries=[{value:projection,labels:[]}],prefix='';
      for(const part of path.split('.')){
        prefix=prefix?prefix+'.'+part:part;
        entries=entries.flatMap(({value,labels})=>{
          if(value==null||!Object.hasOwn(value,part))return [];
          const item=value[part];
          if(field.collections.includes(prefix))return (item||[]).map(row=>({value:row,labels:[...labels,rowLabel(row,prefix,part)]}));
          return [{value:item,labels}];
        });
      }
      return entries;
    }
    function boundField(p,path){
      return boundEntries(p,path).map(({value,labels})=>`<div class="bound-fact">${labels.length?'<strong>'+esc(labels.join(' / '))+'</strong> · ':''}${valueHtml(value,fieldCatalog[path])}</div>`).join('');
    }
    function scaleLabel(scale) {
      if (!scale) return 'Not recorded';
      return scale.map(m=>{
        const number=m.qualifier==='range'?`${m.minimum}–${m.maximum}`:
          m.qualifier==='at_least'?`≥ ${m.minimum??m.value}`:m.qualifier==='at_most'?`≤ ${m.maximum??m.value}`:
          `${m.qualifier==='approximate'?'≈ ':''}${m.value}`;
        return `${number} ${m.unit}${m.scope?' ('+m.scope+')':''}`;
      }).join(' · ')||'Not recorded';
    }
    function datasetScale(d) {
      const values = [d.scale ? scaleLabel(d.scale) : null,d.scale_note].filter(Boolean);
      if (values.length) return values.join(' · ');
      return d.scale_note===null ? 'Scale unconfirmed' : 'Not recorded';
    }
    function accessBadge(access) {
      return `<span class="dataset-access ${esc(access||'unknown')}">${esc(access==='unknown'?'Unconfirmed':vocabLabel('dataset_access',access))}</span>`;
    }
    function datasetCoverage(d) {
      return d.coverage?'Release coverage: '+vocabLabel('release_coverage',d.coverage):null;
    }
    function datasetParent(p,d) {
      const parent=query.technical(p).datasets?.find(candidate=>candidate.id===d.parent);
      return parent?'Subset of '+parent.name:null;
    }
    function datasetUrl(p,d) {
      return query.identity.resourceUrl(p,d.resource);
    }
    function datasetReleases(p,d) {
      const relevant=query.matchedReleases(p,d,state,curation,papers);
      return relevant.map(r=>`<div class="dataset-release"><strong>${esc(r.subset)}</strong> ${releaseBadge(r)}<span class="dataset-meta">${esc([r.purpose?.map(v=>vocabLabel('dataset_purpose',v)).join(', '),r.scale&&scaleLabel(r.scale)].filter(Boolean).join(' · '))}${resourceReference(p,r.resource)}${evidenceLink(r.evidence)}</span></div>`).join('');
    }
    function displayedDatasets(p, rows=query.datasetRows(p)) {
      const rowsForEntity=query.entityRows(p,vocabularies,state,{entity:'datasets',curation,papers});
      return rows.filter(row=>rowsForEntity.some(match=>match.id?match.id===row.id:match.indexed_resource&&match.resource===row.resource));
    }
    function datasetEntries(p,field) {
      const rows=query.datasetRows(p), matching=new Set(displayedDatasets(p,rows));
      const entry=d=>`<div class="dataset-entry">${datasetUrl(p,d)?`<a href="${esc(datasetUrl(p,d))}" target="_blank" rel="noopener noreferrer">${esc(d.name)} ↗</a>`:`<strong>${esc(d.name)}</strong>`}${field==='data'?` ${accessBadge(d.access)}${datasetParent(p,d)?`<span class="dataset-meta">${esc(datasetParent(p,d))}</span>`:''}${d.coverage?`<span class="dataset-meta">${esc(datasetCoverage(d))}</span>`:''}${d.purpose?.length?`<span class="dataset-meta">${esc(d.purpose.map(v=>vocabLabel('dataset_purpose',v)).join(' · '))}</span>`:''}${datasetReleases(p,d)}`:''}${field==='scale'?`<span class="dataset-meta">${esc(datasetScale(d))}</span>`:''}</div>`;
      if (!rows.length) return '';
      const matched=rows.filter(d=>matching.has(d)), other=rows.filter(d=>!matching.has(d));
      return matched.map(entry).join('')+(other.length?`<details><summary>${other.length} other dataset${other.length===1?'':'s'}</summary>${other.map(entry).join('')}</details>`:'');
    }
    // Plain catalog rendering for every field; an empty string means nothing is recorded.
    function fieldHtml(p,field) {
      const list=(values,fmt=v=>esc(v))=>values.filter(v=>v!=null&&v!=='').map(v=>`<div>${fmt(v)}</div>`).join('');
      const tick=kind=>{const value=query.project(p,curation,null,papers)[kind].linked;return value===true?'<span class="cmp-yes">✓</span>':value===false?'No link recorded':'';};
      const placements=[...new Set((curation.reverse?.[p.id]||[]).map(m=>query.nodeEntries(curation).find(n=>n.id===m.node)?.title).filter(Boolean))];
      if(Object.hasOwn(workPaths,field))return esc(labels(p,field).join(' · '));
      switch(field) {
        case 'track': return p.track?.primary?`<span class="track-chip primary" data-track="${esc(p.track.primary)}">${esc(vocabLabel('track',p.track.primary))}</span>`:'';
        case 'secondary_track': return esc((p.track?.secondary||[]).map(v=>vocabLabel('track',v)).join(' · '));
        case 'contributions': return (p.contributions||[]).length?`<ol class="cell-list">${p.contributions.map(c=>`<li>${esc(c)}</li>`).join('')}</ol>`:'';
        case 'date': return p.published?`<time datetime="${esc(p.published)}" title="${esc(dateBasis(p))}">${esc(p.published)}</time>`:'';
        case 'venue': return venueBadge(p);
        case 'github_stars': {const value=query.starCount(p);return value==null?'':esc(value.toLocaleString('en-US'));}
        case 'hf_upvotes': return p.hf_upvotes?.upvotes==null?'':esc(p.hf_upvotes.upvotes.toLocaleString('en-US'));
        case 'authors': return esc(query.identity.preferredAuthors(p).join(', '));
        case 'taxonomy': return esc(placements.join(' · '));
        case 'tldr': return esc(p.tldr||'');
        case 'abstract': return esc(p.abstract||'');
        case 'tasks': return esc((p.tasks||[]).map(t=>vocabLabel('task',t)).join(' · '));
        case 'links': { const html=iconLinks(p); return html?`<div class="icon-links">${html}</div>`:''; }
        case 'code': return tick('code');
        case 'data_link': return tick('data');
        case 'weights': return tick('weights');
        case 'code_release': return boundField(p,'code.released');
        case 'weights_release': return boundField(p,'weights.released');
        case 'components': return list((p.components||[]).filter(c=>c.release),c=>`${esc(vocabLabel('component_kind',c.kind))} ${releaseBadge(c.release)}`);
        case 'resource_status': return p.resource_status?.status?esc(vocabLabel('resource_status',p.resource_status.status).replaceAll('_',' ')):'';
        case 'delivery': return esc(query.deliveryModes(p).map(v=>vocabLabel('delivery',v)).join(' · '));
        case 'base_models': return boundField(p,'base_models');
        case 'training_methods': return boundField(p,'technical_details.training.reported_methods')+boundField(p,'technical_details.training.stages.methods');
        case 'engines': return boundField(p,'technical_details.simulation.engines');
        case 'acceleration': return boundField(p,'technical_details.acceleration');
        case 'model_roles': return list(query.technical(p).models||[],m=>`${esc(m.name||m.id)} · ${esc((m.roles||[]).map(role=>vocabLabel('model_role',role)).join(', '))}`);
        case 'training_stages': return list(query.technical(p).training?.stages||[],t=>`${esc(t.name||t.id)} · ${esc((t.methods||[]).map(v=>vocabLabel('training_method',v)).join(', '))}`);
        case 'conditioning': return boundField(p,'technical_details.conditioning');
        case 'world_states': return boundField(p,'technical_details.world_states');
        case 'data': return list(query.technical(p).datasets||[],d=>`<strong>${esc(d.name)}</strong> ${accessBadge(d.access)}`);
        case 'scale': return list(query.technical(p).datasets||[],d=>esc(datasetScale(d)));
        case 'dataset_purpose': return list(query.technical(p).datasets||[],d=>esc(d.purpose?.map(v=>vocabLabel('dataset_purpose',v)).join(', ')||''));
        case 'benchmarks': return list(query.technical(p).benchmarks||[],b=>`<strong>${esc(b.name)}</strong>`);
        case 'benchmark_input': return list((query.technical(p).benchmarks||[]).map(b=>b.input));
        case 'benchmark_artifact': return list((query.technical(p).benchmarks||[]).map(b=>b.artifact));
        case 'benchmark_evidence': return list((query.technical(p).benchmarks||[]).map(b=>b.checks));
        case 'evaluated_on': return boundField(p,'evaluated_benchmarks');
        case 'compared_against': return boundField(p,'baselines');
        case 'runtime': return esc(query.technical(p).performance_note||'');
        case 'verified': return p.verification?esc(`${p.verification.checked} · ${String(p.verification.basis||'').replaceAll('_',' ')}`):'';
        case 'added': return esc(p.added||'');
      }
      return boundField(p,field);
    }
    function tagValues(p,field){
      const paths=field==='training_methods'?['technical_details.training.reported_methods','technical_details.training.stages.methods']:
        field==='base_models'?['technical_details.base_model_names','technical_details.models.base_models']:[searchUI.displayFields[field].path];
      const tags=[];
      for(const path of paths){
        const descriptor=fieldCatalog[path];
        if(!descriptor)continue;
        for(const {value,labels} of boundEntries(p,path)){
          for(const raw of [value].flat()){
            const value=raw?.reference===true?query.expression.nameLabel(raw):raw;
            if(value===undefined||value===''||typeof value==='object'&&value!==null)continue;
            const name=value===null?'Unknown':typeof value==='boolean'?value?'Released':'Not released':descriptor.vocabulary?vocabLabel(descriptor.vocabulary,value):String(value);
            const prefix=labels.length?labels.join(' / '):({dataset_access:'Data',base_models:'Base',code_release:'Code',weights_release:'Weights',training_methods:'Training'})[field];
            const text=prefix?`${prefix} · ${name}`:name;
            const title=`${searchUI.displayFields[field].title}: ${text}`;
            const filter=descriptor.queryable&&!labels.length&&(value!==null||descriptor.type==='boolean')?query.clause(path,typeof value==='boolean'?(value?'yes':'no'):value===null?'unknown':value,fieldCatalog):null;
            if(!tags.some(tag=>tag.text===text&&tag.filter===filter))tags.push({text,title,filter});
          }
        }
      }
      return tags;
    }
    function cardTags(p){
      const groups=display.tags.map(id=>tagValues(p,id)).filter(tags=>tags.length);
      const tags=[...groups.map(tags=>tags[0]),...groups.flatMap(tags=>tags.slice(1))];
      if(!tags.length)return '';
      return `<div class="card-tags" role="group" aria-label="Paper tags">${tags.map((tag,index)=>{
        const attrs=`class="card-tag" title="${esc(tag.title)}"${index>=3?' hidden':''}`;
        return tag.filter?`<button type="button" ${attrs} data-tag-query="${esc(tag.filter)}">${esc(tag.text)}</button>`:`<span ${attrs}>${esc(tag.text)}</span>`;
      }).join('')}<button type="button" class="tag-more" data-expand-tags aria-expanded="false" aria-label="Show all ${tags.length} tags"${tags.length<=3?' hidden':''}>+${Math.max(1,tags.length-3)}</button></div>`;
    }
    function dateBasis(p) {
      return p.date_basis==='arxiv_first_submission'?'First arXiv submission':p.date_basis==='official_release'?'First documented official release':'Date unconfirmed';
    }
    function matchedFactPanel(p,collapsed=false) {
      if(!state.ast)return '';
      const rows=query.paperWitnesses(p,state,{curation,papers}).map(({row,field,condition})=>{
        const label=rowLabel(row,field.path,field.label);
        return `<p><strong>${esc(label)}</strong> · ${esc(query.expression.print(condition))}${evidenceLink(row.evidence)}</p>`;
      });
      return rows.length?`<details class="matched-facts"${collapsed?'':' open'}><summary>Matching facts (${rows.length})</summary>${rows.join('')}</details>`:'';
    }
    function authorMatches(p,collapsed=false) {
      const matches=query.authorMatches(p,state.author_term);
      if(!matches.length)return '';
      return `<details class="matched-facts author-matches" aria-label="Matched author wording"${collapsed?'':' open'}><summary>Matched author wording</summary>${matches.map(row=>{
        const offset=row.text.toLocaleLowerCase().indexOf(state.author_term.toLocaleLowerCase());
        const start=Math.max(0,offset-65),end=Math.min(row.text.length,offset+state.author_term.length+85);
        return `<p><strong>${esc(row.field)}</strong>${row.speaker?' · '+esc(row.speaker):''} · ${row.source?`<a href="${esc(row.source)}" target="_blank" rel="noopener noreferrer">${esc(row.location||'Source')} ↗</a>`:''}<br>${start?'…':''}${esc(row.text.slice(start,end))}${end<row.text.length?'…':''}</p>`;
      }).join('')}</details>`;
    }
    // Cards keep the same header, title, summary and resource actions.
    function worldCard(p) {
      return `<article class="paper-card" data-paper="${esc(p.id)}" data-month="${p.published?p.published.slice(0,7):'unknown'}">
        <div class="record-topline"><div class="topline-facts">${p.published?fieldHtml(p,'date'):'Date TBC'}${badges(p)}</div>${curatedMark(p)}</div>
        <h3>${detailTitle(p,highlighted(query.identity.preferredTitle(p)))}</h3>
        <p class="paper-summary">${highlighted(p.tldr)}</p>
        ${matchedFactPanel(p)}${authorMatches(p)}
        <div class="world-card-bottom">${cardTags(p)}<div class="card-links"><div class="icon-links">${iconLinks(p)}</div>${paperActions(p)}</div></div></article>`;
    }


    function results(items, sort, hasErrors) {
      if(!items.length)return `<div class="empty-state"><h3>${hasErrors?'Finish or correct the command.':'No matching records'}</h3><p>Use fewer words or remove a filter. Missing metadata can limit the results.</p><button data-reset class="button primary">Clear query</button></div>`;
      if(state.view==='table')return matrix(items);
      // Group headings follow the sort, so the timeline and the list share anchors.
      const groups=new Map();
      for(const p of items){const key=searchUI.sortGroup(p,sort);if(!groups.has(key))groups.set(key,[]);groups.get(key).push(p);}
      return [...groups].map(([key,list])=>`<h2 class="month-heading" id="${esc(groupId(key,sort))}" data-group-heading="${esc(key)}"><span>${esc(key)}</span><span class="month-count">${list.length}</span></h2><div class="month-group">${list.map(worldCard).join('')}</div>`).join('');
    }
    function groupId(key,sort) {
      return ['newest','oldest'].includes(sort)?'commit-'+(key==='Date TBC'?'unknown':key):'group-'+String(key).replace(/[^\w]+/g,'-');
    }
    // A Taxonomy pick reads like a reference: title, the editorial reason, then a quiet meta line.
    function memberCard(p, member, object) {
      const kind=member.dataset?'Dataset':member.benchmark?'Benchmark':null;
      return `<li class="member-card" data-paper="${esc(p.id)}">
        <div class="member-title">${detailTitle(p,esc(object?.name||query.identity.preferredTitle(p)))}${object&&object.name!==p.short_title?`<span class="member-object"> · ${kind} in ${esc(p.short_title)}</span>`:''}</div>
        ${member.reason?`<p class="member-reason">${esc(member.reason)}</p>`:''}
        <div class="member-meta"><time>${esc(date(p))}</time>${badges(p,true)}<span class="icon-links">${iconLinks(p)}</span>${paperActions(p)}</div></li>`;
    }
    return {results, groupId, paperDetail, comparison, fieldHtml, tagValues, trackChip, rankBadge, worldActionIcon, memberCard, badges, bestRanking, icon};
  }
  root.CWM_VIEWS = {createViews, esc};
})(globalThis);
