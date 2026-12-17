"""Command-line interface for grokipedia2zim."""

from __future__ import annotations

import asyncio
import multiprocessing as mp
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import click
from rich.console import Console
from rich.table import Table

from .db import ArchiveDB
from .fetcher import fetch_articles
from .sitemap import sync_sitemaps
from .zim_builder import build_zim_from_db, build_zim_from_ndjson

console = Console()


def _fmt_bytes(n: int) -> str:
    val = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if val < 1024.0:
            return f"{val:.2f} {unit}"
        val /= 1024.0
    return f"{val:.2f} PB"


@click.group()
@click.option(
    "--data-dir",
    type=click.Path(path_type=Path),
    default=Path("data"),
    show_default=True,
    help="Directory for state.db and articles.db.",
)
@click.pass_context
def cli(ctx: click.Context, data_dir: Path) -> None:
    """Self-hosted toolkit to archive Grokipedia locally and build Kiwix .zim files."""
    ctx.ensure_object(dict)
    ctx.obj["data_dir"] = data_dir


@cli.command("sync-urls")
@click.option("--concurrency", default=6, show_default=True, help="Concurrent sitemap downloads.")
@click.option("--max-sitemaps", type=int, default=None, help="Limit number of sitemaps (for testing).")
@click.pass_context
def cmd_sync_urls(ctx: click.Context, concurrency: int, max_sitemaps: int | None) -> None:
    """Sync article URLs from Grokipedia XML sitemaps into state.db."""
    db = ArchiveDB(ctx.obj["data_dir"])
    try:
        asyncio.run(sync_sitemaps(db, concurrency=concurrency, max_sitemaps=max_sitemaps))
        s = db.stats()
        console.print(
            f"[bold green]Done![/bold green] Total URLs tracked: [bold]{s['total']:,}[/bold] "
            f"(pending: {s['pending']:,}, done: {s['done']:,})"
        )
    finally:
        db.close()


@cli.command("fetch")
@click.option("--rate", default=2.0, show_default=True, help="Initial requests per second (be polite!).")
@click.option("--max-rate", type=float, default=None, help="Ceiling requests/sec for adaptive recovery (defaults to --rate).")
@click.option("--concurrency", default=4, show_default=True, help="Max concurrent HTTP requests.")
@click.option("--limit", type=int, default=None, help="Stop after fetching N articles.")
@click.option("--batch-size", default=50, show_default=True, help="SQLite commit batch size.")
@click.option("--retry-errors", is_flag=True, help="Include previously failed URLs.")
@click.option(
    "--clean-workers",
    default=8,
    show_default=True,
    help="OS processes that clean HTML. Forked before the database opens.",
)
@click.option(
    "--min-rate",
    default=8.0,
    show_default=True,
    help="Floor for auto-throttle. Stays at least this fast after timeouts.",
)
@click.pass_context
def cmd_fetch(
    ctx: click.Context,
    rate: float,
    max_rate: float | None,
    concurrency: int,
    limit: int | None,
    batch_size: int,
    retry_errors: bool,
    clean_workers: int,
    min_rate: float,
) -> None:
    """Fetch pending articles slowly and steadily into articles.db (resumable)."""
    # Fork cleaners before sqlite opens. A forked copy of an open database
    # connection can close it out from under the parent.
    clean_pool = ProcessPoolExecutor(
        max_workers=max(1, clean_workers),
        mp_context=mp.get_context("fork"),
    )
    db = ArchiveDB(ctx.obj["data_dir"])
    try:
        summary = asyncio.run(
            fetch_articles(
                db,
                rate=rate,
                max_rate=max_rate,
                concurrency=concurrency,
                limit=limit,
                batch_size=batch_size,
                retry_errors=retry_errors,
                clean_pool=clean_pool,
                min_rate=min_rate,
            )
        )
        console.print(
            f"[bold]Session complete:[/bold] "
            f"[green]{summary['fetched']:,} fetched[/green], "
            f"[yellow]{summary['not_found']:,} 404[/yellow], "
            f"[red]{summary['errors']:,} errors[/red]"
        )
    finally:
        db.close()
        clean_pool.shutdown(wait=True)


