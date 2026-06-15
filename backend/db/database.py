import sqlite3
from contextlib import contextmanager
from pathlib import Path

from config import DATA_DIR

DB_PATH = DATA_DIR / "veille.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS google_alert_feeds (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    rss_url TEXT NOT NULL UNIQUE,
    enabled INTEGER NOT NULL DEFAULT 1,
    last_fetched_at TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS google_alert_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    feed_id INTEGER NOT NULL REFERENCES google_alert_feeds(id) ON DELETE CASCADE,
    guid TEXT NOT NULL,
    title TEXT NOT NULL,
    url TEXT,
    source TEXT,
    published_at TEXT,
    summary TEXT,
    fetched_at TEXT NOT NULL DEFAULT (datetime('now')),
    status TEXT NOT NULL DEFAULT 'new',
    UNIQUE(feed_id, guid)
);

CREATE TABLE IF NOT EXISTS analysis_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    mode TEXT NOT NULL,
    raw_input TEXT,
    base_count INTEGER DEFAULT 0,
    signal_count INTEGER DEFAULT 0,
    tokens_used INTEGER,
    concurrents TEXT,
    tendances TEXT,
    rejected_duplicates TEXT,
    rejected_by_llm TEXT
);

CREATE TABLE IF NOT EXISTS analysis_signals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL REFERENCES analysis_runs(id) ON DELETE CASCADE,
    signal_json TEXT NOT NULL,
    score INTEGER DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_alert_items_status ON google_alert_items(status);
CREATE INDEX IF NOT EXISTS idx_alert_items_feed ON google_alert_items(feed_id);
CREATE INDEX IF NOT EXISTS idx_analysis_runs_created ON analysis_runs(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_analysis_signals_run ON analysis_signals(run_id);

CREATE TABLE IF NOT EXISTS lenses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    keywords TEXT NOT NULL DEFAULT '[]',
    categories TEXT NOT NULL DEFAULT '[]',
    min_score INTEGER NOT NULL DEFAULT 5,
    enabled INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS monitoring_sources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    source_type TEXT NOT NULL,
    url TEXT NOT NULL,
    lens_id INTEGER REFERENCES lenses(id) ON DELETE SET NULL,
    enabled INTEGER NOT NULL DEFAULT 1,
    last_fetched_at TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS inbox_articles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id INTEGER REFERENCES monitoring_sources(id) ON DELETE SET NULL,
    lens_id INTEGER REFERENCES lenses(id) ON DELETE SET NULL,
    guid TEXT NOT NULL,
    title TEXT NOT NULL,
    url TEXT,
    source_name TEXT,
    published_at TEXT,
    content TEXT,
    summary TEXT,
    source_type TEXT,
    fetched_at TEXT NOT NULL DEFAULT (datetime('now')),
    status TEXT NOT NULL DEFAULT 'new',
    UNIQUE(url)
);

CREATE TABLE IF NOT EXISTS veille_signals (
    id INTEGER PRIMARY KEY,
    signal_json TEXT NOT NULL,
    inbox_id INTEGER REFERENCES inbox_articles(id) ON DELETE SET NULL,
    diffused_channels TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS pipeline_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL DEFAULT (datetime('now')),
    finished_at TEXT,
    sources_fetched INTEGER DEFAULT 0,
    articles_ingested INTEGER DEFAULT 0,
    signals_qualified INTEGER DEFAULT 0,
    signals_added INTEGER DEFAULT 0,
    errors TEXT DEFAULT '[]'
);

CREATE INDEX IF NOT EXISTS idx_inbox_status ON inbox_articles(status);
CREATE INDEX IF NOT EXISTS idx_veille_diffusion ON veille_signals(id);
CREATE INDEX IF NOT EXISTS idx_sources_enabled ON monitoring_sources(enabled);

CREATE TABLE IF NOT EXISTS diffusion_recipients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    channel TEXT NOT NULL,
    email TEXT NOT NULL,
    name TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(channel, email)
);

CREATE TABLE IF NOT EXISTS diffusion_email_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    channel TEXT NOT NULL,
    recipients TEXT NOT NULL,
    subject TEXT NOT NULL,
    signal_count INTEGER DEFAULT 0,
    sent_at TEXT NOT NULL DEFAULT (datetime('now')),
    status TEXT NOT NULL DEFAULT 'sent',
    error TEXT
);
"""


def init_db() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with get_connection() as conn:
        conn.executescript(SCHEMA)
        conn.commit()


@contextmanager
def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
    finally:
        conn.close()
