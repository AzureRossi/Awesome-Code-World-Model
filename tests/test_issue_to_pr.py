import copy
import json
import time
from unittest.mock import Mock

import pytest
from markdown_it import MarkdownIt
from pydantic import ValidationError
from pydantic_ai.models.test import TestModel
from ruamel.yaml import YAML

import cwm.intake.issue_to_pr as issue
from cwm import ROOT, automation
from cwm.agents.llm import get_model
from cwm.catalog.identifiers import paper_keys
from cwm.catalog.loader import resource_status
from cwm.catalog.validate import validate_catalog
from cwm.intake import proposals


@pytest.fixture
def submission(monkeypatch):
    monkeypatch.setattr(
        proposals, "fetch_arxiv_atom", Mock(return_value=(ROOT / "tests/fixtures/arxiv.xml").read_bytes())
    )
    return {
        "number": 42,
        "title": "A paper",
        "body": "### Primary source URL / arXiv ID\n\nhttps://arxiv.org/pdf/2610.99999v2.pdf#page=1\n\n### Official resources\n\nCode: https://example.com/code",
    }


def proposal(sample, **facts):
    core = {k: sample[k] for k in ("track", "contributions", "tldr") if k in sample}
    return {
        "facts": {**core, **facts},
        "evidence": ["https://arxiv.org/html/2610.99999 — Section 3"],
        "uncertainties": ["Confirm scope"],
    }


def source_evidence():
    return {"source": "https://arxiv.org/html/2610.99999v2", "location": "Section 3", "checked": "2026-10-01"}


def test_no_api_key_is_schema_valid_draft(submission, monkeypatch, catalog_data):
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    assert get_model() is None
    paper, notes, _ = issue.make_draft(submission, model=get_model())
    assert "status" not in paper["verification"]
    assert paper_keys(paper) == ["arxiv:2610.99999"]
    assert paper["publications"][0]["type"] == "preprint"
    assert "scope" not in paper and "resources" not in paper and "tldr" not in paper
    assert "Closes #42" in notes and "Model unavailable" in notes
    assert "https://example.com/code" in notes
    assert not proposals.proposal_errors(paper, catalog_data[1], catalog_data[0])


def test_duplicate_stops_before_network(submission):
    submission["body"] = submission["body"].replace("2610.99999v2", "2608.25927v1")
    paper, notes, _ = issue.make_draft(submission)
    assert paper is None and "existing record code-world-model" in notes
    proposals.fetch_arxiv_atom.assert_not_called()


def test_fact_check_testmodel(submission, catalog_data, monkeypatch):
    c, t = copy.deepcopy(catalog_data)
    result = proposal(
        c["papers"][0],
        resources=[
            {
                "id": "code",
                "kind": "code",
                "url": "https://example.com/code",
                "provenance": "https://arxiv.org/html/2610.99999",
                "evidence": source_evidence(),
            }
        ],
    )
    calls = []

    def fetch_url(self, url: str) -> str:
        self.inspected_urls.update({"https://arxiv.org/html/2610.99999", source_evidence()["source"]})
        calls.append("url")
        return "page text"

    def search_github(query: str) -> str:
        calls.append("github")
        return "[]"

    def search_publications(title: str) -> str:
        calls.append("publications")
        return "[]"

    def search_huggingface(query: str, kind: str) -> str:
        calls.append("hf")
        return "[]"

    for name, function in [
        ("fetch_url", fetch_url),
        ("search_github", search_github),
        ("search_publications", search_publications),
        ("search_huggingface", search_huggingface),
    ]:
        monkeypatch.setattr(
            issue.SourceReader, name, function if name == "fetch_url" else staticmethod(function)
        )
    model = TestModel(call_tools="all", custom_output_text=json.dumps(result))
    paper, notes, _ = issue.make_draft(submission, model=model)
    output = proposals.FactCheckResult[proposals.PaperFacts].model_json_schema()
    facts = output["$defs"][output["properties"]["facts"]["$ref"].split("/")[-1]]
    assert {"id", "verification", "title", "author_statements"}.isdisjoint(facts["properties"])
    assert "Release" in output["$defs"]
    assert sorted(calls) == ["github", "hf", "publications", "url"]
    assert paper["title"] != "A paper" and paper_keys(paper) == ["arxiv:2610.99999"]
    assert "status" not in paper["verification"] and "Confirm scope" in notes
    assert paper["resources"][0]["provenance"] == "https://arxiv.org/html/2610.99999"
    c["papers"].append(paper)
    assert not validate_catalog(c, t)
    assert not validate_catalog(c, t, allow_draft=True)


def test_invalid_fact_check_output():
    with pytest.raises(ValidationError):
        proposals.FactCheckResult[proposals.PaperPatch].model_validate({"category": "g_scene"})


@pytest.mark.parametrize(
    "url", ["file:///etc/passwd", "http://127.0.0.1", "http://[::1]", "http://169.254.169.254"]
)
def test_fetch_blocks_nonpublic_urls(url):
    assert issue.fetch_url(url) is None


