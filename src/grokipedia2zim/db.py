"""SQLite storage layer: state.db (URL queue) and articles.db (zstd HTML blobs)."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Iterator

import zstandard as zstd

_COMPRESSOR = zstd.ZstdCompressor(level=6)
_DECOMPRESSOR = zstd.ZstdDecompressor()


class ArchiveDB:
    """Manages two lightweight WAL-mode SQLite databases in `data_dir`:

    - `state.db`: URL queue, lastmod, fetch status, retry counts, and errors.
    - `articles.db`: Zstd-compressed cleaned HTML body + extracted title per slug.
    """

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.state_path = self.data_dir / "state.db"
        self.articles_path = self.data_dir / "articles.db"

        self.state = sqlite3.connect(self.state_path, timeout=30.0)
        self.articles = sqlite3.connect(self.articles_path, timeout=30.0)
        self._configure(self.state)
        self._configure(self.articles)
        self._init_schema()

    @staticmethod
    def _configure(conn: sqlite3.Connection) -> None:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA temp_store=MEMORY;")
        conn.execute("PRAGMA cache_size=-64000;")  # 64 MB cache

    def _init_schema(self) -> None:
        self.state.executescript(
            """
            CREATE TABLE IF NOT EXISTS urls (
                slug TEXT PRIMARY KEY,
                url TEXT NOT NULL,
                lastmod TEXT,
                status TEXT NOT NULL DEFAULT 'pending',
                attempts INTEGER NOT NULL DEFAULT 0,
                last_error TEXT,
                updated_at TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_urls_status ON urls(status);
            """
        )
        self.articles.executescript(
            """
            CREATE TABLE IF NOT EXISTS articles (
                slug TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                html_zst BLOB NOT NULL,
                raw_bytes INTEGER NOT NULL,
                fetched_at TEXT NOT NULL
            );
            """
        )
        self.state.commit()
        self.articles.commit()

    def close(self) -> None:
        self.state.close()
        self.articles.close()

    def upsert_urls(self, rows: list[tuple[str, str, str | None]]) -> int:
        """Insert new (slug, url, lastmod) rows without overwriting existing status."""
        before = self.state.total_changes
        self.state.executemany(
            """
            INSERT INTO urls (slug, url, lastmod)
            VALUES (?, ?, ?)
            ON CONFLICT(slug) DO UPDATE SET
                lastmod = COALESCE(excluded.lastmod, urls.lastmod)
            """,
            rows,
        )
        self.state.commit()
        return self.state.total_changes - before

    def next_pending(self, batch_size: int = 100, include_errors: bool = False) -> list[tuple[str, str]]:
        if include_errors:
            cur = self.state.execute(
                "SELECT slug, url FROM urls WHERE status IN ('pending', 'error') ORDER BY attempts ASC, rowid ASC LIMIT ?",
                (batch_size,),
            )
        else:
            cur = self.state.execute(
                "SELECT slug, url FROM urls WHERE status = 'pending' ORDER BY rowid ASC LIMIT ?",
                (batch_size,),
            )
        return cur.fetchall()

    def save_article_batch(
        self,
        items: list[tuple[str, str, str, str]],
    ) -> None:
        """Save a batch of (slug, title, clean_html, fetched_at) and mark done."""
        if not items:
            return
        article_rows = []
        state_rows = []
        for slug, title, clean_html, fetched_at in items:
            raw = clean_html.encode("utf-8")
            compressed = _COMPRESSOR.compress(raw)
            article_rows.append((slug, title, compressed, len(raw), fetched_at))
            state_rows.append((fetched_at, slug))

        self.articles.executemany(
            """
            INSERT INTO articles (slug, title, html_zst, raw_bytes, fetched_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(slug) DO UPDATE SET
                title = excluded.title,
                html_zst = excluded.html_zst,
                raw_bytes = excluded.raw_bytes,
                fetched_at = excluded.fetched_at
            """,
            article_rows,
        )
        self.articles.commit()

        self.state.executemany(
            """
            UPDATE urls
            SET status = 'done', attempts = attempts + 1, last_error = NULL, updated_at = ?
            WHERE slug = ?
            """,
            state_rows,
        )
        self.state.commit()

    def mark_errors(self, errors: list[tuple[str, str, str, str]]) -> None:
        """Mark (status, error_msg, updated_at, slug) for failed/404 fetches."""
        if not errors:
            return
        self.state.executemany(
            """
            UPDATE urls
            SET status = ?, attempts = attempts + 1, last_error = ?, updated_at = ?
            WHERE slug = ?
            """,
            errors,
        )
        self.state.commit()

    def stats(self) -> dict[str, int]:
        counts = {"total": 0, "pending": 0, "done": 0, "error": 0, "not_found": 0}
        for status, count in self.state.execute(
            "SELECT status, COUNT(*) FROM urls GROUP BY status"
        ):
            counts[status] = count
            counts["total"] += count
        row = self.articles.execute(
            "SELECT COUNT(*), COALESCE(SUM(raw_bytes), 0), COALESCE(SUM(LENGTH(html_zst)), 0) FROM articles"
        ).fetchone()
        counts["articles_stored"] = row[0]
        counts["raw_bytes"] = row[1]
        counts["compressed_bytes"] = row[2]
        return counts

    def iter_articles(self, limit: int | None = None) -> Iterator[tuple[str, str, str]]:
        """Yield (slug, title, clean_html) for all stored articles."""
        sql = "SELECT slug, title, html_zst FROM articles ORDER BY rowid ASC"
        params: tuple = ()
        if limit is not None:
            sql += " LIMIT ?"
            params = (limit,)
        cur = self.articles.execute(sql, params)
        while True:
            rows = cur.fetchmany(500)
            if not rows:
                break
            for slug, title, blob in rows:
                html = _DECOMPRESSOR.decompress(blob).decode("utf-8")
                yield slug, title, html
