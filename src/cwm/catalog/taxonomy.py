"""Derive editorial membership from the paper and object source records."""

from collections import defaultdict
from copy import deepcopy
from pathlib import Path

from pydantic import MISSING, ValidationError

from cwm.catalog import CatalogIssue, paper_file
from cwm.catalog.records import technical
from cwm.catalog.taxonomy_markdown import render_markdown, topic_tabs
from cwm.catalog.yaml_source import PaperDataError, load_yaml, regular_directory
from cwm.schema.taxonomy import DIRECTIONS, TAB_IDS, TaxonomyTab, TaxonomyTopic

OBJECT_TABS = {"benchmarks": "benchmark", "datasets": "dataset"}


def member_key(member):
    return (member["paper"], member.get("benchmark", ""), member.get("dataset", ""))


def unique_members(members):
    result = {}
    for member in members:
        result.setdefault(member_key(member), {k: v for k, v in member.items() if k != "reason"})
    return list(result.values())


def counts(tab, members):
    return {
        "objects": sum(OBJECT_TABS[tab] in m for m in members) if tab in OBJECT_TABS else len(members),
        "papers": len({m["paper"] for m in members}),
    }


def parse_taxonomy(root, papers=None):
    """Read ordered theme files, then derive membership from the supplied paper records."""
    directory = Path(root) / "data/taxonomy"
    tabs, errors, node_ids = [], [], set()
    source_files = {}

    def issue(file, where, message):
        errors.append(
            CatalogIssue(file, where, "taxonomy", message, "Correct the editorial taxonomy source.")
        )

    def nodes(rows, file, tab, direction=None):
        result = []
        for node in rows:
            if node.id in node_ids:
                issue(file, node.id, "Duplicate taxonomy node ID")
                continue
            node_ids.add(node.id)
            source_files[node.id] = file
            branch = direction if node.direction is MISSING else node.direction
            if node.direction is not MISSING and (
                tab not in OBJECT_TABS or direction and direction != branch
            ):
                issue(file, node.id, "Direction is inherited from a resource branch")
                continue
            result.append(
                {
                    **node.model_dump(exclude={"direction", "children"}),
                    **({"direction": branch} if branch else {}),
                    "children": nodes([] if node.children is MISSING else node.children, file, tab, branch),
                }
            )
        return result

    def read(path, model):
        return model.model_validate(load_yaml(path))

    if directory.exists() and not regular_directory(directory):
        issue("data/taxonomy", "", "Expected an ordinary taxonomy directory")
    elif directory.exists():
        for path in sorted(directory.iterdir()):
            file = str(path.relative_to(root))
            if path.name not in TAB_IDS or not regular_directory(path):
                issue(file, "", "Use one ordinary directory per taxonomy tab")
                continue
            try:
                tab = read(path / "index.yaml", TaxonomyTab)
                if tab.id != path.name:
                    raise ValueError("Tab ID must match directory")
                if set(p.name for p in path.iterdir()) != {
                    "index.yaml",
                    *(topic + ".yaml" for topic in tab.topics),
                }:
                    raise ValueError("Topic files must match the tab index")
                children = []
                for topic in tab.topics:
                    source = read(path / (topic + ".yaml"), TaxonomyTopic)
                    children.extend(
                        nodes(
                            source.nodes,
                            file + "/" + topic + ".yaml",
                            tab.id,
                            tab.id if tab.id in DIRECTIONS else None,
                        )
                    )
                source_files["tab:" + tab.id] = file + "/index.yaml"
                tabs.append({**tab.model_dump(exclude={"topics"}), "nodes": children})
            except ValidationError as exc:
                for error in exc.errors(include_url=False, include_input=False):
                    issue(file, ".".join(map(str, error["loc"])), error["msg"])
            except (OSError, PaperDataError, ValueError, RecursionError) as exc:
                issue(file, "", f"Invalid taxonomy YAML: {exc}")
    tabs.sort(key=lambda tab: TAB_IDS.index(tab["id"]))
    for key, message in content_issues({"tabs": tabs}, papers, Path(root) / "site"):
        issue(source_files.get(key, "data/taxonomy"), key + ".content", message)
    result, membership_errors = derive_memberships({"tabs": tabs}, papers or ())
    return result, [*errors, *membership_errors]


def content_issues(taxonomy, papers=None, site_root=None):
    """Check references only against complete indexes supplied by the caller."""
    topic_index = topic_tabs(taxonomy)
    paper_ids = None if papers is None else {p["id"] for p in papers if isinstance(p.get("id"), str)}

    def check(item, key):
        if content := item.get("content"):
            try:
                render_markdown(content, papers=paper_ids, topics=topic_index, site_root=site_root)
            except ValueError as exc:
                yield key, str(exc)

    def visit(nodes):
        for node in nodes:
            yield from check(node, node["id"])
            yield from visit(node["children"])

    for tab in taxonomy.get("tabs", []):
        yield from check(tab, "tab:" + tab["id"])
        yield from visit(tab["nodes"])


