import json
from typing import Any

from config import COLUMNS, DEFAULT_REFERENCE
from db.database import get_connection
from services.excel_service import df_to_records, get_next_id, read_excel_file


# --- Lenses ---


def list_lenses() -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM lenses ORDER BY created_at DESC").fetchall()
        result = []
        for r in rows:
            d = dict(r)
            d["keywords"] = json.loads(d["keywords"] or "[]")
            d["categories"] = json.loads(d["categories"] or "[]")
            result.append(d)
        return result


def create_lens(
    name: str,
    keywords: list[str],
    categories: list[str] | None = None,
    min_score: int = 5,
) -> dict:
    with get_connection() as conn:
        cur = conn.execute(
            "INSERT INTO lenses (name, keywords, categories, min_score) VALUES (?, ?, ?, ?)",
            (name, json.dumps(keywords, ensure_ascii=False), json.dumps(categories or [], ensure_ascii=False), min_score),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM lenses WHERE id = ?", (cur.lastrowid,)).fetchone()
        d = dict(row)
        d["keywords"] = json.loads(d["keywords"])
        d["categories"] = json.loads(d["categories"])
        return d


def get_lens(lens_id: int) -> dict | None:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM lenses WHERE id = ?", (lens_id,)).fetchone()
        if not row:
            return None
        d = dict(row)
        d["keywords"] = json.loads(d["keywords"])
        d["categories"] = json.loads(d["categories"])
        return d


def delete_lens(lens_id: int) -> bool:
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM lenses WHERE id = ?", (lens_id,))
        conn.commit()
        return cur.rowcount > 0


# --- Monitoring Sources ---


def list_sources() -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT s.*, l.name AS lens_name,
                   (SELECT COUNT(*) FROM inbox_articles i
                    WHERE i.source_id = s.id AND i.status = 'new') AS inbox_count
            FROM monitoring_sources s
            LEFT JOIN lenses l ON l.id = s.lens_id
            ORDER BY s.created_at DESC
            """
        ).fetchall()
        return [dict(r) for r in rows]


def create_source(
    name: str,
    source_type: str,
    url: str,
    lens_id: int | None = None,
) -> dict:
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO monitoring_sources (name, source_type, url, lens_id)
            VALUES (?, ?, ?, ?)
            """,
            (name, source_type, url, lens_id),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM monitoring_sources WHERE id = ?", (cur.lastrowid,)
        ).fetchone()
        return dict(row)


def get_source(source_id: int) -> dict | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM monitoring_sources WHERE id = ?", (source_id,)
        ).fetchone()
        return dict(row) if row else None


def delete_source(source_id: int) -> bool:
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM monitoring_sources WHERE id = ?", (source_id,))
        conn.commit()
        return cur.rowcount > 0


def update_source_fetched(source_id: int) -> None:
    with get_connection() as conn:
        conn.execute(
            "UPDATE monitoring_sources SET last_fetched_at = datetime('now') WHERE id = ?",
            (source_id,),
        )
        conn.commit()


def list_enabled_sources() -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM monitoring_sources WHERE enabled = 1 ORDER BY id"
        ).fetchall()
        return [dict(r) for r in rows]


# --- Inbox ---


