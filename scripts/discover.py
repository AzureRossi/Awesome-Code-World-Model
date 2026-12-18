#!/usr/bin/env python3
"""本地论文发现：分页检索、去重和候选报告。"""
import argparse
import hashlib
import json
import os
import re
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

from catalog import load_catalog

ROOT=Path(__file__).resolve().parents[1]
NS={'a':'http://www.w3.org/2005/Atom','o':'http://a9.com/-/spec/opensearch/1.1/'}
USER_AGENT='AwesomeCodeWorldModel/0.1 (research metadata discovery)'


def normalized_title(title):
    return re.sub(r'[^\w]+','',unicodedata.normalize('NFKC',title).casefold())


def canonical_arxiv(value):
    value = value.strip()
    parsed = urllib.parse.urlsplit(value)
    if parsed.scheme in ('http', 'https'):
        if parsed.hostname not in ('arxiv.org', 'www.arxiv.org', 'export.arxiv.org'):
            return None
        match = re.fullmatch(r'/(?:abs|pdf|html)/([^/]+)/?', parsed.path)
        if not match:
            return None
        value = match.group(1).removesuffix('.pdf')
    else:
        value = re.sub(r'^arxiv:', '', value, flags=re.I)
    match = re.fullmatch(r'(\d{4}\.\d{4,5})(?:v\d+)?', value)
    return match.group(1) if match else None


def parse_atom(data):
    root=ET.fromstring(data)
    result=[]
    for e in root.findall('a:entry',NS):
        link=e.findtext('a:id',default='',namespaces=NS)
        arxiv=canonical_arxiv(link)
        if not arxiv:
            raise ValueError('arXiv 返回错误条目或不支持的 ID: '+link[:150])
        title=' '.join(e.findtext('a:title',default='',namespaces=NS).split())
        published=e.findtext('a:published',default='',namespaces=NS)
        if not title or not published:
            raise ValueError('arXiv 条目缺少标题或首次提交日期')
        result.append({'id':'arxiv-'+arxiv,'arxiv':arxiv,'title':title,
            'authors':[a.findtext('a:name',default='',namespaces=NS) for a in e.findall('a:author',NS)],
            'published':published[:10], 'updated':e.findtext('a:updated',default='',namespaces=NS)[:10],
            'abstract':' '.join(e.findtext('a:summary',default='',namespaces=NS).split()),
            'url':'https://arxiv.org/abs/'+arxiv,'source_type':'arxiv'})
    return result,int(root.findtext('o:totalResults',default=str(len(result)),namespaces=NS))


def suggest(item):
    text=(item['title']+' '+item.get('abstract','')).casefold()
    rules=[
        ('a_software',['software engineering','python execution','docker-free','execution trace']),
        ('u_real2sim',['video-to-simulation','system identification','real2sim','real-to-sim','digital twin']),
        ('u_inverse',['reconstruct','inverse graphics','video-to-code','image-to-code']),
        ('g_supervision',['privileged','distillation','synthetic supervision','verifiable reward']),
        ('g_previs',['previs','previsualization','code-to-video','blockout']),
        ('g_memory',['revisit','appearance memory','appearance persistence']),
        ('g_game',['game generation','game creation','playtest']),
        ('u_verification',['verification','benchmark','evaluation','obligation']),
        ('u_reasoning',['physical reasoning','solver generation','abductive']),
        ('u_planning',['planning','monte carlo','model-predictive','transition function']),
        ('g_learning',['curriculum','agent learning','evolving agents','train agents']),
        ('g_rendering',['renderer','rendering','proxy video','diffusion']),
        ('g_hybrid',['persistent','gameplay','programmable','playable']),
        ('g_simulation',['simulation','physics engine','physical world']),
        ('g_scene',['3d scene','scene program','3d code','asset'])]
    matches=[(category,[term for term in terms if term in text]) for category,terms in rules]
    hits=[(category,terms) for category,terms in matches if terms]
    relevant=[term for term in ['code world','executable world','world program','coding agent','program synthesis','code generation','generative render'] if term in text]
    return {'category':hits[0][0] if hits else None,'confidence':'low',
        'matched_terms':sorted(set(relevant+[term for _,terms in hits for term in terms])),
        'relevance_score':len(relevant)*3+sum(len(terms) for _,terms in hits),
        'note':'规则只用于排序；主分类必须阅读来源后确认。生成代码不一定属于生成主线。'}


def merge_candidates(existing, incoming, curated, today):
    known_arxiv={p['arxiv'] for p in curated if p.get('arxiv')}
    known_titles={normalized_title(p['title']) for p in curated}
    known_urls={r['url'].rstrip('/').casefold() for p in curated for r in p.get('resources',[])}
    result=[dict(p) for p in existing]
    by_arxiv={p['arxiv']:p for p in result if p.get('arxiv')}
    by_title={normalized_title(p['title']):p for p in result}
    by_url={p['url'].rstrip('/').casefold():p for p in result}
    counts={'new':0,'updated':0,'already_curated':0,'duplicates':0}
    for item in incoming:
        aid=item.get('arxiv');title=normalized_title(item['title']);url=item['url'].rstrip('/').casefold()
        if aid and aid in known_arxiv or title in known_titles or url in known_urls:
            counts['already_curated']+=1
            continue
        old=by_arxiv.get(aid) if aid else None
        old=old or by_title.get(title) or by_url.get(url)
        if old:
            if old.get('source_type')=='arxiv' and item.get('source_type')=='github':
                # 同名项目只能补充关联资源，不能覆盖论文身份、日期或摘要。
                old['related_urls']=sorted(set(old.get('related_urls',[])+[item['url']]))
                by_url[url]=old
                counts['duplicates']+=1
                continue
            # 保留人工决定与首次发现时间；只有新元数据才更新。
            changed=any(old.get(k)!=item.get(k) for k in ['title','abstract','updated'])
            if changed and item.get('updated','')>=old.get('updated',''):
                preserved={k:v for k,v in old.items() if k in {'id','status','decision_reason','discovered_at','reviewed_at'}}
                old.update(item);old.update(preserved);old['suggestion']=suggest(item)
                counts['updated']+=1
            else:counts['duplicates']+=1
            if aid:by_arxiv[aid]=old
            by_title[title]=old;by_url[url]=old
            continue
        candidate={**item,'status':'pending','discovered_at':today,'suggestion':suggest(item)}
        result.append(candidate)
        if aid:by_arxiv[aid]=candidate
        by_title[title]=candidate;by_url[url]=candidate;counts['new']+=1
    result.sort(key=lambda p:(p['discovered_at'],p['id']),reverse=True)
    return result,counts


