"""Human approval promotion uses live REST evidence and immutable data only."""

from copy import deepcopy
import base64
import hashlib
import json
import subprocess
from pathlib import Path

import pytest

from format_papers import format_paper
from pr_context import BOT_ID, BOT_LOGIN, PROMOTION_PREFIX, ReviewError, Snapshot, bounded_yaml
import promote_papers as promotion


HEAD = 'a' * 40
BASE = 'b' * 40
BASE_TREE = 'c' * 40
REVIEWED_AT = '2026-01-02T00:00:00Z'
APPROVED_AT = '2026-01-02T01:00:00Z'
AUTHOR = 'contributor'
OWNER = 'owner'
REPO = 'owner/library'
FORK = 'contributor/fork'
PATH = 'data/papers/proposed.yaml'
USERS = {OWNER: 1, AUTHOR: 2, 'second': 3, 'outsider': 4}


def human(login):
    return {'login': login, 'type': 'User', 'id': USERS[login]}


def review(login=OWNER, review_id=5, state='APPROVED', head=HEAD, submitted=APPROVED_AT):
    return {'id':review_id, 'state':state, 'user':human(login), 'commit_id':head, 'submitted_at':submitted}


def draft():
    return {'id':'proposed','title':'Example','short_title':'Example','authors':['Author'],
            'published':'2026-01-01','date_basis':'official_release','summary':'Existing research fact',
            'verification':{'status':'draft','basis':'official_project','source':'https://example.org/paper','checked':'2026-01-02'},
            'added':'2026-01-02'}


def proposal(after=None, before=None):
    after = deepcopy(after if after is not None else draft())
    return {'paper_id':after['id'], 'path':f"data/papers/{after['id']}.yaml", 'before':before,
            'after':after,'content':format_paper(after).encode()}