def taxonomy_navigation(taxonomy):
    """Compact research navigation shared by Intake and Review."""
    result = {}

    def visit(tab, nodes, parent=None, depth=0):
        for node in nodes:
            result[node["id"]] = {
                "id": node["id"],
                "title": node["title"],
                "tab": tab,
                "parent": parent,
                "depth": depth,
                **({"direction": node["direction"]} if "direction" in node else {}),
            }
            visit(tab, node["children"], node["id"], depth + 1)

    for tab in taxonomy.get("tabs", []):
        visit(tab["id"], tab["nodes"])
    return result


def taxonomy_context(taxonomy, node_id):
    """Read one theme with ancestor context, without attaching paper memberships."""

    def context(item):
        return {key: item[key] for key in ("id", "title", "content", "direction") if key in item}

    def visit(nodes, ancestors):
        for node in nodes:
            if node["id"] == node_id:
                return {"node": context(node), "ancestors": ancestors}
            if result := visit(node["children"], [*ancestors, context(node)]):
                return result
        return None

    for tab in taxonomy.get("tabs", []):
        if result := visit(tab["nodes"], [context(tab)]):
            return result
    return {"error": "Unknown taxonomy node"}


def placements(paper):
    owners = [(None, paper)]
    for kind in OBJECT_TABS.values():
        entries = technical(paper).get(kind + "s")
        if isinstance(entries, list):
            owners.extend((kind, obj) for obj in entries if isinstance(obj, dict))
    for kind, owner in owners:
        if not isinstance(owner.get("id"), str) or not isinstance(owner.get("taxonomy", []), list):
            continue
        for i, value in enumerate(owner.get("taxonomy", [])):
            row = {"node": value} if isinstance(value, str) else value
            if not isinstance(row, dict) or not isinstance(row.get("node"), str):
                continue
            if "order" in row and type(row["order"]) is not int:
                continue
            if "reason" in row and not isinstance(row["reason"], str):
                continue
            yield kind, owner, row, i


def derive_memberships(taxonomy, papers):
    """Rebuild all aggregates, including when validating a draft against trusted definitions."""
    tabs = deepcopy(taxonomy.get("tabs", []))
    by_node, errors = {}, []
    directional = defaultdict(lambda: defaultdict(list))
    reverse = defaultdict(list)

    def index(tab, nodes):
        for node in nodes:
            node["members"] = []
            by_node[node["id"]] = (tab, node)
            index(tab, node["children"])

    for tab in tabs:
        index(tab["id"], tab["nodes"])

    for paper in papers:
        if not isinstance(paper.get("id"), str):
            continue
        seen = set()
        for kind, owner, row, i in placements(paper):
            identifier = row["node"]
            path = f"technical_details.{kind}s.{owner.get('id')}.taxonomy.{i}" if kind else f"taxonomy.{i}"
            key = (kind, owner.get("id"), identifier)
            target = by_node.get(identifier)
            message = None
            if not target:
                message = f"Unknown curated node {identifier}"
            elif OBJECT_TABS.get(target[0]) != kind:
                message = f"Membership type does not match {identifier}"
            elif kind and target[1].get("direction") not in DIRECTIONS:
                message = "Object membership requires a directional node"
            elif key in seen:
                message = "Duplicate membership"
            if message:
                errors.append(
                    CatalogIssue(
                        paper_file(paper.get("id")),
                        path,
                        "taxonomy",
                        message,
                        "Check the membership against the topic definition.",
                    )
                )
                continue
            seen.add(key)
            tab, node = target
            member = {"paper": paper["id"], **({kind: owner["id"]} if kind else {})}
            if "reason" in row:
                member["reason"] = row["reason"]
            node["members"].append((row.get("order", float("inf")), member))

    def aggregate(tab, nodes):
        for node in nodes:
            direct = [
                member
                for _, member in sorted(node["members"], key=lambda item: (item[0], member_key(item[1])))
            ]
            node["members"] = direct
            for member in direct:
                reverse[member["paper"]].append(
                    {
                        "tab": tab,
                        "node": node["id"],
                        **{k: member[k] for k in ("dataset", "benchmark") if k in member},
                    }
                )
                if tab in OBJECT_TABS:
                    directional[tab][node["direction"]].append(member)
            children = aggregate(tab, node["children"])
            node["all_members"] = unique_members([*direct, *children])
            node["counts"] = counts(tab, node["all_members"])
        return unique_members(m for node in nodes for m in node["all_members"])

    for tab in tabs:
        tab["all_members"] = aggregate(tab["id"], tab["nodes"])
        tab["counts"] = counts(tab["id"], tab["all_members"])
    cross_direction = {}
    for tab in OBJECT_TABS:
        groups = directional[tab]
        directions = defaultdict(set)
        for direction, members in groups.items():
            for member in members:
                directions[member_key(member)].add(direction)
        cross_direction[tab] = unique_members(
            m for members in groups.values() for m in members if len(directions[member_key(m)]) > 1
        )
    return {"tabs": tabs, "reverse": dict(reverse), "cross_direction": cross_direction}, errors


def reference_issues(taxonomy, papers):
    _, errors = derive_memberships(taxonomy, papers)
    yield from errors
    for key, message in content_issues(taxonomy, papers):
        yield CatalogIssue("data/taxonomy", key + ".content", "taxonomy", message, "Check editorial links.")
