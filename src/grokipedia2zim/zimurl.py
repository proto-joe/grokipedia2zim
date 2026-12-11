"""Article paths and hrefs, matching mwoffliner / Wikipedia ZIMs.

The ZIM entry path is the article id itself (``Earth``, ``C++``, ``/dev/null``).
Libzim puts front articles in namespace A, so Kiwix serves them at ``/A/<id>``.
The path is not percent-encoded. Links in HTML use ``encodeURIComponent``,
except ``/`` stays a slash so it remains part of the id. A leading ``/`` is
written ``.//...`` so the browser treats it as a relative link.
"""

from __future__ import annotations

from urllib.parse import quote

# Characters encodeURIComponent leaves untouched.
_URI_COMPONENT_SAFE = "-_.!~*'()"


def article_path(slug: str) -> str:
    """Path stored in the ZIM. Not prefixed with ``A/`` and not percent-encoded."""
    return slug


def article_href(target: str, source: str | None = None) -> str:
    """Href from ``source`` to ``target``, using the mwoffliner rules."""
    ident = f"./{target}" if target.startswith("/") else target
    encoded = quote(ident, safe=_URI_COMPONENT_SAFE).replace("%2F", "/")
    if source:
        encoded = "../" * source.count("/") + encoded
    return encoded


def stylesheet_href(source: str) -> str:
    """CSS link from an article whose browser URL is ``/A/<source>``."""
    return "../" * source.count("/") + "./assets/style.css"
