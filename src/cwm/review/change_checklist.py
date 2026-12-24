"""Print a read-only review checklist from the paper diff. Never approve a record."""

import re
import subprocess
from itertools import chain

from cwm import ROOT, git_dirty, git_head
from cwm.catalog.coverage import changed_fields
from cwm.catalog.loader import decode_paper_yaml, load_catalog
from cwm.catalog.records import affected_evaluations
from cwm.catalog.taxonomy import placements
from cwm.catalog.yaml_source import read_bytes
from cwm.review import markdown_literal
from cwm.schema.common import PAPER_PATH


def require_sha(value):
    if not re.fullmatch(r"[a-f0-9]{40}", value):
        raise ValueError("Expected a full commit SHA")
    return value


def changed_paths(base):
    require_sha(base)
    names = (
        subprocess.check_output(["git", "diff", "--no-renames", "--name-only", "-z", base, "--"], cwd=ROOT)
        .decode()
        .split("\0")
    )
    new = (
        subprocess.check_output(["git", "ls-files", "--others", "--exclude-standard", "-z"], cwd=ROOT)
        .decode()
        .split("\0")
    )
    return sorted(set(names + new) - {""})


def is_paper(name):
    return name.startswith("data/papers/")


def revision_context(base, paths, proposed_head=None):
    checkout = require_sha(git_head(ROOT))
    dirty = git_dirty(ROOT)
    yield f"Base revision: `{base}`"
    if proposed_head:
        yield f"Proposed PR head: `{require_sha(proposed_head)}`"
    yield f"Checked-out revision: `{checkout}`"
    if dirty:
        yield "The working tree contains changes beyond the checked-out revision. Review the final committed diff before approval."
    else:
        yield "The checklist covers the checked-out tree, which may be the PR test merge commit."
    count = sum(is_paper(name) for name in paths)
    yield f"Paper YAML paths changed: {count}. Other paths changed: {len(paths) - count}."
    if len(paths) != count:
        yield "Inspect other changed paths independently for unrelated changes or altered review tooling before approving."


def changes(base, names):
    known = set(
        subprocess.check_output(
            ["git", "ls-tree", "-r", "-z", "--name-only", base, "--", "data/papers"], cwd=ROOT
        )
        .decode()
        .split("\0")
    )
    for name in names:
        if not is_paper(name):
            continue
        if not PAPER_PATH.fullmatch(name):
            raise ValueError("Unexpected paper path")
        path = ROOT / name
        old = subprocess.check_output(["git", "show", f"{base}:{name}"], cwd=ROOT) if name in known else None
        before = decode_paper_yaml(old) if old else {}
        after = decode_paper_yaml(read_bytes(path)) if path.exists() else {}
        yield path.stem, before, after


def checklist(rows, context=(), *, papers=()):
    yield "## Paper review"
    yield "Structural checks only. Run the review-paper skill from the trusted base in a fresh session."
    yield from context
    for slug, before, after in rows:
        yield f"\n### `{slug}`"
        if not after:
            yield "- Removal. Check permanent IDs, citations and incoming links."
            continue
        fields = sorted(changed_fields(before, after))
        # Only schema field names, never free text, enter the workflow summary.
        safe = [f"`{k}`" for k in fields if re.fullmatch("[a-z_]+", k)]
        yield "- Changed fields: " + (", ".join(safe) or "format only")
        if not before:
            yield "- New proposal. Confirm primary sources and scope."
        elif not fields:
            yield "- Formatting only. Confirm source facts and review dates remain unchanged."
        else:
            yield "- Correction. Recheck changed facts against the previous verified record."
        before_details = before.get("technical_details", {})
        after_details = after.get("technical_details", {})
        changed_modules = changed_fields(before_details, after_details)
        changed = set(fields) | changed_modules
        if changed & {"resources", "datasets", "components", "training"}:
            yield "- Verify component and subset access separately. Check actual training use and release claims."
        if changed & {"benchmarks", "evaluations", "relations"}:
            yield "- Check the original experiment table, variants, citations and comparison scope."
        if changed_modules & {
            "world_states",
            "conditioning",
            "proxies",
            "code_usage",
            "memory",
            "simulation",
            "reconstruction",
        }:
            yield "- Inspect the exact object bindings, operative state, observed information, signal timing, and runtime evidence."
        if changed_modules & {"datasets", "benchmarks"}:
            affected = affected_evaluations(papers, before, after)
            if affected:
                yield "- Recheck evaluations in " + ", ".join(map(markdown_literal, affected))
        if "domains" in fields:
            yield "- Verify the application domains within the classification scope."
        if "author_statements" in fields:
            yield "- Verify the speaker and public statement permalink. Separate attribution from confirmed facts."
        if set(fields) & {"verification", "module_coverage"}:
            yield "- Confirm changed module coverage with a maintainer."


def taxonomy_checklist(paths, rows):
    """Report editorial changes in paper records and structural topic files."""

    def memberships(paper):
        return {(kind or "paper", owner["id"], row["node"]): row for kind, owner, row, _ in placements(paper)}

    for slug, before, after in rows:
        old, new = memberships(before), memberships(after)
        if old == new:
            continue
        yield f"\n### Taxonomy membership for {markdown_literal(slug)}"
        for key in sorted(old.keys() | new.keys()):
            if old.get(key) != new.get(key):
                action = "Added" if key not in old else "Removed" if key not in new else "Changed"
                yield f"- {action} {markdown_literal('/'.join(key))}: {markdown_literal(new.get(key, old.get(key)))}"
    paths = [name for name in paths if name.startswith("data/taxonomy/")]
    if paths:
        yield "\n## Taxonomy structure"
        yield "Review stable node IDs, topic order and reading boundaries independently."
        for path in paths:
            yield f"- {markdown_literal(path)}"


def check_transitions(*, base: str, allow_draft: bool = False):
    from cwm.catalog.coverage import transition_errors

    failed = False
    for slug, before, after in changes(base, changed_paths(base)):
        for error in transition_errors(before or None, after or None, allow_draft=allow_draft):
            print(f"{slug}: {error}")
            failed = True
    return int(failed)


def run(*, base: str, head: str | None = None):
    paths = changed_paths(base)
    rows = list(changes(base, paths))
    # GitHub limits each job summary to 1 MiB. Keep large migrations reviewable
    # without claiming that a truncated structural checklist covers every record.
    budget = 900_000
    papers = load_catalog(ROOT)[0]["papers"] if rows else ()
    for line in chain(
        checklist(rows, revision_context(base, paths, head), papers=papers),
        taxonomy_checklist(paths, rows),
    ):
        size = len(line.encode("utf-8")) + 1
        if size > budget:
            print(
                "\nChecklist truncated at the summary size limit. Inspect the complete diff for remaining records."
            )
            break
        print(line)
        budget -= size
