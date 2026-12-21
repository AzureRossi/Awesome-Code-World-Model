"""Markdown subset used by the generated documents."""
import html
import posixpath
import re
from functools import partial
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

# The public page names are independent of repository Markdown filenames.
DOCUMENT_SOURCES = {
    'taxonomy': 'docs/taxonomy.md',
    'data-guide': 'docs/data-guide.md',
    'contributing': 'CONTRIBUTING.md',
    'agent-review': 'scripts/prompts/classify.md',
    'readme': 'README.md',
    'benchmarks': 'docs/benchmarks.md',
}
PUBLISHED_LINKS = {
    **{source: name + '.html' for name, source in DOCUMENT_SOURCES.items()},
    'data/vocabularies.yaml': 'vocabularies.json',
    'data/taxonomy': 'curation.json',
    'schema/paper.schema.yaml': 'schema.json',
    'data/news.yaml': 'news.json',
    'LICENSE': 'LICENSE',
}
ROOT = Path(__file__).resolve().parents[1]


def web_link(url, source='README.md', repository=''):
    """Translate a repository-relative link for the flat generated website."""
    parsed = urlparse(url)
    if repository and parsed.scheme == 'https':
        owner, name = repository.split('/')
        prefix = f'/{name}/'
        if parsed.netloc == owner.lower()+'.github.io' and parsed.path.startswith(prefix):
            relative = parsed.path.removeprefix(prefix) or 'index.html'
            if '..' not in relative.split('/'):
                return relative + ('?' + parsed.query if parsed.query else '') + ('#' + parsed.fragment if parsed.fragment else '')
    if parsed.scheme or parsed.netloc or not parsed.path:
        return url
    path = posixpath.normpath(posixpath.join(posixpath.dirname(source), parsed.path))
    if path in PUBLISHED_LINKS:
        target = PUBLISHED_LINKS[path]
    elif path.startswith('site/'):
        target = path.removeprefix('site/')
    elif repository and not path.startswith(('../', '/')) and (ROOT / path).exists():
        # Source files and skills are maintained on GitHub, not copied to Pages.
        kind = 'tree' if (ROOT / path).is_dir() else 'blob'
        target = f'https://github.com/{repository}/{kind}/main/{path}'
    else:
        return url
    return target + ('?' + parsed.query if parsed.query else '') + ('#' + parsed.fragment if parsed.fragment else '')


class SafeReadmeHTML(HTMLParser):
    """Allow GitHub README formatting while removing event attributes and unsafe URLs."""
    allowed={'div','h1','h2','h3','p','b','strong','a','img','br','table','tbody','tr','td','details','summary'}
    attributes={'align','width','height','border','cellspacing','cellpadding','alt','id','valign','colspan'}

    def __init__(self, link=web_link):
        self.link=link
        super().__init__(convert_charrefs=True)
        self.parts=[]

    def handle_starttag(self,tag,attrs):
        if tag not in self.allowed:return
        safe=[]
        for key,value in attrs:
            if value is None:continue
            if key in {'href','src'} and urllib_scheme_safe(value):safe.append((key,self.link(value)))
            elif key in self.attributes:safe.append((key,value))
        self.parts.append('<'+tag+''.join(f' {k}="{html.escape(v,quote=True)}"' for k,v in safe)+'>')

    def handle_endtag(self,tag):
        if tag in self.allowed and tag not in {'img','br'}:self.parts.append('</'+tag+'>')

    def handle_data(self,data):
        self.parts.append(html.escape(data))


def safe_readme_html(text, link=web_link):
    parser=SafeReadmeHTML(link);parser.feed(text)
    return ''.join(parser.parts)