def test_form_requires_only_a_source_and_preserves_unverified_context(submission):
    form = YAML(typ="safe", pure=True).load((ROOT / ".github/ISSUE_TEMPLATE/quick.yml").read_text())
    assert [field["id"] for field in form["body"] if field.get("validations", {}).get("required")] == [
        "source"
    ]
    submission["body"] = """### Primary source URL / arXiv ID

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
"""
    paper, notes, _ = issue.make_draft(submission)
    assert "status" not in paper["verification"]
    assert "tldr" not in paper and "resources" not in paper
    assert submission["body"].strip() in notes.replace("    ", "")
    assert "Table 2" in notes and "Proposed method summary" in notes


def test_manual_queue_on_non_arxiv_and_metadata_failure(submission, monkeypatch):
    original = submission["body"]
    submission["body"] = original.replace(
        "https://arxiv.org/pdf/2610.99999v2.pdf#page=1", "https://publisher.example/paper"
    )
    paper, notes, _ = issue.make_draft(submission)
    assert paper is None and "Manual review" in notes and "publisher.example" in notes
    assert "Closes #" not in notes
    proposals.fetch_arxiv_atom.assert_not_called()
    submission["body"] = original
    monkeypatch.setattr(proposals, "fetch_arxiv_atom", Mock(side_effect=TimeoutError()))
    paper, notes, _ = issue.make_draft(submission)
    assert paper is None and "Retry primary arXiv metadata" in notes


def test_title_match_is_a_review_candidate(submission, catalog_data, monkeypatch):
    rows, total = proposals.parse_atom((ROOT / "tests/fixtures/arxiv.xml").read_bytes())
    existing = catalog_data[0]["papers"][0]
    next(row for row in rows if "arxiv:2610.99999" in paper_keys(row))["title"] = existing["title"].upper()
    monkeypatch.setattr(proposals, "parse_atom", Mock(return_value=(rows, total)))
    paper, notes, _ = issue.make_draft(submission)
    assert paper_keys(paper) == ["arxiv:2610.99999"] and "possible duplicate " + existing["id"] in notes


def test_model_http_failure_stops_generation_without_leaking_body(submission, monkeypatch, capsys, tmp_path):
    from cwm.agents.llm import ProviderError

    output = tmp_path / "output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    error = ProviderError("HTTP 403")
    monkeypatch.setattr(issue, "fact_check", Mock(side_effect=error))
    with pytest.raises(SystemExit):
        issue.make_draft(submission, model="fake")
    assert output.read_text().strip() == "failure_reason=Model request failed (HTTP 403)."
    assert (
        capsys.readouterr().err.strip() == "Model request failed (HTTP 403). No draft created for issue #42."
    )


@pytest.mark.parametrize("wrapped", [False, True])
def test_model_failure_routes_to_manual_without_exposing_error(submission, monkeypatch, wrapped):
    from pydantic_ai.exceptions import UnexpectedModelBehavior

    error = proposals.InvalidProposal if wrapped else UnexpectedModelBehavior
    monkeypatch.setattr(issue, "fact_check", Mock(side_effect=error("secret=do-not-print")))
    paper, notes, context = issue.make_draft(submission, model="fake")
    assert "2610.99999" in context["evidence"]
    assert "Confirm identity" in context["uncertainties"][0]
    assert paper is None and "Manual review" in notes
    assert context["failure"] in notes
    assert "secret=do-not-print" not in notes


@pytest.mark.parametrize("corrects", [True, False])
@pytest.mark.parametrize("discovery", [False, True])
def test_model_retry_replaces_whole_invalid_patch(submission, catalog_data, corrects, discovery):
    import time

    from pydantic_ai.messages import ModelResponse, RetryPromptPart, TextPart
    from pydantic_ai.models.function import FunctionModel

    from cwm.agents.source_tools import SourceReader

    catalog, vocab = catalog_data
    base = proposals.bibliography("2610.99999", set())
    source = source_evidence()
    reader = SourceReader(max_calls=1, max_bytes=4096, deadline=time.monotonic() + 30)
    reader.inspected_urls.update({source["source"], "https://arxiv.org/html/2610.99999"})
    attempts = []

    def respond(messages, info):
        if attempts:
            assert any(
                isinstance(p, RetryPromptPart) and "missing" in str(p.content) for p in messages[-1].parts
            )
        target = "renderer" if attempts and corrects else "missing"
        attempts.append(target)
        args = proposal(
            catalog["papers"][0],
            module_coverage={
                k: dict(status="partial", scope=["full_text"], evidence=source)
                for k in ("technical_details",)
            },
            technical_details=dict(
                models=[{"id": "renderer", "roles": ["renderer"], "evidence": source}],
                conditioning=[
                    {
                        "target": target,
                        "signal": "depth",
                        "role": "input",
                        "stages": ["inference"],
                        "evidence": source,
                    }
                ],
            ),
        )
        return ModelResponse(parts=[TextPart(json.dumps(args))])

    def run():
        return proposals.fact_check(
            base, {}, vocab, FunctionModel(respond), catalog, reader=reader, discovery=discovery
        )

    if corrects:
        _, draft = run()
        assert (
            draft["technical_details"]["conditioning"][0]["target"] == "renderer"
            and draft["technical_details"]["models"][0]["id"] == "renderer"
        )
    else:
        with pytest.raises(proposals.InvalidProposal):
            run()
    assert len(attempts) == 2 and "models" not in base.get("technical_details", {})


