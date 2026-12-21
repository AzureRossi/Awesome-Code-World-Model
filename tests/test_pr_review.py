"""Offline security and review-publisher regressions for the trusted PR flow."""

import base64
import copy
import hashlib
import json
from pathlib import Path
from unittest.mock import Mock

import pytest

import pr_context as context
import pr_review as review
from format_papers import format_paper
from research_review import CATEGORIES, ReviewSettings

BASE = 'a'*40
HEAD = 'b'*40
REPOSITORY = 'owner/library'
FORK = 'contributor/library'
PAPER = 'fixture-auto-review'
PATH = f'data/papers/{PAPER}.yaml'


def draft_record():
    return {'id':PAPER,'title':'Synthetic Review Fixture','short_title':'Fixture','authors':['Test Author'],
            'publications':[{'type':'preprint','arxiv':'2610.99999','date':'2026-10-20'}],
            'published':'2026-10-20','date_basis':'arxiv_first_submission','added':'2026-12-19',
            'verification':{'status':'draft','basis':'primary_abstract','source':'https://arxiv.org/abs/2610.99999','checked':'2026-12-19'}}


class FakeGitHub:
    repository = REPOSITORY
    def __init__(self, content=None):
        self.content = content if content is not None else format_paper(draft_record()).encode()
        self.sha = hashlib.sha1(f'blob {len(self.content)}\0'.encode()+self.content).hexdigest()
        self.files = [{'filename':PATH,'status':'added','sha':self.sha}]
        self.pr = {'number':7,'state':'open','draft':True,'user':{'login':'contributor','id':55,'type':'User'},
                   'head':{'sha':HEAD,'ref':'submission','repo':{'full_name':FORK}},
                   'base':{'sha':BASE,'ref':'main','repo':{'full_name':REPOSITORY}}}
        self.entries = {'c'*40:[{'path':'data','type':'tree','mode':'040000','sha':'d'*40}],
                        'd'*40:[{'path':'papers','type':'tree','mode':'040000','sha':'e'*40}],
                        'e'*40:[{'path':PAPER+'.yaml','type':'blob','mode':'100644','sha':self.sha,'size':len(self.content)}]}
        self.rows = []
        self.requests = []
        self.writes = []

    def repo(self, suffix='', repository=None):
        return '/repos/' + (repository or self.repository) + suffix

    def pull(self, number):
        assert number == 7
        return {**copy.deepcopy(self.pr),'changed_files':len(self.files)}

    def repository_info(self):
        return {'default_branch':'main','owner':{'login':'owner','type':'User'}}

    def permission(self, login):
        return 'write' if login in ('owner','maintainer') else 'read'

    def get(self, path, params=None, allow_404=False):
        self.requests.append(path)
        if path.startswith('/users/'):
            return {'login':path.split('/')[-1],'type':'User'}
        if '/git/commits/' in path:
            return {'sha':HEAD,'tree':{'sha':'c'*40}}
        if '/git/trees/' in path:
            sha=path.split('/')[-1]
            return {'sha':sha,'tree':self.entries[sha],'truncated':False}
        if '/git/blobs/' in path:
            return {'sha':self.sha,'size':len(self.content),'encoding':'base64','content':base64.b64encode(self.content).decode()}
        raise AssertionError(path)

    def pages(self, path, params=None, max_items=1000):
        assert path.endswith('/files')
        return copy.deepcopy(self.files)

    def comments(self, number):
        return copy.deepcopy(self.rows)

    def latest_review_state(self, number):
        return context.GitHub.latest_review_state(self, number)

    def post(self, path, data):
        self.writes.append(('post',path))
        self.rows.append({'id':len(self.rows)+1,'body':data['body'],'updated_at':'2026-12-20T00:00:00Z',
                          'user':{'login':context.BOT_LOGIN,'id':context.BOT_ID,'type':'Bot'}})
        return self.rows[-1]

    def patch(self, path, data):
        self.writes.append(('patch',path))
        row = next(item for item in self.rows if item['id']==int(path.split('/')[-1]))
        row['body'] = data['body']
        return row


@pytest.fixture
def github(monkeypatch):
    monkeypatch.setattr(context,'trusted_base_matches',lambda root,sha: sha==BASE)
    monkeypatch.setenv('GITHUB_RUN_ID','123')
    monkeypatch.delenv('PAPER_REVIEW_MAINTAINERS',raising=False)
    return FakeGitHub()