def fetch(url, retries=3, opener=urllib.request.urlopen, sleep=time.sleep):
    headers={'User-Agent':USER_AGENT,'Accept':'application/atom+xml, application/json'}
    if urllib.parse.urlparse(url).hostname=='api.github.com' and os.environ.get('GITHUB_TOKEN'):
        headers['Authorization']='Bearer '+os.environ['GITHUB_TOKEN']
    for attempt in range(retries):
        try:
            with opener(urllib.request.Request(url,headers=headers),timeout=40) as response:
                return response.read()
        except (urllib.error.URLError,TimeoutError,OSError) as error:
            if attempt==retries-1:raise
            if isinstance(error,urllib.error.HTTPError) and error.code not in {403,429,500,502,503,504}:raise
            sleep(min(30,3*2**attempt))


def atomic_json(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')
    tmp.replace(path)


def arxiv_pages(query, page_size):
    rows = []
    total = None
    while total is None or len(rows) < total:
        if rows:
            time.sleep(3.1)
        url = 'https://export.arxiv.org/api/query?' + urllib.parse.urlencode({
            'search_query':query, 'start':len(rows), 'max_results':page_size,
            'sortBy':'submittedDate', 'sortOrder':'descending'})
        page, total = parse_atom(fetch(url))
        if not page:
            break
        rows.extend(page)
    return rows, total


def github_pages(query):
    rows = []
    total = None
    incomplete = False
    for page in range(1, 11):  # Search API exposes at most 1000 results.
        url = 'https://api.github.com/search/repositories?' + urllib.parse.urlencode({
            'q':query, 'per_page':100, 'page':page, 'sort':'updated'})
        result = json.loads(fetch(url))
        total = result['total_count']
        incomplete |= result.get('incomplete_results', False)
        for r in result['items']:
            rows.append({'id':'github-'+hashlib.sha256(r['full_name'].casefold().encode()).hexdigest()[:16],
                         'arxiv':None,'title':r['name'].replace('-',' '),'authors':[],'published':None,
                         'updated':r['pushed_at'][:10],'abstract':r.get('description') or '',
                         'url':r['html_url'],'source_type':'github','repository_created':r['created_at'][:10]})
        if not result['items'] or len(rows) >= min(total, 1000):
            break
    return rows, total, incomplete


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--days', type=int)
    parser.add_argument('--fixture', type=Path, help='Offline arXiv Atom fixture')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--skip-github', action='store_true')
    args = parser.parse_args()
    config = json.loads((ROOT/'data/discovery.json').read_text())
    now = datetime.now(timezone.utc)
    days = args.days if args.days is not None else config['lookback_days']
    if days < 1:
        parser.error('--days must be positive')
    since = now - timedelta(days=days)
    incoming, sources = [], []

    def collect(source, query, operation):
        try:
            result = operation()
            rows, total = result[:2]
            incoming.extend(rows)
            sources.append({'source':source,'query':query,'ok':True,'returned':len(rows),
                            'total':total,'truncated':total>len(rows) or (len(result)>2 and result[2])})
        except (OSError, ValueError, ET.ParseError, KeyError) as error:
            sources.append({'source':source,'query':query,'ok':False,'error':str(error)})

    if args.fixture:
        collect('fixture', str(args.fixture), lambda:parse_atom(args.fixture.read_bytes()))
    else:
        for i, query in enumerate(config['arxiv_queries']):
            if i:
                time.sleep(3.1)
            full = f'({query}) AND submittedDate:[{since:%Y%m%d}0000 TO {now:%Y%m%d}2359]'
            collect('arxiv',full,lambda:arxiv_pages(full,config['max_results_per_query']))
        if not args.skip_github:
            for query in config['github_queries']:
                full = query+f' created:>={since:%Y-%m-%d}'
                collect('github',full,lambda:github_pages(full))
    succeeded = sum(s['ok'] for s in sources)
    curated = load_catalog(ROOT)[0]['papers']
    candidates, counts = merge_candidates([], incoming, curated, now.date().isoformat())
    report = {'run_at':now.isoformat(),'status':'ok' if succeeded==len(sources) else 'partial' if succeeded else 'failed',
              'sources':sources,'counts':counts,'candidates':candidates}
    if args.output:
        atomic_json(args.output, report)
    else:
        print(json.dumps(report,ensure_ascii=False,indent=2))
    return 0 if succeeded else 1


if __name__ == '__main__':
    raise SystemExit(main())
