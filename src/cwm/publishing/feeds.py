"""Two static serializations of the same reviewed paper events."""

import html
import json
import re
from datetime import UTC, datetime
from email.utils import format_datetime
from xml.etree import ElementTree as ET

from cwm.catalog.identifiers import primary_url

EVENTS = {"publication_updated", "code_released", "dataset_released", "weights_released", "research_updated"}
TITLE = "Awesome Code World Model"
LIMIT = 100


def events(papers, news):
    """Manual updates use immutable keys, independent of mutable titles and URLs."""
    records = {p["id"]: p for p in papers}
    rows = [(p["added"], "added/" + key, "paper_added", p, "") for key, p in records.items()]
    known = set()
    for entry in news:
        if "event" not in entry:
            continue
        event = entry["event"]
        if (
            not isinstance(event, dict)
            or set(event) != {"id", "paper", "type"}
            or not all(isinstance(value, str) for value in event.values())
        ):
            raise ValueError("news.yaml: expected event id, paper and type")
        key = event["id"]
        paper = records.get(event["paper"])
        if (
            not paper
            or event["type"] not in EVENTS
            or not re.fullmatch("[a-z0-9-]+", key)
            or key in known
            or not isinstance(entry.get("date"), str)
            or entry["date"] < paper["added"]
        ):
            raise ValueError(f"news.yaml: invalid, duplicate or unverified paper event {key}")
        if not isinstance(entry.get("body"), str) or not entry["body"].strip():
            raise ValueError("news.yaml: missing event summary")
        datetime.strptime(entry["date"], "%Y-%m-%d")
        known.add(key)
        rows.append((entry["date"], "update/" + key, event["type"], paper, entry["body"]))
    return sorted(rows, reverse=True)


def feeds(view):
    base = view["SITE_URL"]
    items = []
    rss = ET.Element("rss", version="2.0")
    channel = ET.SubElement(rss, "channel")
    ET.SubElement(channel, "title").text = TITLE
    ET.SubElement(channel, "link").text = base
    ET.SubElement(channel, "description").text = view["catalog"]["description"]
    for day, key, kind, p, note in events(view["papers"], view["news"])[:LIMIT]:
        when = datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=UTC)
        url = base + "index.html?paper=" + p["id"]
        title = kind.replace("_", " ").capitalize() + " · " + p["title"]
        links = list(
            dict.fromkeys(
                [primary_url(p) or p["verification"]["source"], *(r["url"] for r in p.get("resources", []))]
            )
        )
        text = "\n\n".join(
            filter(None, [note, p["summary"], "First public: " + (p["published"] or "unknown"), *links])
        )
        items.append(
            {
                "id": key,
                "title": title,
                "url": url,
                "content_text": text,
                "date_published": when.isoformat().replace("+00:00", "Z"),
                "_cwm": {
                    "paper": p["id"],
                    "event": kind,
                    "published": p["published"],
                    "scope": p["scope"],
                    "summary": p["summary"],
                    "change": note,
                    "links": links,
                    "detail_url": base + "papers/" + p["id"] + ".json",
                },
            }
        )
        item = ET.SubElement(channel, "item")
        ET.SubElement(item, "guid", isPermaLink="false").text = key
        ET.SubElement(item, "title").text = title
        ET.SubElement(item, "link").text = url
        ET.SubElement(item, "pubDate").text = format_datetime(when, usegmt=True)
        ET.SubElement(item, "description").text = html.escape(text).replace("\n", "<br>")
    payload = {
        "version": "https://jsonfeed.org/version/1.1",
        "title": TITLE,
        "home_page_url": base,
        "feed_url": base + "feed.json",
        "items": items,
    }
    xml = ET.tostring(rss, encoding="utf-8", xml_declaration=True).decode()
    ET.fromstring(xml)
    return {"feed.xml": xml + "\n", "feed.json": json.dumps(payload, ensure_ascii=False, indent=2) + "\n"}
