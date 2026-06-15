import re
from html import unescape
from urllib.parse import urlparse

import feedparser

from db import repository


def _strip_html(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"<[^>]+>", " ", text)
    return unescape(re.sub(r"\s+", " ", text)).strip()


def _extract_source(entry: dict, link: str) -> str:
    source = entry.get("source", {})
    if isinstance(source, dict) and source.get("title"):
        return source["title"]
    if link:
        try:
            return urlparse(link).netloc.replace("www.", "")
        except Exception:
            pass
    return "Google Alerts"


def _parse_entry(entry: dict) -> dict:
    guid = entry.get("id") or entry.get("link") or entry.get("title", "")
    title = _strip_html(entry.get("title", "Sans titre"))
    link = entry.get("link", "")
    summary = _strip_html(entry.get("summary", entry.get("description", "")))

    published_at = None
    if entry.get("published_parsed"):
        try:
            import time
            published_at = time.strftime(
                "%Y-%m-%d", entry["published_parsed"]
            )
        except Exception:
            pass

    return {
        "guid": guid,
        "title": title,
        "url": link,
        "source": _extract_source(entry, link),
        "published_at": published_at,
        "summary": summary[:500] if summary else title,
    }


def fetch_feed_entries(rss_url: str) -> list[dict]:
    parsed = feedparser.parse(rss_url)
    if parsed.bozo and not parsed.entries:
        raise ValueError(
            f"Impossible de lire le flux RSS : {parsed.bozo_exception or 'format invalide'}"
        )
    return [_parse_entry(e) for e in parsed.entries]


def fetch_and_store_feed(feed_id: int) -> dict:
    feed = repository.get_feed(feed_id)
    if not feed:
        raise ValueError("Flux introuvable")

    entries = fetch_feed_entries(feed["rss_url"])
    new_count = 0
    for entry in entries:
        inserted = repository.insert_alert_item(
            feed_id=feed_id,
            guid=entry["guid"],
            title=entry["title"],
            url=entry.get("url"),
            source=entry.get("source"),
            published_at=entry.get("published_at"),
            summary=entry.get("summary"),
        )
        if inserted:
            new_count += 1

    repository.update_feed_fetched(feed_id)
    return {"feed_id": feed_id, "fetched": len(entries), "new": new_count}


def fetch_all_enabled() -> list[dict]:
    feeds = repository.list_enabled_feeds()
    results = []
    for feed in feeds:
        try:
            result = fetch_and_store_feed(feed["id"])
            results.append(result)
        except Exception as e:
            results.append({"feed_id": feed["id"], "error": str(e)})
    return results


def alert_item_to_text(item: dict) -> str:
    return (
        f"---\n"
        f"Titre : {item.get('title', '')}\n"
        f"Source : {item.get('source', 'Google Alerts')}\n"
        f"URL : {item.get('url', '')}\n"
        f"Date : {item.get('published_at') or ''}\n"
        f"Contenu : {item.get('summary', '')}\n"
        f"---"
    )


def alerts_to_batch_text(items: list[dict]) -> str:
    return "\n\n".join(alert_item_to_text(i) for i in items)
