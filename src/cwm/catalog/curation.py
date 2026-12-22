"""Read editorial selections and derive exact, object-level membership views."""

import re
from collections import defaultdict
from pathlib import Path

from cwm.catalog.yaml_source import PaperDataError, decode_yaml, read_bytes

TAB_IDS = ("generation", "understanding", "benchmarks", "datasets", "surveys")
DIRECTIONS = {"generation", "understanding"}
OBJECT_TABS = {"benchmarks": "benchmark", "datasets": "dataset"}
ID = re.compile(r"[a-z0-9]+(?:[-_][a-z0-9]+)*\Z")


def member_key(member):
    """A work and each of its protocols or datasets have distinct identities."""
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


def parse_curation(root):
    """Validate source structure and derive the public index without consulting facts."""
    directory = Path(root) / "data/taxonomy"
    tabs, errors, node_ids = [], [], set()
    reverse = defaultdict(list)
    directional = defaultdict(lambda: defaultdict(list))

    def issue(file, where, message):
        errors.append((file, where, "curation", message))

    def nodes(rows, file, tab, where, direction=None):
        if not isinstance(rows, list):
            issue(file, where, "Expected a node list")
            return []
        result = []
        for i, row in enumerate(rows):
            path = f"{where}.{i}"
            fields = {"id", "title", "question", "boundary"}
            if (
                not isinstance(row, dict)
                or not fields <= row.keys()
                or set(row) - fields - {"direction", "members", "children"}
                or not all(isinstance(row[key], str) and row[key].strip() for key in fields)
                or not ID.fullmatch(row["id"])
            ):
                issue(file, path, "Invalid curation node fields or stable ID")
                continue
            if row["id"] in node_ids:
                issue(file, path, "Duplicate curation node ID")
                continue
            node_ids.add(row["id"])
            branch = row.get("direction", direction)
            if "direction" in row and (
                tab not in OBJECT_TABS
                or not isinstance(branch, str)
                or branch not in DIRECTIONS
                or direction
                and direction != branch
            ):
                issue(file, path, "Direction is inherited from a resource branch")
                continue
            direct = []
            members = row.get("members", [])
            if not isinstance(members, list):
                issue(file, path, "Expected a member list")
                members = []
            keys = set()
            for j, member in enumerate(members):
                position = f"{path}.members.{j}"
                if (
                    not isinstance(member, dict)
                    or not {"paper", "reason"} <= member.keys()
                    or set(member) - {"paper", "reason", OBJECT_TABS.get(tab)}
                    or not all(isinstance(value, str) and value.strip() for value in member.values())
                    or not all(ID.fullmatch(val) for key, val in member.items() if key != "reason")
                ):
                    issue(
                        file,
                        position,
                        "Expected a paper and optional exact object ID with an editorial reason",
                    )
                    continue
                if tab in OBJECT_TABS and branch not in DIRECTIONS:
                    issue(file, position, "Resource members must belong to a directional branch")
                    continue
                key = member_key(member)
                if key in keys:
                    issue(file, position, "Duplicate exact member in one node")
                    continue
                keys.add(key)
                direct.append(member)
                reverse[member["paper"]].append(
                    {
                        "tab": tab,
                        "node": row["id"],
                        **{k: member[k] for k in ("dataset", "benchmark") if k in member},
                    }
                )
                if tab in OBJECT_TABS and OBJECT_TABS[tab] in member:
                    directional[tab][branch].append(member)
            children = nodes(row.get("children", []), file, tab, path + ".children", branch)
            all_members = unique_members([*direct, *(m for child in children for m in child["all_members"])])
            if not all_members:
                issue(file, path, "Empty nodes must be omitted")
            result.append(
                {
                    **{k: row[k] for k in ("id", "title", "question", "boundary")},
                    **({"direction": branch} if branch else {}),
                    "members": direct,
                    "children": children,
                    "all_members": all_members,
                    "counts": counts(tab, all_members),
                }
            )
        return result

    if directory.parent.is_symlink():
        issue("data/taxonomy", "", "Expected an ordinary data directory")
        candidates = []
    elif directory.exists() and directory.is_dir() and not directory.is_symlink():
        candidates = sorted(directory.iterdir())
    elif directory.exists() or directory.is_symlink():
        issue("data/taxonomy", "", "Expected an ordinary taxonomy directory")
        candidates = []
    else:
        # Partial fixture catalogs need not contain an editorial tree.
        candidates = []
    for path in candidates:
        file = str(path.relative_to(root))
        if path.stem not in TAB_IDS or path.suffix != ".yaml" or not path.is_file() or path.is_symlink():
            issue(file, "", "Use one ordinary YAML file per supported taxonomy tab")
            continue
        try:
            _, data = decode_yaml(read_bytes(path))
            if (
                not isinstance(data, dict)
                or set(data) != {"id", "title", "nodes"}
                or data["id"] != path.stem
                or not isinstance(data["title"], str)
                or not data["title"].strip()
            ):
                raise ValueError("Invalid taxonomy tab fields")
            children = nodes(
                data["nodes"], file, path.stem, "nodes", path.stem if path.stem in DIRECTIONS else None
            )
            if not children:
                issue(file, "nodes", "Empty tabs must be omitted")
                continue
            members = unique_members(m for node in children for m in node["all_members"])
            tabs.append(
                {
                    "id": data["id"],
                    "title": data["title"],
                    "nodes": children,
                    "all_members": members,
                    "counts": counts(data["id"], members),
                }
            )
        except (OSError, PaperDataError, ValueError, RecursionError) as exc:
            issue(file, "", f"Invalid curation YAML: {exc}")

    cross_direction = {}
    for tab in OBJECT_TABS:
        groups = directional[tab]
        other = {member_key(m) for m in groups["understanding"]}
        cross_direction[tab] = unique_members(m for m in groups["generation"] if member_key(m) in other)
    tabs.sort(key=lambda tab: TAB_IDS.index(tab["id"]))
    return {"tabs": tabs, "reverse": dict(reverse), "cross_direction": cross_direction}, errors


def reference_issues(curation, papers):
    """Validate direct membership against the live candidate paper set."""
    by_id = {p["id"]: p for p in papers if isinstance(p.get("id"), str)}

    def visit(tab, nodes):
        for node in nodes:
            for i, member in enumerate(node["members"]):
                path = f"nodes.{node['id']}.members.{i}"
                paper = by_id.get(member["paper"])
                if paper is None:
                    yield path, "reference", f"Unknown curated paper {member['paper']}"
                    continue
                for kind in ("dataset", "benchmark"):
                    if kind not in member:
                        continue
                    objects = paper.get(kind + "s", [])
                    if not isinstance(objects, list) or not any(
                        isinstance(item, dict) and item.get("id") == member[kind] for item in objects
                    ):
                        yield path, "reference", f"Unknown {kind} {member[kind]} on {member['paper']}"
            yield from visit(tab, node["children"])

    for tab in curation["tabs"]:
        for path, code, message in visit(tab["id"], tab["nodes"]):
            yield f"data/taxonomy/{tab['id']}.yaml", path, code, message
