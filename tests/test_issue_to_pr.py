import copy
from unittest.mock import Mock

import pytest
import yaml
from pydantic_ai.models.test import TestModel
from pydantic import ValidationError

from catalog import ROOT, validate_catalog
from identifiers import paper_keys
import issue_to_pr as issue
from llm import get_model


@pytest.fixture
def submission(monkeypatch):
    monkeypatch.setattr(issue, 'fetch', Mock(return_value=(ROOT/'tests/fixtures/arxiv.xml').read_bytes()))
    return {'number': 42, 'title': 'A paper', 'body': '### Primary source URL / arXiv ID\n\nhttps://arxiv.org/pdf/2610.99999v2.pdf#page=1\n\n### Official resources\n\nCode: https://example.com/code'}


def proposal(sample, **facts):
    core = {k: sample[k] for k in ('scope', 'dimensions', 'contributions', 'benchmarks', 'summary') if k in sample}
    return {'facts': {**core, **facts}, 'evidence': ['https://arxiv.org/html/2610.99999 — Section 3'],
            'uncertainties': ['Confirm scope']}


def source_evidence():
    return {'source': 'https://arxiv.org/html/2610.99999v2', 'location': 'Section 3', 'checked': '2026-10-01'}


def test_no_api_key_is_schema_valid_draft(submission, monkeypatch, catalog_data):
    monkeypatch.delenv('LLM_API_KEY', raising=False)
    assert get_model() is None
    paper, notes = issue.make_draft(submission, model=get_model())
    assert paper['verification']['status'] == 'draft'
    assert paper_keys(paper) == ['arxiv:2610.99999']
    assert paper['publications'][0]['type'] == 'preprint'
    assert 'scope' not in paper and 'resources' not in paper and 'summary' not in paper
    assert 'Closes #42' in notes and 'Model unavailable' in notes
    assert 'https://example.com/code' in notes
    assert not issue.proposal_errors(paper, catalog_data[1])


def test_duplicate_stops_before_network(submission):
    submission['body'] = submission['body'].replace('2610.99999v2', '2608.25927v1')
    paper, notes = issue.make_draft(submission)
    assert paper is None and 'existing record code-world-model' in notes
    issue.fetch.assert_not_called()


def test_fact_check_testmodel(submission, catalog_data, monkeypatch):
    c, t = copy.deepcopy(catalog_data)
    result = proposal(c['papers'][0], resources=[{'id': 'code', 'kind': 'code', 'url': 'https://example.com/code',
        'provenance': 'https://arxiv.org/html/2610.99999', 'evidence': source_evidence()}])
    calls = []
    def fetch_url(url: str) -> str:
        calls.append('url')
        return 'page text'
    def search_github(query: str) -> str:
        calls.append('github')
        return '[]'
    def search_publications(title: str) -> str:
        calls.append('publications')
        return '[]'
    def search_huggingface(query: str, kind: str) -> str:
        calls.append('hf')
        return '[]'
    for name, function in [('fetch_url', fetch_url), ('search_github', search_github),
                           ('search_publications', search_publications), ('search_huggingface', search_huggingface)]:
        monkeypatch.setattr(issue, name, function)
    model = TestModel(call_tools='all', custom_output_args=result)
    paper, notes = issue.make_draft(submission, model=model)
    assert sorted(calls) == ['github', 'hf', 'publications', 'url']
    assert paper['title'] != 'A paper' and paper_keys(paper) == ['arxiv:2610.99999']
    assert paper['verification']['status'] == 'draft' and 'Confirm scope' in notes
    assert paper['resources'][0]['provenance'] == 'https://arxiv.org/html/2610.99999'
    paper['resource_status'] = issue.resource_status(paper)
    c['papers'].append(paper)
    assert {e.code for e in validate_catalog(c, t)} == {'draft'}
    assert not validate_catalog(c, t, allow_draft=True)


def test_invalid_fact_check_output():
    with pytest.raises(ValidationError):
        issue.PaperFactCheckResult.model_validate({'category': 'g_scene'})


