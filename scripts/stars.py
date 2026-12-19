"""Enrich a generated catalog with a single GitHub GraphQL request."""

import json
import re
import sys
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


def repositories(paper):
    urls = [r['url'] for r in paper['resources']]
    urls.extend(d['url'] for d in paper.get('datasets', []) if d.get('url'))
    result = set()
    for url in urls:
        parsed = urlsplit(url)
        parts = parsed.path.strip('/').split('/')
        if parsed.hostname == 'github.com' and len(parts) >= 2:
            owner, name = parts[:2]
            name = name.removesuffix('.git')
            if re.fullmatch(r'[A-Za-z0-9-]+', owner) and re.fullmatch(r'[A-Za-z0-9_.-]+', name):
                result.add((owner.lower(), name.lower()))
    return sorted(result)


def fetch_stars(papers, token):
    repos = sorted({repo for paper in papers for repo in repositories(paper)})
    if not token or not repos:
        return {}
    aliases = [f'r{i}' for i in range(len(repos))]
    fields = [f'{alias}:repository(owner:{json.dumps(owner)},name:{json.dumps(name)})'
              '{nameWithOwner url stargazerCount isPrivate}' for alias, (owner, name) in zip(aliases, repos)]
    request = Request('https://api.github.com/graphql',
                      data=json.dumps({'query':'query { '+' '.join(fields)+' }'}).encode(),
                      headers={'Authorization':'Bearer '+token, 'Content-Type':'application/json',
                               'User-Agent':'AwesomeCodeWorldModel/1.0'})
    try:
        with urlopen(request, timeout=35) as response:
            data = json.load(response).get('data') or {}
    except (OSError, ValueError) as exc:
        print(f'GitHub stars unavailable: {exc}', file=sys.stderr)
        return {}
    result = {}
    for alias, repo in zip(aliases, repos):
        row = data.get(alias)
        if row is not None and not row['isPrivate']:
            result[repo] = {'repository':row['nameWithOwner'], 'url':row['url'], 'stars':row['stargazerCount']}
    print(f'GitHub stars: {len(result)}/{len(repos)} repositories resolved.', file=sys.stderr)
    return result


def enrich_stars(catalog, token):
    counts = fetch_stars(catalog['papers'], token)
    papers = []
    for paper in catalog['papers']:
        matches = [counts[repo] for repo in repositories(paper) if repo in counts]
        # Keep unknown counts absent and retain all distinct repositories for details.
        by_repo = {row['repository'].casefold():row for row in matches}
        papers.append({**paper, 'github_stars':sorted(by_repo.values(), key=lambda r: (-r['stars'], r['repository']))}
                      if by_repo else paper)
    return {**catalog, 'papers':papers}