def test_cross_work_reference_is_atomic(submission, catalog_data):
    catalog, vocab = catalog_data
    base = proposals.bibliography("2610.99999", set())
    target = next(
        p
        for p in catalog["papers"]
        if p.get("technical_details", {}).get("benchmarks") and p.get("technical_details", {}).get("datasets")
    )
    row = {
        "protocol": {"paper": target["id"], "benchmark": target["technical_details"]["benchmarks"][0]["id"]},
        "dataset_refs": [
            {"paper": target["id"], "dataset": target["technical_details"]["datasets"][0]["id"]}
        ],
        "evidence": source_evidence(),
    }
    facts = proposal(
        catalog["papers"][0],
        technical_details={"evaluations": [row]},
        module_coverage={
            "evaluations": dict(status="partial", scope=["full_text"], evidence=source_evidence())
        },
    )["facts"]
    assert proposals.apply_proposal(base, facts, catalog, vocab)["technical_details"]["evaluations"] == [row]
    facts["technical_details"]["evaluations"].append(
        {**row, "protocol": {"paper": target["id"], "benchmark": "missing"}}
    )
    with pytest.raises(ValueError, match="reference"):
        proposals.apply_proposal(base, facts, catalog, vocab)
    assert "evaluations" not in base.get("technical_details", {})


def test_non_arxiv_identity_update_uses_existing_record_without_fetch(submission, catalog_data, monkeypatch):
    catalog, vocabularies = copy.deepcopy(catalog_data)
    target = catalog["papers"][0]
    target["publications"] = [{"type": "journal", "doi": "10.1234/canonical", "openreview": "CaseSensitive"}]
    monkeypatch.setattr(issue, "load_catalog", lambda root: (catalog, vocabularies))
    for source in ["https://doi.org/10.1234/CANONICAL", "openreview:CaseSensitive"]:
        submission["body"] = (
            f"### Primary source URL / arXiv ID\n\n{source}\n\n### Corrections or fact notes\n\nFormal publication update."
        )
        paper, notes, _ = issue.make_draft(submission, model=None)
        assert paper is None and target["id"] in notes
    proposals.fetch_arxiv_atom.assert_not_called()


def test_short_title_slug_collision_never_overwrites(submission, catalog_data, monkeypatch):
    catalog, vocabularies = copy.deepcopy(catalog_data)
    occupied = catalog["papers"][0]["id"]
    monkeypatch.setattr(issue, "load_catalog", lambda root: (catalog, vocabularies))
    submission["body"] = submission["body"].replace(
        "\n\n### Official resources",
        "\n\n### Preferred short title\n\n" + occupied + "\n\n### Official resources",
    )
    paper, notes, _ = issue.make_draft(submission, model=None)
    assert paper["id"] != occupied
    assert paper["short_title"] == paper["title"]
    assert "status" not in paper["verification"]


def test_atomic_publications_and_protected_coverage(submission, catalog_data):
    catalog, vocab = catalog_data
    base = proposals.bibliography("2610.99999", set())
    evidence = source_evidence()
    conference = {
        "type": "conference",
        "venue": "Test Conference",
        "doi": "10.1234/new",
        "evidence": evidence,
    }
    facts = proposal(
        catalog["papers"][0],
        publications=[conference, *base["publications"]],
        resources=[
            {
                "id": "hf-paper",
                "kind": "hf_paper",
                "url": "https://huggingface.co/papers/2610.99999",
                "provenance": evidence["source"],
                "evidence": evidence,
            }
        ],
    )["facts"]
    draft = proposals.apply_proposal(base, facts, catalog, vocab)
    assert draft["publications"] == [conference, *base["publications"]]
    assert resource_status(draft)["status"] != "available"
    with pytest.raises(ValueError, match="original preprint"):
        proposals.apply_proposal(base, dict(facts, publications=[conference]), catalog, vocab)
    with pytest.raises(ValueError, match="partial"):
        proposals.apply_proposal(
            base,
            dict(
                facts,
                module_coverage={
                    "technical_details": {"status": "reviewed", "scope": ["full_text"], "evidence": evidence}
                },
            ),
            catalog,
            vocab,
        )
    catalog = copy.deepcopy(catalog)
    doi = "10.1234/existing"
    catalog["papers"][0].setdefault("publications", []).append({"type": "journal", "doi": doi})
    with pytest.raises(ValueError, match="duplicate|already|Duplicate"):
        proposals.apply_proposal(
            base, dict(facts, publications=[dict(conference, doi=doi), *base["publications"]]), catalog, vocab
        )


def test_non_arxiv_source_backed_draft(catalog_data):
    catalog, vocab = catalog_data
    url = "https://doi.org/10.1234/non-arxiv"
    metadata = {"url": url, "identifier": "doi:10.1234/non-arxiv"}
    facts = {
        "title": "New work",
        "authors": ["A Author"],
        "publications": [
            {
                "type": "journal",
                "doi": "10.1234/non-arxiv",
                "evidence": {"source": url, "location": "Publisher header", "checked": "2026-10-01"},
            }
        ],
    }
    paper = proposals.apply_proposal(metadata, facts, catalog, vocab, allow_draft=True)
    assert paper_keys(paper) == [metadata["identifier"]] and paper["published"] is None


