"""Normalize research leads and retire local billing."""

import json
from datetime import date

from alembic import op

from cwm.catalog.json_source import digest
from cwm.maintenance import updates

revision = "0002_research_queue"
down_revision = "0001_queue"


def upgrade():
    db = op.get_bind()
    if db.exec_driver_sql("PRAGMA user_version").fetchone()[0] != 2:
        op.execute("UPDATE work SET reason='core' WHERE reason='double_core'")
        upgrade_leads(db)
    op.execute("DELETE FROM state WHERE key='migrated:submitted_leads'")
    op.drop_table("calls", if_exists=True)
    op.create_index("work_fingerprint", "work", ["fingerprint"], if_not_exists=True)
    # Prevent pre-Alembic v1 clients from opening a checkpoint without calls.
    op.execute("PRAGMA user_version=2")


def downgrade():
    raise NotImplementedError("Restore a prior checkpoint to recover historical calls")


def normalize(changes, *, baseline=False):
    replacements = {}
    for i, item in enumerate(changes.get("conference", [])):
        if isinstance(item, str):
            venue, year, *source = item.split(maxsplit=2)
            replacements[item] = changes["conference"][i] = {
                "venue": venue,
                "year": int(year),
                "source": source[0] if source else "",
            }
    for i, item in enumerate(changes.get("activity", [])):
        if isinstance(item, str):
            url, _, description = item.partition(" ")
            replacements[item] = changes["activity"][i] = {
                "url": url,
                "description": description,
                "changes": {},
            }
    for key in list(changes):
        if key.startswith("access:"):
            url = key.removeprefix("access:")
            flags = changes.pop(key)
            if baseline:
                changes.setdefault("activity:" + url, flags)
            else:
                lead = {"url": url, "access": flags}
                changes.setdefault("access", []).append(lead)
                replacements[f"{key} {json.dumps(flags, sort_keys=True)}"] = lead
    return replacements


def upgrade_leads(db):
    for key, value in db.exec_driver_sql("SELECT key,value FROM state WHERE key LIKE 'links:%'").fetchall():
        links = json.loads(value)
        normalize(links, baseline=True)
        db.exec_driver_sql("UPDATE state SET value=? WHERE key=?", (json.dumps(links), key))

    rows = (
        db.exec_driver_sql("SELECT * FROM work WHERE json_extract(source,'$.paper') IS NOT NULL")
        .mappings()
        .all()
    )
    for row in rows:
        source = json.loads(row["source"])
        replacements = normalize(source.get("changes", {}))
        result = json.loads(row["result"] or "null")
        fingerprint = digest({k: v for k, v in source.items() if k != "comments"})
        if replacements:
            # Keep IDs stable even for queued siblings named after the old fingerprint.
            db.exec_driver_sql(
                "UPDATE work SET source=?,fingerprint=? WHERE id=?",
                (json.dumps(source), fingerprint, row["id"]),
            )
            if isinstance(result, dict) and result.get("leads"):
                for items in result["leads"].values():
                    for i, item in enumerate(items):
                        if isinstance(item, str) and item in replacements:
                            items[i] = replacements[item]
                db.exec_driver_sql("UPDATE work SET result=? WHERE id=?", (json.dumps(result), row["id"]))
        if row["stage"] == "submitted" and ("changes" in source or "arxiv" in source):
            result = result or {}
            if result.get("leads") is None:
                result["leads"] = updates.classify_updates(source, {}, result.get("draft", {}))
                db.exec_driver_sql("UPDATE work SET result=? WHERE id=?", (json.dumps(result), row["id"]))
            if result["leads"]["unresolved"]:
                followup = {"leads": result["leads"], "prior_pr": row["pr"]}
                db.exec_driver_sql(
                    """INSERT INTO work(id,fingerprint,source,stage,reason,received,result)
                    VALUES(?,?,?,'manual','Unresolved maintenance leads',?,?) ON CONFLICT(id) DO NOTHING""",
                    (
                        "followup:" + row["id"],
                        fingerprint,
                        json.dumps(source),
                        date.today().isoformat(),
                        json.dumps(followup),
                    ),
                )