def insert_inbox_article(
    source_id: int | None,
    lens_id: int | None,
    guid: str,
    title: str,
    url: str | None,
    source_name: str | None,
    published_at: str | None,
    content: str | None,
    summary: str | None,
    source_type: str,
) -> bool:
    with get_connection() as conn:
        try:
            conn.execute(
                """
                INSERT INTO inbox_articles
                (source_id, lens_id, guid, title, url, source_name, published_at,
                 content, summary, source_type)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    source_id, lens_id, guid, title, url, source_name,
                    published_at, content, summary, source_type,
                ),
            )
            conn.commit()
            return True
        except Exception:
            return False


def list_inbox(status: str | None = None, limit: int = 100) -> list[dict]:
    query = """
        SELECT i.*, s.name AS monitoring_source_name, l.name AS lens_name
        FROM inbox_articles i
        LEFT JOIN monitoring_sources s ON s.id = i.source_id
        LEFT JOIN lenses l ON l.id = i.lens_id
        WHERE 1=1
    """
    params: list[Any] = []
    if status:
        query += " AND i.status = ?"
        params.append(status)
    query += " ORDER BY i.fetched_at DESC LIMIT ?"
    params.append(limit)

    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]


def update_inbox_status(inbox_id: int, status: str) -> bool:
    with get_connection() as conn:
        cur = conn.execute(
            "UPDATE inbox_articles SET status = ? WHERE id = ?",
            (status, inbox_id),
        )
        conn.commit()
        return cur.rowcount > 0


def get_inbox_article(inbox_id: int) -> dict | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM inbox_articles WHERE id = ?", (inbox_id,)
        ).fetchone()
        return dict(row) if row else None


def inbox_count_by_status() -> dict[str, int]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT status, COUNT(*) AS c FROM inbox_articles GROUP BY status"
        ).fetchall()
        return {r["status"]: r["c"] for r in rows}


# --- Veille Base ---


def get_next_veille_id() -> int:
    with get_connection() as conn:
        row = conn.execute("SELECT MAX(id) AS m FROM veille_signals").fetchone()
        db_max = row["m"] or 0
    if DEFAULT_REFERENCE.exists():
        df = read_excel_file(DEFAULT_REFERENCE)
        excel_max = get_next_id(df) - 1
        return max(db_max, excel_max) + 1
    return db_max + 1


def list_veille_signals(
    diffusion: str | None = None,
    category: str | None = None,
    min_score: int | None = None,
    search: str | None = None,
    limit: int = 500,
) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM veille_signals ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()

    signals = []
    for r in rows:
        sig = json.loads(r["signal_json"])
        sig["_db_id"] = r["id"]
        sig["_diffused"] = json.loads(r["diffused_channels"] or "[]")
        sig["_inbox_id"] = r["inbox_id"]

        if diffusion and sig.get("Diffusion") != diffusion:
            continue
        if category and sig.get("Catégorie") != category:
            continue
        if min_score and int(sig.get("Score /10", 0)) < min_score:
            continue
        if search:
            q = search.lower()
            text = f"{sig.get('Titre', '')} {sig.get('Résumé', '')} {sig.get('Mots-clés', '')}".lower()
            if q not in text:
                continue
        signals.append(sig)
    return signals


def get_all_veille_for_dedup() -> list[dict]:
    return list_veille_signals(limit=10000)


def insert_veille_signal(signal: dict, inbox_id: int | None = None) -> dict:
    signal_id = signal.get("ID") or get_next_veille_id()
    signal["ID"] = signal_id

    with get_connection() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO veille_signals (id, signal_json, inbox_id, updated_at)
            VALUES (?, ?, ?, datetime('now'))
            """,
            (signal_id, json.dumps(signal, ensure_ascii=False), inbox_id),
        )
        conn.commit()
    return signal


def update_veille_signal(signal_id: int, signal: dict) -> dict | None:
    signal["ID"] = signal_id
    with get_connection() as conn:
        cur = conn.execute(
            """
            UPDATE veille_signals
            SET signal_json = ?, updated_at = datetime('now')
            WHERE id = ?
            """,
            (json.dumps(signal, ensure_ascii=False), signal_id),
        )
        conn.commit()
        if cur.rowcount == 0:
            return None
    return signal


def delete_veille_signal(signal_id: int) -> bool:
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM veille_signals WHERE id = ?", (signal_id,))
        conn.commit()
        return cur.rowcount > 0


