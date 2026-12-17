"""Build a small ZIM that keeps infoboxes, basic emphasis, and images.

This does not change the full archive. It re-fetches a few live pages.
"""

from __future__ import annotations

import html as html_lib
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import unquote, urlparse

import httpx
from bs4 import BeautifulSoup, Comment, Tag

from grokipedia2zim.cleaner import STYLESHEET, wrap_page_html
from grokipedia2zim.zim_builder import _StaticItem
from grokipedia2zim.zimurl import article_href

PAGES = ["Paris", "Albert_Einstein", "Earth", "London", "United_States"]
KEEP_CLASSES = {
    "infobox",
    "ib-row",
    "font-bold",
    "font-medium",
    "italic",
    "font-serif",
    "ref-row",
    "ref-num",
}
EXTRA_CSS = """
strong, b, .font-bold { font-weight: 700; }
.font-medium { font-weight: 600; }
em, i, .italic { font-style: italic; }
.font-serif { font-family: Georgia, "Iowan Old Style", Palatino, serif; }
aside.infobox {
  float: right;
  clear: right;
  width: min(280px, 100%);
  margin: 0 0 1.1rem 1.25rem;
  border: 1px solid var(--border);
  border-radius: 12px;
  overflow: hidden;
  background: var(--surface);
  font-size: 0.84rem;
}
aside.infobox figure { margin: 0; }
aside.infobox img { display: block; width: 100%; height: auto; }
aside.infobox figcaption {
  padding: 0.45rem 0.7rem 0.6rem;
  text-align: center;
  color: var(--muted);
  font-size: 0.75rem;
  line-height: 1.35;
}
.ib-row {
  display: grid;
  grid-template-columns: 92px 1fr;
  gap: 0.35rem 0.6rem;
  padding: 0.35rem 0.75rem;
  border-top: 1px solid var(--border);
}
.ib-row dt { font-weight: 600; }
.ib-row dd { margin: 0; }
figure { margin: 1rem 0; }
figcaption {
  margin-top: 0.35rem;
  text-align: center;
  color: var(--muted);
  font-size: 0.85rem;
}
img { max-width: 100%; height: auto; }
thead th { background: var(--surface); }
aside.infobox > div:first-child {
  text-align: center;
  font-weight: 600;
  padding: 0.55rem 0.75rem;
  border-bottom: 1px solid var(--border);
}
ol.references {
  margin-top: 0.5rem;
  padding-left: 0;
  list-style: none;
  column-count: 2;
  column-gap: 2rem;
}
.ref-row {
  display: grid;
  grid-template-columns: 2rem 1fr;
  gap: 0.4rem 0.6rem;
  break-inside: avoid;
  padding: 0.45rem 0;
  border-bottom: 1px solid var(--border);
  font-size: 0.84rem;
}
.ref-num { color: var(--muted); text-decoration: none; }
li.ref-row div > a + span::before { content: " ("; }
li.ref-row div > a + span::after { content: ")"; }
li.ref-row div > a + span { color: var(--muted); }
"""

ROOT = Path(__file__).resolve().parents[2]


def _flatten_citations(root: Tag) -> None:
    """Grokipedia wraps each note as sup > a > sup > a. Keep the inner one."""
    changed = True
    while changed:
        changed = False
        for sup in list(root.find_all("sup")):
            anchor = sup.find("a", recursive=False)
            inner = anchor.find("sup", recursive=False) if anchor else None
            if inner is None:
                continue
            sup.replace_with(inner)
            changed = True
            break


def _drop_chrome(root: Tag) -> None:
    for node in list(root.find_all(string=lambda text: isinstance(text, str) and "Fact-checked by Grok" in text)):
        span = node.find_parent("span")
        if span:
            span.decompose()
    for tag in list(root.find_all(class_=lambda value: value and "ref-num-arrow" in value)):
        tag.decompose()


def _offline_page(href: str) -> tuple[str, str] | None:
    """Return the decoded article id if this link points at a Grokipedia page."""
    path = href
    for prefix in ("https://grokipedia.com/page/", "http://grokipedia.com/page/", "/page/"):
        if path.startswith(prefix):
            path = path[len(prefix):]
            break
    else:
        return None
    frag = ""
    if "#" in path:
        path, frag = path.split("#", 1)
        frag = "#" + frag
    if "?" in path:
        path = path.split("?", 1)[0]
    return unquote(path), frag


