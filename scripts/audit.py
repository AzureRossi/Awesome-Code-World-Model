"""Check indexed external link status and identify overdue code-resource reviews."""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from catalog import ROOT, load_catalog, validate_catalog
from identifiers import publication_links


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


def evidence_urls(value):
    """Include provenance and evidence sources throughout associated research facts."""
    if isinstance(value, dict):
        for key, child in value.items():
            if key in ('source', 'provenance') and isinstance(child, str):
                yield child
            else:
                yield from evidence_urls(child)
    elif isinstance(value, list):
        for child in value:
            yield from evidence_urls(child)


def audit(papers, today=None, workers=8):
    today = today or date.today()
    urls = {}
    overdue = []
    unchecked = []
    skipped_drafts = []
    for paper in papers:
        if paper['verification']['status'] == 'draft':
            skipped_drafts.append(paper['id'])
            continue
        links = {r['url'] for r in paper.get('resources', [])}
        links.update(publication_links(paper))
        links.update(evidence_urls(paper))
        for url in links:
            urls.setdefault(url, []).append(paper['id'])
        if not any(r['kind']=='code' for r in paper.get('resources', [])):
            candidate = {'id': paper['id'], 'title': paper['title'], 'source': paper['verification']['source']}
            checked = paper.get('resources_checked')
            if not checked:
                unchecked.append(candidate)
            elif date.fromisoformat(checked) < today-timedelta(days=60):
                overdue.append({**candidate, 'checked': checked})
    ordered = sorted(urls)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        statuses = list(pool.map(check_url, ordered))
    return {'links':[{'url':url,'status':status,'papers':urls[url]} for url,status in zip(ordered,statuses)],
            'overdue_code':overdue, 'unchecked_code':unchecked, 'paper_count': len(papers) - len(skipped_drafts),
            'skipped_drafts': skipped_drafts}


def markdown(report):
    lines = ['# Link audit', '', f"Reviewed catalog works: {report['paper_count']}."]
    if report['skipped_drafts']:
        lines.append('Unreviewed drafts skipped: ' + ', '.join(report['skipped_drafts']))
    lines.extend(['', '| Status | URL | Papers |', '| --- | --- | --- |'])
    lines.extend(f"| {r['status']} | {r['url']} | {', '.join(r['papers'])} |" for r in report['links'])
    lines.extend(['', '## Code links due for recheck', ''])
    lines.extend(f"- [{p['title']}]({p['source']}) — {p['checked']}" for p in report['overdue_code'])
    lines.extend(['', '## Works with code resources not yet checked', ''])
    lines.extend(f"- [{p['title']}]({p['source']})" for p in report['unchecked_code'])
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--format', choices=('json','markdown'), default='markdown')
    args = parser.parse_args()
    catalog, taxonomy = load_catalog(ROOT)
    errors = validate_catalog(catalog, taxonomy, allow_draft=True)
    if errors:
        parser.error(f'Invalid catalog: {errors[0].file}: {errors[0].field}: {errors[0].message}')
    report = audit(catalog['papers'])
    print(json.dumps(report,ensure_ascii=False,indent=2) if args.format=='json' else markdown(report))


if __name__ == '__main__':
    main()
