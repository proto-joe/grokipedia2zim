"""Polite, resumable async fetcher with a continuous worker pool and adaptive AIMD throttling."""

from __future__ import annotations

import asyncio
import multiprocessing as mp
import signal
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from urllib.parse import urlsplit, urlunsplit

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
from .rich_sample import process_page
from .db import ArchiveDB

USER_AGENT = "grokipedia2zim/0.1 (personal offline archive)"

# Fixed and tested 10 Dec 2026. Encoding raw %, ?, #, and / in the sitemap
# title recovered 32 of 34 percent-sign pages (those return HTTP 400 when
# raw) and 2,239 of 2,337 not-found rows whose title contained ?, /, #, or
# %. Report and examples: docs/sitemap-unescaped-percent.md.
def article_request_url(slug: str, stored_url: str) -> str:
    """Build a fetchable article URL from the article title.

    Use the slug, not the stored sitemap loc. Some stored locs are already
    percent-encoded, and quoting them again turns ``%2F`` into ``%252F``.
    Encode only characters the origin treats as URL syntax. Leave unicode,
    plus signs, parentheses, apostrophes, and existing ``%HH`` sequences.
    """
    raw = stored_url or ""
    marker = "/page/"
    idx = raw.find(marker)
    base = raw[:idx] if idx != -1 else "https://grokipedia.com"
    title = slug or (raw[idx + len(marker) :] if idx != -1 else "")
    encoded: list[str] = []
    i = 0
    while i < len(title):
        if (
            title[i] == "%"
            and i + 2 < len(title)
            and all(ch in "0123456789abcdefABCDEF" for ch in title[i + 1 : i + 3])
        ):
            encoded.append(title[i : i + 3])
            i += 3
            continue
        encoded.append(
            {
                "%": "%25",
                "?": "%3F",
                "#": "%23",
                "/": "%2F",
                '"': "%22",
                " ": "%20",
            }.get(title[i], title[i])
        )
        i += 1
    return f"{base}{marker}{''.join(encoded)}"


console = Console()


class AdaptiveTokenBucket:
    """Async rate limiter with AIMD (multiplicative decrease on 429/403, gentle recovery)."""

    def __init__(
        self,
        initial_rate: float,
        min_rate: float = 1.0,
        max_rate: float | None = None,
    ) -> None:
        self.min_rate = max(min_rate, 0.1)
        self.max_rate = max(max_rate if max_rate is not None else initial_rate, self.min_rate)
        self.rate = min(max(initial_rate, self.min_rate), self.max_rate)
        self._lock = asyncio.Lock()
        self._next_time = 0.0
        self._clean_since = time.monotonic()
        self._clean_streak = 0
        self._recent_timeouts: list[float] = []
        self.throttle_events = 0

    async def acquire(self) -> None:
        async with self._lock:
            now = time.monotonic()
            if now < self._next_time:
                await asyncio.sleep(self._next_time - now)
                now = time.monotonic()
            self._next_time = now + (1.0 / self.rate)

    async def on_success(self) -> None:
        async with self._lock:
            self._clean_streak += 1
            if (
                self.rate < self.max_rate
                and self._clean_streak >= 300
                and (time.monotonic() - self._clean_since) >= 90.0
            ):
                self.rate = min(self.max_rate, round(self.rate + 0.25, 2))
                self._clean_streak = 0

    async def on_timeout(self) -> bool:
        """Track timeouts; only throttle if >= 4 timeouts occur within 60 seconds."""
        async with self._lock:
            now = time.monotonic()
            self._recent_timeouts = [t for t in self._recent_timeouts if now - t < 60.0]
            self._recent_timeouts.append(now)
            if len(self._recent_timeouts) >= 4:
                self._recent_timeouts.clear()
                return True
            return False

    async def on_throttle(self, reason: str) -> float:
        async with self._lock:
            self.throttle_events += 1
            self._clean_streak = 0
            self._clean_since = time.monotonic()
            new_rate = max(self.min_rate, round(self.rate * 0.65, 2))
            if new_rate < self.rate:
                console.print(
                    f"[bold yellow]{reason} — auto-throttling rate "
                    f"{self.rate:.2f} -> {new_rate:.2f} req/s[/bold yellow]"
                )
                self.rate = new_rate
            return self.rate


