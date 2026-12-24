"""Examples from historical Weekly checkpoints."""

from cwm.maintenance.release_links import filter_changes, release_links


def test_noise_only_checkpoint_does_not_trigger_research():
    page = "https://paper.example/"
    links = [
        "https://github.com/features/actions",
        "https://github.com/contact/report-content?content_url=foo",
        "https://github.com/nerfies/nerfies.github.io",
        "https://github.com/eliahuhorwitz/Academic-project-page-template",
        "https://huggingface.co/inference/models",
        "https://huggingface.co/tasks/image-to-video",
        "https://api.github.com/repos/team/paper/releases/123",
        "https://uploads.github.com/repos/team/paper/releases/123/assets{?name,label}",
    ]
    assert release_links(" ".join(links)) == []
    assert filter_changes({}, {page: links}) == {}


def test_mixed_checkpoint_keeps_new_links_and_independent_signals():
    page = "https://paper.example/"
    repo = "https://github.com/Team/Example"
    model = "https://huggingface.co/Team/Example"
    tag = repo + "/releases/tag/ModelA"
    dataset = "https://huggingface.co/datasets/Team/Example"
    paper = {
        "resources": [{"url": repo}, {"url": model}],
        "publications": [{"openreview": "czK5BBdtMP"}],
    }
    leads = {
        "publication": ["https://doi.org/10.1234/new"],
        "access:" + model: {"private": False, "gated": "manual"},
        "activity": ["new release"],
    }
    original = [
        repo.lower() + ".git",
        repo + "/#usage",
        model + "#checkpoint",
        "https://openreview.net/forum?id=czK5BBdtMP}",
        "https://github.com/features/actions",
        tag,
        dataset,
        dataset + "#description",
    ]
    changes = {page: original.copy(), **leads}
    result = filter_changes(paper, changes)
    assert result == {page: [tag, dataset], **leads}
    assert filter_changes(paper, result) == result
    assert changes[page] == original
