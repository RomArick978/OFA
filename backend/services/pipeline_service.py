import json

from config import DIFFUSION
from db import repository_v2 as repo
from services.dedup_service import filter_duplicates
from services.ingestion_service import article_to_block, fetch_source
from services.offline_service import analyze_signals_offline
import pandas as pd

from config import COLUMNS


def match_lens(text: str, lens: dict) -> bool:
    lower = text.lower()
    keywords = lens.get("keywords", [])
    if not keywords:
        return True
    return any(kw.lower() in lower for kw in keywords)


async def ingest_all_sources() -> tuple[int, int, list[str]]:
    sources = repo.list_enabled_sources()
    ingested = 0
    fetched_sources = 0
    errors: list[str] = []

    for source in sources:
        try:
            entries = fetch_source(source)
            fetched_sources += 1
            for entry in entries:
                text = f"{entry['title']} {entry.get('content', '')}"
                lens_id = source.get("lens_id")
                if lens_id:
                    lens = repo.get_lens(lens_id)
                    if lens and not match_lens(text, lens):
                        continue

                inserted = repo.insert_inbox_article(
                    source_id=source["id"],
                    lens_id=lens_id,
                    guid=entry["guid"],
                    title=entry["title"],
                    url=entry.get("url"),
                    source_name=entry.get("source_name"),
                    published_at=entry.get("published_at"),
                    content=entry.get("content"),
                    summary=entry.get("summary"),
                    source_type=source["source_type"],
                )
                if inserted:
                    ingested += 1
            repo.update_source_fetched(source["id"])
        except Exception as e:
            errors.append(f"{source['name']}: {e}")

    return fetched_sources, ingested, errors


async def qualify_inbox(mode: str = "offline") -> tuple[int, int, list[str]]:
    items = repo.list_inbox(status="new", limit=200)
    qualified_count = 0
    added_count = 0
    errors: list[str] = []

    existing_signals = repo.get_all_veille_for_dedup()
    existing_df = pd.DataFrame(
        [{col: s.get(col) for col in COLUMNS} for s in existing_signals],
        columns=COLUMNS,
    ) if existing_signals else pd.DataFrame(columns=COLUMNS)

    start_id = repo.get_next_veille_id()

    for item in items:
        try:
            block = article_to_block(item)
            if mode == "offline":
                result = await analyze_signals_offline(block, start_id)
            else:
                from services.llm_service import analyze_signals
                result = await analyze_signals(block, start_id)

            signals = result.get("signals", [])
            if not signals:
                repo.update_inbox_status(item["id"], "rejected")
                continue

            qualified_count += len(signals)
            kept, _ = filter_duplicates(signals, existing_df)

            lens = repo.get_lens(item["lens_id"]) if item.get("lens_id") else None
            min_score = lens.get("min_score", 5) if lens else 5

            for sig in kept:
                if int(sig.get("Score /10", 0)) < min_score:
                    continue
                if lens and lens.get("categories"):
                    if sig.get("Catégorie") not in lens["categories"]:
                        continue

                new_id = repo.get_next_veille_id()
                sig["ID"] = new_id
                repo.insert_veille_signal(sig, inbox_id=item["id"])
                existing_df = pd.concat([
                    existing_df,
                    pd.DataFrame([{col: sig.get(col) for col in COLUMNS}]),
                ], ignore_index=True)
                start_id = new_id + 1
                added_count += 1

            repo.update_inbox_status(
                item["id"],
                "qualified" if kept else "rejected",
            )
        except Exception as e:
            errors.append(f"Inbox #{item['id']}: {e}")
            repo.update_inbox_status(item["id"], "error")

    return qualified_count, added_count, errors


async def run_full_pipeline(mode: str = "offline") -> dict:
    run_id = repo.start_pipeline_run()
    all_errors: list[str] = []

    try:
        sources_fetched, ingested, ingest_errors = await ingest_all_sources()
        all_errors.extend(ingest_errors)

        qualified, added, qual_errors = await qualify_inbox(mode)
        all_errors.extend(qual_errors)

        repo.finish_pipeline_run(
            run_id, sources_fetched, ingested, qualified, added, all_errors
        )
        return {
            "run_id": run_id,
            "sources_fetched": sources_fetched,
            "articles_ingested": ingested,
            "signals_qualified": qualified,
            "signals_added": added,
            "errors": all_errors,
        }
    except Exception as e:
        all_errors.append(str(e))
        repo.finish_pipeline_run(run_id, 0, 0, 0, 0, all_errors)
        raise


def build_diffusion_pack(channel: str, min_score: int = 0) -> dict:
    if channel not in DIFFUSION:
        raise ValueError(f"Canal invalide : {channel}")

    signals = repo.list_veille_signals(diffusion=channel, min_score=min_score or None)

    lines = [f"# Veille OFA — {channel}", f"*{len(signals)} signal(s)*\n"]
    for s in signals:
        score = s.get("Score /10", "")
        lines.append(f"## [{score}/10] {s.get('Titre', '')}")
        lines.append(f"**Catégorie** : {s.get('Catégorie', '')} · **Impact** : {s.get('Impact OFA', '')}")
        lines.append(f"**Date** : {s.get('Date publication', '')}")
        if s.get("URL"):
            lines.append(f"**URL** : {s['URL']}")
        lines.append(f"\n{s.get('Résumé', '')}\n")
        why = s.get("Pourquoi c'est important", '')
        lines.append(f"*Pourquoi c'est important* : {why}")
        lines.append(f"*Opportunité OFA* : {s.get('Opportunité OFA', '')}")
        lines.append(f"*Personas* : {s.get('Persona', '')}")
        lines.append("---\n")

    markdown = "\n".join(lines)
    return {
        "channel": channel,
        "count": len(signals),
        "signals": signals,
        "markdown": markdown,
    }
