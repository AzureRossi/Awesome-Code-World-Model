import { $, esc } from './dom.js';
export function inlineMarkdown(text) {
  // Match the source once so markup never rewrites code or link targets.
  return esc(text || '').replace(
    /`([^`]+)`|\[([^\]]+)\]\(([^)\s]+)\)|\*\*([^*]+)\*\*|\*([^*\s][^*]*)\*/g,
    (_, code, label, target, bold, italic) => {
      if (code) return '<code>' + code + '</code>';
      if (bold) return '<strong>' + bold + '</strong>';
      if (italic) return '<em>' + italic + '</em>';
      const paper = target.match(/^paper:([a-z0-9-]+)$/);
      if (paper) return `<a href="index.html?paper=${paper[1]}" data-detail="${paper[1]}">${label}</a>`;
      return /^(https?:\/\/|(?:[\w./?=-]|&amp;)+$)/.test(target)
        ? `<a href="${target}"${/^https?:/.test(target) ? ' target="_blank" rel="noopener noreferrer"' : ''}>${label}</a>`
        : label;
    },
  );
}
export function renderNews(news, byId, renderer) {
  const newsKinds = {
    paper: ['Paper', 'paper'],
    code: ['Code', 'code'],
    weights: ['Weights', 'weights'],
    data: ['Dataset', 'data'],
    benchmark: ['Benchmark', 'benchmark'],
    feature: ['Feature', 'spark'],
    announcement: ['Announcement', 'megaphone'],
  };
  const newsLinkKinds = {
    arxiv: ['paper', 'arXiv'],
    code: ['code', 'Code'],
    project: ['project', 'Project'],
    data: ['data', 'Data'],
    weights: ['weights', 'Weights'],
    hf: ['hf', 'HF paper'],
    blog: ['link', 'Blog'],
    video: ['link', 'Video'],
    docs: ['link', 'Docs'],
  };
  function newsBadges(entry, renderer) {
    return (entry.links || [])
      .map((row) => {
        if (row.paper) {
          const p = byId.get(row.paper);
          return p
            ? `<a class="icon-link" href="index.html?paper=${esc(p.id)}" data-detail="${esc(p.id)}">${renderer.icon('paper')}<span>${esc(p.short_title)}</span></a>`
            : '';
        }
        const [glyph, label] = Object.hasOwn(newsLinkKinds, row.kind) ? newsLinkKinds[row.kind] : ['link', row.kind];
        const github = row.kind === 'code' && /^https:\/\/github\.com\//.test(row.url);
        return `<a class="icon-link" data-resource="${esc(row.kind === 'arxiv' ? 'paper' : row.kind)}" href="${esc(row.url)}" target="_blank" rel="noopener noreferrer">${renderer.icon(github ? 'github' : glyph)}<span>${esc(row.label || (github ? 'GitHub' : label))}</span></a>`;
      })
      .join('');
  }

  const entries = news;
  if (!entries.length) {
    $('#news').hidden = true;
    return;
  }

  const row = (n) => {
    const kind = Object.hasOwn(newsKinds, n.kind) ? n.kind : 'feature';
    const [label, icon] = newsKinds[kind];
    return `<li data-news-kind="${esc(kind)}"><time>${esc(n.date)}</time>
        <span class="news-kind">${renderer.icon(icon)}${esc(label)}</span>
        <span class="news-text">${inlineMarkdown(n.body)}</span>
        ${n.links?.length ? `<span class="icon-links">${newsBadges(n, renderer)}</span>` : ''}</li>`;
  };
  $('#news').innerHTML = `<header><h2>News</h2></header><ol class="news-log">${entries.map(row).join('')}</ol>`;
  $('#news').hidden = false;
}
