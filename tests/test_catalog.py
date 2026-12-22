import copy

import pytest
from ruamel.yaml import YAML

from cwm import ROOT
from cwm.catalog.core import decode_paper_yaml, load_catalog, load_collection, validate_catalog
from cwm.catalog.facts import MISSING_TERMS
from cwm.catalog.yaml_source import MAX_FILE_BYTES, PaperDataError


def test_curated_schema_and_cross_references(catalog_data):
    catalog, vocabularies = catalog_data
    assert len(catalog["papers"]) == len(list((ROOT / "data/papers").glob("*.yaml")))
    assert not validate_catalog(catalog, vocabularies)
    collection = load_collection()
    assert catalog["curated_at"] == (
        collection.get("curated_at")
        or max(max(p["added"], p["verification"]["checked"]) for p in catalog["papers"])
    )
    assert all((ROOT / "data/papers" / f"{p['id']}.yaml").exists() for p in catalog["papers"])


def test_collects_independent_errors(catalog_data):
    catalog, vocabularies = copy.deepcopy(catalog_data)
    a, b, c, d = [p for p in catalog["papers"] if p.get("publications") and "arxiv" in p["publications"][0]][
        :4
    ]
    b["publications"][0]["arxiv"] = a["publications"][0]["arxiv"]
    c["resources"] = [
        {"id": "invalid", "kind": "code", "url": "javascript:alert(1)", "provenance": "https://example.org"}
    ]
    c["verification"]["status"] = "draft"
    c["publications"][0]["arxiv"] = a["publications"][0]["arxiv"]
    c["title"] = a["title"]  # A candidate title alone is not a duplicate identity.
    d["verification"]["status"] = "draft"
    errors = validate_catalog(catalog, vocabularies)
    assert {"duplicate", "schema"} <= {e.code for e in errors}
    assert {"duplicate", "schema"} <= {e.code for e in errors if e.file.endswith(c["id"] + ".yaml")}
    assert all(e.file.endswith(".yaml") and e.field and e.hint for e in errors)
    assert any(e.code == "schema" for e in validate_catalog(catalog, vocabularies, allow_draft=True))


def test_invalid_retired_classification_resource_badge_and_benchmark(catalog_data):
    catalog, vocabularies = copy.deepcopy(catalog_data)
    p = next(p for p in catalog["papers"] if p["id"] == "video2world")
    p["track"] = "nonsense"
    p["resource_status"]["status"] = "wrong"
    assert any(e.code == "schema" and "track" in e.field for e in validate_catalog(catalog, vocabularies))
    del p["track"]
    assert any(e.field == "resource_status" for e in validate_catalog(catalog, vocabularies))
    p["benchmarks"][0]["checks"] = ""
    assert any(e.code == "schema" and "checks" in e.field for e in validate_catalog(catalog, vocabularies))


def test_optional_research_schema(catalog_data):
    catalog, vocabularies = copy.deepcopy(catalog_data)
    p = next(
        p
        for p in catalog["papers"]
        if p["id"] not in catalog["curation"]["reverse"] and p.get("publications")
    )
    p["datasets"] = [
        {
            "id": "fixture-corpus",
            "name": "Corpus",
            "origin": "new",
            "access": "public",
            "scale_note": None,
            "resource": None,
        }
    ]
    p["model_overview"] = {
        "base_models": [],
        "training_methods": [],
        "inference_acceleration": {"supported": None, "techniques": [], "note": None},
        "engines": [],
    }
    assert not validate_catalog(catalog, vocabularies)
    p["publications"][0]["badges"] = [{"label": "Oral", "url": "https://example.com/venue"}]
    assert any(
        "publications.0" in e.field and e.code == "schema" for e in validate_catalog(catalog, vocabularies)
    )


def test_loader_reports_malformed_yaml_and_filename(tmp_path, catalog_data):
    (tmp_path / "data/papers").mkdir(parents=True)
    for name in ("vocabularies.yaml", "collection.yaml"):
        (tmp_path / "data" / name).write_text((ROOT / "data" / name).read_text())
    (tmp_path / "data/papers/broken.yaml").write_text("title: [")
    (tmp_path / "data/papers/wrong.yaml").write_text("id: another\nresource_status: wrong\n")
    c, t = load_catalog(tmp_path)
    errors = validate_catalog(c, t)
    assert {"yaml", "filename", "schema", "derived"} <= {e.code for e in errors}


def test_streaming_delivery_does_not_imply_interaction(catalog_data):
    records = {p["id"]: p for p in catalog_data[0]["papers"]}
    assert records["h3-streaming-vae"]["dimensions"]["interaction"] == ["none"]
    assert records["h3-streaming-vae"]["model_overview"]["delivery"] == ["streaming"]
    assert records["h3-streaming-vae"]["model_overview"]["inference_acceleration"]["supported"] is None
    assert "techniques" not in records["h3-streaming-vae"]["model_overview"]["inference_acceleration"]
    assert records["streaming-cwm"]["dimensions"]["interaction"] == ["unknown"]
    assert records["streaming-cwm"]["model_overview"]["delivery"] == ["streaming"]
    assert all("delivery" not in p.get("dimensions", {}) for p in records.values())
    assert all("collections" not in p for p in records.values())
    assert all(
        not {"streaming", "world_streaming"} & set(p.get("dimensions", {}).get("interaction", []))
        for p in records.values()
    )


