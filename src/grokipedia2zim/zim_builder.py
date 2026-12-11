"""Build Kiwix-compatible .zim archives using python-libzim."""

from __future__ import annotations

import html as html_lib
import json
import struct
import zlib
from datetime import date
from pathlib import Path
from typing import Iterable
from .zimurl import article_href, article_path, stylesheet_href

from libzim.writer import Creator, Hint, Item, StringProvider
from rich.progress import BarColumn, Progress, SpinnerColumn, TextColumn, TimeElapsedColumn

from . import __version__
from .cleaner import STYLESHEET, wrap_page_html
from .db import ArchiveDB

class _StaticItem(Item):
    def __init__(
        self,
        path: str,
        title: str,
        content: str | bytes,
        mimetype: str,
        front_article: bool = False,
    ) -> None:
        super().__init__()
        self._path = path
        self._title = title
        self._content = content
        self._mimetype = mimetype
        self._front_article = front_article

    def get_path(self) -> str:
        return self._path

    def get_title(self) -> str:
        return self._title

    def get_mimetype(self) -> str:
        return self._mimetype

    def get_contentprovider(self) -> StringProvider:
        return StringProvider(self._content)

    def get_hints(self) -> dict[Hint, int]:
        return {
            Hint.FRONT_ARTICLE: 1 if self._front_article else 0,
            Hint.COMPRESS: 1 if self._mimetype.startswith("text/") else 0,
        }


def _make_icon_png(size: int = 48) -> bytes:
    """Generate a clean 48x48 dark-indigo PNG icon with a stylized white G."""
    bg = (24, 28, 48, 255)
    fg = (240, 244, 255, 255)
    accent = (102, 163, 255, 255)

    rows = []
    cx = cy = (size - 1) / 2.0
    r_outer = size * 0.36
    r_inner = size * 0.23
    for y in range(size):
        row = bytearray([0])
        for x in range(size):
            dx = x - cx
            dy = y - cy
            dist = (dx * dx + dy * dy) ** 0.5
            in_ring = r_inner <= dist <= r_outer
            is_gap = dx > 0 and -size * 0.16 < dy < 0
            is_bar = (0 <= dx <= r_outer) and (0 <= dy <= size * 0.08)
            if (in_ring and not is_gap) or is_bar:
                px = fg
            elif r_outer < dist <= r_outer + 3.0:
                px = accent
            else:
                px = bg
            row.extend(px)
        rows.append(bytes(row))

    raw = b"".join(rows)

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )


def _render_index_page(total_articles: int, sample_links: list[tuple[str, str]], build_date: str) -> str:
    items_html = "\n".join(
        f'  <li><a href="{article_href(slug)}">{html_lib.escape(title)}</a></li>'
        for slug, title in sample_links
    )
    body = (
        "<h1>Grokipedia (Offline Archive)</h1>\n"
        f"<p>This offline ZIM archive contains <strong>{total_articles:,}</strong> articles, "
        f"built on <strong>{build_date}</strong> using <code>grokipedia2zim</code>.</p>\n"
        "<p>Use the Kiwix search bar above to search by title or full text across all articles.</p>\n"
        "<h2>Sample Articles</h2>\n"
        f"<ul>\n{items_html}\n</ul>\n"
    )
    return wrap_page_html("Grokipedia", body)


def _write_zim(
    output_path: Path,
    articles_iter: Iterable[tuple[str, str, str]],
    total_hint: int | None,
    title: str,
    description: str,
    workers: int = 8,
    fulltext_index: bool = True,
) -> int:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    today = date.today().isoformat()

    seen_paths: set[str] = set()
    sample_links: list[tuple[str, str]] = []
    count = 0

    creator = Creator(str(output_path))
    creator.config_nbworkers(workers)
    creator.config_indexing(fulltext_index, "eng")

    with creator:
        creator.set_mainpath("index.html")
        creator.add_metadata("Name", "grokipedia_en_nopic")
        creator.add_metadata("Title", title)
        creator.add_metadata("Creator", "Grokipedia (local archive)")
        creator.add_metadata("Publisher", "Self-built via grokipedia2zim")
        creator.add_metadata("Date", today)
        creator.add_metadata("Description", description)
        creator.add_metadata("Language", "eng")
        creator.add_metadata("Tags", "_category:encyclopedia;_pictures:no")
        creator.add_metadata("Scraper", f"grokipedia2zim {__version__}")
        creator.add_illustration(_make_icon_png(48), 48)

        creator.add_item(
            _StaticItem(
                path="assets/style.css",
                title="",
                content=STYLESHEET,
                mimetype="text/css",
                front_article=False,
            )
        )

        with Progress(
            SpinnerColumn(),
            TextColumn("[bold green]{task.description}"),
            BarColumn(),
            TextColumn("{task.completed:,}" + (f"/{total_hint:,}" if total_hint else "")),
            TimeElapsedColumn(),
        ) as progress:
            task = progress.add_task("Packing ZIM archive", total=total_hint)
            for slug, art_title, body_html in articles_iter:
                # Same as a Wikipedia ZIM: the path is the article id.
                # Libzim files it under namespace A.
                path = article_path(slug)
                if path in seen_paths:
                    continue
                seen_paths.add(path)

                full_html = body_html.replace(
                    'href="../assets/style.css"',
                    f'href="{stylesheet_href(slug)}"',
                    1,
                )
                creator.add_item(
                    _StaticItem(
                        path=path,
                        title=art_title,
                        content=full_html,
                        mimetype="text/html",
                        front_article=True,
                    )
                )
                count += 1
                if len(sample_links) < 40:
                    sample_links.append((slug, art_title))
                progress.advance(task)

        index_html = _render_index_page(count, sample_links, today)
        creator.add_item(
            _StaticItem(
                path="index.html",
                title="Grokipedia",
                content=index_html,
                mimetype="text/html",
                front_article=True,
            )
        )

    return count