def test_non_arxiv_unreachable_source_stays_manual(submission, monkeypatch):
    submission["body"] = "### Primary source URL / arXiv ID\n\nhttps://doi.org/10.1234/non-arxiv"
    monkeypatch.setattr(issue, "fetch_url", Mock(return_value=None))
    model = Mock()
    monkeypatch.setattr(issue, "fact_check", model)
    paper, notes, _ = issue.make_draft(submission, model="fake")
    assert paper is None and "Primary source retrieval was incomplete" in notes
    model.assert_not_called()


def test_model_proposed_resource_requires_locatable_evidence(submission, catalog_data, monkeypatch):
    sample = catalog_data[0]["papers"][0]
    result = proposal(
        sample,
        resources=[
            {
                "id": "code",
                "kind": "code",
                "url": "https://example.com/code",
                "provenance": "https://arxiv.org/html/2610.99999",
            }
        ],
    )
    with pytest.raises(ValueError, match="add primary-source evidence"):
        proposals.apply_proposal(proposals.bibliography("2610.99999", set()), result["facts"], *catalog_data)


def test_page_reader_preserves_primary_outgoing_links():
    from cwm.agents.source_tools import PageText

    parser = PageText("https://example.org/paper")
    parser.feed(
        '<p>Resources <a href="https://github.com/author/code">Code</a> <a href="/pdf">PDF</a></p>'
        '<script>hidden</script><a href="javascript:noop()">Bad</a>'
    )
    text = " ".join(parser.parts)
    assert "https://github.com/author/code" in text and "https://example.org/pdf" in text
    assert "hidden" not in text and "javascript:" not in text


def test_pdf_reader_retains_page_locations_for_evidence(monkeypatch):
    import pypdf

    from cwm.agents.source_tools import extract_pdf

    reader = Mock()
    reader.pages = [
        Mock(extract_text=Mock(return_value="The paper")),
        Mock(extract_text=Mock(return_value="Table 2")),
    ]
    monkeypatch.setattr(pypdf, "PdfReader", Mock(return_value=reader))
    text, limited = extract_pdf(b"%PDF", "Table 2")
    assert "[PDF page 2]\nTable 2" in text
    assert not limited


def test_review_notes_use_bounded_inert_sections():
    body = "### Primary source URL / arXiv ID\n\n2610.99999\n\nUnique context"
    notes = issue.review_notes({"number": 7, "body": body}, [], [], draft=True)
    assert notes.count("Unique context") == 1
    assert body in MarkdownIt().render(notes)
    hostile = "~~~\r## Injected\n<script>bad</script>\n" + "~" * 20000 + "✨" * 20000
    notes = issue.review_notes({"number": 7, "body": hostile}, [hostile], [hostile] * 30, draft=True)
    assert len(notes.encode("utf-8")) < 65536
    assert "Closes #7" in notes and "[Truncated." in notes
    html = MarkdownIt().render(notes)
    assert html.count("<pre><code>") == 3
    assert "<script>" not in html and "<h2>Injected" not in html


def test_quick_issue_ignores_extra_form_headings():
    assert issue.parse_issue("### Primary source URL / arXiv ID\n\n2610.12345\n### Other\nabc") == {
        "Primary source URL / arXiv ID": "2610.12345"
    }


def test_draft_artifact_round_trip_is_validated_without_a_model(submission, tmp_path):
    source = issue.load_catalog(ROOT)
    paper, _, context = issue.make_draft(submission)
    paper["domains"] = ["games"]
    directory = tmp_path / "artifact"
    issue.write_draft_artifact(directory, paper, context)
    restored, notes = issue.validate_draft_artifact(directory, submission, *source)
    assert restored == paper and "status" not in restored["verification"]
    assert "Closes #42" in notes and "Model unavailable" in notes
    assert {path.name for path in directory.iterdir()} == {"paper.yaml", "review.json"}

    # A proposal cannot replace a primary record or smuggle arbitrary Markdown
    # past the publisher by modifying its typed review data.
    (directory / "review.json").write_text('{"evidence":"@attacker", "uncertainties":[], "extra":"bad"}')
    with pytest.raises(ValueError, match="review context"):
        issue.validate_draft_artifact(directory, submission, *source)


