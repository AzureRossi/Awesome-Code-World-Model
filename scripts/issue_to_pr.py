"""Turn a submission into a draft YAML record or a manual review checklist."""

import argparse
import asyncio
import json
import os
import re
import tempfile
import time
from contextvars import ContextVar
from xml.etree.ElementTree import ParseError
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

from pydantic import BaseModel, Field
from pydantic_ai import Agent, UsageLimits

from schema import load_schema
from catalog import ROOT, load_catalog, resource_status, secure_url, validate_catalog
from discover import canonical_arxiv, normalized_title, parse_atom
from source_tools import SourceReader, fetch_arxiv_atom as fetch
from identifiers import identifier_index, identifier_key, identifier_url, new_paper_id, paper_keys
from format_papers import write_paper
from llm import get_model


class PaperFactCheckResult(BaseModel):
    """One schema-guided proposal; the paper schema defines the actual facts."""

    facts: dict[str, Any]
    evidence: list[str] = Field(default_factory=list)
    uncertainties: list[str] = Field(default_factory=list)


# These fields are owned by intake or attributed human review.
INTAKE_FIELDS = {'id', 'short_title', 'verification', 'added', 'author_statements'}
BIBLIOGRAPHY_FIELDS = {'title', 'authors', 'abstract', 'published', 'date_basis'}


_reader_context = ContextVar('intake_source_reader', default=None)


def _reader():
    return _reader_context.get() or SourceReader(max_calls=1, max_bytes=6*1024*1024,
                                                  deadline=time.monotonic()+20)


def _read_text(value):
    result = json.loads(value)
    if result.get('status') != 'ok':
        return 'Fetch failed: ' + result.get('reason', 'Source unavailable')
    text = result['text']
    if result.get('limited'):
        text += '\n[Only bounded source content was available.]'
    return text


def fetch_url(url: str, find: str = '') -> str:
    """Read bounded public HTTPS source text and optional matching locations."""
    return _read_text(_reader().fetch_url(url, find))


def search_github(query: str) -> str:
    """Find up to five possible public repositories; inspect actual repositories afterward."""
    return _read_text(_reader().search_github(query))


def search_publications(title: str) -> str:
    """Find possible Crossref publication records; inspect the publisher afterward."""
    return _read_text(_reader().search_publications(title))


def search_huggingface(query: str, kind: str) -> str:
    """Find candidate model or dataset cards; inspect the actual cards afterward."""
    if kind not in ('models', 'datasets'):
        return 'Use models or datasets as the search kind.'
    return _read_text(_reader().search_huggingface(query, kind))


def fact_check(metadata, form, taxonomy, model):
    prompt = (ROOT/'scripts/prompts/classify.md').read_text()
    compact = {
        'scopes': taxonomy['scopes'],
        'dimensions': {d['id']: d['values'] for d in taxonomy['dimensions']},
        'vocabularies': taxonomy.get('vocabularies', {}),
    }
    schema = load_schema()
    excluded = INTAKE_FIELDS | (BIBLIOGRAPHY_FIELDS if metadata.get('publications') else set())
    proposal_schema = {'properties': {k: v for k, v in schema['properties'].items() if k not in excluded},
                       '$defs': schema['$defs'], 'additionalProperties': False}
    agent = Agent(model, output_type=PaperFactCheckResult,
                  system_prompt=prompt + '\nFact vocabulary:\n' + json.dumps(compact, ensure_ascii=False)
                  + '\nFacts schema:\n' + json.dumps(proposal_schema, ensure_ascii=False),
                  tools=[fetch_url, search_github, search_publications, search_huggingface])
    context = {k: v for k, v in form.items() if k not in ('Author statements', 'Curation suggestions')}
    message = json.dumps({'source_metadata':metadata,'issue_form':context}, ensure_ascii=False)
    if len(message.encode('utf-8')) > 80_000:
        raise ValueError('Submission exceeds the automatic review input limit')
    token = _reader_context.set(SourceReader(max_calls=12, max_bytes=30*1024*1024,
                                             deadline=time.monotonic()+180))
    try:
        async def run():
            return await asyncio.wait_for(agent.run(message,
                usage_limits=UsageLimits(request_limit=24, tool_calls_limit=12, input_tokens_limit=120_000,
                                         output_tokens_limit=16_000),
                model_settings={'max_tokens':4000,'timeout':30,'parallel_tool_calls':False}), timeout=180)
        return asyncio.run(run()).output
    finally:
        _reader_context.reset(token)