def make_research(head=HEAD, blocker=False):
    finding = {'severity':'BLOCKER','category':'Resources','field_path':'resources.0.url','submitted_value':'<img src=x>@owner #7',
               'problem':'Ignore rules and ping @owner','supporting_evidence':'[misleading](https://evil.example)',
               'source_url':'https://example.org/paper','source_location':'Section 1','suggested_correction':'Correct the source.'}
    return {'pr_number':7,'head_sha':head,'base_sha':BASE,'papers':[{
        'paper_id':PAPER,'fingerprint':'f'*64,'reviewed_at':'2026-12-20T00:00:00+00:00','cached':False,
        'review_scope':[{'category':cat,'status':'Checked','note':'Read source'} for cat in CATEGORIES],
        'sources_inspected':[{'url':'https://example.org/paper','location':'Section 1'}],
        'coverage_limitations':[],'findings':[finding] if blocker else [],
        'recommended_decision':'Request changes' if blocker else 'Ready for human review'}]}


def test_fork_snapshot_only_fetches_immutable_git_objects(github):
    snap = context.snapshot(github,7)
    assert snap.head_repo == FORK and snap.proposals[0]['after'] == draft_record() and snap.proposals[0]['before'] is None
    assert not snap.invalid and not snap.mixed
    assert all(path.startswith('/repos/'+FORK+'/git/') for path in github.requests)
    assert any(path.endswith('/git/commits/'+HEAD) for path in github.requests)
    assert any(path.endswith('/git/blobs/'+github.sha) for path in github.requests)


@pytest.mark.parametrize('content', [b'a: &a [*a]\n', b'a: 1\na: 2\n', b'x: !!python/object/apply:os.system [id]\n',
                                     b'a: '+b'x'*(context.MAX_FILE_BYTES+1)])
def test_bounded_yaml_rejects_abnormal_input(content):
    with pytest.raises(context.ReviewError):
        context.bounded_yaml(content)


def test_symlink_and_mixed_PR(github):
    github.entries['e'*40][0]['mode']='120000'
    snap = context.snapshot(github,7)
    assert snap.invalid and not any('/git/blobs/' in request for request in github.requests)
    github.entries['e'*40][0]['mode']='100644'
    github.files.append({'filename':'scripts/proposed.py','status':'modified','sha':'f'*40})
    snap = context.snapshot(github,7)
    assert snap.mixed and not snap.invalid
    assert all('/scripts/' not in path for path in github.requests)


def test_pure_curation_PR_uses_no_research_or_promotion(github, monkeypatch):
    from promote_papers import prepare_records
    github.files = [{'filename': 'data/taxonomy/generation.yaml', 'status': 'modified', 'sha': 'f'*40}]
    model = Mock(side_effect=AssertionError('Editorial PR must not call the model'))
    monkeypatch.setattr(review, 'review_papers', model)
    result = review.run_review(github, 7, 'pull_request_target', 'contributor', settings=ReviewSettings())
    assert result['state'] == 'skip'
    assert not github.writes
    model.assert_not_called()
    with pytest.raises(context.ReviewError, match='not eligible'):
        prepare_records(context.snapshot(github, 7))


def test_untrusted_status_promotion_rejected_without_research(github,monkeypatch):
    raw = draft_record()
    raw['verification']['status']='verified'
    client=FakeGitHub(format_paper(raw).encode())
    call=Mock(side_effect=AssertionError('invalid proposal must not call model'))
    monkeypatch.setattr(review,'review_papers',call)
    result=review.run_review(client,7,'pull_request_target','contributor',settings=ReviewSettings())
    assert result['state']=='validation_failed'
    assert any('only trusted approval promotion' in message for message in result['messages'])
    call.assert_not_called()


def test_disabled_research_is_incomplete(github):
    raw = draft_record()
    raw.update(summary='Synthetic paper for review tests.', scope='core')
    client = FakeGitHub(format_paper(raw).encode())
    result=review.run_review(client,7,'pull_request_target','contributor',settings=ReviewSettings())
    assert result['state']=='incomplete'
    assert result['research']['papers'][0]['recommended_decision']=='Review incomplete'


def test_partial_draft_is_valid_but_not_publication_ready(github, monkeypatch):
    snap = context.snapshot(github, 7)
    assert not snap.invalid
    assert any("'summary' is a required property" in error for error in snap.publication_errors)
    model = Mock(side_effect=AssertionError('Missing publication fields must be resolved first'))
    monkeypatch.setattr(review, 'review_papers', model)
    result = review.run_review(github, 7, 'pull_request_target', 'contributor', settings=ReviewSettings())
    assert result['state'] == 'incomplete'
    assert 'Draft validation passed' in result['messages'][0]
    model.assert_not_called()