class FakeGitHub:
    repository = REPO

    def __init__(self):
        self.snap = Snapshot(REPO, 17, HEAD, BASE, FORK, 'paper', 'main', AUTHOR, 'open', True,
                             changed_paths=[PATH], proposals=[proposal()],paper_paths=[PATH])
        self.pull_state = {'number':17,'state':'open','head':{'sha':HEAD,'ref':'paper','repo':{'full_name':FORK}},
                           'base':{'sha':BASE,'ref':'main','repo':{'full_name':REPO}},'user':human(AUTHOR)}
        self.review_rows = [review()]
        self.permissions = {OWNER:'admin', AUTHOR:'write', 'second':'maintain', 'outsider':'write'}
        self.marker = {**self.snap.context,'state':'completed','blockers':0,'mixed':False,'reviewed_at':REVIEWED_AT,
                       'review_key':'d'*64,'comment_id':27,'comment_updated_at':REVIEWED_AT,
                       'run_id':'101','run_attempt':'1'}
        self.issue_author = AUTHOR
        self.run = {'id':88,'name':'Paper approval relay','path':'.github/workflows/paper-approval-relay.yml@paper',
                    'event':'pull_request_review','status':'completed','conclusion':'success','actor':human(OWNER),
                    'repository':{'full_name':REPO},'head_repository':{'full_name':FORK},'head_sha':HEAD,'head_branch':'paper',
                    'pull_requests':[{'number':17,'head':{'sha':HEAD},'base':{'sha':BASE}}]}
        self.base_head = BASE
        self.objects = {BASE:{'sha':BASE,'tree':{'sha':BASE_TREE},'message':'Base','parents':[]}}
        self.trees = {BASE_TREE:[{'path':'data','type':'tree','mode':'040000','sha':'e'*40},
                                 {'path':'data/papers','type':'tree','mode':'040000','sha':'f'*40},
                                 {'path':'scripts/build.py','type':'blob','mode':'100644','sha':'1'*40}]}
        self.blobs, self.refs, self.pulls, self.writes = {}, {}, [], []
        self.on_write = None

    def repo(self, suffix='', repository=None):
        return '/repos/' + (repository or REPO) + suffix

    def repository_info(self):
        return {'default_branch':'main','owner':human(OWNER)}

    def pull(self, number):
        if number == self.snap.number:
            return deepcopy(self.pull_state)
        return deepcopy(next(row for row in self.pulls if row['number']==number))

    def permission(self, login):
        return self.permissions.get(login)

    def reviews(self, number):
        assert number == 17
        return deepcopy(self.review_rows)

    def latest_review_state(self, number, verify=False):
        assert number == 17
        return deepcopy(self.marker)

    def get(self, path, params=None, allow_404=False):
        if path.startswith('/users/'):
            login=path.split('/')[-1]
            return human(login) if login in USERS else None
        if path == self.repo('/git/ref/heads/main'):
            return {'ref':'refs/heads/main','object':{'type':'commit','sha':self.base_head}}
        if '/git/ref/' in path:
            ref='refs/'+path.split('/git/ref/')[1]
            return deepcopy(self.refs.get(ref))
        if '/git/commits/' in path:
            return deepcopy(self.objects[path.split('/')[-1]])
        if '/git/trees/' in path:
            ident=path.split('/')[-1]
            return {'sha':ident,'truncated':False,'tree':deepcopy(self.trees[ident])}
        if path == self.repo('/actions/runs/88'):
            return deepcopy(self.run)
        if path == self.repo('/issues/42'):
            return {'number':42,'user':human(self.issue_author)}
        raise AssertionError(path)

    def pages(self, path, params=None, max_items=1000):
        assert path == self.repo('/pulls')
        params=params or {}
        return deepcopy([row for row in self.pulls if params.get('state','all') in ('all',row['state'])
                         and ('head' not in params or params['head']==f"owner:{row['head']['ref']}")
                         and ('base' not in params or params['base']==row['base']['ref'])])

    def patch(self,path,data):
        assert data == {'state':'closed'}
        self.writes.append((path,deepcopy(data)))
        target=int(path.split('/')[-1])
        row=next(row for row in self.pulls if row['number']==target)
        row['state']='closed'
        return deepcopy(row)

    def post(self, path, data):
        self.writes.append((path,deepcopy(data)))
        if self.on_write:
            self.on_write(path)
        if path == self.repo('/git/blobs'):
            content=base64.b64decode(data['content'])
            ident=promotion.blob_sha(content)
            self.blobs[ident]=content
            return {'sha':ident}
        if path == self.repo('/git/trees'):
            entries={e['path']:deepcopy(e) for e in self.trees[data['base_tree']]}
            for row in data['tree']:
                assert row['sha'] in self.blobs
                entries[row['path']]=row
            ident=hashlib.sha1(json.dumps(entries,sort_keys=True).encode()).hexdigest()
            self.trees[ident]=list(entries.values())
            return {'sha':ident}
        if path == self.repo('/git/commits'):
            ident=hashlib.sha1(json.dumps(data,sort_keys=True).encode()).hexdigest()
            self.objects[ident]={'sha':ident,'tree':{'sha':data['tree']},'message':data['message'],
                                 'parents':[{'sha':p} for p in data['parents']],'committer':{'date':APPROVED_AT}}
            return {'sha':ident}
        if path == self.repo('/git/refs'):
            assert data['ref'] not in self.refs
            self.refs[data['ref']]={'ref':data['ref'],'object':{'sha':data['sha'],'type':'commit'}}
            return deepcopy(self.refs[data['ref']])
        if path == self.repo('/pulls'):
            branch=data['head']
            commit=self.refs['refs/heads/'+branch]['object']['sha']
            pull={'number':91+len(self.pulls),'state':'open','head':{'sha':commit,'ref':branch,'repo':{'full_name':REPO}},
                  'base':{'sha':BASE,'ref':'main','repo':{'full_name':REPO}},'body':data['body'],
                  'user':{'type':'Bot','login':BOT_LOGIN,'id':BOT_ID}}
            self.pulls.append(pull)
            return deepcopy(pull)
        raise AssertionError(path)


@pytest.fixture
def github(monkeypatch):
    api=FakeGitHub()
    monkeypatch.setenv('PAPER_REVIEW_MAINTAINERS','second')
    monkeypatch.setattr(promotion,'snapshot',lambda client,number,root: client.snap)
    monkeypatch.setattr(promotion,'trusted_base_matches',lambda root,base: base==BASE)
    return api


def run(api, actor=OWNER, review_id=5, override='', relay=None, validate=lambda *_:None):
    return promotion.promote(api,17,actor,review_id,override,relay,root=Path('/trusted'),validate=validate)


def test_fork_approval_promotes_exact_reviewed_data_and_is_idempotent(github):
    result=run(github,relay=88)
    assert result['number']==91 and result['state']=='promotion_pr'
    assert result['branch'].startswith(PROMOTION_PREFIX)
    commit=github.objects[result['conversion_sha']]
    assert commit['parents']==[{'sha':BASE}]
    audit=json.loads(commit['message'].split(promotion.AUDIT_PREFIX,1)[1])
    assert (audit['head_sha'],audit['base_sha'],audit['review_id'],audit['reviewer'])==(HEAD,BASE,5,OWNER)
    assert audit['contributor']==AUTHOR and audit['converted']==['proposed']
    promoted=bounded_yaml(next(iter(github.blobs.values())))
    expected=draft();expected['verification']['status']='verified'
    assert promoted==expected
    assert all(path.startswith('/repos/'+REPO+'/') for path,_ in github.writes)
    assert result['conversion_sha'] in github.pulls[0]['body']
    writes=deepcopy(github.writes)
    assert run(github,relay=88)==result and github.writes==writes