def test_draft_artifact_rejects_unapproved_fields_and_file_types(submission, tmp_path):
    source = issue.load_catalog(ROOT)
    paper, _, context = issue.make_draft(submission)
    directory = tmp_path / "artifact"
    issue.write_draft_artifact(directory, paper, context)
    paper["taxonomy"] = {"tabs": []}  # Editorial structures cannot enter a paper artifact.
    issue.write_paper(directory / "paper.yaml", paper)
    with pytest.raises(ValueError, match="catalog validation"):
        issue.validate_draft_artifact(directory, submission, *source)
    del paper["taxonomy"]
    paper["author_statements"] = [
        {
            "kind": "author_statement",
            "speaker": "Fixture author",
            "claim": "A release is planned.",
            "scope": "Training",
            "evidence": {
                "source": "https://example.org/author/statement",
                "location": "Announcement",
                "checked": "2026-12-20",
            },
        }
    ]
    issue.write_paper(directory / "paper.yaml", paper)
    with pytest.raises(ValueError, match="protected approval"):
        issue.validate_draft_artifact(directory, submission, *source)
    del paper["author_statements"]
    issue.write_paper(directory / "paper.yaml", paper)
    extra = directory / "surprise.txt"
    extra.write_text("unexpected")
    with pytest.raises(ValueError, match="exactly two regular"):
        issue.validate_draft_artifact(directory, submission, *source)
    extra.unlink()
    review = directory / "review.json"
    target = tmp_path / "outside.json"
    review.rename(target)
    review.symlink_to(target)
    with pytest.raises(ValueError, match="exactly two regular"):
        issue.validate_draft_artifact(directory, submission, *source)


def test_shared_openai_configuration(monkeypatch):
    from cwm.agents.llm import api_key

    monkeypatch.setenv("LLM_API_KEY", "intake")
    assert api_key() == "intake"
    assert get_model("review") == automation.settings().models.review
    assert get_model() == automation.settings().models.intake


@pytest.mark.parametrize("tool_calls,input_tokens,finish", [(0, 0, False), (9, 0, True), (1, 120000, True)])
def test_responses_corrects_invalid_structure(
    submission, catalog_data, tool_calls, input_tokens, finish, monkeypatch
):

    import httpx
    import openai
    from pydantic_ai import RunUsage

    catalog, vocab = catalog_data
    base = proposals.bibliography("2610.99999", set())
    requests = []

    def respond(request):
        body = json.loads(request.content)
        requests.append(body)
        assert request.url.path == "/v1/responses"
        assert "technical_details" in str(body.get("instructions") or body["input"])
        assert any(tool["name"] == "lookup_objects" for tool in body["tools"])
        # The provider returns a protected field; native validation must request a replacement.
        patch = {"title": "Untrusted title"} if len(requests) == 1 else {}
        return httpx.Response(
            200,
            json={
                "id": "resp_offline",
                "object": "response",
                "created_at": 1,
                "status": "completed",
                "model": "test-model",
                "output": [
                    {
                        "id": f"msg_{len(requests)}",
                        "type": "message",
                        "role": "assistant",
                        "status": "completed",
                        "content": [
                            {"type": "output_text", "annotations": [], "text": json.dumps({"facts": patch})}
                        ],
                    }
                ],
                "usage": {"input_tokens": 10, "output_tokens": 10, "total_tokens": 20},
            },
        )

    client = openai.AsyncOpenAI(
        api_key="offline-test-key",
        base_url="https://example.invalid/v1",
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(respond)),
        max_retries=0,
    )
    monkeypatch.setattr(openai, "AsyncOpenAI", lambda **kwargs: client)
    monkeypatch.setenv("LLM_API_KEY", "offline")
    model = get_model()

    result, draft = proposals.fact_check(
        base,
        {},
        vocab,
        model,
        catalog,
        discovery=finish,
        usage=RunUsage(tool_calls=tool_calls, input_tokens=input_tokens),
    )
    if finish:
        assert all(r["tool_choice"] == "none" for r in requests)
    assert client.is_closed() and len(requests) == 2
    from cwm.agents.llm import OUTPUT_LIMIT

    limits = [r["max_output_tokens"] for r in requests]
    assert limits == [OUTPUT_LIMIT, OUTPUT_LIMIT - 10]
    assert result.facts.model_dump() == {} and draft is None
    assert "title" in str(requests[1]["input"][-1])


def test_pydantic_ai_budget_stops_before_model_request(submission, catalog_data):
    from pydantic_ai.models.function import FunctionModel
    from pydantic_ai.usage import RunUsage

    catalog, vocab = catalog_data
    base = proposals.bibliography("2610.99999", set())

    def respond(messages, info):
        pytest.fail("An exhausted run must not send a provider request")

    with pytest.raises(proposals.InvalidProposal):
        proposals.fact_check(base, {}, vocab, FunctionModel(respond), catalog, usage=RunUsage(requests=16))


def test_incremental_technical_patch_preserves_actual_code_world_model(catalog_data):
    from copy import deepcopy

    catalog, vocab = catalog_data
    paper = next(p for p in catalog["papers"] if p["id"] == "code-world-model")
    before = deepcopy(paper)
    facts = {"technical_details": {"training": {"note": "Fixture: source-specific training context."}}}
    draft = proposals.apply_proposal(paper, facts, catalog, vocab, before=paper)
    expected = deepcopy(before)
    expected["technical_details"]["training"]["note"] = facts["technical_details"]["training"]["note"]
    assert draft == expected and paper == before

    models = deepcopy(before["technical_details"]["models"])
    models[0].pop("evidence")
    with pytest.raises(ValueError, match="complete object"):
        proposals.apply_proposal(
            paper, {"technical_details": {"models": models}}, catalog, vocab, before=paper
        )

    models = deepcopy(before["technical_details"]["models"])
    models[0]["evidence"] = {**models[0]["evidence"], "location": "Unrelated section"}
    with pytest.raises(ValueError, match="Removing evidence"):
        proposals.apply_proposal(
            paper, {"technical_details": {"models": models}}, catalog, vocab, before=paper
        )


