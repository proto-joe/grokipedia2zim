"""Build Kiwix-compatible .zim archives using python-libzim."""

from __future__ import annotations

import html as html_lib
import json
from datetime import date
from pathlib import Path
from typing import Iterable
from .zimurl import article_href, article_path, stylesheet_href

from libzim.writer import Compression, Creator, Hint, Item, StringProvider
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
        # Leave blobs uncompressed. Nomad's Kiwix reports
        # "Data corruption detected" for articles packed later in a zstd cluster.
        return {
            Hint.FRONT_ARTICLE: 1 if self._front_article else 0,
            Hint.COMPRESS: 0,
        }


def _icon_png() -> bytes:
    """48px Grokipedia mark from the site favicon (white Grok G on black)."""
    return (Path(__file__).parent / "assets" / "icon-48.png").read_bytes()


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


def _unique_title(title: str, slug: str, used: set[str]) -> str:
    """Title stored in the ZIM index, not the article heading.

    Libzim aborts the whole archive if one title contains more than 240
    characters that Xapian will not index, which includes a single overlong
    word and a paragraph of punctuation. A few saved titles are whole
    paragraphs. Keep the index title short, and disambiguate repeats.
    """
    base = " ".join((title or "").replace("_", " ").split())
    if not base:
        base = slug.replace("_", " ")
    if len(base) > 160:
        base = base[:160].rsplit(" ", 1)[0] or base[:160]

    def clip(text: str) -> str:
        text = " ".join(text.split())
        return text[:180]

    candidate = base
    folded = candidate.casefold()
    if folded in used:
        extra = " ".join(slug.replace("_", " ").split())
        candidate = clip(f"{base} ({extra})")
        folded = candidate.casefold()
    n = 2
    stem = candidate[:160]
    while folded in used:
        candidate = clip(f"{stem} {n}")
        folded = candidate.casefold()
        n += 1
        if n > 1000:
            candidate = clip(f"{stem} {slug} {n}")
            folded = candidate.casefold()
            break
    used.add(folded)
    return candidate


def _image_names(html: str) -> list[str]:
    names: list[str] = []
    needle = "assets/img/"
    start = 0
    while True:
        i = html.find(needle, start)
        if i < 0:
            return names
        j = i + len(needle)
        k = j
        while k < len(html) and html[k] not in "\"' <":
            k += 1
        names.append(html[j:k])
        start = k


def _write_zim(
    output_path: Path,
    articles_iter: Iterable[tuple[str, str, str]],
    total_hint: int | None,
    title: str,
    description: str,
    workers: int = 8,
    fulltext_index: bool = True,
    image_dir: Path | None = None,
) -> int:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    today = date.today().isoformat()

    seen_paths: set[str] = set()
    used_titles: set[str] = set()
    sample_links: list[tuple[str, str]] = []
    count = 0

    creator = Creator(str(output_path))
    creator.config_nbworkers(workers)
    creator.config_indexing(fulltext_index, "eng")
    creator.config_compression(Compression.none)
    image_names: set[str] = set()

    with creator:
        creator.set_mainpath("index.html")
        creator.add_metadata("Name", "grokipedia_en_nopic")
        creator.add_metadata("Title", title)
        creator.add_metadata("Creator", "Grokipedia (local archive)")
        creator.add_metadata("Publisher", "Self-built via grokipedia2zim")
        creator.add_metadata("Date", today)
        creator.add_metadata("Description", description)
        creator.add_metadata("Language", "eng")
        creator.add_metadata("Tags", "_category:encyclopedia;_pictures:yes")
        creator.add_metadata("Scraper", f"grokipedia2zim {__version__}")
        creator.add_illustration(_icon_png(), 48)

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
                ).replace(
                    'href="./assets/style.css"',
                    f'href="{stylesheet_href(slug)}"',
                    1,
                )
                image_names.update(_image_names(full_html))
                creator.add_item(
                    _StaticItem(
                        path=path,
                        title=_unique_title(art_title, slug, used_titles),
                        content=full_html,
                        mimetype="text/html",
                        front_article=True,
                    )
                )
                count += 1
                if len(sample_links) < 40:
                    sample_links.append((slug, art_title))
                progress.advance(task)

        if image_dir is not None:
            for name in sorted(image_names):
                src = image_dir / name
                if not src.is_file():
                    continue
                suffix = src.suffix.lower()
                mime = {
                    ".jpg": "image/jpeg",
                    ".jpeg": "image/jpeg",
                    ".png": "image/png",
                    ".webp": "image/webp",
                }.get(suffix, "application/octet-stream")
                creator.add_item(
                    _StaticItem(
                        path=f"assets/img/{name}",
                        title="",
                        content=src.read_bytes(),
                        mimetype=mime,
                        front_article=False,
                    )
                )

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
        description=f"Self-built offline archive of {total:,} Grokipedia articles.",
        image_dir=db.data_dir / "images",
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