@pytest.mark.parametrize('url', ['file:///etc/passwd', 'http://127.0.0.1', 'http://[::1]', 'http://169.254.169.254'])
def test_fetch_blocks_nonpublic_urls(url):
    assert 'Fetch failed' in issue.fetch_url(url)


def test_form_requires_only_a_source_and_preserves_unverified_context(submission):
    form = yaml.safe_load((ROOT/'.github/ISSUE_TEMPLATE/paper.yml').read_text())
    assert [field['id'] for field in form['body'] if field.get('validations', {}).get('required')] == ['source']
    submission['body'] = '''### Primary source URL / arXiv ID

2610.99999

### TL;DR

Proposed method summary.

### Official resources

Code: https://example.org/code
Data: https://example.org/data
Project: http://example.org/unsafe

### Corrections or fact notes

Authored by contributor.
### Some nested heading
`text`

### Experiment table or section

Table 2
'''
    paper, notes = issue.make_draft(submission)
    assert paper['verification']['status'] == 'draft'
    assert 'summary' not in paper and 'resources' not in paper
    assert submission['body'] in notes
    assert 'Table 2' in notes and 'Proposed method summary' in notes and 'Verify submitted resources' in notes


def test_manual_queue_on_non_arxiv_and_metadata_failure(submission, monkeypatch):
    original = submission['body']
    submission['body'] = original.replace('https://arxiv.org/pdf/2610.99999v2.pdf#page=1', 'https://publisher.example/paper')
    paper, notes = issue.make_draft(submission)
    assert paper is None and 'Manual review' in notes and 'publisher.example' in notes
    assert 'Closes #' not in notes
    issue.fetch.assert_not_called()
    submission['body'] = original
    monkeypatch.setattr(issue, 'fetch', Mock(side_effect=TimeoutError()))
    paper, notes = issue.make_draft(submission)
    assert paper is None and 'Retry primary arXiv metadata' in notes


def test_title_match_is_a_review_candidate(submission, catalog_data, monkeypatch):
    rows, total = issue.parse_atom((ROOT/'tests/fixtures/arxiv.xml').read_bytes())
    existing = catalog_data[0]['papers'][0]
    next(row for row in rows if 'arxiv:2610.99999' in paper_keys(row))['title'] = existing['title'].upper()
    monkeypatch.setattr(issue, 'parse_atom', Mock(return_value=(rows, total)))
    paper, notes = issue.make_draft(submission)
    assert paper_keys(paper) == ['arxiv:2610.99999'] and 'possible duplicate ' + existing['id'] in notes


def test_model_failure_keeps_known_bibliography_without_exposing_error(submission, monkeypatch):
    monkeypatch.setattr(issue, 'fact_check', Mock(side_effect=RuntimeError('secret=do-not-print')))
    paper, notes = issue.make_draft(submission, model='fake')
    assert paper['verification']['status'] == 'draft' and 'scope' not in paper
    assert 'Automated fact check failed' in notes
    assert 'secret=do-not-print' not in notes


@pytest.mark.parametrize('valid', [True, False])
def test_technical_proposals_validate_without_changing_core_identity(submission, catalog_data, monkeypatch, valid):
    sample = catalog_data[0]['papers'][0]
    evidence = source_evidence()
    result = proposal(sample, models=[{'id': 'renderer', 'role': 'renderer', 'evidence': evidence}],
        conditioning=[{'target': 'renderer' if valid else 'missing', 'signal': 'depth', 'role': 'input',
                       'stages': ['inference'], 'evidence': evidence}],
        module_coverage={'conditioning': {'status': 'reviewed', 'scope': ['full_text'], 'evidence': evidence}},
        verification={'status': 'verified'})
    monkeypatch.setattr(issue, 'fact_check', Mock(return_value=issue.PaperFactCheckResult.model_validate(result)))
    paper, notes = issue.make_draft(submission, model='fake')
    assert paper['verification']['status'] == 'draft'
    assert 'unsupported or protected proposal keys: verification' in notes
    if valid:
        assert paper['scope'] == sample['scope']
        assert paper['conditioning'][0]['signal'] == 'depth'
        assert paper['module_coverage']['conditioning']['status'] == 'partial'
    else:
        assert 'conditioning' not in paper
        assert 'fact proposal' in notes and 'missing' in notes