def _norm_frag(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", unquote(value).lower()).strip("-")


def _fix_anchors(root: Tag) -> None:
    by_norm = {}
    for tag in root.find_all(id=True):
        by_norm.setdefault(_norm_frag(tag["id"]), tag["id"])
    for link in root.find_all("a", href=True):
        href = link["href"]
        if "#" not in href:
            continue
        base, frag = href.split("#", 1)
        if root.find(id=frag):
            continue
        fixed = by_norm.get(_norm_frag(frag))
        if fixed:
            link["href"] = f"{base}#{fixed}" if base else f"#{fixed}"


def _keep_class(tag: Tag) -> str:
    classes = tag.get("class") or []
    if "infobox" in classes:
        return "infobox"
    if "ib-row" in classes:
        return "ib-row"
    kept = [name for name in classes if name in KEEP_CLASSES]
    return " ".join(kept)


def _clean(html: str, slug: str, image_map: dict[str, str]) -> tuple[str, str]:
    return _clean_soup(BeautifulSoup(html, "lxml"), slug, image_map)


def _clean_soup(soup: BeautifulSoup, slug: str, image_map: dict[str, str]) -> tuple[str, str]:
    title = ""
    h1 = soup.find("h1")
    if h1:
        title = h1.get_text(" ", strip=True)
    if not title:
        title = slug.replace("_", " ")

    root = soup.find("article") or soup.find("main") or soup.body
    for comment in root.find_all(string=lambda t: isinstance(t, Comment)):
        comment.extract()
    for bad_id in ("tts-player", "tts-listen-btn"):
        el = root.find(id=bad_id)
        if el:
            el.decompose()
    for tag in list(root.find_all(["script", "style", "noscript", "button", "svg", "iframe", "form", "input", "nav"])):
        tag.decompose()
    _drop_chrome(root)
    _flatten_citations(root)

    for tag in list(root.find_all(True)):
        if not isinstance(tag, Tag):
            continue
        kept = _keep_class(tag)
        new_attrs = {}
        if kept:
            new_attrs["class"] = kept
        for key in ("href", "src", "alt", "id", "colspan", "rowspan", "scope"):
            value = tag.get(key)
            if isinstance(value, str) and value:
                new_attrs[key] = value
        if "href" in new_attrs:
            offline = _offline_page(new_attrs["href"])
            if offline is not None:
                target, frag = offline
                new_attrs["href"] = article_href(target, slug) + frag
        if tag.name == "ol" and tag.find(class_="ref-row"):
            new_attrs["class"] = "references"
        if tag.name == "img" and "src" in new_attrs:
            local = image_map.get(new_attrs["src"])
            if local:
                new_attrs["src"] = local
            else:
                tag.decompose()
                continue
        tag.attrs = new_attrs

    for tag in list(root.find_all(["div", "span"])):
        if not tag.contents and not tag.get("id") and not tag.get("class"):
            tag.decompose()
    _fix_anchors(root)

    body = "".join(str(child) for child in root.contents).strip()
    return title, wrap_page_html(title, body, slug)


def _image_record(url: str, content: bytes) -> tuple[str, str, bytes]:
    name = Path(urlparse(url).path).name or "image"
    suffix = Path(name).suffix.lower()
    mime = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
    }.get(suffix, "application/octet-stream")
    return f"./assets/img/{name}", mime, content


def _download_one(client: httpx.Client, url: str) -> tuple[str, tuple[str, str, bytes] | None]:
    try:
        response = client.get(url)
        response.raise_for_status()
    except httpx.HTTPError as exc:
        print("image skip", url, exc, flush=True)
        return url, None
    return url, _image_record(url, response.content)


def _download_images(urls: list[str]) -> dict[str, tuple[str, str, bytes]]:
    targets = [url for url in urls if urlparse(url).netloc == "assets.grokipedia.com"]
    saved: dict[str, tuple[str, str, bytes]] = {}
    if not targets:
        return saved
    headers = {"User-Agent": "grokipedia2zim/0.1 (personal offline archive)"}
    with httpx.Client(headers=headers, timeout=30.0, follow_redirects=True) as client:
        if len(targets) == 1:
            results = [_download_one(client, targets[0])]
        else:
            workers = min(8, len(targets))
            with ThreadPoolExecutor(max_workers=workers) as pool:
                results = list(pool.map(lambda url: _download_one(client, url), targets))
    for url, record in results:
        if record is not None:
            saved[url] = record
    total = sum(len(blob) for _local, _mime, blob in saved.values())
    print(f"images {len(saved)}/{len(targets)} {total}", flush=True)
    return saved


