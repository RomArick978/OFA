import json
from typing import Any

from db.database import get_connection


# --- Google Alert Feeds ---


def list_feeds() -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT f.*,
                   (SELECT COUNT(*) FROM google_alert_items i
                    WHERE i.feed_id = f.id AND i.status = 'new') AS new_count
            FROM google_alert_feeds f
            ORDER BY f.created_at DESC
            """
        ).fetchall()
        return [dict(r) for r in rows]


def create_feed(name: str, rss_url: str) -> dict:
    with get_connection() as conn:
        cur = conn.execute(
            "INSERT INTO google_alert_feeds (name, rss_url) VALUES (?, ?)",
            (name, rss_url),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM google_alert_feeds WHERE id = ?", (cur.lastrowid,)
        ).fetchone()
        return dict(row)


def get_feed(feed_id: int) -> dict | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM google_alert_feeds WHERE id = ?", (feed_id,)
        ).fetchone()
        return dict(row) if row else None


def delete_feed(feed_id: int) -> bool:
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM google_alert_feeds WHERE id = ?", (feed_id,))
        conn.commit()
        return cur.rowcount > 0


def update_feed_fetched(feed_id: int) -> None:
    with get_connection() as conn:
        conn.execute(
            "UPDATE google_alert_feeds SET last_fetched_at = datetime('now') WHERE id = ?",
            (feed_id,),
        )
        conn.commit()


def list_enabled_feeds() -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM google_alert_feeds WHERE enabled = 1 ORDER BY id"
        ).fetchall()
        return [dict(r) for r in rows]


# --- Google Alert Items ---


def insert_alert_item(
    feed_id: int,
    guid: str,
    title: str,
    url: str | None,
    source: str | None,
    published_at: str | None,
    summary: str | None,
) -> bool:
    """Returns True if inserted, False if duplicate."""
    with get_connection() as conn:
        try:
            conn.execute(
                """
                INSERT INTO google_alert_items
                (feed_id, guid, title, url, source, published_at, summary)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (feed_id, guid, title, url, source, published_at, summary),
            )
            conn.commit()
            return True
        except Exception:
            return False


def list_alert_items(status: str | None = None, feed_id: int | None = None) -> list[dict]:
    query = """
        SELECT i.*, f.name AS feed_name
        FROM google_alert_items i
        JOIN google_alert_feeds f ON f.id = i.feed_id
        WHERE 1=1
    """
    params: list[Any] = []
    if status:
        query += " AND i.status = ?"
        params.append(status)
    if feed_id:
        query += " AND i.feed_id = ?"
        params.append(feed_id)
    query += " ORDER BY i.published_at DESC, i.fetched_at DESC"

    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]


def get_alert_item(item_id: int) -> dict | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM google_alert_items WHERE id = ?", (item_id,)
        ).fetchone()
        return dict(row) if row else None


def update_alert_item_status(item_id: int, status: str) -> bool:
    with get_connection() as conn:
        cur = conn.execute(
            "UPDATE google_alert_items SET status = ? WHERE id = ?",
            (status, item_id),
        )
        conn.commit()
        return cur.rowcount > 0


def mark_items_processed(item_ids: list[int]) -> None:
    if not item_ids:
        return
    with get_connection() as conn:
        placeholders = ",".join("?" * len(item_ids))
        conn.execute(
            f"UPDATE google_alert_items SET status = 'processed' WHERE id IN ({placeholders})",
            item_ids,
        )
        conn.commit()


# --- Analysis Runs ---


def save_run(
    mode: str,
    raw_input: str | None,
    base_count: int,
    signals: list[dict],
    rejected_duplicates: list[dict],
    rejected_by_llm: list[dict],
    concurrents: list[str],
    tendances: list[str],
    tokens_used: int | None = None,
) -> int:
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO analysis_runs
            (mode, raw_input, base_count, signal_count, tokens_used,
             concurrents, tendances, rejected_duplicates, rejected_by_llm)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                mode,
                raw_input,
                base_count,
                len(signals),
                tokens_used,
                json.dumps(concurrents, ensure_ascii=False),
                json.dumps(tendances, ensure_ascii=False),
                json.dumps(rejected_duplicates, ensure_ascii=False),
                json.dumps(rejected_by_llm, ensure_ascii=False),
            ),
        )
        run_id = cur.lastrowid
        for signal in signals:
            conn.execute(
                "INSERT INTO analysis_signals (run_id, signal_json, score) VALUES (?, ?, ?)",
                (
                    run_id,
                    json.dumps(signal, ensure_ascii=False),
                    int(signal.get("Score /10", 0)),
                ),
            )
        conn.commit()
        return run_id


def list_runs(limit: int = 50, offset: int = 0) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT r.*,
                   (SELECT MAX(score) FROM analysis_signals s WHERE s.run_id = r.id) AS max_score
            FROM analysis_runs r
            ORDER BY r.created_at DESC
            LIMIT ? OFFSET ?
            """,
            (limit, offset),
        ).fetchall()
        return [dict(r) for r in rows]


def get_run(run_id: int) -> dict | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM analysis_runs WHERE id = ?", (run_id,)
        ).fetchone()
        if not row:
            return None
        run = dict(row)
        signal_rows = conn.execute(
            "SELECT signal_json FROM analysis_signals WHERE run_id = ? ORDER BY score DESC",
            (run_id,),
        ).fetchall()
        run["signals"] = [json.loads(r["signal_json"]) for r in signal_rows]
        run["concurrents"] = json.loads(run["concurrents"] or "[]")
        run["tendances"] = json.loads(run["tendances"] or "[]")
        run["rejected_duplicates"] = json.loads(run["rejected_duplicates"] or "[]")
        run["rejected_by_llm"] = json.loads(run["rejected_by_llm"] or "[]")
        return run


def delete_run(run_id: int) -> bool:
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM analysis_runs WHERE id = ?", (run_id,))
        conn.commit()
        return cur.rowcount > 0