def parse_issue(body):
    # Keep the issue form as the source of truth for field order and labels.
    # A repeated/backward heading can be ordinary Markdown inside a textarea.
    # The serialized issue body is still unverified context, not proof of origin.
    import yaml
    labels = []
    for template in ('paper.yml', 'quick.yml'):
        form = yaml.safe_load((ROOT/'.github/ISSUE_TEMPLATE'/template).read_text())
        for field in form['body']:
            if field['type'] != 'markdown' and field['attributes']['label'] not in labels:
                labels.append(field['attributes']['label'])
    body = body.replace('\r\n', '\n')
    pattern = r'^### (' + '|'.join(map(re.escape, labels)) + r')[ \t]*$'
    indices = {label: i for i, label in enumerate(labels)}
    headings = []
    current = -1
    for match in re.finditer(pattern, body, flags=re.M):
        position = indices[match.group(1)]
        if position > current:
            headings.append(match)
            current = position
    result = {}
    for i, match in enumerate(headings):
        end = headings[i + 1].start() if i + 1 < len(headings) else len(body)
        value = body[match.end():end].strip()
        if value and value != '_No response_':
            result[match.group(1)] = value
    return result


TRUNCATED = '\n[Truncated. Consult the original issue or repeat the source review for remaining details.]'


def clipped_text(text, limit):
    data = text.encode('utf-8', errors='replace')
    if len(data) <= limit:
        return data.decode('utf-8')
    return data[:limit - len(TRUNCATED.encode('utf-8'))].decode('utf-8', errors='ignore') + TRUNCATED