def process_page(html: str, slug: str, image_dir: Path) -> tuple[str, str]:
    """Clean one live page and store its images under ``image_dir``."""
    soup = BeautifulSoup(html, "lxml")
    urls = []
    for img in soup.find_all("img"):
        src = img.get("src") or ""
        if src.startswith("https://assets.grokipedia.com/") and src not in urls:
            urls.append(src)
    downloaded = _download_images(urls)
    image_dir = Path(image_dir)
    image_dir.mkdir(parents=True, exist_ok=True)
    image_map = {}
    for url, (local, _mime, blob) in downloaded.items():
        dest = image_dir / local.rsplit("/", 1)[-1]
        if not dest.exists():
            dest.write_bytes(blob)
        image_map[url] = local
    return _clean_soup(soup, slug, image_map)


def main() -> None:
    headers = {"User-Agent": "grokipedia2zim/0.1 (personal offline archive)"}
    pages: list[tuple[str, str]] = []
    with httpx.Client(headers=headers, timeout=40.0, follow_redirects=True) as client:
        for slug in PAGES:
            response = client.get(f"https://grokipedia.com/page/{slug}")
            response.raise_for_status()
            pages.append((slug, response.text))
            print("fetched", slug, len(response.text))

    image_urls: list[str] = []
    for _, html in pages:
        soup = BeautifulSoup(html, "lxml")
        for img in soup.find_all("img"):
            src = img.get("src") or ""
            if src.startswith("https://assets.grokipedia.com/") and src not in image_urls:
                image_urls.append(src)
    print("images to fetch", len(image_urls))
    downloaded = _download_images(image_urls)
    image_map = {url: local for url, (local, _mime, _blob) in downloaded.items()}

    articles = []
    for slug, html in pages:
        title, wrapped = _clean(html, slug, image_map)
        articles.append((slug, title, wrapped))
        print(
            "cleaned",
            slug,
            "infobox",
            "infobox" in wrapped,
            "imgs",
            wrapped.count("<img"),
            "bold",
            "font-bold" in wrapped,
        )

    out = ROOT / "output" / "grokipedia_rich_test.zim"

    def _iter():
        yield from articles

    # Build with the normal writer, then add images by a second pass is awkward.
    # _write_zim only packs articles. Add images by wrapping Creator here instead
    # when there are binaries. Use _write_zim for the HTML, then... images must
    # be inside the same file. So call Creator directly.
    from datetime import date

    from libzim.writer import Creator

    creator = Creator(str(out))
    creator.config_nbworkers(4)
    creator.config_indexing(False, "eng")
    css = STYLESHEET + "\n" + EXTRA_CSS
    with creator:
        creator.set_mainpath("Paris")
        creator.add_metadata("Title", "Grokipedia rich sample")
        creator.add_metadata(
            "Description",
            "Three-page sample keeping infoboxes, emphasis, tables, and images.",
        )
        creator.add_metadata("Language", "eng")
        creator.add_metadata("Date", date.today().isoformat())
        creator.add_metadata("Name", "grokipedia_rich_test")
        creator.add_item(
            _StaticItem("assets/style.css", "", css, "text/css", False)
        )
        seen = set()
        for url, (local, mime, blob) in downloaded.items():
            path = local.removeprefix("./")
            if path in seen:
                continue
            seen.add(path)
            creator.add_item(_StaticItem(path, "", blob, mime, False))
        for slug, title, html in articles:
            creator.add_item(_StaticItem(slug, title, html, "text/html", True))
        links = "\n".join(
            f'<li><a href="{html_lib.escape(article_href(slug))}">{html_lib.escape(title)}</a></li>'
            for slug, title, _ in articles
        )
        index = wrap_page_html(
            "Grokipedia rich sample",
            f"<h1>Rich sample</h1><ul>\n{links}\n</ul>",
            "index.html",
        )
        creator.add_item(_StaticItem("index.html", "Sample", index, "text/html", True))
    print("wrote", out, "images", len(seen))


if __name__ == "__main__":
    main()
