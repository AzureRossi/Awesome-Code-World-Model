"""One dated series per public repository or arXiv ID. Only refresh accesses the network."""

import json
from collections import Counter
from datetime import UTC, date, datetime, timedelta
from random import Random
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from cwm import ROOT
from cwm.catalog.format_papers import atomic_write
from cwm.catalog.identifiers import preferred_identifier, reference_keys
from cwm.catalog.json_source import decode_json
from cwm.errors import CwmError
from cwm.publishing import stars
from cwm.schema.common import REPOSITORY_NAME_PATTERN

PATH = ROOT / "data/metrics.json"
Repo = Annotated[str, StringConstraints(pattern="^" + REPOSITORY_NAME_PATTERN + "$")]
Arxiv = Annotated[str, StringConstraints(pattern=r"^[0-9]{4}\.[0-9]{4,5}$")]


class StarHistoryEstimate(BaseModel):
    """Creation dates of still-present GitHub stars, independently of daily observations."""

    model_config = ConfigDict(extra="forbid", strict=True)
    method: Literal["github_surviving_stars"]
    repository_id: Annotated[int, Field(gt=0)]
    created_at: datetime
    as_of: datetime
    daily: list[tuple[date, Annotated[int, Field(ge=0)]]] = Field(min_length=1)

    @model_validator(mode="after")
    def ordered(self):
        if (
            self.as_of.utcoffset() != timedelta(0)
            or self.created_at.utcoffset() != timedelta(0)
            or self.created_at > self.as_of
            or self.daily[0][0] < self.created_at.date()
            or self.daily[-1][0] != self.as_of.date()
            or any(b != a + timedelta(days=1) or x > y for (a, x), (b, y) in zip(self.daily, self.daily[1:]))
        ):
            raise ValueError("Invalid GitHub star history estimate")
        return self


