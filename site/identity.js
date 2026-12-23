/* Exact work identity shared by the browser and the Node client. */
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.CWM_IDENTITY = api;
})(globalThis, function () {
  'use strict';
  const kinds = ['arxiv', 'doi', 'openreview'];
  const arxiv = /^(\d{4}\.\d{4,5}|[a-z][a-z0-9.-]*\/\d{7})(?:v[1-9]\d*)?$/i;
  const doi = /^10\.\d{4,9}\/[^\s\x00-\x1f\x7f]+$/i;
  const openreview = /^[A-Za-z0-9_-]+$/;
  const slug = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;

  function normalize(value, kind) {
    if (typeof value !== 'string') return null;
    value = value.trim();
    const prefix = value.match(/^(arxiv|doi|openreview):(.*)$/i);
    if (prefix) {
      if (kind && kind !== prefix[1].toLowerCase()) return null;
      kind = prefix[1].toLowerCase();
      value = prefix[2].trim();
    }
    if (/[\s\x00-\x1f]/.test(value)) return null;
    if (/^https?:/i.test(value)) {
      // Read the raw path instead of letting WHATWG URLs normalize DOI dot segments.
      const parsed = value.match(/^(https?):\/\/([a-z0-9.-]+)(?::([0-9]+))?(\/[^?#]*)?(?:\?([^#]*))?(?:#.*)?$/i);
      if (!parsed || value.includes('\\')) return null;
      const [,scheme,rawHost,port,path='/',query=''] = parsed;
      const host = rawHost.toLowerCase();
      if (port && Number(port) !== (scheme.toLowerCase()==='https' ? 443 : 80)) return null;
      if (/%(?![0-9a-f]{2})/i.test(path)) return null;
      try {
        if (path.split('/').some(part=>['.','..'].includes(decodeURIComponent(part)))) return null;
        if (['arxiv.org', 'www.arxiv.org', 'export.arxiv.org'].includes(host) && (!kind || kind === 'arxiv')) {
          const match = decodeURIComponent(path).match(/^\/(?:abs|pdf|html)\/(.+?)\/?$/i);
          if (!match) return null;
          kind = 'arxiv';
          value = match[1].replace(/\.pdf$/i, '');
        } else if (['doi.org', 'dx.doi.org', 'www.doi.org'].includes(host) && (!kind || kind === 'doi')) {
          kind = 'doi';
          value = decodeURIComponent(path.slice(1));
        } else if (['openreview.net', 'www.openreview.net'].includes(host) && (!kind || kind === 'openreview')) {
          if (!['/forum','/pdf','/attachment','/revisions'].includes(path.replace(/\/$/, ''))) return null;
          const ids = new URLSearchParams(query).getAll('id');
          if (ids.length !== 1) return null;
          kind = 'openreview';
          value = ids[0];
        } else return null;
      } catch { return null; }
    }
    if (/[\s\x00-\x1f]/.test(value)) return null;
    const match = value.match(arxiv);
    if ((!kind || kind === 'arxiv') && match) return ['arxiv', match[1].toLowerCase()];
    if ((!kind || kind === 'doi') && doi.test(value)) return ['doi', value.toLowerCase()];
    if (kind === 'openreview' && openreview.test(value)) return ['openreview', value];
    return null;
  }
  function key(value, kind) {
    return normalize(value, kind)?.join(':') || null;
  }
  function url(key) {
    const colon = key.indexOf(':');
    const kind = key.slice(0, colon), value = key.slice(colon + 1);
    const encode = value => encodeURIComponent(value).replace(/[!'()*]/g,c=>'%'+c.charCodeAt(0).toString(16).toUpperCase());
    const encoded = value.split('/').map(encode).join('/');
    if (kind === 'arxiv') return 'https://arxiv.org/abs/' + encoded;
    if (kind === 'doi') {
      const slash = value.indexOf('/');
      if (value.split('/').some(part=>part==='.'||part==='..')) {
        return 'https://doi.org/' + value.slice(0,slash+1) + encode(value.slice(slash+1));
      }
      return 'https://doi.org/' + encoded;
    }
    if (kind === 'openreview') return 'https://openreview.net/forum?id=' + encode(value);
    return '';
  }
  function recordKeys(record = {}) {
    if (!record) return [];
    return kinds.flatMap(kind => [record[kind], ...(record.identifiers?.[kind] || [])]
      .map(value => key(value, kind)).filter(Boolean));
  }
  function paperKeys(paper) {
    return [...new Set([ ...recordKeys({identifiers:paper.identifiers}),
      ...(paper.publications || []).flatMap(recordKeys) ])].sort();
  }
  function index(papers) {
    const byId = new Map(), byExternal = new Map(), duplicateIds = new Set();
    for (const paper of papers) {
      if (byId.has(paper.id)) duplicateIds.add(paper.id);
      byId.set(paper.id, paper);
      for (const identifier of paperKeys(paper)) {
        if (!byExternal.has(identifier)) byExternal.set(identifier, new Set());
        byExternal.get(identifier).add(paper.id);
      }
    }
    return {byId, byExternal, duplicateIds};
  }
  // A bare OpenReview ID is meaningful only if known; its case is preserved.
  function queryKey(value, getCatalog, allowInternal = true) {
    const explicit = value.match(/^id:(.+)$/i);
    if (explicit) return slug.test(explicit[1].toLowerCase()) ? 'id:' + explicit[1].toLowerCase() : null;
    const external = key(value);
    if (external) return external;
    if (!openreview.test(value)) return null;
    const catalog = getCatalog();
    if (allowInternal && catalog.byId.has(value.toLowerCase())) return 'id:' + value.toLowerCase();
    const candidate = 'openreview:' + value;
    return catalog.byExternal.has(candidate) ? candidate : null;
  }
  function targets(identifier, catalog) {
    if (identifier.startsWith('id:')) {
      const id = identifier.slice(3);
      return new Set(catalog.byId.has(id) && !catalog.duplicateIds.has(id) ? [id] : []);
    }
    return catalog.byExternal.get(identifier) || new Set();
  }
  function resolve(reference, catalog) {
    const ids = new Set(recordKeys(reference).flatMap(identifier => [...targets(identifier, catalog)]));
    const conflict = ids.size > 1 || [...ids].some(id=>catalog.duplicateIds.has(id));
    return {target: ids.size === 1 && !conflict ? catalog.byId.get([...ids][0]) : null, conflict};
  }

  function preferredPublication(paper) {
    return paper.publications?.[0];
  }
  function preferredTitle(paper) { return preferredPublication(paper)?.title || paper.title; }
  function preferredAuthors(paper) { return preferredPublication(paper)?.authors || paper.authors; }
  function resourceUrl(paper, id) {
    return id ? paper?.resources?.find(resource => resource.id === id)?.url : undefined;
  }
  function publicationUrl(record, paper) {
    if (!record) return '';
    const keys = recordKeys(record);
    const identifier = ['doi','openreview','arxiv'].map(kind => keys.find(key => key.startsWith(kind + ':'))).find(Boolean);
    return identifier ? url(identifier) : record.source || resourceUrl(paper, record.resource) || '';
  }
  function primaryUrl(paper) {
    return publicationUrl(preferredPublication(paper), paper) ||
      paper.resources?.find(resource => resource.kind === 'paper')?.url || paper.verification.source;
  }
  return {kinds, normalize, key, url, recordKeys, paperKeys, index, queryKey, targets, resolve,
    preferredPublication, preferredTitle, preferredAuthors, resourceUrl, publicationUrl, primaryUrl};
});