def test_dimension_missing_states_are_exclusive(catalog_data):
    catalog, vocabularies = copy.deepcopy(catalog_data)
    assert set(vocabularies["missing_states"]) == MISSING_TERMS | {"unrecorded", "false", "null"}
    paper = next(p for p in catalog["papers"] if p["id"] == "streaming-cwm")
    paper["dimensions"]["interaction"] = ["unknown", "offline"]
    assert any(
        e.code == "contradiction" and e.field == "dimensions.interaction"
        for e in validate_catalog(catalog, vocabularies)
    )


def test_collection_rejects_duplicate_citation_source(tmp_path):
    collection = load_collection()
    collection["citation"]["url"] = "https://example.org"
    (tmp_path / "data").mkdir()
    YAML(typ="safe").dump(collection, tmp_path / "data/collection.yaml")
    with pytest.raises(PaperDataError, match="citation"):
        load_collection(tmp_path)


def test_curated_date_can_be_overridden(tmp_path):
    (tmp_path / "data/papers").mkdir(parents=True)
    (tmp_path / "data/vocabularies.yaml").write_text((ROOT / "data/vocabularies.yaml").read_text())
    collection = load_collection()
    collection["curated_at"] = "2026-12-01"
    YAML(typ="safe").dump(collection, tmp_path / "data/collection.yaml")
    paper = next((ROOT / "data/papers").glob("*.yaml"))
    (tmp_path / "data/papers" / paper.name).write_text(paper.read_text())
    catalog, _ = load_catalog(tmp_path)
    assert catalog["curated_at"] == "2026-12-01"


def test_curated_selections_and_discovery_are_independent(catalog_data):
    catalog, vocabularies = catalog_data
    assert set(t["id"] for t in catalog["curation"]["tabs"]) == {
        "generation",
        "understanding",
        "benchmarks",
        "datasets",
        "surveys",
    }
    assert set(catalog["curation"]["reverse"]) < {p["id"] for p in catalog["papers"]}
    assert all("category" not in p and "classic" not in p for p in catalog["papers"])


def test_documented_streaming_does_not_require_an_editorial_index(catalog_data):
    catalog, vocabularies = copy.deepcopy(catalog_data)
    paper = next(p for p in catalog["papers"] if p["id"] == "h3-streaming-vae")
    assert paper["id"] not in catalog["curation"]["reverse"]
    assert paper["model_overview"]["delivery"] == ["streaming"]
    assert not validate_catalog(catalog, vocabularies)


@pytest.mark.parametrize(
    "content",
    [
        b"x: &a [*a]\n",
        b"x: 1\nx: 2\n",
        b"x: " + b"a" * MAX_FILE_BYTES,
        b"x: " + b"[" * 40 + b"0" + b"]" * 40,
        b"x: " + b"[" + b"0," * 21_000 + b"0]",
        b"x: !!set {unsafe: null}",
        b"x: .nan",
        b"[]",
    ],
)
def test_bounded_paper_source_parser_rejects_abnormal_data(content):
    with pytest.raises(PaperDataError):
        decode_paper_yaml(content)


def test_loader_rejects_unexpected_files_and_symlinks(tmp_path):
    directory = tmp_path / "data/papers"
    directory.mkdir(parents=True)
    for name in ("vocabularies.yaml", "collection.yaml"):
        (tmp_path / "data" / name).write_text((ROOT / "data" / name).read_text())
    ordinary = directory / "not-a-card.txt"
    ordinary.write_text("ignored before the strict source check")
    link = directory / "link.yaml"
    link.symlink_to(ROOT / "data/papers/worldrender.yaml")
    (directory / "hidden-directory").mkdir()
    catalog, vocabulary = load_catalog(tmp_path)
    assert {e.file for e in validate_catalog(catalog, vocabulary) if e.code == "filename"} == {
        "data/papers/not-a-card.txt",
        "data/papers/link.yaml",
        "data/papers/hidden-directory",
    }


def test_nonregular_paper_directory_fails_closed(tmp_path):
    directory = tmp_path / "data"
    directory.mkdir()
    for name in ("vocabularies.yaml", "collection.yaml"):
        (directory / name).write_text((ROOT / "data" / name).read_text())
    (directory / "papers").symlink_to(ROOT / "data/papers", target_is_directory=True)
    catalog, vocabulary = load_catalog(tmp_path)
    assert not catalog["papers"]
    assert any(
        e.file == "data/papers" and e.code == "filename" for e in validate_catalog(catalog, vocabulary)
    )


def test_loading_and_derivation_are_independent(catalog_data):
    from cwm.catalog.core import derive_catalog

    raw, vocabularies = load_catalog()
    assert not validate_catalog(raw, vocabularies)
    assert "module_coverage" not in raw
    assert all("resource_status" not in p for p in raw["papers"])
    derived = derive_catalog(raw)
    assert derived == catalog_data[0]
    assert all("resource_status" not in p for p in raw["papers"])


@pytest.mark.parametrize(
    "change",
    [
        {"track": {"primary": "method", "secondary": ["method"]}},
        {"track": {"primary": "generation"}},
        {"track": {"primary": "system", "secondary": ["dataset", "dataset"]}},
        {"track": {"secondary": ["dataset"]}},
        {"contributions": [{"kind": "method", "primary": True}]},
        {"contributions": [" "]},
    ],
)
def test_track_and_highlight_constraints(catalog_data, change):
    catalog, vocab = copy.deepcopy(catalog_data)
    catalog["papers"][0].update(change)
    assert validate_catalog(catalog, vocab)
