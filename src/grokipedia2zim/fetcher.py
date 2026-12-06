"""Polite, resumable async fetcher with rate limiting and exponential backoff."""

from __future__ import annotations

import asyncio
import signal
import time
from datetime import datetime, timezone

import httpx
from rich.console import Console
from rich.progress import (
    BarColumn,
    Progress,
    SpinnerColumn,
    TextColumn,
    TimeElapsedColumn,
    TimeRemainingColumn,
)

from .cleaner import extract_clean_article
from .db import ArchiveDB

USER_AGENT = "grokipedia2zim/0.1 (personal offline archive)"
console = Console()


class TokenBucket:
    """Simple async rate limiter (requests per second)."""

    def __init__(self, rate: float) -> None:
        self.interval = 1.0 / max(rate, 0.05)
        self._lock = asyncio.Lock()
        self._next_time = 0.0

    async def acquire(self) -> None:
        async with self._lock:
            now = time.monotonic()
            if now < self._next_time:
                await asyncio.sleep(self._next_time - now)
                now = time.monotonic()
            self._next_time = now + self.interval


async def fetch_articles(
    db: ArchiveDB,
    rate: float = 2.0,
    concurrency: int = 4,
    limit: int | None = None,
    batch_size: int = 50,
    retry_errors: bool = False,
) -> dict[str, int]:
    """Fetch pending URLs from `db` at a polite rate and store cleaned HTML."""
    stop_event = asyncio.Event()

    def _handle_sigint() -> None:
        if not stop_event.is_set():
            console.print("\n[yellow]Stopping gracefully after in-flight requests finish...[/yellow]")
            stop_event.set()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, _handle_sigint)
        except NotImplementedError:
            pass

    stats = db.stats()
    remaining_total = stats["pending"] + (stats["error"] if retry_errors else 0)
    target = min(remaining_total, limit) if limit is not None else remaining_total

    if target == 0:
        console.print("[green]Nothing pending to fetch![/green]")
        return {"fetched": 0, "not_found": 0, "errors": 0}

    bucket = TokenBucket(rate)
    sem = asyncio.Semaphore(concurrency)
    backoff_until = 0.0
    backoff_lock = asyncio.Lock()

    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "en-US,en;q=0.9",
    }
    limits = httpx.Limits(max_connections=concurrency + 4, max_keepalive_connections=concurrency)

    fetched = 0
    not_found = 0
    errors = 0

    async def fetch_one(client: httpx.AsyncClient, slug: str, url: str):
        nonlocal backoff_until
        async with sem:
            for attempt in range(4):
                if stop_event.is_set():
                    return None
                # Respect global backoff if another worker hit 429/503
                now = time.monotonic()
                if backoff_until > now:
                    await asyncio.sleep(backoff_until - now)

                await bucket.acquire()
                if stop_event.is_set():
                    return None

                try:
                    resp = await client.get(url)
                    ts = datetime.now(timezone.utc).isoformat(timespec="seconds")

                    if resp.status_code == 200:
                        title, clean_html = extract_clean_article(resp.text, slug)
                        return ("ok", slug, title, clean_html, ts)

                    if resp.status_code in (404, 410):
                        return ("not_found", slug, f"HTTP {resp.status_code}", ts)

                    if resp.status_code in (429, 500, 502, 503, 504):
                        retry_after = resp.headers.get("Retry-After")
                        delay = float(retry_after) if retry_after and retry_after.isdigit() else (5.0 * (2 ** attempt))
                        async with backoff_lock:
                            backoff_until = max(backoff_until, time.monotonic() + delay)
                        if attempt == 3:
                            return ("error", slug, f"HTTP {resp.status_code}", ts)
                        await asyncio.sleep(delay)
                        continue

                    return ("error", slug, f"HTTP {resp.status_code}", ts)

                except Exception as exc:
                    ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
                    if attempt == 3:
                        return ("error", slug, f"{type(exc).__name__}: {exc}", ts)
                    await asyncio.sleep(2.0 * (2 ** attempt))
            return None

    async with httpx.AsyncClient(
        headers=headers, timeout=30.0, follow_redirects=True, limits=limits, http2=False
    ) as client:
        with Progress(
            SpinnerColumn(),
            TextColumn("[bold cyan]{task.description}"),
            BarColumn(),
            TextColumn("{task.completed:,}/{task.total:,}"),
            TextColumn("• [green]{task.fields[ok]} ok[/green] [yellow]{task.fields[nf]} 404[/yellow] [red]{task.fields[err]} err[/red]"),
            TimeElapsedColumn(),
            TimeRemainingColumn(),
            console=console,
        ) as progress:
            task = progress.add_task("Fetching articles", total=target, ok=0, nf=0, err=0)
            processed = 0

            while not stop_event.is_set() and processed < target:
                to_take = min(batch_size, target - processed)
                batch = db.next_pending(batch_size=to_take, include_errors=retry_errors)
                if not batch:
                    break

                results = await asyncio.gather(*(fetch_one(client, slug, url) for slug, url in batch))

                ok_rows = []
                err_rows = []
                for res in results:
                    if res is None:
                        continue
                    kind = res[0]
                    if kind == "ok":
                        _, slug, title, clean_html, ts = res
                        ok_rows.append((slug, title, clean_html, ts))
                        fetched += 1
                    elif kind == "not_found":
                        _, slug, msg, ts = res
                        err_rows.append(("not_found", msg, ts, slug))
                        not_found += 1
                    else:
                        _, slug, msg, ts = res
                        err_rows.append(("error", msg, ts, slug))
                        errors += 1
                    processed += 1
                    progress.update(task, completed=processed, ok=fetched, nf=not_found, err=errors)

                if ok_rows:
                    db.save_article_batch(ok_rows)
                if err_rows:
                    db.mark_errors(err_rows)

    return {"fetched": fetched, "not_found": not_found, "errors": errors}
