"""Extract and sanitize Grokipedia HTML into clean, lightweight offline HTML."""

from __future__ import annotations

import html as html_lib
import re
from urllib.parse import unquote

from .zimurl import article_href, stylesheet_href

from bs4 import BeautifulSoup, Comment, Tag

STYLESHEET = """
:root {
  --bg: #ffffff;
  --fg: #1a1a1a;
  --muted: #595959;
  --border: #e2e2e2;
  --link: #0b57d0;
  --link-visited: #5e35b1;
  --surface: #f7f7f8;
  --code-bg: #f1f3f5;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #121212;
    --fg: #e8e8e8;
    --muted: #9e9e9e;
    --border: #2c2c2c;
    --link: #7ab3ff;
    --link-visited: #b39ddb;
    --surface: #1c1c1e;
    --code-bg: #232326;
  }
}
* { box-sizing: border-box; }
body {
  margin: 0;
  padding: 1.5rem 1.25rem 4rem;
  background: var(--bg);
  color: var(--fg);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Georgia, serif;
  line-height: 1.68;
  font-size: 16px;
}
main {
  max-width: 820px;
  margin: 0 auto;
}
h1, h2, h3, h4, h5, h6 {
  line-height: 1.25;
  font-weight: 600;
  margin-top: 1.8em;
  margin-bottom: 0.6em;
}
h1 {
  font-size: 2rem;
  margin-top: 0;
  padding-bottom: 0.45rem;
  border-bottom: 1px solid var(--border);
}
h2 {
  font-size: 1.45rem;
  padding-bottom: 0.25rem;
  border-bottom: 1px solid var(--border);
}
h3 { font-size: 1.18rem; }
p { margin: 0.85em 0; }
a { color: var(--link); text-decoration: none; }
a:hover { text-decoration: underline; }
a:visited { color: var(--link-visited); }
ul, ol { padding-left: 1.5rem; margin: 0.8em 0; }
li { margin: 0.35em 0; }
blockquote {
  margin: 1rem 0;
  padding: 0.5rem 1rem;
  border-left: 3px solid var(--border);
  background: var(--surface);
  color: var(--muted);
}
pre, code {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  background: var(--code-bg);
  border-radius: 4px;
}
code { padding: 0.12em 0.35em; font-size: 0.9em; }
pre { padding: 0.9rem 1rem; overflow-x: auto; }
pre code { padding: 0; background: none; }
table {
  width: 100%;
  border-collapse: collapse;
  margin: 1.2rem 0;
  font-size: 0.94rem;
  display: block;
  overflow-x: auto;
}
th, td {
  border: 1px solid var(--border);
  padding: 0.5rem 0.65rem;
  text-align: left;
  vertical-align: top;
}
th { background: var(--surface); font-weight: 600; }
sup { font-size: 0.75em; line-height: 0; }
.references {
  margin-top: 2.5rem;
  padding-top: 1rem;
  border-top: 1px solid var(--border);
  font-size: 0.88rem;
  color: var(--muted);
}
.references ol { padding-left: 1.6rem; }
.references li { margin: 0.45rem 0; word-break: break-word; }
.footer-note {
  margin-top: 3rem;
  padding-top: 0.75rem;
  border-top: 1px solid var(--border);
  font-size: 0.8rem;
  color: var(--muted);
}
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
""".strip()

_REMOVE_TAGS = {"script", "style", "noscript", "button", "svg", "iframe", "form", "input", "nav"}
_KEEP_ATTRS = {"href", "id", "colspan", "rowspan", "scope", "title", "alt"}


def _rewrite_href(href: str, source_slug: str) -> str:
    if href.startswith("/page/"):
        slug = unquote(href[len("/page/"):])
        frag = ""
        if "#" in slug:
            slug, frag = slug.split("#", 1)
            frag = "#" + frag
        return article_href(slug, source_slug) + frag
    return href


def extract_clean_article(raw_html: str, fallback_slug: str) -> tuple[str, str]:
    """Parse raw Grokipedia page HTML and return `(title, clean_body_html)`.

    Strips interactive UI widgets (TTS player, buttons, SVGs, scripts),
    strips Tailwind utility classes/inline styles, and rewrites `/page/<slug>`
    links into relative ZIM paths.
    """
    soup = BeautifulSoup(raw_html, "lxml")

    # Extract human-readable title
    title = ""
    h1 = soup.find("h1")
    if h1:
        title = h1.get_text(" ", strip=True)
    if not title:
        title_tag = soup.find("title")
        if title_tag:
            title = re.sub(r"\s*[—–-]\s*Grokipedia\s*$", "", title_tag.get_text(strip=True))
    if not title:
        title = fallback_slug.replace("_", " ")

    article = soup.find("article") or soup.find("main") or soup.body
    if article is None:
        return title, f"<h1>{html_lib.escape(title)}</h1><p>No content extracted.</p>"

    # Remove comments
    for comment in article.find_all(string=lambda t: isinstance(t, Comment)):
        comment.extract()

    # Remove unwanted interactive/UI elements by id or tag
    for bad_id in ("tts-player", "tts-listen-btn"):
        el = article.find(id=bad_id)
        if el:
            el.decompose()

    for tag in list(article.find_all(_REMOVE_TAGS)):
        tag.decompose()

    # Remove images in nopic mode (avoids broken external image requests offline)
    for img in list(article.find_all("img")):
        img.decompose()

    # Clean attributes & rewrite internal links
    for tag in list(article.find_all(True)):
        if not isinstance(tag, Tag):
            continue
        # Mark references section semantically before stripping classes
        classes = tag.get("class") or []
        is_ref_section = tag.name == "section" and any("ref" in c for c in classes)

        new_attrs: dict[str, str] = {}
        for k, v in list(tag.attrs.items()):
            if k in _KEEP_ATTRS:
                if k == "href" and isinstance(v, str):
                    new_attrs["href"] = _rewrite_href(v, fallback_slug)
                elif isinstance(v, str):
                    new_attrs[k] = v
        if is_ref_section:
            new_attrs["class"] = "references"
        tag.attrs = new_attrs

    # Remove empty divs/spans left over after stripping buttons/SVGs
    for tag in list(article.find_all(["div", "span"])):
        if not tag.contents and not tag.get("id"):
            tag.decompose()

    # Serialize inner HTML of <article>
    inner = "".join(str(child) for child in article.contents).strip()
    return title, inner


def wrap_page_html(title: str, body_html: str, source_slug: str = "") -> str:
    """Wrap clean body HTML in a full offline HTML5 document."""
    escaped_title = html_lib.escape(title)
    css = stylesheet_href(source_slug)
    return (
        "<!DOCTYPE html>\n"
        "<html lang=\"en\">\n"
        "<head>\n"
        "  <meta charset=\"utf-8\">\n"
        "  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
        f"  <title>{escaped_title}</title>\n"
        f"  <link rel=\"stylesheet\" href=\"{css}\">\n"
        "</head>\n"
        "<body>\n"
        "<main>\n"
        f"{body_html}\n"
        "<div class=\"footer-note\">Offline snapshot built with grokipedia2zim.</div>\n"
        "</main>\n"
        "</body>\n"
        "</html>\n"
    )