def inline_markdown(text, link=web_link):
    """Render the Markdown subset used by project documents; escape raw HTML by default."""
    pattern=re.compile(r'(`[^`]+`|\[[^\]]+\]\([^)]+\)|\*\*[^*]+\*\*|<br>)')
    output=[];pos=0
    for match in pattern.finditer(text):
        output.append(html.escape(text[pos:match.start()].replace('\\|','|')))
        token=match.group()
        if token.startswith('`'):output.append('<code>'+html.escape(token[1:-1])+'</code>')
        elif token.startswith('**'):output.append('<strong>'+inline_markdown(token[2:-2], link)+'</strong>')
        elif token=='<br>':output.append('<br>')
        else:
            match_link=re.match(r'\[([^\]]+)\]\(([^)]+)\)',token)
            label,url=match_link.groups();url=link(url)
            if urllib_scheme_safe(url):output.append(f'<a href="{html.escape(url,quote=True)}">{inline_markdown(label, link)}</a>')
            else:output.append(html.escape(label))
        pos=match.end()
    output.append(html.escape(text[pos:].replace('\\|','|')))
    return ''.join(output)


def urllib_scheme_safe(url):
    return urlparse(url).scheme in {'','https','http'} and not url.startswith('//')


def markdown_body(content, source='README.md', repository=''):
    link = partial(web_link, source=source, repository=repository)
    inline = partial(inline_markdown, link=link)
    safe_html = partial(safe_readme_html, link=link)
    lines=content.splitlines();out=[];i=0
    while i<len(lines):
        line=lines[i]
        if not line.strip():i+=1;continue
        if line.strip()=='---':out.append('<hr>');i+=1;continue
        if re.fullmatch(r'</?details>|<summary>.*</summary>',line.strip()):
            out.append(safe_html(line));i+=1;continue
        block=re.match(r'^<(div|table)\b',line)
        if block:
            raw=[line];i+=1
            while i<len(lines) and f'</{block[1]}>' not in raw[-1]:raw.append(lines[i]);i+=1
            out.append(safe_html('\n'.join(raw)));continue
        if re.fullmatch(r'<a id="[a-z0-9_-]+"></a>',line.strip()):
            out.append(safe_html(line));i+=1;continue
        if line.startswith('```'):
            code=[];i+=1
            while i<len(lines) and not lines[i].startswith('```'):code.append(lines[i]);i+=1
            out.append('<pre><code>'+html.escape('\n'.join(code))+'</code></pre>');i+=1;continue
        heading=re.match(r'^(#{1,6}) (.+)',line)
        if heading:
            level=len(heading[1]);out.append(f'<h{level}>'+inline(heading[2])+f'</h{level}>');i+=1;continue
        if line.startswith('|') and i+1<len(lines) and re.match(r'^\|[\s:|\-]+\|$',lines[i+1]):
            cells=lambda s:re.split(r'(?<!\\)\|',s.strip().strip('|'))
            out.append('<div class="table-scroll" tabindex="0"><table><thead><tr>'+''.join('<th>'+inline(c.strip())+'</th>' for c in cells(line))+'</tr></thead><tbody>');i+=2
            while i<len(lines) and lines[i].startswith('|'):
                row = [c.strip() for c in cells(lines[i])]
                # Only generated protocol rows have a trusted anchor prefix.
                # All data in these cells remains escaped by inline_markdown.
                anchor = ''
                if source == DOCUMENT_SOURCES['benchmarks'] and row:
                    match = re.match(r'^<a id="benchmark-[a-z0-9_-]+--[a-z0-9_-]+"></a>', row[0])
                    if match:
                        anchor = match.group()
                        row[0] = row[0][match.end():]
                rendered = [inline(cell) for cell in row]
                if rendered:
                    rendered[0] = anchor + rendered[0]
                out.append('<tr>'+''.join('<td>'+cell+'</td>' for cell in rendered)+'</tr>');i+=1
            out.append('</tbody></table></div>');continue
        if re.match(r'^(?:- |\d+\. )',line):
            ordered=bool(re.match(r'^\d+\.',line));tag='ol' if ordered else 'ul';pattern=r'^\d+\. ' if ordered else r'^- '
            out.append('<'+tag+'>')
            while i<len(lines) and re.match(pattern,lines[i]):out.append('<li>'+inline(re.sub(pattern,'',lines[i]))+'</li>');i+=1
            out.append('</'+tag+'>');continue
        paragraph=[line];i+=1
        while i<len(lines) and lines[i].strip() and not re.match(r'^(#|\||```|- |\d+\. )',lines[i]):paragraph.append(lines[i]);i+=1
        out.append('<p>'+inline(' '.join(paragraph))+'</p>')
    return '\n'.join(out)
