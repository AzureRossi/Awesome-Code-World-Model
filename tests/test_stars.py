import io
import json
from unittest.mock import Mock

import stars


def test_batch_request_deduplicates_and_preserves_unknown(monkeypatch):
    papers = [
        {'id':'a', 'resources':[{'url':'https://github.com/Owner/Repo/tree/main'}, {'url':'https://github.com/owner/repo'}]},
        {'id':'b', 'resources':[{'url':'https://github.com/owner/other'}]},
        {'id':'c', 'resources':[{'url':'https://example.org/code'}]},
    ]
    response={'data':{'r0':None,'r1':{'nameWithOwner':'Owner/Repo','url':'https://github.com/Owner/Repo','stargazerCount':0}}}
    opener=Mock(return_value=io.BytesIO(json.dumps(response).encode()))
    monkeypatch.setattr(stars,'urlopen',opener)
    catalog={'papers':papers}
    enriched=stars.enrich_stars(catalog,'test')
    assert opener.call_count==1
    request=opener.call_args.args[0]
    query=json.loads(request.data)['query']
    assert query.count('repository(')==2
    assert enriched['papers'][0]['github_stars']==[{'repository':'Owner/Repo','url':'https://github.com/Owner/Repo','stars':0}]
    assert 'github_stars' not in enriched['papers'][1]
    assert 'github_stars' not in enriched['papers'][2]
    assert 'github_stars' not in papers[0]


def test_missing_token_never_requests(monkeypatch):
    opener=Mock()
    monkeypatch.setattr(stars,'urlopen',opener)
    assert not stars.fetch_stars([{'resources':[{'url':'https://github.com/owner/repo'}]}],None)
    opener.assert_not_called()
