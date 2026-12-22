/* Search display preferences, navigation parameters and completion. */
(function (root, factory) {
  const api = factory(typeof module === 'object' && module.exports ? require('./query.js') : root.CWM_QUERY);
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.CWM_SEARCH_UI = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function (query) {
  'use strict';
  const {identity, sortOptions, parse, nodeEntries, fields, filterDefinitions, componentBase, encodeValue, starCount} = query;

  const displayFields = {
    date:{title:'First public date'}, track:{title:'Primary track'}, secondary_track:{title:'Secondary tracks'}, summary:{title:'TL;DR'},
    data:{title:'Datasets & access'}, scale:{title:'Dataset scale'}, links:{title:'Resource links'},
    impact:{title:'Publication & community'}, scope:{title:'Collection scope'},
    code_role:{title:'Code role'}, representation:{title:'Representation'}, dynamics:{title:'Dynamics'},
    feedback:{title:'Feedback'}, interaction:{title:'Interaction'}, evaluation:{title:'Evaluation'}, domain:{title:'Domain'}
  };
  const presets = {
    reading:{view:'list',fields:['date','track','summary','representation','impact','links'],density:'comfortable'},
    datasets:{view:'table',fields:['date','data','scale','links'],density:'comfortable'},
    mechanisms:{view:'table',fields:['date','code_role','dynamics','interaction','evaluation','scope'],density:'comfortable'}
  };
  function validateDisplay(config) {
    if (!config || !['list','table'].includes(config.view) ||
        !Object.keys(config).every(key=>['view','fields','density','sort'].includes(key)) ||
        !Array.isArray(config.fields) || config.fields.length>Object.keys(displayFields).length ||
        !config.fields.every(field=>typeof field==='string' && Object.hasOwn(displayFields,field)) ||
        (config.density!==undefined && !['comfortable','compact'].includes(config.density)))
      throw new Error('Unsupported display configuration.');
    const sort = config.sort;
    if (sort!==undefined && !sortOptions.some(option=>option.value===sort)) throw new Error('Unknown sort.');
    return {view:config.view,fields:[...new Set(config.fields)],
      density:config.density || 'comfortable', ...(sort===undefined?{}:{sort})};
  }

  function validateSearchPreset(config,vocabularies,papers,curation={}) {
    if(!config||Object.keys(config).some(key=>!['query','entity','layout','sort','display','mode','tab','focusNode'].includes(key))||
      typeof config.query!=='string'||config.query.length>8192||!['papers','benchmarks','datasets'].includes(config.entity)||
      !['list','table'].includes(config.layout)||!sortOptions.some(option=>option.value===config.sort)||
      !['discovery','taxonomy'].includes(config.mode))throw new Error('Unsupported search preset.');
    const parsed=parse(config.query,vocabularies,papers,curation);
    if(parsed.errors.length)throw new Error(parsed.errors.join(' '));
    if(config.mode==='taxonomy'&&!(curation.tabs||[]).some(tab=>tab.id===config.tab))throw new Error('Unknown taxonomy tab.');
    if(config.focusNode&&!nodeEntries(curation).some(node=>node.id===config.focusNode&&node.tab===config.tab))throw new Error('Unknown taxonomy node.');
    const display=validateDisplay(config.display);
    return {...config,display};
  }
  function complete(text, caret, vocabularies, papers, curation={}) {
    const start = text.lastIndexOf(' ', Math.max(0,caret - 1)) + 1;
    let end = text.indexOf(' ', caret);
    if (end < 0) end = text.length;
    const fragment = text.slice(start,caret).toLowerCase();
    const options = fields(vocabularies,papers,curation);
    const match = fragment.match(/^([a-z_][a-z_0-9]*):(.*)$/);
    let items = [];
    if (match) {
      const key = match[1];
      const direct = vocabularies.dimensions.find(d => d.id === key);
      let list = direct ? Object.entries(direct.values).map(([value,label]) => ({value,label})) : options[componentBase(key)];
      if (['id',...identity.kinds].includes(key) && !identity.normalize(text.slice(start,caret)) && !(key==='id' && papers.some(p=>p.id===match[2]))) {
        list = papers.flatMap(paper => key==='id' ? [{value:paper.id,label:paper.short_title}] :
          identity.paperKeys(paper).filter(value=>value.startsWith(key+':'))
            .map(value=>({value:value.slice(key.length+1),label:paper.short_title})));
      }
      if (Array.isArray(list)) items = list.filter(item => item.value.toLowerCase().startsWith(match[2]) || item.label.toLowerCase().includes(match[2])).map(item => ({text:`${key}:${encodeValue(item.value)}`, label:item.label}));
      if (['id',...identity.kinds].includes(key)) items = items.slice(0,30);
    } else if (fragment && /^[a-z_]+$/.test(fragment)) {
      items = [...Object.keys(options),'id',...identity.kinds].filter(key => key.startsWith(fragment)).map(key => ({text:`${key}:`, label:`Filter by ${key}`}));
    }
    return {start,end,items};
  }

  function fromParams(params, vocabularies, papers, curation={}) {
    const terms=params.getAll('q');
    const query=[terms[0]||''];
    if(terms.length>1)query.push('url_filter:'+encodeValue('Repeated q parameter'));
    const allowed=new Set(['arxiv','doi','openreview','id',...filterDefinitions(vocabularies,papers,curation).map(field=>field.key)]);
    const reserved=new Set(['q','paper','mode','tab','layout','entity','fields','density']);
    for (const [key,value] of params.entries()) {
      if(reserved.has(key))continue;
      if(allowed.has(componentBase(key))) query.push(key+':'+encodeValue(value));
      else query.push('url_filter:'+encodeValue(key+'='+value));
    }
    return query.filter(Boolean).join(' ');
  }
  function sortGroup(p,sort) {
    if (sort==='title') {
      const title=identity.preferredTitle(p);
      return /^[A-Z]/.test(title.toUpperCase())?title[0].toUpperCase():'#';
    }
    if (sort==='dataset_count') return String(p.datasets?.length||0);
    if (sort==='stars'||sort==='upvotes') {
      const count=sort==='stars'?starCount(p):p.hf_upvotes?.upvotes;
      if (count==null) return 'Unknown';
      return count===0?'0':count<10?'1–9':count<100?'10–99':count<1000?'100–999':'1,000+';
    }
    if (sort==='curation') return 'Curated order';
    return p.published?.slice(0,7)||'Date TBC';
  }
  return {displayFields, presets, validateDisplay, validateSearchPreset, complete, fromParams, sortGroup};
});