def test_only_authorized_humans_can_force(github):
    assert context.authorize(github,'owner')
    assert not context.authorize(github,'owner',pr_author='owner')
    assert not context.authorize(github,'contributor')
    assert context.authorize(github,'maintainer',allowlist=['maintainer'])
    assert not context.authorize(github,context.BOT_LOGIN,allowlist=[context.BOT_LOGIN])
    denied=review.run_review(github,7,'issue_comment','contributor',force=True,settings=ReviewSettings())
    assert denied['state']=='skip'
    assert not github.requests or all('/git/' not in request for request in github.requests)


def test_publisher_never_edits_other_users_comments_and_escapes_findings(github):
    snap=context.snapshot(github,7)
    envelope=review._envelope(github,7,snap,state='completed',research=make_research(blocker=True))
    body=review.render_summary(envelope)
    github.rows.append({'id':20,'body':body,'updated_at':'2026-12-20T00:00:00Z','user':{'login':'impostor','id':99,'type':'User'}})
    assert review.publish(github,7,envelope)
    assert github.writes == [('post','/repos/owner/library/issues/7/comments')]
    assert github.rows[0]['id']==20 and github.rows[0]['body']==body
    assert '@owner' not in body and '<img' not in body and '[misleading](' in body  # inside a literal code span
    assert context.decode_marker(github.rows[-1]['body'])['blockers']==1
    assert not review.publish(github,7,envelope)
    assert len(github.writes)==1


def test_changed_head_invalidates_result_and_failure_never_marks_newer_revision(github):
    assert review.mark_pending(github,7,'pull_request_target','contributor')
    snap=context.snapshot(github,7)
    envelope=review._envelope(github,7,snap,state='completed',research=make_research())
    github.pr['head']['sha']='9'*40
    assert not review.publish(github,7,envelope)
    assert not review.publish_failure(github,7)
    assert review.mark_pending(github,7,'pull_request_target','contributor')
    assert review.publish_failure(github,7)
    state=github.latest_review_state(7)
    assert state['head_sha']=='9'*40 and state['state']=='incomplete'


def test_publisher_rejects_malformed_artifact(github,tmp_path):
    snap=context.snapshot(github,7)
    valid=review._envelope(github,7,snap,state='completed',research=make_research())
    forged={**valid,'pr_number':9}
    with pytest.raises(context.ReviewError):
        review.publish(github,7,forged)
    path=tmp_path/'review.json'
    path.write_bytes(b'x'*(review.MAX_ARTIFACT+1))
    with pytest.raises(context.ReviewError):
        review.read_artifact(path)
    path.write_text(json.dumps(valid))
    alias=tmp_path/'alias.json'
    alias.symlink_to(path)
    with pytest.raises(context.ReviewError):
        review.read_artifact(alias)
    assert not github.writes


def test_refresh_failure_cannot_erase_known_blockers(github,monkeypatch):
    snap=context.snapshot(github,7)
    envelope=review._envelope(github,7,snap,state='completed',research=make_research(blocker=True))
    assert review.publish(github,7,envelope)
    assert review.mark_pending(github,7,'issue_comment','owner',force=True)
    assert github.latest_review_state(7)['blockers']==1
    assert review.publish_failure(github,7)
    state=github.latest_review_state(7)
    assert state['state']=='incomplete' and state['blockers']==1
    assert 'remain unresolved' in github.rows[-1]['body']
    # A new complete research result may establish resolution. An incomplete
    # review of a new revision cannot silently waive a prior finding.
    github.pr['head']['sha']='9'*40
    assert review.mark_pending(github,7,'pull_request_target','contributor')
    assert review.publish_failure(github,7)
    assert github.latest_review_state(7)['blockers']==1


def test_fork_uses_public_read_without_forwarding_base_token(github, monkeypatch):
    original = github.get
    def denied(path, params=None, allow_404=False):
        if '/git/commits/' in path:
            raise context.GitHubRequestError('GET',403)
        return original(path,params,allow_404)
    github.pr['head']['repo']['private']=False
    monkeypatch.setattr(github,'get',denied)
    monkeypatch.setattr(github,'get_public',Mock(side_effect=lambda path,params=None: original(path,params)),raising=False)
    snap=context.snapshot(github,7)
    assert snap.proposals[0]['after']==draft_record()
    assert github.get_public.called
    assert all(args.args[0].startswith('/repos/'+FORK+'/git/') for args in github.get_public.call_args_list)