def test_patch_preserves_scalar_arrays_and_order(catalog_data):
    catalog, vocab = catalog_data
    paper = next(p for p in catalog["papers"] if p["id"] == "artilogic")
    paper = dict(paper, institutions=["ShanghaiTech University", "Other University"])
    institutions = paper["institutions"]
    with pytest.raises(ValueError, match="Removing or changing"):
        proposals.apply_proposal(
            paper, {"institutions": ["Invented University", *institutions[1:]]}, catalog, vocab, before=paper
        )
    proposals.check_replacement(["A", "B"], ["B", "A", "C"], "institutions")
    proposals.check_replacement(["A", "B"], ["A", "B", "C"], "authors")
    with pytest.raises(ValueError, match="reordering"):
        proposals.check_replacement(["A", "B"], ["B", "A"], "authors")


def test_patch_preserves_object_bindings_and_evidence():
    evidence = source_evidence()
    old = [{"id": "renderer", "name": "Original", "evidence": evidence}]
    with pytest.raises(ValueError, match="Ambiguous replacement"):
        proposals.check_replacement(old, [*old, dict(old[0], roles=["renderer"])], "technical_details.models")
    with pytest.raises(ValueError):
        proposals.check_replacement(
            old, [{"id": "renderer", "name": "Other", "evidence": evidence}], "technical_details.models"
        )
    with pytest.raises(ValueError, match="Removing evidence"):
        proposals.check_replacement(
            old,
            [{"id": "renderer", "name": "Original", "evidence": dict(evidence, location="Other section")}],
            "technical_details.models",
        )
    proposals.check_replacement(
        old,
        [{"id": "extra"}, dict(old[0], roles=["renderer"])],
        "technical_details.models",
    )


def test_patch_preserves_unidentified_rows_without_positional_binding():
    evidence = source_evidence()
    rows = [
        {"kind": "citation", "label": "First", "evidence": evidence},
        {"kind": "dependency", "label": "Second", "evidence": evidence},
    ]
    proposals.check_replacement(rows, [*rows[::-1], {"kind": "citation", "label": "Third"}], "relations")
    changed = copy.deepcopy(rows)
    changed[0]["label"] = "Unrelated"
    with pytest.raises(ValueError):
        proposals.check_replacement(rows, changed, "relations")
    changed = copy.deepcopy(rows)
    del changed[0]["evidence"]
    with pytest.raises(ValueError, match="complete object"):
        proposals.check_replacement(rows, changed, "relations")


def test_anonymous_matches_reserve_exact_rows_and_reject_ambiguity():
    a = {"kind": "citation"}
    b = dict(a, label="B")
    c = dict(a, label="C")
    proposals.check_replacement([a, b], [b, c], "relations")
    named = dict(a, id="fixed")
    proposals.check_replacement([a, named], [dict(named, note="extra"), b], "relations")
    with pytest.raises(ValueError, match="Ambiguous"):
        proposals.check_replacement([a], [b, c], "relations")
    with pytest.raises(ValueError):
        proposals.check_replacement([a, a], [a, {"kind": "dependency"}], "relations")


def test_dataset_release_needs_new_evidence_and_same_subset():
    old = {"subset": "train", "released": False, "evidence": source_evidence()}

    def datasets(row):
        return [{"id": "set", "releases": [row]}]

    new = dict(old, released=True, evidence=[old["evidence"], dict(source_evidence(), location="Release")])
    path = "technical_details.datasets"
    proposals.check_replacement(datasets(old), datasets(new), path)
    with pytest.raises(ValueError, match="Ambiguous"):
        proposals.check_replacement([old], [old, new], "technical_details.datasets.item.releases")
    for bad in (
        dict(new, evidence=old["evidence"]),
        dict(new, subset="test"),
        dict(new, evidence=new["evidence"][1]),
    ):
        with pytest.raises(ValueError):
            proposals.check_replacement(datasets(old), datasets(bad), path)


def test_patch_allows_checked_resource_and_evidenced_release_updates():
    evidence = source_evidence()
    resource = {
        "id": "repo",
        "kind": "code",
        "url": "https://example.org/code",
        "provenance": evidence["source"],
        "checked": "2026-10-01",
        "reachability": "unknown",
    }
    updated = dict(resource, checked="2026-10-02", reachability="reachable")
    proposals.check_replacement([resource], [updated], "resources")
    with pytest.raises(ValueError):
        proposals.check_replacement([resource], [dict(updated, checked="2026-09-01")], "resources")
    assert (
        proposals.merge_facts({"resources_checked": "2026-10-01"}, {"resources_checked": "2026-10-02"})[
            "resources_checked"
        ]
        == "2026-10-02"
    )
    prior = [{"id": "model", "kind": "weights", "release": {"released": None}}]
    updated = [
        {
            "id": "model",
            "kind": "weights",
            "release": {"released": True, "coverage": "full", "access": "public", "evidence": evidence},
        }
    ]
    proposals.check_replacement(prior, updated, "components")
    with pytest.raises(ValueError):
        proposals.check_replacement(
            prior,
            [
                {
                    "id": "model",
                    "kind": "weights",
                    "release": {"released": True, "coverage": "full", "access": "public"},
                }
            ],
            "components",
        )


