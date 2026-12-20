"""Markdown subset used by the generated documents."""
import html
import re
from html.parser import HTMLParser
from urllib.parse import urlparse

def web_link(url):
    links={'docs/TAXONOMY.md':'taxonomy.html','TAXONOMY.md':'taxonomy.html','docs/TOPIC_REVIEW.md':'topic-review.html','TOPIC_REVIEW.md':'topic-review.html','docs/RESEARCH.md':'research.html','RESEARCH.md':'research.html','CONTRIBUTING.md':'contributing.html',
           'docs/DEPLOYMENT.md':'deployment.html','docs/FRONTEND.md':'frontend.html','FRONTEND.md':'frontend.html','docs/CRAWLER_HANDOFF.md':'crawler.html','CRAWLER_HANDOFF.md':'crawler.html','docs/AGENT_REVIEW_PROMPT.md':'agent-review.html','scripts/prompts/classify.md':'agent-review.html',
           'docs/BENCHMARKS.md':'benchmarks.html','BENCHMARKS.md':'benchmarks.html','DESIGN.md':'design.html','../DESIGN.md':'design.html','site/index.html':'./','data/papers.json':'papers.json','site/papers.bib':'papers.bib','site/papers.csv':'papers.csv','LICENSE':'LICENSE'}
    return links.get(url, url[8:] if url.startswith('../site/') else url[5:] if url.startswith('site/') else url)


class SafeReadmeHTML(HTMLParser):
    """允许 GitHub README 的排版标签，丢弃事件属性和不安全 URL。"""
    allowed={'div','h1','h2','h3','p','b','strong','a','img','br','table','tbody','tr','td','details','summary'}
    attributes={'align','width','height','border','cellspacing','cellpadding','alt','id','valign','colspan'}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts=[]

    def handle_starttag(self,tag,attrs):
        if tag not in self.allowed:return
        safe=[]
        for key,value in attrs:
            if value is None:continue
            if key in {'href','src'} and urllib_scheme_safe(value):safe.append((key,web_link(value)))
            elif key in self.attributes:safe.append((key,value))
        self.parts.append('<'+tag+''.join(f' {k}="{html.escape(v,quote=True)}"' for k,v in safe)+'>')

    def handle_endtag(self,tag):
        if tag in self.allowed and tag not in {'img','br'}:self.parts.append('</'+tag+'>')

    def handle_data(self,data):
        self.parts.append(html.escape(data))


def safe_readme_html(text):
    parser=SafeReadmeHTML();parser.feed(text)
    return ''.join(parser.parts)


def inline_markdown(text):
    """只处理项目文档使用的 Markdown 子集；原始 HTML 默认转义。"""
    pattern=re.compile(r'(`[^`]+`|\[[^\]]+\]\([^)]+\)|\*\*[^*]+\*\*|<br>)')
    output=[];pos=0
    for match in pattern.finditer(text):
        output.append(html.escape(text[pos:match.start()].replace('\\|','|')))
        token=match.group()
        if token.startswith('`'):output.append('<code>'+html.escape(token[1:-1])+'</code>')
        elif token.startswith('**'):output.append('<strong>'+inline_markdown(token[2:-2])+'</strong>')
        elif token=='<br>':output.append('<br>')
        else:
            link=re.match(r'\[([^\]]+)\]\(([^)]+)\)',token)
            label,url=link.groups();url=web_link(url)
            if urllib_scheme_safe(url):output.append(f'<a href="{html.escape(url,quote=True)}">{inline_markdown(label)}</a>')
            else:output.append(html.escape(label))
        pos=match.end()
    output.append(html.escape(text[pos:].replace('\\|','|')))
    return ''.join(output)


def urllib_scheme_safe(url):
    return urlparse(url).scheme in {'','https','http'} and not url.startswith('//')


def markdown_body(content):
    lines=content.splitlines();out=[];i=0
    while i<len(lines):
        line=lines[i]
        if not line.strip():i+=1;continue
        if line.strip()=='---':out.append('<hr>');i+=1;continue
        if re.fullmatch(r'</?details>|<summary>.*</summary>',line.strip()):
            out.append(safe_readme_html(line));i+=1;continue
        block=re.match(r'^<(div|table)\b',line)
        if block:
            raw=[line];i+=1
            while i<len(lines) and f'</{block[1]}>' not in raw[-1]:raw.append(lines[i]);i+=1
            out.append(safe_readme_html('\n'.join(raw)));continue
        if re.fullmatch(r'<a id="[a-z0-9-]+"></a>',line.strip()):
            out.append(safe_readme_html(line));i+=1;continue
        if line.startswith('```'):
            code=[];i+=1
            while i<len(lines) and not lines[i].startswith('```'):code.append(lines[i]);i+=1
            out.append('<pre><code>'+html.escape('\n'.join(code))+'</code></pre>');i+=1;continue
        heading=re.match(r'^(#{1,6}) (.+)',line)
        if heading:
            level=len(heading[1]);out.append(f'<h{level}>'+inline_markdown(heading[2])+f'</h{level}>');i+=1;continue
        if line.startswith('|') and i+1<len(lines) and re.match(r'^\|[\s:|\-]+\|$',lines[i+1]):
            cells=lambda s:re.split(r'(?<!\\)\|',s.strip().strip('|'))
            out.append('<div class="table-scroll" tabindex="0"><table><thead><tr>'+''.join('<th>'+inline_markdown(c.strip())+'</th>' for c in cells(line))+'</tr></thead><tbody>');i+=2
            while i<len(lines) and lines[i].startswith('|'):
                out.append('<tr>'+''.join('<td>'+inline_markdown(c.strip())+'</td>' for c in cells(lines[i]))+'</tr>');i+=1
            out.append('</tbody></table></div>');continue
        if re.match(r'^(?:- |\d+\. )',line):
            ordered=bool(re.match(r'^\d+\.',line));tag='ol' if ordered else 'ul';pattern=r'^\d+\. ' if ordered else r'^- '
            out.append('<'+tag+'>')
            while i<len(lines) and re.match(pattern,lines[i]):out.append('<li>'+inline_markdown(re.sub(pattern,'',lines[i]))+'</li>');i+=1
            out.append('</'+tag+'>');continue
        paragraph=[line];i+=1
        while i<len(lines) and lines[i].strip() and not re.match(r'^(#|\||```|- |\d+\. )',lines[i]):paragraph.append(lines[i]);i+=1
        out.append('<p>'+inline_markdown(' '.join(paragraph))+'</p>')
    return '\n'.join(out)