def test_non_arxiv_identity_update_uses_existing_record_without_fetch(submission, catalog_data, monkeypatch):
    catalog, taxonomy = copy.deepcopy(catalog_data)
    target = catalog['papers'][0]
    target['publications'] = [{'type': 'journal', 'doi': '10.1234/canonical', 'openreview': 'CaseSensitive'}]
    monkeypatch.setattr(issue, 'load_catalog', lambda root: (catalog, taxonomy))
    for source in ['https://doi.org/10.1234/CANONICAL', 'openreview:CaseSensitive']:
        submission['body'] = f'### Primary source URL / arXiv ID\n\n{source}\n\n### Corrections or fact notes\n\nFormal publication update.'
        paper, notes = issue.make_draft(submission, model=None)
        assert paper is None and target['id'] in notes
    issue.fetch.assert_not_called()


def test_short_title_slug_collision_never_overwrites(submission, catalog_data, monkeypatch):
    catalog, taxonomy = copy.deepcopy(catalog_data)
    occupied = catalog['papers'][0]['id']
    monkeypatch.setattr(issue, 'load_catalog', lambda root: (catalog, taxonomy))
    submission['body'] = submission['body'].replace('\n\n### Official resources',
        '\n\n### Preferred short title\n\n' + occupied + '\n\n### Official resources')
    paper, notes = issue.make_draft(submission, model=None)
    assert paper['id'] != occupied
    assert paper['id'].startswith(occupied+'-')
    assert paper['verification']['status'] == 'draft'


def test_primary_publication_history_and_hf_paper_remain_distinct(submission, catalog_data, monkeypatch):
    evidence = source_evidence()
    result = proposal(catalog_data[0]['papers'][0], title='Do not replace official metadata',
        publications=[{'type': 'conference', 'venue': 'Test Conference', 'doi': '10.1234/new', 'evidence': evidence}],
        resources=[{'id': 'hf-paper', 'kind': 'hf_paper', 'url': 'https://huggingface.co/papers/2610.99999',
                    'provenance': 'https://huggingface.co/api/papers/2610.99999', 'evidence': evidence}])
    monkeypatch.setattr(issue, 'fact_check', Mock(return_value=issue.PaperFactCheckResult.model_validate(result)))
    paper, notes = issue.make_draft(submission, model='fake')
    assert paper['title'] != 'Do not replace official metadata'
    assert [p['type'] for p in paper['publications']] == ['conference', 'preprint']
    assert paper['publications'][1]['arxiv'] == '2610.99999'
    assert paper['resources'][0]['kind'] == 'hf_paper'
    assert issue.resource_status(paper)['status'] != 'available'
    assert 'protected proposal keys: title' in notes


def test_discovered_publication_identity_overlap_routes_to_review(submission, catalog_data, monkeypatch):
    catalog, taxonomy = copy.deepcopy(catalog_data)
    target = catalog['papers'][0]
    target['publications'].append({'type': 'journal', 'doi': '10.1234/existing'})
    monkeypatch.setattr(issue, 'load_catalog', lambda root: (catalog, taxonomy))
    result = proposal(target, publications=[{'type': 'journal', 'doi': '10.1234/existing', 'evidence': source_evidence()}])
    monkeypatch.setattr(issue, 'fact_check', Mock(return_value=issue.PaperFactCheckResult.model_validate(result)))
    paper, notes = issue.make_draft(submission, model='fake')
    assert paper is None and 'overlaps existing records' in notes and target['id'] in notes