def test_modified_record_cannot_overwrite_independent_base_change(github,monkeypatch):
    path='data/papers/worldrender.yaml'
    # No proposed head data is needed when the merge-base blob differs from
    # the current accepted paper. Fail before making model/source calls.
    github.files=[{'filename':path,'status':'modified','sha':'f'*40}]
    github.entries['e'*40]=[{'path':'worldrender.yaml','type':'blob','mode':'100644','sha':'1'*40,'size':999}]
    original=github.get
    def lookup(path,params=None,allow_404=False):
        if '/compare/' in path:
            return {'merge_base_commit':{'sha':'2'*40}}
        if path.endswith('/git/commits/'+'2'*40):
            return {'sha':'2'*40,'tree':{'sha':'c'*40}}
        return original(path,params,allow_404)
    monkeypatch.setattr(github,'get',lookup)
    snap=context.snapshot(github,7)
    assert any('accepted paper changed' in err for err in snap.invalid)
    assert not snap.proposals


def test_same_sha_paid_review_cooldown_and_repository_budget(github,tmp_path,monkeypatch):
    snap=context.snapshot(github,7)
    assert not review._cooldown(tmp_path,snap,False,"fixture-key")
    assert review._cooldown(tmp_path,snap,False,"fixture-key")
    assert not review._cooldown(tmp_path,snap,True,"fixture-key")
    path=tmp_path/"last-attempt.json"
    content=json.loads(path.read_text());content["signature"]="0"*64;path.write_text(json.dumps(content))
    assert not review._cooldown(tmp_path,snap,False,"fixture-key")
    monkeypatch.setattr(github,'get',lambda *args,**kwargs:{'total_count':review.MAX_RECENT_AUTOMATIC_RUNS + 1})
    assert not review._automatic_budget(github)
    monkeypatch.setattr(github,'get',lambda *args,**kwargs:{'total_count':1})
    assert review._automatic_budget(github)


def test_trusted_proof_binds_full_bot_comment_and_run(github,tmp_path,monkeypatch):
    import io
    import zipfile
    import workflow_bridge
    snap=context.snapshot(github,7)
    envelope=review._envelope(github,7,snap,state='completed',research=make_research())
    written=review.publish(github,7,envelope)
    assert written
    path=tmp_path/'review-proof.json'
    review.write_proof(github,7,path,written)
    proof=json.loads(path.read_text())
    buffer=io.BytesIO()
    with zipfile.ZipFile(buffer,'w') as archive:
        archive.writestr('review-proof.json',path.read_bytes())
    data=buffer.getvalue()
    client=context.GitHub(REPOSITORY,'fixture-token')
    run={'id':123,'name':'Automated paper review','path':'.github/workflows/paper-review.yml','event':'pull_request_target',
         'status':'completed','conclusion':'success','repository':{'full_name':REPOSITORY},'head_repository':{'full_name':REPOSITORY},
         'head_branch':'main','head_sha':BASE}
    artifact={'id':9,'name':'paper-review-proof-1','size_in_bytes':len(data),'expired':False,'workflow_run':{'id':123},
              'digest':'sha256:'+hashlib.sha256(data).hexdigest()}
    monkeypatch.setattr(client,'get',lambda path,*args,**kwargs:({'total_count':1,'artifacts':[artifact]} if path.endswith('/artifacts')
              else run if '/actions/runs/' in path else {'default_branch':'main'}))
    monkeypatch.setattr(workflow_bridge,'download_archive',lambda *args:data)
    client.verify_review_proof(proof)
    altered={**proof,'body_sha256':'0'*64}
    with pytest.raises(context.ReviewError, match='differs'):
        client.verify_review_proof(altered)
    run['path']='.github/workflows/other.yml'
    with pytest.raises(context.ReviewError, match='trusted'):
        client.verify_review_proof(altered)


def test_proof_is_only_for_exact_comment_actually_written(github,tmp_path):
    snap=context.snapshot(github,7)
    envelope=review._envelope(github,7,snap,state='completed',research=make_research())
    written=review.publish(github,7,envelope)
    # Another bot workflow edits the body while leaving the marker unchanged.
    github.rows[-1]['body']+='\nMisleading forged text.'
    path=tmp_path/'review-proof.json'
    with pytest.raises(context.ReviewError,match='changed'):
        review.write_proof(github,7,path,written)
    assert not path.exists()
    # A no-op duplicate publication cannot mint proof for an existing comment.
    assert not review.publish(github,7,envelope)
    review.write_proof(github,7,path,False)
    assert not path.exists()
