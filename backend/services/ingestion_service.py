import re
import time
from html import unescape
from urllib.parse import urlparse

import feedparser
import httpx
from bs4 import BeautifulSoup

SOURCE_TYPES = ("rss", "google_alerts", "web", "linkedin")


def _strip_html(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"<[^>]+>", " ", text)
    return unescape(re.sub(r"\s+", " ", text)).strip()


def _domain(url: str) -> str:
    try:
        return urlparse(url).netloc.replace("www.", "")
    except Exception:
        return "Web"


def fetch_rss_entries(url: str) -> list[dict]:
    parsed = feedparser.parse(url)
    if parsed.bozo and not parsed.entries:
        raise ValueError(f"Flux RSS invalide : {parsed.bozo_exception}")
    entries = []
    for e in parsed.entries:
        guid = e.get("id") or e.get("link") or e.get("title", "")
        title = _strip_html(e.get("title", "Sans titre"))
        link = e.get("link", "")
        summary = _strip_html(e.get("summary", e.get("description", "")))
        published_at = None
        if e.get("published_parsed"):
            try:
                published_at = time.strftime("%Y-%m-%d", e["published_parsed"])
            except Exception:
                pass
        source = e.get("source", {})
        source_name = source.get("title") if isinstance(source, dict) else _domain(link)
        entries.append({
            "guid": guid,
            "title": title,
            "url": link,
            "source_name": source_name or _domain(link),
            "published_at": published_at,
            "content": summary or title,
            "summary": summary[:500] if summary else title,
        })
    return entries


def scrape_web_page(url: str) -> dict:
    headers = {
        "User-Agent": "Mozilla/5.0 (compatible; OFA-Veille/1.0; +https://onceforall.com)",
        "Accept-Language": "fr-FR,fr;q=0.9",
    }
    with httpx.Client(timeout=20.0, follow_redirects=True, headers=headers) as client:
        resp = client.get(url)
        resp.raise_for_status()
        html = resp.text

    soup = BeautifulSoup(html, "html.parser")

    title = ""
    for sel in ("meta[property='og:title']", "meta[name='twitter:title']", "title", "h1"):
        tag = soup.select_one(sel)
        if tag:
            title = tag.get("content") or tag.get_text()
            if title:
                break
    title = _strip_html(title) or "Sans titre"

    description = ""
    for sel in ("meta[property='og:description']", "meta[name='description']", "meta[name='twitter:description']"):
        tag = soup.select_one(sel)
        if tag and tag.get("content"):
            description = _strip_html(tag["content"])
            break

    if not description:
        for p in soup.find_all("p"):
            text = _strip_html(p.get_text())
            if len(text) > 80:
                description = text[:600]
                break

    content = description or title
    return {
        "guid": url,
        "title": title,
        "url": url,
        "source_name": _domain(url),
        "published_at": None,
        "content": content,
        "summary": content[:500],
    }


def scrape_linkedin(url: str) -> dict:
    if "linkedin.com" not in url.lower():
        raise ValueError("URL LinkedIn invalide")
    result = scrape_web_page(url)
    result["source_name"] = "LinkedIn"
    return result


def fetch_source(source: dict) -> list[dict]:
    source_type = source["source_type"]
    url = source["url"]

    if source_type in ("rss", "google_alerts"):
        return fetch_rss_entries(url)
    if source_type == "web":
        entry = scrape_web_page(url)
        return [entry]
    if source_type == "linkedin":
        entry = scrape_linkedin(url)
        return [entry]
    raise ValueError(f"Type de source inconnu : {source_type}")


def article_to_block(article: dict) -> str:
    return (
        f"---\n"
        f"Titre : {article.get('title', '')}\n"
        f"Source : {article.get('source_name', '')}\n"
        f"URL : {article.get('url', '')}\n"
        f"Date : {article.get('published_at') or ''}\n"
        f"Contenu : {article.get('content') or article.get('summary', '')}\n"
        f"---"
    )