def test_non_arxiv_can_prepare_source_backed_draft(submission, monkeypatch):
    submission['body'] = '### Primary source URL / arXiv ID\n\nhttps://doi.org/10.1234/non-arxiv'
    monkeypatch.setattr(issue, 'fetch_url', Mock(return_value='Primary publisher metadata and abstract'))
    result = issue.PaperFactCheckResult(facts={'title': 'New work', 'authors': ['A Author'],
        'abstract': 'Original text.', 'publications': [{'type': 'journal', 'doi': '10.1234/non-arxiv',
                    'evidence': {'source': 'https://doi.org/10.1234/non-arxiv', 'location': 'Publisher header', 'checked': '2026-10-01'}}]},
        evidence=['https://doi.org/10.1234/non-arxiv — Publisher header'])
    monkeypatch.setattr(issue, 'fact_check', Mock(return_value=result))
    paper, notes = issue.make_draft(submission, model='fake')
    assert paper['verification']['status'] == 'draft'
    assert paper_keys(paper) == ['doi:10.1234/non-arxiv']
    assert paper['abstract'] == 'Original text.' and paper['published'] is None
    assert 'Closes #42' in notes


def test_non_arxiv_unreachable_source_stays_manual(submission, monkeypatch):
    submission['body'] = '### Primary source URL / arXiv ID\n\nhttps://doi.org/10.1234/non-arxiv'
    monkeypatch.setattr(issue, 'fetch_url', Mock(return_value='HTTP 403'))
    model = Mock()
    monkeypatch.setattr(issue, 'fact_check', model)
    paper, notes = issue.make_draft(submission, model='fake')
    assert paper is None and 'Primary source retrieval was incomplete' in notes
    model.assert_not_called()


def test_model_proposed_resource_requires_locatable_evidence(submission, catalog_data, monkeypatch):
    sample = catalog_data[0]['papers'][0]
    result = proposal(sample, resources=[{'id': 'code', 'kind': 'code', 'url': 'https://example.com/code',
                                         'provenance': 'https://arxiv.org/html/2610.99999'}])
    monkeypatch.setattr(issue, 'fact_check', Mock(return_value=issue.PaperFactCheckResult.model_validate(result)))
    paper, notes = issue.make_draft(submission, model='fake')
    assert 'resources' not in paper
    assert 'add primary-source evidence' in notes


def test_page_reader_preserves_primary_outgoing_links():
    from source_tools import PageText
    parser = PageText('https://example.org/paper')
    parser.feed('<p>Resources <a href="https://github.com/author/code">Code</a> <a href="/pdf">PDF</a></p>'
                '<script>hidden</script><a href="javascript:noop()">Bad</a>')
    text = ' '.join(parser.parts)
    assert 'https://github.com/author/code' in text and 'https://example.org/pdf' in text
    assert 'hidden' not in text and 'javascript:' not in text


def test_pdf_reader_retains_page_locations_for_evidence(monkeypatch):
    from source_tools import extract_pdf
    import pypdf
    reader = Mock()
    reader.pages = [Mock(extract_text=Mock(return_value='The paper')),
                    Mock(extract_text=Mock(return_value='Table 2'))]
    monkeypatch.setattr(pypdf, 'PdfReader', Mock(return_value=reader))
    text, limited = extract_pdf(b'%PDF', 'Table 2')
    assert '[PDF page 2]\nTable 2' in text
    assert not limited


def test_review_notes_use_bounded_inert_sections():
    body = '### Primary source URL / arXiv ID\n\n2610.99999\n\nUnique context'
    notes = issue.review_notes({'number': 7, 'body': body}, {}, [], [], draft=True)
    assert notes.count('Unique context') == 1 and body in notes
    hostile = '`' * 20000 + '~' * 20000 + '✨' * 20000
    notes = issue.review_notes({'number': 7, 'body': hostile}, {}, [hostile], [hostile] * 30,
                               draft=True, proposals=[hostile])
    assert len(notes.encode('utf-8')) < 65536
    assert 'Closes #7' in notes and '[Truncated.' in notes
    assert 'More review items were omitted.' in notes
    for section in ('Original submission (unverified)', 'Proposed evidence', 'Proposed facts requiring correction'):
        text = notes.split(f'## {section}\n', 1)[1].split('\n\n## ', 1)[0]
        opening, *_, closing = text.splitlines()
        assert opening.endswith('text') and closing == opening[:-4]