def test_second_current_maintainer_approval_reuses_existing_promotion(github):
    result=run(github)
    writes=deepcopy(github.writes)
    github.review_rows.append(review('second',6,submitted='2026-01-02T02:00:00Z'))
    assert run(github,actor='second',review_id=6)==result
    assert github.writes==writes


def test_same_head_fresh_effective_approval_replaces_stale_promotion_once(github):
    old=run(github)
    github.review_rows[0]['state']='DISMISSED'
    github.review_rows.append(review(OWNER,6,submitted='2026-01-02T02:00:00Z'))
    new=run(github,review_id=6)
    assert new['number']!=old['number'] and new['branch']!=old['branch']
    assert new['branch'].endswith('-review-6')
    assert [row['state'] for row in github.pulls]==['closed','open']
    writes=deepcopy(github.writes)
    assert run(github,review_id=6)==new and github.writes==writes


def test_fork_relay_can_use_exact_head_when_pr_associations_empty(github):
    github.run['pull_requests']=[]
    assert run(github,relay=88)['state']=='promotion_pr'


@pytest.mark.parametrize('change', ['actor','state','head','base','dismissed','summary_base','summary_newer','same_second','pending','missing','user_identity','mixed','deleted','self_verified','untrusted_reviewed'])
def test_invalid_review_or_data_has_no_writes(github, change):
    actor=OWNER
    if change=='actor': actor='outsider';github.review_rows=[review(actor)]
    elif change=='state': github.review_rows=[review(state='CHANGES_REQUESTED')]
    elif change=='head': github.review_rows=[review(head='2'*40)]
    elif change=='base': github.base_head='2'*40
    elif change=='dismissed': github.review_rows=[review(),review(review_id=6,state='DISMISSED')]
    elif change=='summary_base': github.marker['base_sha']='2'*40
    elif change=='summary_newer': github.marker['comment_updated_at']='2026-01-02T02:00:00Z'
    elif change=='same_second': github.marker['comment_updated_at']=APPROVED_AT
    elif change=='pending': github.marker['state']='pending'
    elif change=='missing': github.marker=None
    elif change=='user_identity': github.review_rows[0]['user']['id']=999
    elif change=='mixed': github.snap.mixed=True
    elif change=='deleted': github.snap.changed_paths.append('data/papers/deleted.yaml')
    elif change=='self_verified':
        record=draft();record['verification']['status']='verified';github.snap.proposals=[proposal(record)]
    elif change=='untrusted_reviewed':
        record=draft();record['module_coverage']={'resources':{'status':'reviewed'}};github.snap.proposals=[proposal(record)]
    with pytest.raises(ReviewError): run(github,actor=actor)
    assert not github.writes


def test_bot_and_self_approval_are_rejected(github):
    github.review_rows[0]['user']={'login':BOT_LOGIN,'type':'Bot','id':BOT_ID}
    with pytest.raises(ReviewError): run(github,actor=BOT_LOGIN)
    github.snap.author=OWNER
    github.pull_state['user']=human(OWNER)
    github.review_rows=[review()]
    with pytest.raises(ReviewError): run(github)
    assert not github.writes


def test_later_authorized_objection_blocks_until_dismissed(github):
    github.review_rows.append(review('second',6,'CHANGES_REQUESTED',submitted='2026-01-02T02:00:00Z'))
    with pytest.raises(ReviewError,match='changes-requested'): run(github)
    assert not github.writes
    github.review_rows[-1]['state']='DISMISSED'
    assert run(github)['state']=='promotion_pr'


def test_model_blockers_need_manual_override_whereas_incomplete_review_can_be_approved(github):
    github.marker['blockers']=1
    with pytest.raises(ReviewError,match='override'): run(github)
    with pytest.raises(ReviewError,match='manual dispatch'): run(github,relay=88,override='Verified separately')
    with pytest.raises(ReviewError): run(github,override='Confirmed using primary source')
    assert not github.writes
    github.review_rows[0]['body']='/override-paper-blockers Confirmed using primary source'
    result=run(github,override='Confirmed using primary source')
    assert 'Confirmed using primary source' in github.pulls[0]['body']
    assert github.objects[result['conversion_sha']]['message'].find('override_reason')!=-1