def build_zim_from_db(
    db: ArchiveDB,
    output_path: Path,
    limit: int | None = None,
    workers: int = 8,
    fulltext_index: bool = True,
) -> int:
    stats = db.stats()
    stored = stats["articles_stored"]
    total = min(stored, limit) if limit is not None else stored
    if total == 0:
        raise RuntimeError("No articles stored in articles.db yet. Run `grokipedia2zim fetch` first.")

    return _write_zim(
        output_path=output_path,
        articles_iter=db.iter_articles(limit=limit),
        total_hint=total,
        title="Grokipedia",
        description=f"Self-built offline archive of {total:,} Grokipedia articles (no images).",
        workers=workers,
        fulltext_index=fulltext_index,
    )


def _render_ndjson_article(obj: dict) -> tuple[str, str, str] | None:
    """Convert one record from htriedman/grokipedia-v0.1-dump NDJSON into (slug, title, body_html)."""
    slug = obj.get("title") or ""
    data = obj.get("data") or {}
    if not slug:
        return None
    main_title = data.get("main_title") or slug.replace("_", " ")
    parts = [f"<h1>{html_lib.escape(main_title)}</h1>"]

    sections = data.get("sections") or []
    if sections:
        for sec in sections:
            level = sec.get("level", "h2")
            if level not in ("h2", "h3", "h4", "h5", "h6"):
                level = "h2"
            sec_title = sec.get("title", "")
            sec_id = sec.get("id", "")
            if sec_title and sec_title != main_title:
                id_attr = f' id="{html_lib.escape(sec_id)}"' if sec_id else ""
                parts.append(f"<{level}{id_attr}>{html_lib.escape(sec_title)}</{level}>")
            for block in sec.get("content") or []:
                if isinstance(block, str):
                    parts.append(f"<p>{html_lib.escape(block)}</p>")
                elif isinstance(block, dict):
                    text = block.get("text") or block.get("content") or ""
                    if text:
                        parts.append(f"<p>{html_lib.escape(str(text))}</p>")
    else:
        for para in data.get("paragraphs") or []:
            if para:
                parts.append(f"<p>{html_lib.escape(str(para))}</p>")

    tables = data.get("tables") or []
    for tbl in tables:
        headers = tbl.get("headers") or []
        rows = tbl.get("rows") or []
        if not headers and not rows:
            continue
        t_parts = ["<table>"]
        if headers:
            t_parts.append(
                "<thead><tr>"
                + "".join(f"<th>{html_lib.escape(str(h))}</th>" for h in headers)
                + "</tr></thead>"
            )
        if rows:
            t_parts.append("<tbody>")
            for r in rows:
                t_parts.append(
                    "<tr>" + "".join(f"<td>{html_lib.escape(str(c))}</td>" for c in r) + "</tr>"
                )
            t_parts.append("</tbody>")
        t_parts.append("</table>")
        parts.append("".join(t_parts))

    refs = data.get("references") or []
    if refs:
        r_items = []
        for ref in refs:
            if isinstance(ref, dict):
                r_text = html_lib.escape(str(ref.get("text") or ref.get("url") or ""))
                r_link = ref.get("link") or ref.get("url")
                if r_link:
                    r_items.append(f'<li><a href="{html_lib.escape(str(r_link))}">{r_text}</a></li>')
                elif r_text:
                    r_items.append(f"<li>{r_text}</li>")
            elif isinstance(ref, str):
                r_items.append(f"<li>{html_lib.escape(ref)}</li>")
        if r_items:
            parts.append(
                '<section class="references"><h2>References</h2><ol>'
                + "".join(r_items)
                + "</ol></section>"
            )

    return slug, main_title, "\n".join(parts)


def build_zim_from_ndjson(
    ndjson_path: Path,
    output_path: Path,
    limit: int | None = None,
    workers: int = 8,
    fulltext_index: bool = True,
) -> int:
    def _stream():
        emitted = 0
        with open(ndjson_path, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                obj = json.loads(line)
                rendered = _render_ndjson_article(obj)
                if rendered is not None:
                    yield rendered
                    emitted += 1
                    if limit is not None and emitted >= limit:
                        break

    return _write_zim(
        output_path=output_path,
        articles_iter=_stream(),
        total_hint=limit,
        title="Grokipedia (v0.1)",
        description="Self-built offline archive converted from local NDJSON dump.",
        workers=workers,
        fulltext_index=fulltext_index,
    )
