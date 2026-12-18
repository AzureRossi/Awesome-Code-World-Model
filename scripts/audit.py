"""Check indexed external link status and identify overdue code-resource reviews."""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from catalog import ROOT, load_catalog


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def check_url(url):
    opener = build_opener(NoRedirect())
    headers = {'User-Agent': 'AwesomeCodeWorldModel/1.0', 'Range': 'bytes=0-1023'}
    for method in ('HEAD', 'GET'):
        try:
            with opener.open(Request(url, headers=headers, method=method), timeout=15) as response:
                return response.status
        except HTTPError as error:
            # Some public hosts reject HEAD while serving GET.
            if method == 'HEAD' and error.code in (403, 405, 501):
                continue
            return error.code
        except (TimeoutError, URLError, OSError) as error:
            return 'timeout' if 'timed out' in str(error).lower() or isinstance(error, TimeoutError) else 'unreachable'


def audit(papers, today=None, workers=8):
    today = today or date.today()
    urls = {}
    overdue = []
    for paper in papers:
        links = {r[key] for r in paper['resources'] for key in ('url','provenance')}
        links.add(paper['verification']['source'])
        links.update(b['source'] for b in paper['benchmarks'])
        links.update(d['url'] for d in paper.get('datasets', []) if d['url'])
        links.update(b['url'] for b in paper.get('publication', {}).get('badges', []))
        for url in links:
            urls.setdefault(url, []).append(paper['id'])
        if not any(r['kind']=='code' for r in paper['resources']) and date.fromisoformat(paper['resources_checked']) < today-timedelta(days=60):
            overdue.append({'id':paper['id'],'title':paper['title'],'checked':paper['resources_checked'],
                            'source':paper['verification']['source']})
    ordered = sorted(urls)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        statuses = list(pool.map(check_url, ordered))
    return {'links':[{'url':url,'status':status,'papers':urls[url]} for url,status in zip(ordered,statuses)],
            'overdue_code':overdue}


def markdown(report):
    lines = ['# Link audit', '', '| Status | URL | Papers |', '| --- | --- | --- |']
    lines.extend(f"| {r['status']} | {r['url']} | {', '.join(r['papers'])} |" for r in report['links'])
    lines.extend(['', '## Code links due for recheck', ''])
    lines.extend(f"- [{p['title']}]({p['source']}) — {p['checked']}" for p in report['overdue_code'])
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--format', choices=('json','markdown'), default='markdown')
    args = parser.parse_args()
    report = audit(load_catalog(ROOT)[0]['papers'])
    print(json.dumps(report,ensure_ascii=False,indent=2) if args.format=='json' else markdown(report))


if __name__ == '__main__':
    main()