def test_model_unavailable_allows_real_approval_after_current_validation(github):
    github.marker['state']='incomplete'
    assert run(github)['state']=='promotion_pr'


@pytest.mark.parametrize('change',['actor','repository','event','name','sha','association','path'])
def test_relay_inputs_are_never_authority(github,change):
    if change=='actor': github.run['actor']=human(AUTHOR)
    elif change=='repository': github.run['repository']['full_name']=FORK
    elif change=='event': github.run['event']='push'
    elif change=='name': github.run['name']='Something else'
    elif change=='sha': github.run['pull_requests']=[];github.run['head_sha']='2'*40
    elif change=='association': github.run['pull_requests'][0]['number']=42
    elif change=='path': github.run['path']='.github/workflows/other.yml@paper'
    with pytest.raises(ReviewError): run(github,relay=88)
    assert not github.writes


def test_review_revoked_while_checking_has_no_remote_writes(github):
    def change_review(*_):
        github.review_rows[0]['state']='DISMISSED'
    with pytest.raises(ReviewError): run(github,validate=change_review)
    assert not github.writes


def test_head_changed_during_immutable_writes_never_creates_branch(github):
    def change_head(path):
        if path.endswith('/git/blobs'): github.pull_state['head']['sha']='2'*40
    github.on_write=change_head
    with pytest.raises(ReviewError): run(github)
    assert github.writes and not github.refs and not github.pulls


def test_validation_failure_blocks_all_writes(github):
    def fail(*_): raise ReviewError('Strict publication check failed')
    with pytest.raises(ReviewError,match='Strict publication'): run(github,validate=fail)
    assert not github.writes


def test_existing_verified_correction_has_no_meaningless_promotion(github):
    old=draft();old['verification']['status']='verified'
    changed=deepcopy(old);changed['summary']='Corrected research fact'
    github.snap.proposals=[proposal(changed,old)]
    seen=[]
    result=run(github,validate=lambda snap,changes,root:seen.append(bounded_yaml(changes[PATH])))
    assert result['state']=='approved_correction' and seen==[changed] and not github.writes


def test_verified_correction_submitted_as_draft_can_be_promoted(github):
    old=draft();old['verification']['status']='verified'
    changed=deepcopy(old);changed['summary']='Corrected research fact';changed['verification']['status']='draft'
    github.snap.proposals=[proposal(changed,old)]
    assert run(github)['state']=='promotion_pr'
    changed['verification']['status']='verified'
    assert bounded_yaml(next(iter(github.blobs.values())))==changed


def test_issue_author_cannot_self_approve_bot_created_draft(github, monkeypatch):
    github.snap.author=BOT_LOGIN
    github.snap.contributor=AUTHOR
    github.snap.head_repo=REPO
    github.snap.head_ref='paper/issue-42'
    github.pull_state['user']={'type':'Bot','login':BOT_LOGIN,'id':BOT_ID}
    github.pull_state['head']['ref']='paper/issue-42'
    github.pull_state['head']['repo']['full_name']=REPO
    monkeypatch.setenv('PAPER_REVIEW_MAINTAINERS',AUTHOR)
    github.review_rows=[review(AUTHOR)]
    with pytest.raises(ReviewError):
        run(github,actor=AUTHOR)
    assert not github.writes
    github.review_rows=[review()]
    result=run(github)
    audit=json.loads(github.objects[result['conversion_sha']]['message'].split(promotion.AUDIT_PREFIX,1)[1])
    assert audit['pr_author']==BOT_LOGIN and audit['contributor']==AUTHOR
    assert promotion.verify_promotion_pr(github,result['number'],Path('/trusted'))['state']=='promotion_verified'


def test_promotion_proof_reconstructs_data_tree_and_rejects_mutation(github):
    result=run(github)
    assert promotion.verify_promotion_pr(github,result['number'],Path('/trusted'))['state']=='promotion_verified'
    tree=github.objects[result['conversion_sha']]['tree']['sha']
    github.trees[tree].append({'path':'scripts/injected.py','type':'blob','mode':'100644','sha':'2'*40})
    with pytest.raises(ReviewError):
        promotion.verify_promotion_pr(github,result['number'],Path('/trusted'))


