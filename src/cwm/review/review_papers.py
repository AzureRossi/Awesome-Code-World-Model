"""Print a read-only review checklist from the paper diff. Never approve a record."""

import html
import re
import subprocess

from cwm import ROOT
from cwm.catalog.core import decode_paper_yaml
from cwm.catalog.yaml_source import decode_yaml, read_bytes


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


def revision_context(base, proposed_head=None):
    paths = changed_paths(base)
    checkout = require_sha(subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip())
    dirty = subprocess.check_output(["git", "status", "--porcelain", "-z"], cwd=ROOT)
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


def changes(base):
    names = changed_paths(base)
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
        if not re.fullmatch(r"data/papers/[a-z0-9]+(?:-[a-z0-9]+)*\.yaml", name):
            raise ValueError("Unexpected paper path")
        path = ROOT / name
        if path.is_symlink():
            raise ValueError("Paper symlinks are unsupported")
        old = subprocess.check_output(["git", "show", f"{base}:{name}"], cwd=ROOT) if name in known else None
        before = decode_paper_yaml(old) if old else {}
        after = decode_paper_yaml(read_bytes(path)) if path.exists() else {}
        yield path.stem, before, after


def checklist(rows, context=()):
    yield "## Paper review"
    yield "Structural checks only. Run the review-paper skill from the trusted base in a fresh session."
    yield from context
    for slug, before, after in rows:
        yield f"\n### `{slug}`"
        if not after:
            yield "- Removal. Check permanent IDs, citations and incoming links."
            continue
        fields = sorted(
            k
            for k in before.keys() | after.keys()
            if k not in before or k not in after or before[k] != after[k]
        )
        # Only schema field names, never free text, enter the workflow summary.
        safe = [f"`{k}`" for k in fields if re.fullmatch("[a-z_]+", k)]
        yield "- Changed fields: " + (", ".join(safe) or "format only")
        if not before:
            yield "- New proposal. Confirm primary sources and scope."
        elif not fields:
            yield "- Formatting only. Confirm source facts and review dates remain unchanged."
        else:
            yield "- Correction. Recheck changed facts against the previous verified record."
        if set(fields) & {"resources", "datasets", "components", "training"}:
            yield "- Verify component and subset access separately. Check actual training use and release claims."
        if set(fields) & {"benchmarks", "evaluations", "relations"}:
            yield "- Check the original experiment table, variants, citations and comparison scope."
        if "author_statements" in fields:
            yield "- Verify the speaker and public statement permalink. Separate attribution from confirmed facts."
        if set(fields) & {"verification", "module_coverage"}:
            yield "- Confirm changed module coverage with a maintainer."


def literal(value):
    text = " ".join(str(value).split())[:600].replace("@", "＠")
    text = html.escape(text).replace("::", "∷")
    fence = "`" * (1 + max((len(match) for match in re.findall(r"`+", text)), default=0))
    return f"{fence} {text} {fence}"


def curation_nodes(document):
    def visit(nodes, parent=None):
        for position, node in enumerate(nodes):
            members = {
                (member["paper"], member.get("dataset"), member.get("benchmark")): member["reason"]
                for member in node.get("members", [])
            }
            metadata = (
                node.get("title"),
                node.get("question"),
                node.get("boundary"),
                node.get("direction"),
                parent,
                position,
                tuple(members),
            )
            yield node["id"], (metadata, members)
            yield from visit(node.get("children", []), node["id"])

    return dict(visit((document or {}).get("nodes", [])))


def member_name(key):
    paper, dataset, benchmark = key
    return "/".join(
        [
            paper,
            *([f"dataset:{dataset}"] if dataset else []),
            *([f"benchmark:{benchmark}"] if benchmark else []),
        ]
    )


def curation_checklist(base):
    """Display editorial scope changes separately from the paper review."""
    paths = [name for name in changed_paths(base) if re.fullmatch(r"data/taxonomy/[a-z-]+\.yaml", name)]
    if not paths:
        return
    yield "\n## Curation review"
    yield "Editorial review only. Check the research question, reasons and referenced entities independently."
    known = set(
        subprocess.check_output(
            ["git", "ls-tree", "-r", "-z", "--name-only", base, "--", "data/taxonomy"], cwd=ROOT
        )
        .decode()
        .split("\0")
    )
    for name in paths:
        current = ROOT / name
        old = subprocess.check_output(["git", "show", f"{base}:{name}"], cwd=ROOT) if name in known else None
        before = curation_nodes(decode_yaml(old)[1] if old else {})
        after = curation_nodes(decode_yaml(read_bytes(current))[1] if current.exists() else {})
        yield f"\n### {literal(name)}"
        yield f"- Nodes: {len(before)} → {len(after)}. Direct member references: {sum(len(x[1]) for x in before.values())} → {sum(len(x[1]) for x in after.values())}."
        for node in sorted(before.keys() | after.keys()):
            previous = before.get(node, ((), {}))
            proposed = after.get(node, ((), {}))
            if previous == proposed:
                continue
            yield f"- Node {literal(node)}: {len(previous[1])} → {len(proposed[1])} direct members."
            if previous[0] != proposed[0] and node in after:
                title, question, boundary, direction, parent, position, member_order = proposed[0]
                yield f"  - Title: {literal(title)}. Question: {literal(question)}. Boundary: {literal(boundary)}."
                yield f"  - Direction: {literal(direction)}. Parent: {literal(parent)}. Position: {position + 1}."
                if node in before and previous[0][-1] != member_order:
                    yield "  - Member ordering changed."
            old_members, new_members = previous[1], proposed[1]
            for key in sorted(old_members.keys() | new_members.keys(), key=member_name):
                if old_members.get(key) == new_members.get(key):
                    continue
                action = (
                    "Added"
                    if key not in old_members
                    else "Removed"
                    if key not in new_members
                    else "Reason changed"
                )
                yield f"  - {action} {literal(member_name(key))}: {literal(new_members.get(key, old_members.get(key)))}"


def run(*, base: str, head: str | None = None, check_transitions: bool = False):

    if check_transitions:
        from cwm.review.pr_context import transition_errors

        failures = []
        for slug, before, after in changes(base):
            failures.extend(f"{slug}: {error}" for error in transition_errors(before or None, after or None))
        if failures:
            for line in failures:
                # Field paths are drawn from the schema and transition validator.
                print(line)
            raise SystemExit(1)
    # GitHub limits each job summary to 1 MiB. Keep large migrations reviewable
    # without claiming that a truncated structural checklist covers every record.
    budget = 900_000
    from itertools import chain

    for line in chain(checklist(changes(base), revision_context(base, head)), curation_checklist(base)):
        size = len(line.encode("utf-8")) + 1
        if size > budget:
            print(
                "\nChecklist truncated at the summary size limit. Inspect the complete diff for remaining records."
            )
            break
        print(line)
        budget -= size
