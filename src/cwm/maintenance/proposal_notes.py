"""Render review notes from the proposal and its recorded evidence."""

import html
import re

from cwm.review import markdown_literal


def prose(value):
    text = html.escape(" ".join(str(value).split())).replace("@", "＠")
    return re.sub(r"([\\`*_{}\[\]()#+!|~])", r"\\\1", text)


def evidence_line(item):
    url, _, detail = item.partition(" — ")
    arxiv = re.fullmatch(r"https://arxiv\.org/abs/(\d{4}\.\d{4,5}v\d+)", url)
    if arxiv:
        link = f"[arXiv {arxiv[1]}]({url})"
    elif re.fullmatch(r"https://[a-zA-Z0-9.-]+/[a-zA-Z0-9./_~%-]+", url):
        link = f"<{url}>"
    else:
        return prose(item)
    return f"{link} — {prose(detail)}" if detail else link


def describe(lead, before, draft):
    if isinstance(lead, dict):
        if "venue" in lead:
            label = prose(f"{lead['venue']} {lead['year']}")
            return label + (" · " + evidence_line(lead["source"]) if lead.get("source") else "")
        if "access" in lead:
            return f"Verify access and release status for {evidence_line(lead['url'])}."
        lines = [evidence_line(lead["url"])]
        if lead.get("description"):
            lines.append(prose(lead["description"]))
        for field, values in lead.get("changes", {}).items():
            lines.append(
                f"  - {prose(field.replace('_', ' ').capitalize())} · {markdown_literal(values['before'])} → {markdown_literal(values['after'])}"
            )
        return "\n".join(lines)
    match = re.fullmatch(r"arXiv:(\d{4}\.\d{4,5})v(\d+)", lead)
    if not match:
        return evidence_line(lead)

    def entry(record):
        return next((p for p in record.get("publications", []) if p.get("arxiv") == match[1]), {})

    old, new = entry(before), entry(draft)
    changes = []
    for key, label in (("version", "version"), ("updated", "last updated")):
        if new.get(key) and old.get(key) != new[key]:
            changes.append(f"{label} {prose(old.get(key) or 'not recorded')} → {prose(new[key])}")
    label = f"arXiv {match[1]}v{match[2]}"
    if old.get("version") == new.get("version") and not old.get("updated") and new.get("updated"):
        return (
            f"Added the missing update date ({prose(new['updated'])}) for {label}. The version is unchanged."
        )
    if old.get("version") == new.get("version") and changes:
        return f"{label} · {', '.join(changes)}. The version is unchanged."
    return label + (" · " + ", ".join(changes) if changes else "")


def proposal_notes(before, draft, result, leads):
    if before:
        fields = sorted(k for k in before.keys() | draft.keys() if before.get(k) != draft.get(k))
        lines = [
            "## Proposed update",
            "",
            "Changed fields — " + ", ".join(markdown_literal(k) for k in fields),
        ]
        if before.get("published") and before["published"] == draft.get("published"):
            lines.append(f"\nFirst published on {prose(before['published'])} (unchanged).")
    else:
        lines = ["## New paper", "", prose(draft.get("title") or draft["id"])]
    if leads:
        lines.extend(["", "### Applied", ""])
        lines.extend("- " + describe(item, before, draft) for item in leads["applied"])
    if result["evidence"]:
        lines.extend(["", "### Evidence", ""])
        lines.extend("- " + evidence_line(item) for item in result["evidence"])
    followup = [describe(item, {}, {}) for item in (leads or {}).get("unresolved", [])]
    followup.extend(prose(note) for note in result["uncertainties"])
    if followup:
        lines.extend(["", "### Unresolved", ""])
        lines.extend("- " + text for text in followup)
    lines.extend(["", "Please check the evidence and the scope of the proposed changes before approval."])
    return "\n".join(lines)