@cli.command("status")
@click.pass_context
def cmd_status(ctx: click.Context) -> None:
    """Show current archive progress and storage stats."""
    db = ArchiveDB(ctx.obj["data_dir"])
    try:
        s = db.stats()
        pct = (s["done"] / s["total"] * 100.0) if s["total"] else 0.0
        ratio = (s["raw_bytes"] / s["compressed_bytes"]) if s["compressed_bytes"] else 0.0

        table = Table(title="grokipedia2zim Archive Status")
        table.add_column("Metric", style="bold cyan")
        table.add_column("Value", justify="right")
        table.add_row("Total URLs in sitemap", f"{s['total']:,}")
        table.add_row("Fetched (done)", f"{s['done']:,} ({pct:.2f}%)")
        table.add_row("Pending", f"{s['pending']:,}")
        table.add_row("Not found (404/410)", f"{s['not_found']:,}")
        table.add_row("Errors (retryable)", f"{s['error']:,}")
        table.add_row("Raw cleaned HTML", _fmt_bytes(s["raw_bytes"]))
        table.add_row("Stored (Zstd)", f"{_fmt_bytes(s['compressed_bytes'])} ({ratio:.1f}x ratio)")
        console.print(table)
    finally:
        db.close()


@cli.command("build")
@click.option(
    "--output",
    "-o",
    type=click.Path(path_type=Path),
    default=Path("output/grokipedia_en_nopic.zim"),
    show_default=True,
    help="Output .zim file path.",
)
@click.option("--limit", type=int, default=None, help="Limit number of articles (for quick test builds).")
@click.option("--workers", default=8, show_default=True, help="libzim compression/indexing worker threads.")
@click.option("--no-index", is_flag=True, help="Skip Xapian full-text search index (faster test builds).")
@click.pass_context
def cmd_build(
    ctx: click.Context,
    output: Path,
    limit: int | None,
    workers: int,
    no_index: bool,
) -> None:
    """Build a Kiwix .zim archive from locally fetched articles."""
    db = ArchiveDB(ctx.obj["data_dir"])
    try:
        count = build_zim_from_db(
            db,
            output_path=output,
            limit=limit,
            workers=workers,
            fulltext_index=not no_index,
        )
        size = output.stat().st_size
        console.print(
            f"[bold green]Built {output}[/bold green] — "
            f"{count:,} articles ({_fmt_bytes(size)})"
        )
    finally:
        db.close()


@cli.command("build-from-ndjson")
@click.argument("ndjson_path", type=click.Path(exists=True, path_type=Path))
@click.option(
    "--output",
    "-o",
    type=click.Path(path_type=Path),
    default=Path("output/grokipedia_v0.1_nopic.zim"),
    show_default=True,
    help="Output .zim file path.",
)
@click.option("--limit", type=int, default=None, help="Limit number of articles (for testing).")
@click.option("--workers", default=8, show_default=True, help="libzim worker threads.")
@click.option("--no-index", is_flag=True, help="Skip Xapian full-text search index.")
def cmd_build_from_ndjson(
    ndjson_path: Path,
    output: Path,
    limit: int | None,
    workers: int,
    no_index: bool,
) -> None:
    """Convert a local grokipedia_scrape.ndjson dump directly into a .zim file."""
    count = build_zim_from_ndjson(
        ndjson_path=ndjson_path,
        output_path=output,
        limit=limit,
        workers=workers,
        fulltext_index=not no_index,
    )
    size = output.stat().st_size
    console.print(
        f"[bold green]Built {output}[/bold green] — "
        f"{count:,} articles ({_fmt_bytes(size)})"
    )