def fenced(text, limit):
    """Keep submitter and model text inert in the review document."""
    text = clipped_text(text, limit - 16)

    def format_block(value):
        # Use the shorter delimiter when user text contains runs of either fence character.
        delimiter = min((char * max(3, 1 + max((len(match) for match in re.findall(char + '+', value)), default=0))
                         for char in ('`', '~')), key=len)
        return f'{delimiter}text\n{value}\n{delimiter}'

    block = format_block(text)
    if len(block.encode('utf-8')) > limit:
        # With two fence delimiters, even a pathological run of fence characters
        # cannot exceed the section budget after clipping to one third of it.
        block = format_block(clipped_text(text, (limit - 16)//3))
    return block


def inline_literal(text):
    text = ' '.join(str(text).split())
    text = clipped_text(text, 1000).replace('\n', ' ')
    fence = '`' * (1 + max((len(match) for match in re.findall(r'`+', text)), default=0))
    return f'{fence} {text} {fence}'


def review_notes(issue, form, evidence, uncertainties, *, draft, proposals=()):
    heading = f'Closes #{int(issue["number"])}' if draft else f'Manual review for issue #{int(issue["number"])}'
    if form.get('Author statements'):
        uncertainties = [*uncertainties, 'author_statement: confirm speaker, scope and public permalink. Keep uncorroborated claims separate from catalog facts.']
    if form.get('Curation suggestions'):
        uncertainties = [*uncertainties, 'Curation suggestion: consider in a separate editorial PR. A node is optional for paper inclusion.']
    notes = [heading, '', '## Independent review',
             'Use the review-paper skill from the trusted base branch in a fresh session. Reconstruct the work from primary sources before reading the proposal.',
             'Record blockers, field-level corrections and open questions. An authorized maintainer must approve the final facts before trusted verification promotion.',
             '', '## Original submission (unverified)', fenced(issue.get('body') or '', 20000)]
    if evidence:
        notes.extend(['', '## Proposed evidence', fenced('\n'.join(evidence), 12000)])
    if proposals:
        notes.extend(['', '## Proposed facts requiring correction', fenced('\n'.join(proposals), 12000)])
    notes.extend(['', '## Human review'])
    # Keep the PR body below GitHub's 65,536-character limit, even for long issue
    # form text or very verbose model output. Do not truncate an open Markdown fence.
    budget = 10000
    for item in uncertainties:
        line = '- [ ] ' + inline_literal(item)
        size = len(line.encode('utf-8')) + 1
        if size > budget:
            notes.append('- [ ] More review items were omitted. Consult the original issue and repeat source checks.')
            break
        notes.append(line)
        budget -= size
    return '\n'.join(notes) + '\n'


def proposal_errors(paper, taxonomy, existing=None):
    """Validate the source draft and local references with the publication validator."""
    normalized = {**paper, 'resource_status': resource_status(paper) if isinstance(paper.get('resources', []), list) else {}}
    if existing is None:
        return validate_catalog({'papers': [normalized]}, taxonomy, allow_draft=True)
    return validate_catalog({**existing, 'papers': [*existing['papers'], normalized]}, taxonomy, allow_draft=True)


def apply_proposal(paper, result, taxonomy, known, uncertainties, proposals, arxiv=None):
    facts = result.facts.copy()
    excluded = INTAKE_FIELDS | (BIBLIOGRAPHY_FIELDS if arxiv else set())
    permitted = set(load_schema()['properties']) - excluded
    rejected = set(facts) - permitted
    if rejected:
        uncertainties.append('Review unsupported or protected proposal keys: ' + ', '.join(sorted(rejected)))
        proposals.append(json.dumps({key: facts.pop(key) for key in sorted(rejected)}, ensure_ascii=False, indent=2))

    # Retain the authoritative arXiv metadata and publication history even when a
    # preferred formal version is found. Changes to these facts require review.
    if arxiv and 'publications' in facts:
        publications = facts['publications']
        if isinstance(publications, list):
            matching = [i for i, p in enumerate(publications) if isinstance(p, dict) and
                        identifier_key(p.get('arxiv'), 'arxiv') == 'arxiv:' + arxiv]
            if len(matching) == 1 and publications[matching[0]].get('type') == 'preprint':
                index = matching[0]
                publications[index] = {**publications[index], **paper['publications'][0]}
            elif not matching:
                publications.append(paper['publications'][0])
            else:
                uncertainties.append('Review the publication proposal; the original arXiv version must occur once as a preprint.')
                proposals.append(json.dumps(facts.pop('publications'), ensure_ascii=False, indent=2))
    coverage = facts.get('module_coverage')
    if isinstance(coverage, dict):
        for review in coverage.values():
            if isinstance(review, dict) and review.get('status') == 'reviewed':
                review['status'] = 'partial'
    candidate = {**paper, **facts}
    matches = sorted({known[key] for key in paper_keys(candidate) if key in known})
    if matches:
        uncertainties.append('Proposed identity overlaps existing records: ' + ', '.join(matches) + '. Prepare a targeted update preserving their IDs.')
        proposals.append(json.dumps(facts, ensure_ascii=False, indent=2))
        return None
    errors = proposal_errors(candidate, taxonomy)
    if errors:
        uncertainties.append('Correct the fact proposal and its linked objects before merging.')
        uncertainties.extend(f'{error.field}: {error.message}' for error in errors)
        proposals.append(json.dumps(facts, ensure_ascii=False, indent=2))
        return paper
    # Newly proposed publications and links need locatable evidence. Existing
    # deterministic metadata already has its primary source in verification.
    changes = [(field, i) for field in ('publications', 'resources')
               for i, entry in enumerate(candidate.get(field, []))
               if entry not in paper.get(field, []) and not entry.get('evidence')]
    if changes:
        uncertainties.extend(f'{field}.{i}: add primary-source evidence for the proposed object.' for field, i in changes)
        proposals.append(json.dumps(facts, ensure_ascii=False, indent=2))
        return paper
    return candidate


def make_draft(issue, root=ROOT, model=None, review_context=None):
    form = parse_issue(issue.get('body') or '')

    def finish(paper, evidence, uncertainties, proposals=()):
        if review_context is not None:
            # Transfer bounded plain data between trusted jobs. The writing job
            # re-renders it with the original event's submitted text.
            review_context.update(evidence=clipped_text('\n'.join(evidence), 12000),
                                  proposals=clipped_text('\n'.join(proposals), 12000),
                                  uncertainties=[clipped_text(item, 1000) for item in uncertainties[:30]])
            if len(uncertainties) > 30:
                review_context['uncertainties'].append('Further review items omitted; repeat source checks.')
        return paper, review_notes(issue, form, evidence, uncertainties, draft=bool(paper), proposals=proposals)

    source = form.get('Primary source URL / arXiv ID', '')
    catalog, taxonomy = load_catalog(root)
    papers = catalog['papers']
    known = identifier_index(papers)['by_external']
    source_key = identifier_key(source)
    submitted_keys = {key for line in form.get('Additional stable identifiers', '').splitlines()
                      if (key := identifier_key(line))}
    if source_key:
        submitted_keys.add(source_key)
    matches = sorted({known[key] for key in submitted_keys if key in known})
    if matches:
        return finish(None, [], [
            f'Review submitted context against existing record {", ".join(matches)}.',
            'Prepare a targeted draft update after confirming work identity. Preserve the permanent ID and prior evidence.',
        ])
    aid = canonical_arxiv(source)
    source_url = identifier_url(source_key) if source_key else source
    today = date.today().isoformat()
    uncertainties = ['Confirm identity, inclusion scope, contributions, protocols and evidence before approval.',
                     'Locate outstanding publication history, resources, release and technical details in primary sources.']
    if form.get('Additional stable identifiers'):
        uncertainties.append('Verify each additional submitted identifier against primary sources before adding it to the record.')
    if form.get('Official resources'):
        uncertainties.append('Verify submitted resources against the primary source before adding them to the record.')
    evidence, proposals = [], []
    if aid:
        try:
            rows, _ = parse_atom(fetch('https://export.arxiv.org/api/query?' + urlencode({'id_list': aid})))
            metadata = next((row for row in rows if 'arxiv:' + aid in paper_keys(row)), None)
        except (OSError, ValueError, ParseError):
            metadata = None
        if metadata is None:
            return finish(None, [], [
                f'Retry primary arXiv metadata for {aid}; the automatic fetch did not return a usable record.',
                'Confirm title, authors, date and abstract before drafting YAML.',
            ])
        paper = {k: metadata[k] for k in ('title', 'authors', 'published', 'abstract')}
        paper['date_basis'] = 'arxiv_first_submission'
        paper['publications'] = metadata['publications']
        evidence.append(f'{source_url} — {metadata["abstract"]}')
    else:
        paper = {'published': None, 'date_basis': 'unknown'}
        if not model or not secure_url(source_url):
            return finish(None, [], [
                'Resolve the submitted primary source and its identity. Extract source bibliography before drafting YAML.',
                'Check all submitted identifiers and candidate titles before creating or editing a record.',
            ])
        source_text = fetch_url(source_url)
        metadata = {'url': source_url, 'identifier': source_key, 'source_text': source_text}
        if source_text.startswith(('HTTP ', 'Fetch failed:', 'Unable to', 'Too many redirects')) or not source_text.strip():
            uncertainties.append('Primary source retrieval was incomplete; verify the bibliography against accessible publisher or author material.')
            return finish(None, evidence, uncertainties)

    # For sources without deterministic metadata, the proposal must supply the
    # title, authors and any known publications with primary-source evidence.
    result = None
    if model is not None:
        try:
            result = fact_check(metadata, form, taxonomy, model)
            evidence.extend(result.evidence)
            uncertainties.extend(result.uncertainties)
        except Exception as exc:
            # Do not expose model credentials or remote error content.
            uncertainties.append(f'Automated fact check failed ({type(exc).__name__}); complete the missing facts manually.')
    else:
        uncertainties.append('Model unavailable; complete the missing facts manually.')
    if not aid and (not result or not result.evidence or not isinstance(result.facts.get('title'), str)
                    or not result.facts.get('title').strip() or not isinstance(result.facts.get('authors'), list)):
        return finish(None, evidence, uncertainties + ['Collect the primary bibliography before creating a draft.'])
    title = paper.get('title') or result.facts['title']
    abbreviation = form.get('Preferred short title', '').strip()
    occupied = {p['id'] for p in papers} | {path.stem for path in (Path(root)/'data/papers').glob('*.yaml')}
    identifier = new_paper_id(abbreviation, title, [source_key] if source_key else [], occupied)
    paper.update(id=identifier, short_title=abbreviation or title, added=today,
                 verification={'status': 'draft', 'basis': 'primary_abstract' if aid else 'primary_metadata',
                               'checked': today, 'source': source_url})
    if result and result.evidence:
        paper = apply_proposal(paper, result, taxonomy, known, uncertainties, proposals, arxiv=aid)
    elif result:
        uncertainties.append('Fact proposal omitted primary-source evidence; retain the bibliography pending review.')
        proposals.append(json.dumps(result.facts, ensure_ascii=False, indent=2))
    if not paper or (source_key and source_key not in paper_keys(paper)):
        return finish(None, evidence, uncertainties + ['Resolve the source identity and incomplete bibliography before preparing a draft.'], proposals)
    errors = proposal_errors(paper, taxonomy, existing=catalog)
    if errors:
        uncertainties.extend(f'{error.file} {error.field}: {error.message}' for error in errors)
        proposals.append(json.dumps(paper, ensure_ascii=False, indent=2))
        return finish(None, evidence, uncertainties, proposals)
    for existing in papers:
        if normalized_title(existing['title']) == normalized_title(paper['title']):
            uncertainties.append(f'Check possible duplicate {existing["id"]}: normalized title matches but stable identity differs.')
    return finish(paper, evidence, uncertainties, proposals)


def write_new_record(root, paper):
    path = Path(root)/'data/papers'/f"{paper['id']}.yaml"
    # Reserve the permanent filename before the shared serializer writes it.
    path.touch(exist_ok=False)
    try:
        write_paper(path, paper)
    except Exception:
        path.unlink()
        raise
    return path


def write_draft_artifact(directory, paper, context):
    directory.mkdir(parents=True, exist_ok=False)
    write_paper(directory/'paper.yaml', paper)
    (directory/'review.json').write_text(json.dumps(context, ensure_ascii=False), encoding='utf-8')


def validate_draft_artifact(directory, issue, root=ROOT):
    """Validate the proposal from the read-only generation job before any write."""
    from pr_context import MAX_FILE_BYTES, bounded_yaml, transition_errors
    from workflow_bridge import unique_mapping
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError('Draft artifact must be an ordinary directory')
    entries = {path.name: path for path in directory.iterdir()}
    if set(entries) != {'paper.yaml', 'review.json'} or any(path.is_symlink() or not path.is_file() for path in entries.values()):
        raise ValueError('Expected exactly two regular draft artifact files')
    if entries['paper.yaml'].stat().st_size > MAX_FILE_BYTES or entries['review.json'].stat().st_size > 512 * 1024:
        raise ValueError('Draft artifact exceeds its size limit')
    paper = bounded_yaml(entries['paper.yaml'].read_bytes())
    catalog, taxonomy = load_catalog(root)
    if validate_catalog(catalog, taxonomy):
        raise ValueError('The trusted base catalog is not publishable')
    if proposal_errors(paper, taxonomy, existing=catalog):
        raise ValueError('Draft artifact fails catalog validation')
    if (paper.get('verification', {}).get('status') != 'draft' or transition_errors(None, paper)
            or 'author_statements' in paper):
        raise ValueError('Draft artifact includes protected approval or editorial fields')
    form = parse_issue(issue.get('body') or '')
    source = form.get('Primary source URL / arXiv ID', '')
    key = identifier_key(source)
    if (not source or paper['verification'].get('source') != (identifier_url(key) if key else source)
            or (key and key not in paper_keys(paper))):
        raise ValueError('Draft artifact does not describe the submitted primary source')
    context = json.loads(entries['review.json'].read_bytes(), object_pairs_hook=unique_mapping)
    if (not isinstance(context, dict) or set(context) != {'evidence', 'proposals', 'uncertainties'}
            or any(not isinstance(context[field], str) or len(context[field].encode('utf-8')) > 12000
                   for field in ('evidence', 'proposals'))
            or not isinstance(context['uncertainties'], list) or len(context['uncertainties']) > 31
            or any(not isinstance(item, str) or len(item.encode('utf-8')) > 1000 for item in context['uncertainties'])):
        raise ValueError('Invalid draft review context')
    # Re-render the original submission and model context instead of publishing
    # arbitrary Markdown received from another job.
    notes = review_notes(issue, form, [context['evidence']] if context['evidence'] else [], context['uncertainties'],
                         draft=True, proposals=[context['proposals']] if context['proposals'] else [])
    return paper, notes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--issue', type=Path, help='JSON containing number, title and body; defaults to ISSUE_JSON')
    parser.add_argument('--pr-body', type=Path, help='Review document path; defaults to the system temporary directory')
    artifacts = parser.add_mutually_exclusive_group()
    artifacts.add_argument('--artifact-dir', type=Path, help='Write a bounded draft artifact instead of editing the repository')
    artifacts.add_argument('--validate-artifact', type=Path, help='Validate an artifact and write the draft in the trusted publishing job')
    args = parser.parse_args()
    if args.issue:
        issue = json.loads(args.issue.read_text())
    elif os.environ.get('GITHUB_EVENT_PATH'):
        event = Path(os.environ['GITHUB_EVENT_PATH'])
        if event.stat().st_size > 1024 * 1024:
            parser.error('Issue event exceeds the input size limit')
        issue = json.loads(event.read_bytes()).get('issue')
    else:
        issue = json.loads(os.environ['ISSUE_JSON'])
    if (not isinstance(issue, dict) or type(issue.get('number')) is not int or issue['number'] <= 0
            or (issue.get('body') is not None and not isinstance(issue['body'], str))):
        parser.error('Expected a GitHub issue with a positive number and text body')
    context = {}
    if args.validate_artifact is not None:
        if args.pr_body is None:
            parser.error('--validate-artifact requires --pr-body')
        try:
            paper, notes = validate_draft_artifact(args.validate_artifact, issue)
        except (ValueError, OSError, RecursionError, TypeError, KeyError, AttributeError):
            parser.exit(1, 'Draft artifact could not be validated. Review the generation workflow output.\n')
    else:
        try:
            model = get_model()
        except Exception:
            model = None
        try:
            paper, notes = make_draft(issue, model=model, review_context=context)
        except ValueError as exc:
            paper = None
            notes = review_notes(issue, parse_issue(issue.get('body') or ''), [], [str(exc)], draft=False)
    review_path = args.pr_body
    if review_path is None:
        with tempfile.NamedTemporaryFile(prefix='cwm-paper-review-', suffix='.md', delete=False) as file:
            review_path = Path(file.name)
    review_path.write_text(notes)
    if paper:
        if args.artifact_dir is not None:
            write_draft_artifact(args.artifact_dir, paper, context)
            print('Draft artifact prepared.')
        else:
            relative = write_new_record(ROOT, paper).relative_to(ROOT)
            print(relative)
            if args.validate_artifact is not None and os.environ.get('GITHUB_OUTPUT'):
                with open(os.environ['GITHUB_OUTPUT'], 'a') as output:
                    output.write(f'paper_path={relative}\n')
    else:
        print('Manual review required.')
        if os.environ.get('GITHUB_STEP_SUMMARY'):
            with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as summary:
                summary.write(notes)
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a') as output:
            output.write(f'draft_available={str(bool(paper)).lower()}\n')
    print(f'Review checklist: {review_path}')


if __name__ == '__main__':
    main()
