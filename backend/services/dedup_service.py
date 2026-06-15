from difflib import SequenceMatcher

from services.excel_service import get_existing_urls_titles


def normalize_url(url: str | None) -> str:
    if not url:
        return ""
    return url.strip().lower().rstrip("/").split("?")[0].split("#")[0]


def normalize_title(title: str | None) -> str:
    if not title:
        return ""
    return " ".join(title.strip().lower().split())


def title_similarity(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, a, b).ratio()


def is_duplicate(
    signal: dict,
    existing_urls: set[str],
    existing_titles: set[str],
    title_threshold: float = 0.85,
) -> tuple[bool, str]:
    url = normalize_url(signal.get("URL"))
    title = normalize_title(signal.get("Titre"))

    if url and url in existing_urls:
        return True, "URL déjà présente dans la base"

    if title and title in existing_titles:
        return True, "Titre identique déjà présent"

    for existing in existing_titles:
        if title and title_similarity(title, existing) >= title_threshold:
            return True, f"Titre très similaire à un signal existant"

    return False, ""


def filter_duplicates(
    signals: list[dict],
    existing_df,
) -> tuple[list[dict], list[dict]]:
    existing_urls, existing_titles = get_existing_urls_titles(existing_df)
    kept: list[dict] = []
    rejected: list[dict] = []

    seen_urls: set[str] = set()
    seen_titles: set[str] = set()

    for signal in signals:
        url = normalize_url(signal.get("URL"))
        title = normalize_title(signal.get("Titre"))

        is_dup, reason = is_duplicate(signal, existing_urls, existing_titles)
        if is_dup:
            rejected.append({**signal, "_rejection_reason": reason})
            continue

        if url and url in seen_urls:
            rejected.append({**signal, "_rejection_reason": "Doublon dans le lot (URL)"})
            continue
        if title and title in seen_titles:
            rejected.append({**signal, "_rejection_reason": "Doublon dans le lot (titre)"})
            continue

        for seen in seen_titles:
            if title and title_similarity(title, seen) >= 0.85:
                rejected.append({**signal, "_rejection_reason": "Doublon dans le lot (titre similaire)"})
                break
        else:
            kept.append(signal)
            if url:
                seen_urls.add(url)
            if title:
                seen_titles.add(title)
            existing_urls.add(url)
            existing_titles.add(title)

    return kept, rejected