class Series(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    checked_at: datetime
    changes: list[tuple[date, Annotated[int, Field(ge=0)]]] = Field(min_length=1)
    observed_days: list[date] = Field(
        default_factory=lambda data: sorted({day for day, _ in data["changes"]} | {data["checked_at"].date()})
    )
    repository_id: Annotated[int, Field(gt=0)] | None = None
    created_at: datetime | None = None
    estimate: StarHistoryEstimate | None = None

    @model_validator(mode="after")
    def ordered(self):
        if (
            self.checked_at.utcoffset() != timedelta(0)
            or self.changes[-1][0] > self.checked_at.date()
            or any(a >= b or x == y for (a, x), (b, y) in zip(self.changes, self.changes[1:]))
        ):
            raise ValueError("Invalid metric date or change point")
        if self.estimate and self.repository_id != self.estimate.repository_id:
            raise ValueError("GitHub estimate does not match the observed repository identity")
        if self.created_at and (
            not self.repository_id
            or self.created_at.utcoffset() != timedelta(0)
            or self.created_at > self.checked_at
            or self.created_at.date() > self.changes[0][0]
            or (self.estimate and self.estimate.created_at != self.created_at)
        ):
            raise ValueError("Invalid repository creation date")
        change_days = {day for day, _ in self.changes}
        if (
            not self.observed_days
            or self.observed_days != sorted(set(self.observed_days))
            or self.observed_days[0] != self.changes[0][0]
            or self.observed_days[-1] != self.checked_at.date()
            or not change_days <= set(self.observed_days)
        ):
            raise ValueError("Invalid metric observation dates")
        return self

    def observe(self, at, value):
        if at < self.checked_at:
            return
        if at.date() > self.checked_at.date():
            self.observed_days.append(at.date())
        self.checked_at = at
        if self.changes[-1][0] == at.date():
            self.changes.pop()
        if not self.changes or self.changes[-1][1] != value:
            self.changes.append((at.date(), value))


class Metrics(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    github: dict[Repo, Series]
    hf: dict[Arxiv, Series]

    @model_validator(mode="after")
    def unique_repositories(self):
        if len({key.lower() for key in self.github}) != len(self.github):
            raise ValueError("Duplicate GitHub repository")
        if any(series.estimate or series.repository_id or series.created_at for series in self.hf.values()):
            raise ValueError("GitHub repository metadata cannot be attached to HF papers")
        return self

    def dump(self):
        # One stable line per resource, even as a series grows.
        def group(rows):
            return ",\n".join(
                f"    {json.dumps(k)}: {v.model_dump_json(exclude_none=True)}"
                for k, v in sorted(rows.items())
            )

        return (
            '{\n  "github": {\n' + group(self.github) + '\n  },\n  "hf": {\n' + group(self.hf) + "\n  }\n}\n"
        )


def load(path=PATH, *, now=None):
    content = path.read_bytes()
    # Reject duplicate JSON keys before Pydantic parses the date and tuple fields.
    decode_json(content)
    data = Metrics.model_validate_json(content)
    now = now or datetime.now(UTC)
    for series in (*data.github.values(), *data.hf.values()):
        if series.checked_at > now or series.estimate and series.estimate.as_of > now:
            raise CwmError("Metric observation is in the future")
    return data


def refresh(papers, token, path=PATH):
    data = load(path)
    names = {key.lower(): key for key in data.github}
    github = stars.fetch_stars(papers, token)
    hf = stars.fetch_upvotes(papers)
    if not github and not hf:
        raise CwmError("No successful observations. Existing metrics retained.")

    def update(rows, key, row, field):
        at = datetime.fromisoformat(row["checked_at"])
        repository_id = row.get("repository_id")
        created_at = datetime.fromisoformat(row["created_at"]) if row.get("created_at") else None
        previous = rows.get(key)
        if previous and at < previous.checked_at:
            return
        if previous and (
            not repository_id or not previous.repository_id or repository_id == previous.repository_id
        ):
            if repository_id:
                previous.repository_id = repository_id
            if created_at and created_at.date() <= previous.changes[0][0]:
                previous.created_at = created_at
            previous.observe(at, row[field])
        else:
            # An identical repository name may have been recycled after a transfer or deletion.
            rows[key] = Series(
                checked_at=at,
                changes=[(at.date(), row[field])],
                repository_id=repository_id,
                created_at=created_at,
            )

    for repo, row in github.items():
        name = names.get("/".join(repo))
        if row is None:
            data.github.pop(name, None)
        else:
            update(data.github, name or row["repository"], row, "stars")
    for aid, row in hf.items():
        update(data.hf, aid, row, "upvotes")
    content = data.dump()
    Metrics.model_validate_json(content)
    if path.read_text() != content:
        atomic_write(path, content)
    print(f"Refreshed {len(github)} GitHub repositories and {len(hf)} HF papers.")


def mock_metrics(papers):
    """Generate an isolated, repeatable sample for the preview server only."""
    rng = Random(42)
    at = datetime.now(UTC).replace(microsecond=0)

    def sample():
        value = rng.randrange(100)
        rows = []
        for offset in reversed(range(45)):
            value += rng.randint(1, 8)
            rows.append((at.date() - timedelta(days=offset), value))
        return Series(checked_at=at, changes=rows, observed_days=[day for day, _ in rows])

    repos = sorted({"/".join(repo) for p in papers for repo in stars.repositories(p)})
    return Metrics(github={k: sample() for k in repos}, hf={k: sample() for k in stars.hf_ids(papers)})


def arxiv_submission_date(paper, aid):
    """A project's first release can predate the arXiv paper that receives HF votes."""
    dates = [
        record["date"]
        for record in paper.get("publications", [])
        if record.get("type") == "preprint"
        and record.get("date")
        and f"arxiv:{aid}" in reference_keys(record)
    ]
    return min(dates, default=None)


def project(catalog, data, *, history=True):
    """Derive current counts and optional browser series without changing paper records."""
    names = {k.lower(): k for k in data.github}
    counts = {
        tuple(k.lower().split("/")): dict(
            repository=k,
            url="https://github.com/" + k,
            stars=v.changes[-1][1],
            source=stars.GITHUB_API,
            checked_at=v.checked_at.isoformat(),
        )
        for k, v in data.github.items()
    }
    upvotes = {
        k: dict(
            arxiv=k,
            url=stars.HF_PAPERS + k,
            upvotes=v.changes[-1][1],
            source=stars.HF_API + k,
            checked_at=v.checked_at.isoformat(),
        )
        for k, v in data.hf.items()
    }
    papers = []
    active = set()
    for paper in catalog["papers"]:
        roles = stars.repository_roles(paper)
        active.update(roles)
        matches = [{**counts[repo], "role": role} for repo, role in roles.items() if repo in counts]
        result = dict(paper)
        if "official" in roles.values():
            result["github_star_basis"] = "official"
        elif "unknown" in roles.values():
            result["github_star_basis"] = "associated"
        if matches:
            result["github_stars"] = sorted(matches, key=lambda r: (-r["stars"], r["repository"]))
        aid = preferred_identifier(paper, "arxiv")
        if aid in upvotes:
            result["hf_upvotes"] = upvotes[aid]
        papers.append(result)

    ids = set(stars.hf_ids(papers))
    result = {
        **catalog,
        "papers": papers,
        "community_metrics": {
            "github": {"eligible_repositories": len(active), "snapshots": len(active & counts.keys())},
            "hf_upvotes": {"eligible_arxiv_ids": len(ids), "snapshots": len(ids & upvotes.keys())},
        },
    }
    if history:
        entries = {}
        first, last = date.max, date.min
        trend_repositories = {paper["id"]: star_repository(paper, trending=True) for paper in papers}
        shared = {repo for repo, uses in Counter(trend_repositories.values()).items() if uses > 1}
        for paper in papers:
            entry = {}
            repository = trend_repositories[paper["id"]]
            aid = preferred_identifier(paper, "arxiv")
            for kind, series in (
                ("hf", data.hf.get(aid)),
                ("stars", data.github.get(names.get(repository)) if repository not in shared else None),
            ):
                if series:
                    row = {
                        "changes": [(day.isoformat(), n) for day, n in series.changes],
                        "observed_days": [day.isoformat() for day in series.observed_days],
                    }
                    if kind == "stars":
                        row["repository"] = names[repository]
                        created = series.created_at or (series.estimate and series.estimate.created_at)
                        if created:
                            row["created_on"] = created.date().isoformat()
                    elif submitted := arxiv_submission_date(paper, aid):
                        row["created_on"] = submitted
                    if series.estimate:
                        row["estimate"] = series.estimate.model_dump(mode="json")
                        first = min(first, series.estimate.daily[0][0])
                        last = max(last, series.estimate.as_of.date())
                    entry[kind] = row
                    first = min(first, series.changes[0][0])
                    last = max(last, series.checked_at.date())
            if entry:
                entries[paper["id"]] = entry
        if first < last:
            result["metrics_history"] = {
                "first": first.isoformat(),
                "last": last.isoformat(),
                "papers": entries,
            }
    return result


def star_repository(paper, *, trending=False):
    """The repository whose stars represent a paper, matching the site's star ordering."""
    rows = paper.get("github_stars") or []
    official = [row for row in rows if row.get("role") == "official"]
    comparable = (
        official
        if paper.get("github_star_basis") == "official" or official
        else [row for row in rows if row.get("role") not in ("third_party", "upstream")]
    )
    if trending:
        # A link to a branch, file, or subdirectory does not evidence that all
        # stars on the containing repository belong to this paper.
        roots = {
            stars.repository_id(resource["url"])
            for resource in paper.get("resources", [])
            if len(urlsplit(resource["url"]).path.strip("/").split("/")) == 2
        }
        comparable = [row for row in comparable if tuple(row["repository"].casefold().split("/")) in roots]
    best = min(comparable, key=lambda row: (-row["stars"], row["repository"].casefold()), default=None)
    return best["repository"].casefold() if best else None