@pytest.mark.parametrize('change',['head','base','closed','dismissed','later_objection','review_summary'])
def test_reconcile_only_closes_stale_bot_promotion(github,change):
    result=run(github)
    assert promotion.reconcile(github,17)['closed']==[]
    if change=='head': github.pull_state['head']['sha']='2'*40
    elif change=='base': github.pull_state['base']['sha']='2'*40
    elif change=='closed': github.pull_state['state']='closed'
    elif change=='dismissed': github.review_rows[0]['state']='DISMISSED'
    elif change=='later_objection': github.review_rows.append(review('second',6,'CHANGES_REQUESTED',submitted='2026-01-02T02:00:00Z'))
    elif change=='review_summary': github.marker['review_key']='2'*64
    original=deepcopy(github.pull_state)
    assert promotion.reconcile(github,17)['closed']==[result['number']]
    assert github.pull_state==original
    assert promotion.reconcile(github,17)['closed']==[]
    assert github.pulls[0]['state']=='closed'


def test_reconcile_api_error_and_tampered_body_leave_promotion_open(github,monkeypatch):
    run(github)
    def fail(*args,**kwargs): raise ReviewError('GitHub API temporarily unavailable')
    monkeypatch.setattr(github,'reviews',fail)
    writes=deepcopy(github.writes)
    with pytest.raises(ReviewError,match='temporarily unavailable'):
        promotion.reconcile(github,17)
    assert github.writes==writes and github.pulls[0]['state']=='open'
    github.pulls[0]['body']+='\nUnapproved edit'
    with pytest.raises(ReviewError,match='audit body'):
        promotion.reconcile(github,17)
    assert github.writes==writes


def test_same_head_pending_refresh_reconciles_without_new_publication_proof(github, monkeypatch):
    result = run(github)
    github.marker.update(state='pending', review_key='2'*64, run_id='102')
    original = github.latest_review_state
    def pending(number, verify=False):
        if verify:
            raise ReviewError('Replacement review proof is not yet available')
        return original(number)
    monkeypatch.setattr(github, 'latest_review_state', pending)
    assert promotion.reconcile(github, 17)['closed'] == [result['number']]
    assert github.pull_state['state'] == 'open'


def test_existing_branch_collision_is_rejected_without_overwriting(github):
    result=run(github)
    github.objects[result['conversion_sha']]['message']='Untrusted commit'
    writes=deepcopy(github.writes)
    with pytest.raises(ReviewError,match='expected audit record'): run(github)
    assert github.writes==writes


def test_trusted_archive_validation_uses_only_base_code_and_strips_credentials(tmp_path, monkeypatch):
    root=tmp_path/'checkout';root.mkdir()
    (root/'data/papers').mkdir(parents=True)
    (root/'data/papers/old.yaml').write_text('Original trusted file')
    (root/'scripts').mkdir();(root/'scripts/build.py').write_text('# Trusted base code\n')
    def git(*args):
        return subprocess.check_output(['git',*args],cwd=root,text=True).strip()
    git('init','-q');git('add','.');git('-c','user.name=Fixture','-c','user.email=fixture@example.org','-c','commit.gpgsign=false','commit','-qm','Fixture')
    base=git('rev-parse','HEAD')
    (root/'scripts/build.py').write_text('raise RuntimeError("Untrusted working tree")')
    snap=Snapshot(REPO,17,HEAD,base,FORK,'paper','main',AUTHOR,'open',True,
                  changed_paths=[PATH],proposals=[proposal()],paper_paths=[PATH])
    changes,_=promotion.prepare_records(snap)
    monkeypatch.setenv('GITHUB_TOKEN','untrusted-test-token');monkeypatch.setenv('REVIEW_LLM_API_KEY','untrusted-test-secret')
    real_run=subprocess.run;commands=[]
    def inspect(command,**kwargs):
        if command[:2]==['git','archive']:
            return real_run(command,**kwargs)
        commands.append(command)
        assert 'GITHUB_TOKEN' not in kwargs['env'] and 'REVIEW_LLM_API_KEY' not in kwargs['env']
        stage=kwargs['cwd']
        assert (stage/'scripts/build.py').read_text()=='# Trusted base code\n'
        assert (stage/PATH).read_bytes()==changes[PATH]
        return subprocess.CompletedProcess(command,0,b'',b'')
    monkeypatch.setattr(promotion.subprocess,'run',inspect)
    promotion.validate_candidate(snap,changes,root)
    assert any(command[-1]=='--check-data' for command in commands)
    assert ['node','--test','tests/home.test.cjs'] in commands
    assert any('-m' in command and 'pytest' in command for command in commands)
    assert not (root/PATH).exists()
