/* Render the research library from a snapshot of query and display state. */
(function (root) {
  'use strict';
  const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

  function createViews(query, queryExports, searchUI, {papers, vocabularies, curation, state, display, selected, queryTerms, evaluationMembers=query.evaluationMembers(papers,state)}) {
    const dim = id => vocabularies.dimensions.find(d => d.id === id);
    const labels = (p, id) => (p.dimensions?.[id]||[]).map(v => dim(id)?.values[v]||v);
    function date(p) { return p.published || 'Date unconfirmed'; }
    const displayedBenchmarks=p=>query.entityRows(p,vocabularies,state,{entity:'benchmarks',curation,papers,evaluationMembers});
    function resourceLabel(r) {if(r.kind==='paper' && /^https:\/\/(www\.)?arxiv\.org\//.test(r.url)) return 'arXiv'; return {paper:'Paper',code:'Code',project:'Project',data:'Data',weights:'Weights',hf_paper:'HF Paper',demo:'Demo',blog:'Blog',docs:'Docs',source:'Source'}[r.kind]||r.kind;}
    function links(p, all=false) {
      const resources = queryExports.cardResources(p);
      const list = all?resources:resources.slice(0,2);
      return list.map(r=>`<a href="${esc(r.url)}" data-resource="${esc(r.kind)}" target="_blank" rel="noopener noreferrer" aria-label="${esc(resourceLabel(r))} for ${esc(p.short_title)} (opens in a new tab)">${esc(resourceLabel(r))} <span aria-hidden="true">↗</span></a>`).join('');
    }
    function compareButton(p) {return `<button class="compare-toggle" data-compare="${esc(p.id)}" aria-pressed="${selected.has(p.id)}" aria-label="${selected.has(p.id)?'Remove':'Add'} ${esc(p.short_title)} ${selected.has(p.id)?'from':'to'} comparison">${selected.has(p.id)?'✓ Selected':'+ Compare'}</button>`;}
    const hasField=id=>display.fields.includes(id);
    function displayColumns() {
      return display.fields.filter(field=>field!=='scale'||!hasField('data'));
    }
    function fieldTitle(field) {
      if (field==='data'&&hasField('scale')) return 'Dataset · Access · Coverage · Purpose · Scale';
      return searchUI.displayFields[field].title;
    }
    function matrix(items) {
      const columns=displayColumns();
      return `<div class="table-scroll research-table-scroll" tabindex="0" aria-label="Paper comparison table"><table class="research-table"><thead><tr><th scope="col">Paper</th>${columns.map(k=>`<th scope="col" data-field="${esc(k)}">${esc(fieldTitle(k))}</th>`).join('')}</tr></thead><tbody>${items.map(p=>`<tr data-paper="${esc(p.id)}"><th scope="row"><a class="matrix-title" href="${esc(primaryUrl(p))}" target="_blank" rel="noopener noreferrer">${esc(p.short_title)} ↗</a><div class="matrix-actions"><button data-detail="${esc(p.id)}" class="text-link">Details</button>${compareButton(p)}</div>${matchedFactPanel(p,true)}${authorMatches(p)}</th>${columns.map(k=>`<td data-field="${esc(k)}">${fieldContent(p,k,true)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
    }
    function benchmarkAtlas(items) {
      return `<p class="atlas-intro">Compare the task and evidence of success. Each row is a named suite within a research record. <a href="benchmarks.html">Reading guide ↗</a></p><div class="table-scroll" tabindex="0" aria-label="Benchmark protocol comparison"><table class="benchmark-table"><thead><tr><th>Benchmark / paper</th><th>Input → artifact</th><th>Evaluation evidence</th><th>Boundary / version</th></tr></thead><tbody>${items.flatMap(p=>displayedBenchmarks(p).map(b=>`<tr data-benchmark="${esc(p.id)}" data-object="${esc(b.id)}"><td><button class="matrix-title" data-detail="${esc(p.id)}">${esc(b.name)}</button><p class="muted">${esc(date(p))}</p>${compareButton(p)}</td><td><p>${esc(b.input)}</p><p class="artifact-arrow">↓ ${esc(b.artifact)}</p></td><td>${esc(b.checks)}</td><td>${esc(b.caveat)}<p><a href="${esc(b.source)}" target="_blank" rel="noopener noreferrer">Protocol ↗</a></p></td></tr>`)).join('')}</tbody></table></div>`;
    }
    const bibtex = queryExports.bibtex;
    function evidenceLink(e) {
      return e?` <a class="fact-evidence" href="${esc(e.source)}" target="_blank" rel="noopener noreferrer">${esc(e.location)} ↗</a><span class="muted"> · Checked ${esc(e.checked)}</span>`:'';
    }
    function releaseLabel(r) {
      if (!r) return 'Release not recorded';
      if (r.applicable===false) return 'Not applicable';
      const fact=r.released===true?`${vocabLabel('release_access',r.access)} · ${vocabLabel('release_coverage',r.coverage)} release`:
        r.released===false?'Confirmed not released':r.released===null?'Release unknown':'Release not recorded';
      return [fact,r.plan?vocabLabel('release_plan',r.plan):null].filter(Boolean).join(' · ');
    }
    function releaseBadge(r) {
      const className=r?.released===true?(r.coverage==='partial'?'partial':r.access):r?.plan==='announced'?'planned':'unknown';
      return `<span class="release-badge ${esc(className||'unknown')}">${esc(releaseLabel(r))}</span>`;
    }
    const identities = query.identity.index(papers);
    function referenceLink(fact) {
      const keys = query.identity.recordKeys(fact.reference);
      const {target, conflict} = query.identity.resolve(fact.reference, identities);
      const links = [...new Set(keys)].map(key=>`<a href="${esc(query.identity.url(key))}" target="_blank" rel="noopener noreferrer">${esc(key)} ↗</a>`);
      if (target) links.unshift(`<a href="index.html?paper=${esc(target.id)}">${esc(target.short_title)} ↗</a>`);
      if (conflict) links.unshift('Conflicting reference identifiers');
      return links.length ? ' · '+links.join(' · ') : '';
    }
    function identifierDetails(p) {
      const keys = query.identity.recordKeys({identifiers:p.identifiers});
      if (!keys.length) return '';
      return `<section class="detail-facts"><h3>Other work identifiers</h3>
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
        const facts = [record.title,record.authors?.join(', '),record.date,record.updated?'Updated '+record.updated:null,record.version,...(record.recognition||[])].filter(Boolean);
        return `<div class="fact-group"><strong>${esc(title||'Publication')}${i===0?' · Preferred':''}</strong>
          ${facts.length?`<p>${esc(facts.join(' · '))}</p>`:''}
          ${links.length?`<p>${links.join(' · ')}</p>`:''}${evidenceLink(record.evidence)}</div>`;
      });
      return `<section class="detail-facts publication-history"><h3>Publications</h3>${rows.join('')}</section>`;
    }
    function structuredDetails(p) {
      const modelName=id=>p.models?.find(m=>m.id===id)?.name||id;
      const datasetName=id=>p.datasets?.find(d=>d.id===id)?.name||id;
      const section=(title,rows)=>rows.length?`<section class="detail-facts"><h3>${esc(title)}</h3>${rows.join('')}</section>`:'';
      const modelFacts=(p.models||[]).map(m=>`<p><strong>${esc(m.name||m.id)}</strong> · ${esc(vocabLabel('model_role',m.role))}${m.version?' · '+esc(m.version):''}${m.delivery?.length?' · Delivery: '+esc(m.delivery.map(v=>vocabLabel('delivery',v)).join(', ')):''}${m.inference_acceleration?.length?' · Inference acceleration: '+esc(m.inference_acceleration.join(', ')):''}${evidenceLink(m.evidence)}</p>`);
      const conditions=(p.conditioning||[]).map(c=>`<p><strong>${esc(modelName(c.target))}</strong> · ${esc(vocabLabel('condition_signal',c.signal))} · ${esc(vocabLabel('condition_role',c.role))} · ${esc(c.stages.map(v=>vocabLabel('condition_stage',v)).join(', '))}${c.required===true?' · Required':c.required===false?' · Optional':c.required===null?' · Requirement unknown':''}${c.injection?' · '+esc(c.injection):''}${evidenceLink(c.evidence)}</p>`);
      const worlds=(p.worlds||[]).map(w=>`<div class="fact-group"><strong>${esc(w.id)}</strong>${w.state_representation?`<p>State · ${esc(w.state_representation.map(v=>vocabLabel('state_representation',v)).join(', '))}</p>`:''}${w.dynamics?`<p>Dynamics · ${esc(w.dynamics.map(v=>vocabLabel('dynamics_authority',v)).join(', '))}</p>`:''}${w.interaction?`<p>Interaction · ${esc(w.interaction.map(v=>vocabLabel('interaction',v)).join(', '))}</p>`:''}${evidenceLink(w.evidence)}</div>`);
      const training=(p.training?.stages||[]).map(stage=>`<div class="fact-group"><strong>${esc(stage.name||stage.id)} · ${esc(modelName(stage.model))}</strong><p>${esc((stage.methods||[]).map(v=>vocabLabel('training_method',v)).join(', '))} · Disclosure: ${esc(vocabLabel('data_disclosure',stage.data_disclosure))}${query.stageAccess(stage,p.datasets||[])?' · '+esc(query.stageAccess(stage,p.datasets||[]).replaceAll('_',' ')):''}${evidenceLink(stage.evidence)}</p>${(stage.data||[]).map(d=>`<p>${esc(datasetName(d.dataset))}${d.subset?' · '+esc(d.subset):''}${d.sampling_ratio!=null?' · '+esc((d.sampling_ratio*100).toFixed(2).replace(/\.?0+$/,''))+'% ('+esc(d.ratio_basis)+')':''}${evidenceLink(d.evidence)}</p>`).join('')}</div>`);
      const releases=(p.components||[]).map(c=>`<p><strong>${esc(vocabLabel('component_kind',c.kind))}</strong> · ${releaseBadge(c.release)}${evidenceLink(c.release?.evidence||c.evidence)}${resourceReference(p,c.release?.resource||c.resource)}</p>`);
      const evaluations=(p.evaluations||[]).map(e=>`<div class="fact-group"><strong>${esc([e.suite,e.version,e.task,e.split].filter(Boolean).join(' · '))||'Comparison evidence'}</strong>${evidenceLink(e.evidence)}${(e.comparisons||[]).map(c=>`<p>${esc(c.label)}${c.kind==='ablation'?' · Ablation':''}${referenceLink(c)}${c.result_source?' · '+esc(c.result_source):''}${evidenceLink(c.evidence)}</p>`).join('')}</div>`);
      const relations=(p.relations||[]).map(fact=>`<p>${esc(fact.label)} · ${esc(fact.kind)}${referenceLink(fact)}${evidenceLink(fact.evidence)}</p>`);
      const coverage=Object.entries(p.module_coverage||{}).map(([key,m])=>`<p><strong>${esc(key.replaceAll('_',' '))}</strong> · ${esc(vocabLabel('module_status',m.status))}${m.scope?' · '+esc(Array.isArray(m.scope)?m.scope.join(', '):m.scope):''}${evidenceLink(m.evidence)}</p>`);
      return section('Research tasks',(p.tasks||[]).map(task=>`<p>${esc(vocabLabel('task',task))}${evidenceLink(p.module_coverage?.classification?.evidence)}</p>`))+
        section('Worlds & state',worlds)+section('Models',modelFacts)+section('Condition input & targets',conditions)+section('Training stages',training)+
        section('Component availability',releases)+section('Evaluation & comparisons',evaluations)+section('Citations & dependencies',relations)+
        section('Author statements · not independently verified',(p.author_statements||[]).map(a=>
          `<p><strong>${esc(a.speaker)}</strong> · ${esc(a.scope)} — ${esc(a.claim)}${evidenceLink(a.evidence)}</p>`))+
        (coverage.length?section('Module coverage',coverage):'<p class="muted">Module-level technical coverage has not been recorded.</p>');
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
      return `<section class="detail-facts"><h3>Resources</h3>${rows.length?rows.join(''):'<p class="muted">No additional resource links recorded.</p>'}${p.resources_checked?`<p class="muted">Resources checked ${esc(p.resources_checked)}</p>`:''}${p.resources_note?`<p class="muted">${esc(p.resources_note)}</p>`:''}</section>`;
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
        const object=m.dataset||m.benchmark;
        return `<a href="index.html?mode=taxonomy&amp;tab=${esc(m.tab)}&amp;node=${esc(m.node)}">${esc(node.title)}</a>${object?' · '+esc(object):''}`;
      }).filter(Boolean);
      const dimensions = vocabularies.dimensions.map(d =>
        `<div><dt>${esc(d.name)}</dt><dd>${esc(labels(p,d.id).join(' · '))}</dd></div>`
      ).join('');
      const preferred = query.identity.preferredPublication(p);
      const badges = impactBadges(p,true);
      const impact = badges ? `<div class="world-resources">${badges}</div>` : '';
      const datasets = p.datasets?.length ? `<section class="detail-datasets"><h3>Datasets</h3>${p.datasets.map(d=>`<div class="fact-group"><p><strong>${esc(d.name)}</strong>${datasetParent(p,d)?' · '+esc(datasetParent(p,d)):''} · ${accessBadge(d.access)}${d.coverage?' · '+esc(datasetCoverage(d)):''} · ${esc(d.origin||'Origin not recorded')} · ${esc(d.purpose?.join(', ')||'Purpose not recorded')} · ${esc(datasetScale(d))}${datasetUrl(p,d)?` · <a href="${esc(datasetUrl(p,d))}" target="_blank" rel="noopener noreferrer">Data ↗</a>`:''}${evidenceLink(d.evidence)}</p>${(d.releases||[]).map(r=>`<p>${esc(r.subset)} · ${releaseBadge(r)} · ${esc(scaleLabel(r.scale))}${resourceReference(p,r.resource)}${evidenceLink(r.evidence)}</p>`).join('')}</div>`).join('')}</section>` : '';
      let modelOverview = '';
      if (p.model_overview) {
        const overview=p.model_overview, info=overview.inference_acceleration;
        const rows=[['base_models','Base models'],['training_methods','Training methods'],['engines','Engines']]
          .filter(([key])=>overview[key]?.length)
          .map(([key,label])=>`<p><strong>${esc(label)}</strong> · ${esc(overview[key].join(', '))}</p>`);
        if (overview.delivery?.length) rows.push(`<p><strong>Delivery</strong> · ${esc(overview.delivery.map(v=>vocabLabel('delivery',v)).join(', '))}</p>`);
        if (info) {
          const supported=info.supported===null?'Unconfirmed':info.supported===true?'Supported':info.supported===false?'Unsupported':null;
          const facts=[supported,...(info.techniques||[]),info.note].filter(Boolean);
          if (facts.length) rows.push(`<p><strong>Inference acceleration</strong> · ${esc(facts.join(' · '))}</p>`);
        }
        if (rows.length) modelOverview=`<section class="detail-facts"><h3>Model overview</h3>${rows.join('')}</section>`;
      }
      const curated=memberships.length?`<section class="detail-facts"><h3>Curated reading</h3><p>${memberships.join(' · ')}</p></section>`:'';
      const benchmarks = p.benchmarks?.length ? `<section class="detail-benchmarks"><h3>Benchmark protocol</h3>${p.benchmarks.map(b=>`<h4>${esc(b.name)}</h4><dl><dt>Input</dt><dd>${esc(b.input)}</dd><dt>Submitted artifact</dt><dd>${esc(b.artifact)}</dd><dt>Evaluation evidence</dt><dd>${esc(b.checks)}</dd><dt>Boundary / version</dt><dd>${esc(b.caveat)}</dd></dl><a href="${esc(b.source)}" target="_blank" rel="noopener noreferrer">Protocol source ↗</a>`).join('')}</section>` : '';
      return `
        <div class="paper-meta"><span>First public · ${esc(date(p))}</span><span>${preferred?'Preferred · '+esc(preferred.type):'project'}</span><span>Catalog ID · ${esc(p.id)}</span></div>
        <h2 id="dialog-title">${esc(query.identity.preferredTitle(p))}</h2>
        <p class="authors">${esc(query.identity.preferredAuthors(p).join(', ') || 'See the official project for attribution.')}</p>
        <div class="link-group">${links(p,true)}</div>
        <h3>TL;DR</h3>
        <p class="detail-summary">${esc(p.summary)}</p>
        ${p.track?`<p class="detail-tracks">Primary track ${fieldContent(p,'track')}${p.track.secondary?.length?` · Secondary: ${fieldContent(p,'secondary_track')}`:''}</p>`:''}
        ${p.contributions?.length?`<section class="detail-facts"><h3>Contributions</h3><ol>${p.contributions.map(item=>`<li>${esc(item)}</li>`).join('')}</ol></section>`:''}
        <p class="muted">Collection scope: ${esc(vocabularies.scopes[p.scope]||'Not recorded')}</p>
        ${p.performance_note ? `<p class="detail-note">${esc(p.performance_note)}</p>` : ''}
        ${impact}${publicationHistory(p)}${identifierDetails(p)}${datasets}${modelOverview}${curated}${benchmarks}${resourceDetails(p)}
        <dl class="dimensions-grid">${dimensions}</dl>
        ${structuredDetails(p)}
        ${p.abstract ? `<details><summary>Read the source abstract</summary><p class="abstract">${esc(p.abstract)}</p></details>` : ''}
        <h3>Citation <button class="text-link" id="copy-citation">Copy BibTeX ↗</button></h3>
        <pre class="bibtex" id="citation-text">${esc(bibtex(p))}</pre>
        <p class="provenance">Source checked ${esc(p.verification.checked)} · ${esc(basis[p.verification.basis])}.
          ${esc(dateBasis(p))}. Added ${esc(p.added)}.<br>
          <a href="${esc(p.verification.source)}" target="_blank" rel="noopener noreferrer">Source: ${esc(p.verification.source)}</a><br>
          Resource links are distinguished by type. A linked project or repository does not certify a runnable or open-source release.</p>`;
    }
    function fieldValue(p,key) {
      if (key==='date') return p.published;
      if (key==='track') return p.track?vocabLabel('track',p.track.primary):null;
      if (key==='secondary_track') return p.track?.secondary?.map(v=>vocabLabel('track',v)).join(' · ')||null;
      if (key==='scope') return vocabularies.scopes[p.scope]||null;
      if (key==='data'||key==='scale') return p.datasets?.length?p.datasets.map(d=>datasetLabel(d,p)).join(' | '):null;
      if (key==='links') return queryExports.cardResources(p).map(r=>r.url).join(' | ');
      if (key==='impact') return [query.identity.preferredPublication(p)?.venue,query.starCount(p),p.hf_upvotes?.upvotes].filter(v=>v!=null).join(' · ')||null;
      if (dim(key)) return labels(p,key).join(' · ');
      return p[key]||null;
    }
    function comparisonRows(items, differences, hideEmpty) {
      const rows=Object.entries(searchUI.displayFields).map(([key,field])=>({key,label:field.title,values:items.map(p=>fieldValue(p,key))}));
      for(const [key,label] of [['name','Benchmark protocols'],['input','Benchmark input'],['artifact','Submitted artifact'],['checks','Evaluation evidence'],['caveat','Evaluation boundary']])
        rows.push({key:'benchmark_'+key,label,values:items.map(p=>(p.benchmarks||[]).map(b=>b[key]).join(' · ')||null)});
      rows.push({key:'performance',label:'Reported runtime context',values:items.map(p=>p.performance_note||null)});
      return rows.filter(row=>(!differences||new Set(row.values).size>1)&&
        (!hideEmpty||row.values.some(v=>v!=null)));
    }
    function comparison(items, differences, hideEmpty) {
      const rows = comparisonRows(items, differences, hideEmpty);
      return `<div class="table-scroll" tabindex="0" aria-label="Selected paper comparison"><table><thead><tr><th>Field</th>${items.map(p=>`<th>${esc(p.short_title)}</th>`).join('')}</tr></thead><tbody>${rows.map(row=>`<tr><th>${esc(row.label)}</th>${row.values.map(v=>`<td>${esc(v??'Not recorded')}</td>`).join('')}</tr>`).join('')}<tr><th>Source</th>${items.map(p=>`<td><div class="link-group">${links(p)}</div></td>`).join('')}</tr></tbody></table></div>`;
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
    function primaryUrl(p) {
      return query.identity.primaryUrl(p);
    }
    function impactBadges(p, all=false) {
      const visible = all ? (p.github_stars||[]) : query.starRows(p).slice(0,1);
      const preferred = query.identity.preferredPublication(p);
      const venue = preferred?.venue || ({conference:'Conference',journal:'Journal',workshop:'Workshop'}[preferred?.type]);
      const year = preferred?.year || preferred?.date?.slice(0,4);
      const displayVenue = venue && year && !venue.includes(String(year)) ? venue+' '+year : venue;
      const publicationLink = query.identity.publicationUrl(preferred,p);
      const venueLabel = displayVenue ? (publicationLink ?
        `<a class="impact-badge venue-badge" href="${esc(publicationLink)}" target="_blank" rel="noopener noreferrer">${esc(displayVenue)}</a>` :
        `<span class="impact-badge venue-badge">${esc(displayVenue)}</span>`) : '';
      const recognition = (preferred?.recognition || [])
        .filter(value=>!displayVenue?.toLowerCase().includes(value.toLowerCase()))
        .map(value=>`<span class="impact-badge venue-badge">${esc(value)}</span>`).join('');
      const stars=visible.map(r=>{
        const basis=r.role==='official'?'Official GitHub implementation': ['third_party','upstream'].includes(r.role)?r.role.replace('_',' ')+' repository':'Associated GitHub repository';
        const checked=r.checked_at?' · checked '+r.checked_at:' · snapshot date unrecorded';
        return `<a class="impact-badge star-badge" href="${esc(r.url)}" target="_blank" rel="noopener noreferrer" title="${esc(basis+' · '+r.repository+checked)}" aria-label="${esc(basis+' '+r.repository+': '+r.stars+' stars'+checked)}">★ ${r.stars.toLocaleString()}${all?' · '+esc(r.repository):''}</a>`;
      }).join('');
      const hf=p.hf_upvotes;
      const upvotes=hf?`<a class="impact-badge upvote-badge" href="${esc(hf.url)}" target="_blank" rel="noopener noreferrer" title="${esc('Hugging Face upvotes · checked '+hf.checked_at)}">HF ↑ ${hf.upvotes.toLocaleString()}</a>`:'';
      return stars + upvotes + venueLabel + recognition;
    }

    const vocabLabel=(key,value)=>vocabularies.vocabularies?.[key]?.values?.[value]||value?.replaceAll('_',' ')||'Not recorded';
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
      const parent=p.datasets?.find(candidate=>candidate.id===d.parent);
      return parent?'Subset of '+parent.name:null;
    }
    function datasetLabel(d,p) {
      return [d.name,datasetParent(p,d),vocabLabel('dataset_access',d.access),datasetCoverage(d),d.purpose?.map(v=>vocabLabel('dataset_purpose',v)).join(' / '),datasetScale(d)].filter(Boolean).join(' · ');
    }
    function datasetUrl(p,d) {
      return query.identity.resourceUrl(p,d.resource);
    }
    function datasetReleases(p,d) {
      const selected=query.active(state,...query.factKeys.release);
      const relevant=selected?query.matchedDatasetReleases(p,d,state,vocabularies):d.releases||[];
      return relevant.map(r=>`<div class="dataset-release"><strong>${esc(r.subset)}</strong> ${releaseBadge(r)}<span class="dataset-meta">${esc(r.purpose?.map(v=>vocabLabel('dataset_purpose',v)).join(', ')||'Purpose not recorded')}${r.scale?' · '+esc(scaleLabel(r.scale)):''}${resourceReference(p,r.resource)}${evidenceLink(r.evidence)}</span></div>`).join('');
    }
    function displayedDatasets(p, rows=query.datasetRows(p)) {
      const rowsForEntity=query.entityRows(p,vocabularies,state,{entity:'datasets',curation,papers,evaluationMembers});
      return rows.filter(row=>rowsForEntity.some(match=>match.id?match.id===row.id:match.indexed_resource&&match.resource===row.resource));
    }
    function datasetEntries(p,field) {
      const rows=query.datasetRows(p), matching=new Set(displayedDatasets(p,rows));
      const entry=d=>`<div class="dataset-entry">${datasetUrl(p,d)?`<a href="${esc(datasetUrl(p,d))}" target="_blank" rel="noopener noreferrer">${esc(d.name)} ↗</a>`:`<strong>${esc(d.name)}</strong>`}${field==='data'?` ${accessBadge(d.access)}${datasetParent(p,d)?`<span class="dataset-meta">${esc(datasetParent(p,d))}</span>`:''}${d.coverage?`<span class="dataset-meta">${esc(datasetCoverage(d))}</span>`:''}<span class="dataset-meta">${esc(d.purpose?.map(v=>vocabLabel('dataset_purpose',v)).join(' · ')||'Purpose not recorded')}</span>${datasetReleases(p,d)}`:''}${field==='scale'||hasField('scale')?`<span class="dataset-meta">${esc(datasetScale(d))}</span>`:''}</div>`;
      if (!rows.length) return 'No dataset metadata recorded';
      const matched=rows.filter(d=>matching.has(d)), other=rows.filter(d=>!matching.has(d));
      return matched.map(entry).join('')+(other.length?`<details><summary>${other.length} other dataset${other.length===1?'':'s'}</summary>${other.map(entry).join('')}</details>`:'');
    }
    function datasetTable(items) {
      return `<div class="table-scroll" tabindex="0" aria-label="Dataset comparison"><table class="dataset-table"><thead><tr><th>Dataset / record</th><th>Origin</th><th>Access</th><th>Release coverage</th><th>Purpose</th><th>Scale</th><th>Source</th></tr></thead><tbody>${items.flatMap(p=>displayedDatasets(p).map(d=>`<tr data-dataset="${esc(p.id)}" data-object="${esc(d.id||d.resource)}"><td><button class="matrix-title" data-detail="${esc(p.id)}">${esc(d.name)}</button><p class="muted">${esc(p.short_title)}${datasetParent(p,d)?' · '+esc(datasetParent(p,d)):''}</p>${compareButton(p)}${datasetReleases(p,d)}</td><td>${esc(d.origin||'Not recorded')}</td><td>${accessBadge(d.access)}</td><td>${esc(vocabLabel('release_coverage',d.coverage))}</td><td>${esc(d.purpose?.map(v=>vocabLabel('dataset_purpose',v)).join(' · ')||'Not recorded')}</td><td>${esc(datasetScale(d))}</td><td>${datasetUrl(p,d)?`<a href="${esc(datasetUrl(p,d))}" target="_blank" rel="noopener noreferrer">Data ↗</a>`:`<a href="${esc(p.verification.source)}" target="_blank" rel="noopener noreferrer">Source ↗</a>`}</td></tr>`)).join('')}</tbody></table></div>`;
    }
    function resourceLinks(p) {
      const links=queryExports.cardResources(p).map(r=>`<a href="${esc(r.url)}" data-resource="${esc(r.kind)}" target="_blank" rel="noopener noreferrer" aria-label="${esc(resourceLabel(r))} for ${esc(p.short_title)} (opens in a new tab)">${esc(resourceLabel(r))}<span aria-hidden="true">↗</span></a>`).join('');
      const releaseMarks=(p.components||[]).filter(c=>c.release).map(c=>`<span class="component-badge"><span>${esc(vocabLabel('component_kind',c.kind))}</span> ${releaseBadge(c.release)}</span>`);
      return links+releaseMarks.join('');
    }
    function fieldContent(p,field,table=false) {
      if (field==='date') return `<time title="${esc(dateBasis(p))}"${p.published?` datetime="${esc(p.published)}"`:''}>${esc(p.published||'Date TBC')}</time>`;
      if (field==='summary') return table?esc(p.summary):highlighted(p.summary);
      if (field==='data'||field==='scale') return datasetEntries(p,field);
      if (field==='links') return `<div class="world-resources">${resourceLinks(p)}</div>`;
      if (field==='impact') return impactBadges(p)|| (table||!hasField('summary')?'Not recorded':'');
      if (field==='track') return p.track?`<span class="track-badge" title="Primary track">${esc(fieldValue(p,field))}</span>`:(table?'Unclassified':'');
      if (field==='secondary_track') return esc(fieldValue(p,field)||'Not recorded');
      if (field==='scope') return esc(vocabularies.scopes[p.scope]||'Not recorded');
      if (dim(field)) {
        const values=p.dimensions?.[field]||[];
        return values.length?values.map(value=>`<button data-signature="${esc(field)}" data-value="${esc(value)}" aria-pressed="${state[field]===value}">${esc(dim(field).values[value]||value)}</button>`).join(' '):'Not recorded';
      }
      return 'Not recorded';
    }
    function dateBasis(p) {
      return p.date_basis==='arxiv_first_submission'?'First arXiv submission':p.date_basis==='official_release'?'First documented official release':'Date unconfirmed';
    }
    function matchedFactPanel(p,collapsed=false) {
      const has=(...keys)=>query.active(state,...keys);
      const keys=query.factKeys;
      if (!has('model_role','model_family',...Object.values(keys).flat())) return '';
      const models=query.matchingModels(p,state,vocabularies), modelIds=new Set(models.map(m=>m.id));
      const modelName=id=>models.find(m=>m.id===id)?.name||id;
      const rows=[];
      function fact(text,evidence,module) {
        rows.push(`<li>${esc(text)}${evidenceLink(evidence||p.module_coverage?.[module]?.evidence)}</li>`);
      }
      if (has(...query.datasetKeys)) for (const d of query.matchingDatasets(p,state,vocabularies)) {
        if (has(...keys.release)) for(const release of query.matchedDatasetReleases(p,d,state,vocabularies))
          fact(`${d.name} · ${release.subset} · ${releaseLabel(release)}`,release.evidence,'datasets');
        else fact(datasetLabel(d,p),d.evidence,'datasets');
      }
      if (has(...keys.condition)) for (const c of p.conditioning||[])
        if (modelIds.has(c.target)&&query.conditionMatches(c,state)) fact(`${modelName(c.target)} · ${c.signal} · ${c.role||'role not recorded'} · ${c.stages.join(', ')}${c.required===true?' · required':''}`,c.evidence,'conditioning');
      if (has(...keys.training)) for (const stage of query.matchingStages(p,state,vocabularies,models)) {
          const datasets=(stage.data||[]).map(row=>p.datasets?.find(d=>d.id===row.dataset)?.name||row.dataset);
          fact([`${modelName(stage.model)} · ${stage.id}`,query.stageAccess(stage,p.datasets||[])?.replaceAll('_',' '),stage.methods?.join(', '),datasets.join(', ')].filter(Boolean).join(' · '),stage.evidence,'training');
        }
      if(has('model_role','model_family')&&!has(...keys.condition,...keys.training))
        for(const model of models)fact(`${model.name||model.id} · ${vocabLabel('model_role',model.role)}`,model.evidence,'models');
      if(has(...keys.component)) for(const c of query.matchingComponents(p,state,has('model_role','model_family',...keys.condition,...keys.training)?modelIds:null))
          fact(`${vocabLabel('component_kind',c.kind)} · ${releaseLabel(c.release)}`,c.release?.evidence||c.evidence,'resources');
      const boundModels=has('model_role','model_family',...keys.condition,...keys.training)?modelIds:null;
      const worlds=has(...keys.world)?query.matchingWorlds(p,state,boundModels):null;
      for(const world of worlds||[])
          fact([`World ${world.id}`,world.dynamics?.map(v=>vocabLabel('dynamics_authority',v)).join(', '),world.interaction?.map(v=>vocabLabel('interaction',v)).join(', ')].filter(Boolean).join(' · '),world.evidence,'worlds');
      if(has(...keys.code)) for(const usage of query.matchingCodeUsages(p,state,{modelIds:boundModels,worldIds:worlds?new Set(worlds.map(world=>world.id)):null}))
          fact([vocabLabel('code_role',usage.role),usage.stages.map(v=>vocabLabel('code_stage',v)).join(', '),usage.world,usage.model].filter(Boolean).join(' · '),usage.evidence,'code');
      if(has(...keys.evaluation)) for(const e of query.matchingEvaluations(p,state,papers,identities)) {
        const comparisons=(e.comparisons||[]).filter(c=>query.comparisonMatches(c,state.comparison,papers,identities));
        if(comparisons.length)for(const c of comparisons)fact([e.suite,e.version,e.task,c.label].filter(Boolean).join(' · '),c.evidence||e.evidence,'evaluations');
        else fact([e.suite,e.version,e.task].filter(Boolean).join(' · '),e.evidence,'evaluations');
      }
      if(!rows.length)return '';
      const body=`<ul>${rows.join('')}</ul>`;
      return collapsed?`<details class="matched-facts"><summary>Matching facts (${rows.length})</summary>${body}</details>`:
        `<section class="matched-facts" aria-label="Matching technical facts"><strong>Matching facts</strong>${body}</section>`;
    }
    function authorMatches(p) {
      const matches=query.authorMatches(p,state.author_term);
      if(!matches.length)return '';
      return `<section class="matched-facts author-matches" aria-label="Matched author wording"><strong>Matched author wording</strong>${matches.map(row=>{
        const offset=row.text.toLocaleLowerCase().indexOf(state.author_term.toLocaleLowerCase());
        const start=Math.max(0,offset-65),end=Math.min(row.text.length,offset+state.author_term.length+85);
        return `<p><strong>${esc(row.field)}</strong>${row.speaker?' · '+esc(row.speaker):''} · ${row.source?`<a href="${esc(row.source)}" target="_blank" rel="noopener noreferrer">${esc(row.location||'Source')} ↗</a>`:''}<br>${start?'…':''}${esc(row.text.slice(start,end))}${end<row.text.length?'…':''}</p>`;
      }).join('')}</section>`;
    }
    function worldCard(p) {
      const fields=displayColumns();
      const extra=fields.filter(f=>!['date','summary','representation','impact','links','scope','track'].includes(f));
      return `<article class="paper-card" data-paper="${esc(p.id)}" data-month="${p.published?p.published.slice(0,7):'unknown'}">
        <div class="record-topline">${hasField('date')?fieldContent(p,'date'):''}<div class="record-flags">${hasField('track')?fieldContent(p,'track'):''}${hasField('scope')?`<span class="scope-badge">${esc(vocabularies.scopes[p.scope])}</span>`:''}${hasField('impact')?impactBadges(p):''}</div></div>
        <div class="world-heading"><div class="world-heading-line"><h3><a href="${esc(primaryUrl(p))}" target="_blank" rel="noopener noreferrer">${highlighted(query.identity.preferredTitle(p))}</a></h3></div></div>
        ${hasField('summary')?`<p class="paper-summary">${fieldContent(p,'summary')}</p>`:''}
        ${matchedFactPanel(p)}${authorMatches(p)}
        ${hasField('representation')?`<div class="world-signature" role="group" aria-label="Filter by paper tags">${fieldContent(p,'representation')}</div>`:''}
        ${extra.length?`<dl class="card-extra">${extra.map(field=>`<div><dt>${esc(fieldTitle(field))}</dt><dd>${fieldContent(p,field)}</dd></div>`).join('')}</dl>`:''}
        <div class="world-card-bottom">${hasField('links')?`<div class="world-resources">${resourceLinks(p)}</div>`:''}<div class="world-actions"><button data-detail="${esc(p.id)}" title="Paper details" aria-label="Details for ${esc(p.short_title)}">${worldActionIcon('detail')}</button><button class="compare-toggle" data-compare="${esc(p.id)}" aria-pressed="${selected.has(p.id)}" title="Compare paper" aria-label="${selected.has(p.id)?'Remove':'Add'} ${esc(p.short_title)} ${selected.has(p.id)?'from':'to'} comparison">${worldActionIcon('compare')}</button><button data-cite="${esc(p.id)}" title="Copy BibTeX" aria-label="Copy BibTeX for ${esc(p.short_title)}">${worldActionIcon('cite')}</button></div></div></article>`;
    }


    function objectCards(items) {
      return items.flatMap(p=>(state.entity==='datasets'?displayedDatasets(p):displayedBenchmarks(p)).map(row=>{
        const dataset=state.entity==='datasets';
        const body=dataset? `<p>${accessBadge(row.access)} · ${esc(datasetCoverage(row)||'Coverage not recorded')}</p><p>${esc(datasetScale(row))}</p>${datasetReleases(p,row)}`:
          `<p><strong>Input</strong> · ${esc(row.input)}</p><p><strong>Artifact</strong> · ${esc(row.artifact)}</p><p><strong>Evaluation</strong> · ${esc(row.checks)}</p><p>${esc(row.caveat)}</p>`;
        const source=dataset?datasetUrl(p,row):row.source;
        return `<article class="paper-card object-card" data-${dataset?'dataset':'benchmark'}="${esc(p.id)}" data-object="${esc(row.id||row.resource)}"><div class="record-topline"><span>${esc(date(p))}</span><span>${esc(p.short_title)}</span></div><h3>${esc(row.name)}</h3>${body}${authorMatches(p)}<div class="world-card-bottom"><div class="world-resources">${source?`<a href="${esc(source)}" target="_blank" rel="noopener noreferrer">Source ↗</a>`:''}</div><button data-detail="${esc(p.id)}" class="text-link">Paper details</button>${compareButton(p)}</div></article>`;
      })).join('');
    }
    function results(items, sort, hasErrors) {
      if(!items.length)return `<div class="empty-state"><h3>${hasErrors?'Finish or correct the command.':'No matching records'}</h3><p>Use fewer words or remove a filter. Missing metadata can limit the results.</p><button data-reset class="button primary">Clear query</button></div>`;
      if(state.entity==='datasets')return state.view==='table'?datasetTable(items):objectCards(items);
      if(state.entity==='benchmarks')return state.view==='table'?benchmarkAtlas(items):objectCards(items);
      return state.view==='table'?matrix(items):items.map(worldCard).join('');
    }
    return {results, paperDetail, comparison, displayedDatasets, displayedBenchmarks, fieldValue, worldActionIcon};
  }
  root.CWM_VIEWS = {createViews, esc};
})(globalThis);
