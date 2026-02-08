"""
Paper Database — local SQLite store for tracking all fetched/processed papers.

Purposes:
  - Deduplication across runs (don't re-fetch or re-process)
  - Persistent record of everything we've seen from arXiv
  - Separate from the Obsidian index (which only tracks *noted* papers)

Schema:
  papers:
    arxiv_id      TEXT PRIMARY KEY
    title         TEXT
    abstract      TEXT
    authors       TEXT   (JSON list)
    categories    TEXT   (JSON list)
    published     TEXT   (ISO date)
    pdf_url       TEXT
    fetched_at    TEXT   (ISO datetime, when we first saw it)
    status        TEXT   (fetched / classified / noted / skipped)
    category      TEXT   (assigned skill category, nullable)
    note_path     TEXT   (path to Obsidian note, nullable)
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, date
from pathlib import Path
from typing import Optional

import config
from utils.logger import get_logger

logger = get_logger(__name__)


class PaperDB:
    """SQLite-backed paper tracking database."""

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or config.DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn: Optional[sqlite3.Connection] = None
        self._init_db()

    # ── Connection management ─────────────────────────────────

    @property
    def conn(self) -> sqlite3.Connection:
        if self._conn is None:
            self._conn = sqlite3.connect(str(self.db_path))
            self._conn.row_factory = sqlite3.Row
            self._conn.execute("PRAGMA journal_mode=WAL")
        return self._conn

    def close(self) -> None:
        if self._conn:
            self._conn.close()
            self._conn = None

    def _init_db(self) -> None:
        """Create tables if they don't exist."""
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS papers (
                arxiv_id    TEXT PRIMARY KEY,
                title       TEXT NOT NULL,
                abstract    TEXT,
                authors     TEXT,
                categories  TEXT,
                published   TEXT,
                pdf_url     TEXT,
                fetched_at  TEXT NOT NULL,
                status      TEXT NOT NULL DEFAULT 'fetched',
                category    TEXT,
                note_path   TEXT,
                filter_reason TEXT
            );

            CREATE INDEX IF NOT EXISTS idx_papers_status
                ON papers(status);
            CREATE INDEX IF NOT EXISTS idx_papers_fetched_at
                ON papers(fetched_at);
        """)
        self.conn.commit()
        self._migrate_db()
        logger.info(f"Paper DB initialized: {self.db_path}")

    def _migrate_db(self) -> None:
        """Add new columns to existing databases (forward-compatible)."""
        cursor = self.conn.execute("PRAGMA table_info(papers)")
        columns = {row[1] for row in cursor.fetchall()}

        if "filter_reason" not in columns:
            self.conn.execute("ALTER TABLE papers ADD COLUMN filter_reason TEXT")
            self.conn.commit()
            logger.info("  Migrated: added filter_reason column")

    # ── Insert / Update ───────────────────────────────────────

    def upsert_paper(self, paper: dict) -> bool:
        """
        Insert a paper if it doesn't exist (by arxiv_id).
        Returns True if newly inserted, False if already existed.
        """
        arxiv_id = paper["arxiv_id"]
        existing = self.conn.execute(
            "SELECT arxiv_id FROM papers WHERE arxiv_id = ?", (arxiv_id,)
        ).fetchone()

        if existing:
            return False

        self.conn.execute(
            """
            INSERT INTO papers (arxiv_id, title, abstract, authors, categories,
                                published, pdf_url, fetched_at, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'fetched')
            """,
            (
                arxiv_id,
                paper.get("title", ""),
                paper.get("abstract", ""),
                json.dumps(paper.get("authors", []), ensure_ascii=False),
                json.dumps(paper.get("categories", []), ensure_ascii=False),
                str(paper.get("published", "")),
                paper.get("pdf_url", ""),
                datetime.now().isoformat(),
            ),
        )
        self.conn.commit()
        return True

    def upsert_batch(self, papers: list[dict]) -> tuple[int, int]:
        """
        Upsert a batch of papers.
        Returns (new_count, existing_count).
        """
        new_count = 0
        existing_count = 0
        for paper in papers:
            if self.upsert_paper(paper):
                new_count += 1
            else:
                existing_count += 1
        return new_count, existing_count

    def update_status(self, arxiv_id: str, status: str, **kwargs) -> None:
        """Update a paper's status and optional fields."""
        sets = ["status = ?"]
        vals: list = [status]

        if "category" in kwargs:
            sets.append("category = ?")
            vals.append(kwargs["category"])
        if "note_path" in kwargs:
            sets.append("note_path = ?")
            vals.append(kwargs["note_path"])
        if "filter_reason" in kwargs:
            sets.append("filter_reason = ?")
            vals.append(kwargs["filter_reason"])

        vals.append(arxiv_id)
        sql = f"UPDATE papers SET {', '.join(sets)} WHERE arxiv_id = ?"
        self.conn.execute(sql, vals)
        self.conn.commit()

    # ── Query ─────────────────────────────────────────────────

    def is_known(self, arxiv_id: str) -> bool:
        """Check if we've ever seen this paper."""
        row = self.conn.execute(
            "SELECT arxiv_id FROM papers WHERE arxiv_id = ?", (arxiv_id,)
        ).fetchone()
        return row is not None

    def is_processed(self, arxiv_id: str) -> bool:
        """Check if a paper has been fully processed (noted/skipped/filtered)."""
        row = self.conn.execute(
            "SELECT status FROM papers WHERE arxiv_id = ?", (arxiv_id,)
        ).fetchone()
        return row is not None and row["status"] in ("noted", "skipped", "filtered")

    def get_all_ids(self) -> set[str]:
        """Return the set of all known arxiv_ids in the database."""
        rows = self.conn.execute("SELECT arxiv_id FROM papers").fetchall()
        return {row["arxiv_id"] for row in rows}

    def get_new_papers(self) -> list[dict]:
        """Get all papers with status='fetched' (not yet processed)."""
        rows = self.conn.execute(
            "SELECT * FROM papers WHERE status = 'fetched' ORDER BY fetched_at DESC"
        ).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def filter_new(self, papers: list[dict]) -> list[dict]:
        """
        From a list of paper dicts, return only those NOT already in DB.
        This is the main dedup entry point for the fetcher.
        """
        new_papers: list[dict] = []
        for p in papers:
            if not self.is_known(p["arxiv_id"]):
                new_papers.append(p)
        return new_papers

    def get_stats(self) -> dict:
        """Return summary statistics."""
        total = self.conn.execute("SELECT COUNT(*) FROM papers").fetchone()[0]
        by_status = {}
        for row in self.conn.execute(
            "SELECT status, COUNT(*) as cnt FROM papers GROUP BY status"
        ):
            by_status[row["status"]] = row["cnt"]
        return {"total": total, "by_status": by_status}

    # ── Helpers ───────────────────────────────────────────────

    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> dict:
        """Convert a DB row back to a paper dict."""
        d = dict(row)
        # Parse JSON fields back
        if d.get("authors"):
            try:
                d["authors"] = json.loads(d["authors"])
            except json.JSONDecodeError:
                d["authors"] = []
        if d.get("categories"):
            try:
                d["categories"] = json.loads(d["categories"])
            except json.JSONDecodeError:
                d["categories"] = []
        return d
