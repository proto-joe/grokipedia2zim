"""Download and parse Grokipedia XML sitemaps into state.db."""

from __future__ import annotations

import asyncio
from urllib.parse import unquote, urlparse

import httpx
from lxml import etree
from rich.progress import BarColumn, Progress, SpinnerColumn, TextColumn, TimeElapsedColumn

from .db import ArchiveDB

SITEMAP_INDEX_URL = "https://assets.grokipedia.com/sitemap/sitemap-index.xml"
USER_AGENT = "grokipedia2zim/0.1 (personal offline archive)"


def _slug_from_url(url: str) -> str | None:
    parsed = urlparse(url)
    prefix = "/page/"
    if not parsed.path.startswith(prefix):
        return None
    slug = parsed.path[len(prefix) :].strip("/")
    return unquote(slug) if slug else None


def _parse_sitemap_index(xml_bytes: bytes) -> list[str]:
    root = etree.fromstring(xml_bytes)
    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locs = root.xpath("//sm:sitemap/sm:loc/text()", namespaces=ns)
    if not locs:
        locs = root.xpath("//*[local-name()='loc']/text()")
    return [loc.strip() for loc in locs if loc.strip()]


def _parse_urlset(xml_bytes: bytes) -> list[tuple[str, str, str | None]]:
    root = etree.fromstring(xml_bytes)
    rows: list[tuple[str, str, str | None]] = []
    for elem in root:
        if not elem.tag.endswith("url"):
            continue
        loc = None
        lastmod = None
        for child in elem:
            if child.tag.endswith("loc") and child.text:
                loc = child.text.strip()
            elif child.tag.endswith("lastmod") and child.text:
                lastmod = child.text.strip()
        if loc:
            slug = _slug_from_url(loc)
            if slug:
                rows.append((slug, loc, lastmod))
    return rows


async def sync_sitemaps(
    db: ArchiveDB,
    index_url: str = SITEMAP_INDEX_URL,
    concurrency: int = 6,
    max_sitemaps: int | None = None,
) -> int:
    """Fetch sitemap index and all child sitemaps, upserting URLs into `db`."""
    headers = {"User-Agent": USER_AGENT}
    limits = httpx.Limits(max_connections=concurrency + 2, max_keepalive_connections=concurrency)
    async with httpx.AsyncClient(headers=headers, timeout=60.0, follow_redirects=True, limits=limits) as client:
        resp = await client.get(index_url)
        resp.raise_for_status()
        sitemap_urls = _parse_sitemap_index(resp.content)
        if max_sitemaps is not None:
            sitemap_urls = sitemap_urls[:max_sitemaps]

        sem = asyncio.Semaphore(concurrency)
        total_upserted = 0

        async def fetch_one(sm_url: str) -> list[tuple[str, str, str | None]]:
            async with sem:
                for attempt in range(4):
                    try:
                        r = await client.get(sm_url)
                        r.raise_for_status()
                        return _parse_urlset(r.content)
                    except Exception:
                        if attempt == 3:
                            raise
                        await asyncio.sleep(2 ** attempt)
                return []

        with Progress(
            SpinnerColumn(),
            TextColumn("[bold blue]{task.description}"),
            BarColumn(),
            TextColumn("{task.completed}/{task.total} sitemaps"),
            TimeElapsedColumn(),
        ) as progress:
            task = progress.add_task("Syncing sitemaps", total=len(sitemap_urls))
            tasks = [asyncio.create_task(fetch_one(u)) for u in sitemap_urls]
            for coro in asyncio.as_completed(tasks):
                rows = await coro
                if rows:
                    total_upserted += db.upsert_urls(rows)
                progress.advance(task)

    return total_upserted
