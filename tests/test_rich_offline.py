"""Offline checks for the rich cleaner. No network."""
from grokipedia2zim.rich_sample import _clean

PAGE = """
<html><body><article>
<header><h1 id="Earth">Earth</h1>
<div><span>Fact-checked by Grok <span>· <time>today</time></span></span></div>
</header>
<p>See <a href="/page/Hubble%27s_law">Hubble</a>
and <a href="https://grokipedia.com/page/Disney%2B">Disney</a>
and <a href="https://grokipedia.com/page/China%E2%80%93United_States_relations#foreign-direct-investment-and-dollar-hegemony">China</a>.</p>
<p>Cite<sup class="x"><a href="#ref-1"><sup class="x"><a href="#ref-1">[1]</a></sup></a></sup></p>
<p><a href="#Selected_Scientific_Publications">pubs</a></p>
<h3 id="selected-scientific-publications">Selected Scientific Publications</h3>
<img src="https://assets.grokipedia.com/wiki/images/abc.jpg" alt="A photo">
<img src="https://example.com/skip.jpg" alt="">
</article></body></html>
"""


def main() -> None:
    image_map = {"https://assets.grokipedia.com/wiki/images/abc.jpg": "./assets/img/abc.jpg"}
    _title, html = _clean(PAGE, "Earth", image_map)
    checks = [
        ("no double apostrophe", "%2527" not in html),
        ("hubble apostrophe kept", 'href="Hubble\'s_law"' in html),
        ("disney plus offline", 'href="Disney%2B"' in html),
        ("no absolute grokipedia", "grokipedia.com/page/" not in html),
        ("en dash kept in link", "China%E2%80%93United_States_relations#foreign-direct-investment-and-dollar-hegemony" in html),
        ("citation flattened", "</sup></a></sup>" not in html and 'href="#ref-1"' in html),
        ("chrome gone", "Fact-checked by Grok" not in html),
        ("anchor rewritten", 'href="#selected-scientific-publications"' in html),
        ("image rewritten", 'src="./assets/img/abc.jpg"' in html),
        ("foreign image dropped", "example.com" not in html),
    ]
    failed = [name for name, ok in checks if not ok]
    for name, ok in checks:
        print(("OK " if ok else "FAIL ") + name)
    if failed:
        print(html)
        raise SystemExit(1)
    print("offline checks passed", len(checks))


if __name__ == "__main__":
    main()