async def fetch_articles(
    db: ArchiveDB,
    rate: float = 2.0,
    max_rate: float | None = None,
    concurrency: int = 4,
    limit: int | None = None,
    batch_size: int = 100,
    retry_errors: bool = False,
    clean_pool: ProcessPoolExecutor | None = None,
    min_rate: float = 1.0,
) -> dict[str, int]:
    """Fetch pending URLs from `db` using a continuous worker pool + adaptive rate limiting."""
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
        return {"fetched": 0, "not_found": 0, "errors": 0, "throttles": 0}

    image_dir = db.data_dir / "images"
    progress_path = db.data_dir / "fetch-progress.log"
    bucket = AdaptiveTokenBucket(initial_rate=rate, min_rate=min_rate, max_rate=max_rate)
    backoff_until = 0.0
    backoff_lock = asyncio.Lock()

    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "en-US,en;q=0.9",
    }
    limits = httpx.Limits(
        max_connections=concurrency + 4,
        max_keepalive_connections=concurrency,
    )

    work_q: asyncio.Queue[tuple[str, str] | None] = asyncio.Queue(maxsize=concurrency * 4)
    result_q: asyncio.Queue[tuple | None] = asyncio.Queue()
    in_flight_slugs: set[str] = set()

    fetched = 0
    not_found = 0
    errors = 0

    async def producer() -> None:
        queued = 0
        try:
            while not stop_event.is_set() and queued < target:
                # Fetch more than batch_size so we can filter out slugs currently in flight
                fetch_n = min(max(batch_size * 2, concurrency * 4), target - queued + len(in_flight_slugs))
                rows = db.next_pending(batch_size=fetch_n, include_errors=retry_errors)
                added = 0
                for slug, url in rows:
                    if stop_event.is_set() or queued >= target:
                        break
                    if slug in in_flight_slugs:
                        continue
                    in_flight_slugs.add(slug)
                    await work_q.put((slug, url))
                    queued += 1
                    added += 1
                if added == 0:
                    if not in_flight_slugs:
                        break
                    await asyncio.sleep(0.25)
        finally:
            for _ in range(concurrency):
                await work_q.put(None)

    async def worker(client: httpx.AsyncClient) -> None:
        nonlocal backoff_until
        while True:
            item = await work_q.get()
            if item is None:
                work_q.task_done()
                return
            slug, url = item
            try:
                res = None
                for attempt in range(4):
                    if stop_event.is_set():
                        break
                    now = time.monotonic()
                    if backoff_until > now:
                        await asyncio.sleep(backoff_until - now)

                    await bucket.acquire()
                    if stop_event.is_set():
                        break

                    try:
                        resp = await client.get(article_request_url(slug, url))
                        ts = datetime.now(timezone.utc).isoformat(timespec="seconds")

                        if resp.status_code == 200:
                            await bucket.on_success()
                            if clean_pool is not None:
                                title, clean_html = await loop.run_in_executor(
                                    clean_pool, process_page, resp.text, slug, image_dir
                                )
                            else:
                                title, clean_html = await asyncio.to_thread(
                                    process_page, resp.text, slug, image_dir
                                )
                            res = ("ok", slug, title, clean_html, ts)
                            break

                        if resp.status_code in (404, 410):
                            await bucket.on_success()
                            res = ("not_found", slug, f"HTTP {resp.status_code}", ts)
                            break

                        if resp.status_code in (403, 429, 500, 502, 503, 504):
                            if resp.status_code in (403, 429):
                                await bucket.on_throttle(f"HTTP {resp.status_code}")
                            retry_after = resp.headers.get("Retry-After")
                            delay = (
                                float(retry_after)
                                if retry_after and retry_after.isdigit()
                                else (8.0 * (2**attempt))
                            )
                            async with backoff_lock:
                                backoff_until = max(backoff_until, time.monotonic() + delay)
                            if attempt == 3:
                                res = ("error", slug, f"HTTP {resp.status_code}", ts)
                                break
                            await asyncio.sleep(delay)
                            continue

                        res = ("error", slug, f"HTTP {resp.status_code}", ts)
                        break

                    except Exception as exc:
                        ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
                        if isinstance(exc, httpx.TimeoutException):
                            if await bucket.on_timeout():
                                await bucket.on_throttle("Timeout cluster")
                                async with backoff_lock:
                                    backoff_until = max(backoff_until, time.monotonic() + 15.0)
                        if attempt == 3:
                            res = ("error", slug, f"{type(exc).__name__}: {exc}", ts)
                            break
                        await asyncio.sleep(2.0 * (2**attempt))

                if res is not None:
                    await result_q.put(res)
                else:
                    in_flight_slugs.discard(slug)
            finally:
                work_q.task_done()

    async with httpx.AsyncClient(
        headers=headers, timeout=15.0, follow_redirects=True, limits=limits, http2=False
    ) as client:
        with Progress(
            SpinnerColumn(),
            TextColumn("[bold cyan]{task.description}"),
            BarColumn(),
            TextColumn("{task.completed:,}/{task.total:,}"),
            TextColumn(
                "• [green]{task.fields[ok]} ok[/green] "
                "[yellow]{task.fields[nf]} 404[/yellow] "
                "[red]{task.fields[err]} err[/red] "
                "• [magenta]{task.fields[rate]:.1f} r/s[/magenta]"
            ),
            TimeElapsedColumn(),
            TimeRemainingColumn(),
            console=console,
        ) as progress:
            task = progress.add_task(
                "Fetching articles", total=target, ok=0, nf=0, err=0, rate=bucket.rate
            )

            async def writer() -> None:
                nonlocal fetched, not_found, errors
                processed = 0
                ok_buf: list[tuple[str, str, str, str]] = []
                err_buf: list[tuple[str, str, str, str]] = []
                last_flush = time.monotonic()

                def flush() -> None:
                    nonlocal last_flush
                    if ok_buf:
                        db.save_article_batch(ok_buf)
                        for slug, *_ in ok_buf:
                            in_flight_slugs.discard(slug)
                        ok_buf.clear()
                    if err_buf:
                        db.mark_errors(err_buf)
                        for *_, slug in err_buf:
                            in_flight_slugs.discard(slug)
                        err_buf.clear()
                    last_flush = time.monotonic()
                    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
                    with progress_path.open("a", encoding="utf-8") as fh:
                        fh.write(
                            f"{stamp} ok={fetched} nf={not_found} err={errors} "
                            f"rate={bucket.rate:.2f} throttles={bucket.throttle_events}\n"
                        )

                while True:
                    try:
                        res = await asyncio.wait_for(result_q.get(), timeout=2.0)
                    except asyncio.TimeoutError:
                        if ok_buf or err_buf:
                            flush()
                        continue

                    if res is None:
                        flush()
                        return

                    kind = res[0]
                    if kind == "ok":
                        _, slug, title, clean_html, ts = res
                        ok_buf.append((slug, title, clean_html, ts))
                        fetched += 1
                    elif kind == "not_found":
                        _, slug, msg, ts = res
                        err_buf.append(("not_found", msg, ts, slug))
                        not_found += 1
                    else:
                        _, slug, msg, ts = res
                        err_buf.append(("error", msg, ts, slug))
                        errors += 1

                    processed += 1
                    progress.update(
                        task,
                        completed=processed,
                        ok=fetched,
                        nf=not_found,
                        err=errors,
                        rate=bucket.rate,
                    )

                    if (len(ok_buf) + len(err_buf)) >= batch_size or (time.monotonic() - last_flush) >= 5.0:
                        flush()

            prod_task = asyncio.create_task(producer())
            worker_tasks = [asyncio.create_task(worker(client)) for _ in range(concurrency)]
            writer_task = asyncio.create_task(writer())

            await prod_task
            await asyncio.gather(*worker_tasks)
            await result_q.put(None)
            await writer_task

    return {
        "fetched": fetched,
        "not_found": not_found,
        "errors": errors,
        "throttles": bucket.throttle_events,
    }