def test_last_textarea_does_not_escape_into_fact_context(catalog_data, monkeypatch):
    from unittest.mock import AsyncMock
    body = ('### Primary source URL / arXiv ID\n\n2610.99999\n\n'
            '### Author statements\n\nI clarify the release.\n\n### TL;DR\n\nThis remains an attributed claim.\n\n'
            '### Curation suggestions\n\nPropose placement in a reading node.')
    form = issue.parse_issue(body)
    assert 'TL;DR' not in form
    assert '### TL;DR' in form['Author statements']
    agent = Mock()
    agent.run = AsyncMock(return_value=Mock(output=issue.PaperFactCheckResult(facts={})))
    monkeypatch.setattr(issue, 'Agent', Mock(return_value=agent))
    issue.fact_check({'publications': [{'type': 'preprint'}]}, form, catalog_data[1], model='fake')
    context = agent.run.call_args.args[0]
    assert 'attributed claim' not in context and 'Author statements' not in context
    assert 'Curation suggestions' not in context and 'reading node' not in context


def test_draft_artifact_round_trip_is_validated_without_a_model(submission, tmp_path):
    context = {}
    paper, _ = issue.make_draft(submission, review_context=context)
    directory = tmp_path/'artifact'
    issue.write_draft_artifact(directory, paper, context)
    restored, notes = issue.validate_draft_artifact(directory, submission)
    assert restored == paper and restored['verification']['status'] == 'draft'
    assert 'Closes #42' in notes and 'Model unavailable' in notes
    assert {path.name for path in directory.iterdir()} == {'paper.yaml', 'review.json'}

    # A proposal cannot replace a primary record or smuggle arbitrary Markdown
    # past the publisher by modifying its typed review data.
    (directory/'review.json').write_text('{"evidence":"@attacker", "proposals":"", "uncertainties":[], "extra":"bad"}')
    with pytest.raises(ValueError, match='review context'):
        issue.validate_draft_artifact(directory, submission)


def test_draft_artifact_rejects_unapproved_fields_and_file_types(submission, tmp_path):
    context = {}
    paper, _ = issue.make_draft(submission, review_context=context)
    directory = tmp_path/'artifact'
    issue.write_draft_artifact(directory, paper, context)
    paper['curation'] = []  # Editorial structures cannot enter a paper artifact.
    issue.write_paper(directory/'paper.yaml', paper)
    with pytest.raises(ValueError, match='catalog validation'):
        issue.validate_draft_artifact(directory, submission)
    del paper['curation']
    paper['author_statements'] = [{
        'kind': 'author_statement', 'speaker': 'Fixture author', 'claim': 'A release is planned.',
        'scope': 'Training', 'evidence': {'source': 'https://example.org/author/statement',
                                        'location': 'Announcement', 'checked': '2026-12-20'}}]
    issue.write_paper(directory/'paper.yaml', paper)
    with pytest.raises(ValueError, match='protected approval'):
        issue.validate_draft_artifact(directory, submission)
    del paper['author_statements']
    issue.write_paper(directory/'paper.yaml', paper)
    extra = directory/'surprise.txt'
    extra.write_text('unexpected')
    with pytest.raises(ValueError, match='exactly two regular'):
        issue.validate_draft_artifact(directory, submission)
    extra.unlink()
    review = directory/'review.json'
    target = tmp_path/'outside.json'
    review.rename(target)
    review.symlink_to(target)
    with pytest.raises(ValueError, match='exactly two regular'):
        issue.validate_draft_artifact(directory, submission)


def test_incomplete_model_configuration_never_selects_a_default_provider(monkeypatch):
    monkeypatch.setenv('LLM_API_KEY','unused-fixture-token')
    monkeypatch.delenv('LLM_BASE_URL',raising=False)
    monkeypatch.delenv('LLM_MODEL',raising=False)
    assert get_model() is None