def test_revision_uses_verified_text_and_preserves_existing_experiments(catalog_data):
    from cwm.maintenance.arxiv_revisions import revision

    catalog, vocab = catalog_data
    paper = copy.deepcopy(next(p for p in catalog["papers"] if p["id"] == "object-anchor"))
    preprint = next(row for row in paper["publications"] if row.get("arxiv") == "2612.14777")
    preprint.update(version="v1", updated=paper["published"])
    old = dict(suite="Original suite", evidence=source_evidence())
    paper["technical_details"]["evaluations"] = [old]
    paper.setdefault("module_coverage", {})["evaluations"] = dict(
        status="partial", scope=["full_text"], evidence=old["evidence"]
    )
    source = dict(
        arxiv="2612.14777",
        published=paper["published"],
        version=2,
        updated="2026-12-16",
        title="Revised Object Anchor",
        abstract="The revised abstract.",
    )
    base, needs_check = revision(paper, source, received="2026-12-20")
    assert needs_check
    url = "https://arxiv.org/abs/2612.14777v2"
    tests_url = "https://arxiv.org/html/2612.14777v2"
    new = dict(suite="New suite", evidence=dict(source=tests_url, location="Table 1", checked="2026-12-20"))

    def inspect(result, observed):
        reader = issue.SourceReader(max_calls=1, max_bytes=1000, deadline=time.monotonic() + 30)
        reader.inspected_urls.update(observed)
        model = TestModel(call_tools=[], custom_output_text=json.dumps(result))
        return proposals.fact_check(base, source, vocab, model, catalog, before=paper, reader=reader)[1]

    assert inspect({"facts": {}, "uncertainties": ["Title conflict"]}, []) is None
    result = dict(confirm_revision=True, facts={}, evidence=[f"{url} — title and abstract"])
    with pytest.raises(proposals.InvalidProposal):
        inspect(result, [tests_url])
    with pytest.raises(proposals.InvalidProposal):
        inspect(dict(result, evidence=[tests_url]), [tests_url, url])
    draft = inspect(result, [url])
    assert draft == dict(base, title=source["title"], abstract=source["abstract"])
    assert draft["id"] == paper["id"] and draft["published"] == paper["published"]
    result["facts"] = {"technical_details": {"evaluations": [old, new]}}
    draft = inspect(result, [url, tests_url])
    assert draft["technical_details"]["evaluations"] == [old, new]
    assert paper["technical_details"]["evaluations"] == [old]
    with pytest.raises(ValidationError):
        proposals.RevisionResult.model_validate(dict(result, facts={"title": "Unverified title"}))


def test_conference_only_proposal_is_scoped_to_publications(catalog_data):
    catalog, vocab = catalog_data
    paper = next(p for p in catalog["papers"] if p["id"] == "object-anchor")
    conference = {
        "type": "conference",
        "venue": "Example Conference",
        "source": "https://example.org/paper",
        "evidence": dict(source="https://example.org/paper", location="Title", checked="2026-12-20"),
    }
    facts = dict(publications=[conference, *paper["publications"]])
    reader = issue.SourceReader(max_calls=1, max_bytes=1000, deadline=time.monotonic() + 30)
    reader.inspected_urls.add(conference["source"])
    result = dict(facts=facts, evidence=["https://example.org/paper — title"])
    model = TestModel(call_tools=[], custom_output_text=json.dumps(result))
    checked, draft = proposals.fact_check(
        paper,
        {"changes": {"conference": ["Example 2026"]}},
        vocab,
        model,
        catalog,
        before=paper,
        reader=reader,
    )
    assert isinstance(checked.facts, proposals.PublicationFacts)
    assert draft == dict(paper, **facts)


def test_issue_file_accepts_event_and_plain_json(tmp_path, submission):
    path = tmp_path / "issue.json"
    for payload in (submission, {"issue": submission}):
        path.write_text(json.dumps(payload))
        assert issue.read_issue(path) == submission


def test_submit_exposes_artifact_errors(tmp_path, submission, monkeypatch):
    path = tmp_path / "issue.json"
    path.write_text(json.dumps(submission))
    monkeypatch.setattr(issue, "load_catalog", lambda: ({}, {}))
    with pytest.raises(ValueError, match="exactly two regular"):
        issue.submit(repository="org/repo", artifact_dir=tmp_path, issue=path)
    monkeypatch.setattr(issue, "validate_draft_artifact", Mock(side_effect=KeyError("unexpected")))
    with pytest.raises(KeyError, match="unexpected"):
        issue.submit(repository="org/repo", artifact_dir=tmp_path, issue=path)