def mark_diffused(signal_ids: list[int], channel: str) -> int:
    count = 0
    with get_connection() as conn:
        for sid in signal_ids:
            row = conn.execute(
                "SELECT diffused_channels FROM veille_signals WHERE id = ?", (sid,)
            ).fetchone()
            if not row:
                continue
            channels = json.loads(row["diffused_channels"] or "[]")
            if channel not in channels:
                channels.append(channel)
                conn.execute(
                    "UPDATE veille_signals SET diffused_channels = ?, updated_at = datetime('now') WHERE id = ?",
                    (json.dumps(channels, ensure_ascii=False), sid),
                )
                count += 1
        conn.commit()
    return count


def veille_stats() -> dict:
    signals = list_veille_signals(limit=10000)
    by_diffusion: dict[str, int] = {}
    by_category: dict[str, int] = {}
    codir = 0
    for s in signals:
        d = s.get("Diffusion", "Autre")
        by_diffusion[d] = by_diffusion.get(d, 0) + 1
        c = s.get("Catégorie", "Autre")
        by_category[c] = by_category.get(c, 0) + 1
        if int(s.get("Score /10", 0)) >= 9:
            codir += 1
    return {
        "total": len(signals),
        "codir": codir,
        "by_diffusion": by_diffusion,
        "by_category": by_category,
    }


def import_from_excel_reference() -> int:
    if not DEFAULT_REFERENCE.exists():
        return 0
    df = read_excel_file(DEFAULT_REFERENCE)
    records = df_to_records(df)
    imported = 0
    with get_connection() as conn:
        for rec in records:
            sid = rec.get("ID")
            if not sid:
                continue
            exists = conn.execute(
                "SELECT id FROM veille_signals WHERE id = ?", (sid,)
            ).fetchone()
            if exists:
                continue
            conn.execute(
                "INSERT INTO veille_signals (id, signal_json) VALUES (?, ?)",
                (sid, json.dumps(rec, ensure_ascii=False)),
            )
            imported += 1
        conn.commit()
    return imported


# --- Pipeline runs ---


def start_pipeline_run() -> int:
    with get_connection() as conn:
        cur = conn.execute("INSERT INTO pipeline_runs DEFAULT VALUES")
        conn.commit()
        return cur.lastrowid


def finish_pipeline_run(
    run_id: int,
    sources_fetched: int,
    articles_ingested: int,
    signals_qualified: int,
    signals_added: int,
    errors: list[str],
) -> None:
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE pipeline_runs SET
                finished_at = datetime('now'),
                sources_fetched = ?,
                articles_ingested = ?,
                signals_qualified = ?,
                signals_added = ?,
                errors = ?
            WHERE id = ?
            """,
            (
                sources_fetched,
                articles_ingested,
                signals_qualified,
                signals_added,
                json.dumps(errors, ensure_ascii=False),
                run_id,
            ),
        )
        conn.commit()


def get_last_pipeline_run() -> dict | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM pipeline_runs ORDER BY id DESC LIMIT 1"
        ).fetchone()
        if not row:
            return None
        d = dict(row)
        d["errors"] = json.loads(d["errors"] or "[]")
        return d


# --- Diffusion recipients ---


def list_recipients(channel: str | None = None) -> list[dict]:
    query = "SELECT * FROM diffusion_recipients"
    params: list[Any] = []
    if channel:
        query += " WHERE channel = ?"
        params.append(channel)
    query += " ORDER BY channel, email"
    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]


def create_recipient(channel: str, email: str, name: str | None = None) -> dict:
    with get_connection() as conn:
        cur = conn.execute(
            "INSERT INTO diffusion_recipients (channel, email, name) VALUES (?, ?, ?)",
            (channel, email.strip().lower(), name),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM diffusion_recipients WHERE id = ?", (cur.lastrowid,)
        ).fetchone()
        return dict(row)


def delete_recipient(recipient_id: int) -> bool:
    with get_connection() as conn:
        cur = conn.execute(
            "DELETE FROM diffusion_recipients WHERE id = ?", (recipient_id,)
        )
        conn.commit()
        return cur.rowcount > 0


def list_email_log(limit: int = 20) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM diffusion_email_log ORDER BY sent_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]