@pytest.mark.parametrize(
    "kind, expected",
    [("timeout", "timed out"), ("limit", "usage limit"), ("invalid", "after retries")],
)
def test_generation_reports_safe_failure(submission, monkeypatch, tmp_path, capsys, kind, expected):
    from pydantic_ai.exceptions import UnexpectedModelBehavior, UsageLimitExceeded

    cause = {"timeout": TimeoutError, "limit": UsageLimitExceeded, "invalid": UnexpectedModelBehavior}[kind]
    error = proposals.InvalidProposal("private response")
    error.__cause__ = cause("private response")
    monkeypatch.setattr(issue, "get_model", lambda: "fake")
    monkeypatch.setattr(issue, "fact_check", Mock(side_effect=error))
    monkeypatch.setattr(issue, "load_catalog", lambda root: ({"papers": []}, {}))
    # An invalid bibliography cannot be used as a fallback.
    monkeypatch.setattr(issue, "proposal_errors", lambda *args: [Mock(message="invalid bibliography")])
    event = tmp_path / "event.json"
    event.write_text(json.dumps(submission))
    output, summary = tmp_path / "output", tmp_path / "summary"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    with pytest.raises(SystemExit) as failed:
        issue.generate(artifact_dir=tmp_path / "draft", issue=event)
    assert failed.value.code != 0
    assert not (tmp_path / "draft").exists()
    assert output.read_text().startswith("failure_reason=")
    captured = capsys.readouterr()
    assert "private response" not in captured.out
    for text in (captured.err, output.read_text(), summary.read_text()):
        assert expected in text and "private response" not in text


def test_manual_intake_warns_without_failing(submission, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(issue, "get_model", lambda: None)
    monkeypatch.setattr(issue, "load_catalog", lambda root: ({"papers": []}, {}))
    submission["body"] = "### Primary source URL / arXiv ID\n\nhttps://publisher.example/paper"
    event = tmp_path / "event.json"
    event.write_text(json.dumps(submission))
    output = tmp_path / "output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    issue.generate(artifact_dir=tmp_path / "draft", issue=event)
    assert "::warning::Manual review required" in capsys.readouterr().out
    assert output.read_text().strip() == "draft_available=false"
    assert not (tmp_path / "draft").exists()


def test_usage_limit_retains_only_verified_arxiv_metadata(submission, catalog_data, monkeypatch, tmp_path):
    from pydantic_ai.exceptions import UsageLimitExceeded

    def exhaust(metadata, *args, **kwargs):
        metadata["title"] = "unverified private content"
        raise proposals.InvalidProposal("private response") from UsageLimitExceeded(
            "Exceeded the input_tokens_limit of 120000 (private response)"
        )

    monkeypatch.setattr(issue, "get_model", lambda: "fake")
    monkeypatch.setattr(issue, "fact_check", exhaust)
    event = tmp_path / "event.json"
    event.write_text(json.dumps(submission))
    output, summary = tmp_path / "output", tmp_path / "summary"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    directory = tmp_path / "draft"
    issue.generate(artifact_dir=directory, issue=event)
    paper, notes = issue.validate_draft_artifact(directory, submission, *catalog_data)
    assert paper_keys(paper) == ["arxiv:2610.99999"]
    assert "tldr" not in paper and "track" not in paper
    assert "private" not in paper["title"]
    assert "draft_available=true" in output.read_text()
    assert "metadata_notice=" in output.read_text()
    for text in (notes, summary.read_text(), output.read_text()):
        assert "input tokens" in text and "Only arXiv metadata" in text
        assert "private response" not in text
    with pytest.raises(ValueError):
        proposals.validate_draft(*catalog_data, paper, None)


def test_discovery_defers_only_the_technical_schema():
    compact = proposals.FactCheckResult[proposals.DiscoveryFacts].model_json_schema()
    full = proposals.FactCheckResult[proposals.PaperFacts].model_json_schema()
    assert len(json.dumps(compact)) < len(json.dumps(full)) / 2
    assert "TechnicalDetails" not in compact["$defs"]
    assert "TechnicalDetails" in full["$defs"]
    schema = proposals.technical_schema(["models", "conditioning"])
    assert set(schema["properties"]) == {"models", "conditioning"}
    assert "Model" in schema["$defs"]
    assert "models" in proposals.technical_schema(["missing"])["available"]
    with pytest.raises(ValidationError):
        proposals.DiscoveryFacts(technical_details={"models": [{"made_up": "unverified"}]})


def test_daily_exclusion_requires_inspected_evidence(submission, catalog_data):
    from pydantic_ai.messages import ModelResponse, TextPart
    from pydantic_ai.models.function import FunctionModel

    catalog, vocab = catalog_data
    base = proposals.bibliography("2610.99999", set())

    def exclude(messages, info):
        return ModelResponse(
            parts=[
                TextPart(
                    json.dumps(
                        {
                            "out_of_scope": True,
                            "facts": {},
                            "evidence": ["https://arxiv.org/abs/2610.99999 — abstract"],
                        }
                    )
                )
            ]
        )

    with pytest.raises(proposals.InvalidProposal, match="No validated proposal"):
        proposals.fact_check(base, {}, vocab, FunctionModel(exclude), catalog, discovery=True)
