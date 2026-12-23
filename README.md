# grokipedia2zim

Build an offline Grokipedia archive as a Kiwix `.zim` file, so a Project NOMAD library can carry Grokipedia the same way it already carries Wikipedia.

This repository is the toolkit only. It does not include Grokipedia articles, images, or finished archives.

## What it does

Wikipedia already has official offline ZIM files. Grokipedia does not ship one. This toolkit:

1. Reads Grokipedia's public sitemaps into a local queue.
2. Fetches article pages politely, and can resume after a stop.
3. Cleans each page into offline HTML, keeping infoboxes, tables, and images when the article has them.
4. Packs the saved articles into a Kiwix ZIM with a homepage, title search, and full-text search.

The ZIM is meant to be copied onto a Project NOMAD machine and opened in the Information Library, with no network required after the archive is built.

## Before you use it

Grokipedia is not a public-domain dump. Its articles belong to their rights holders, and the site's own terms apply.

- Grokipedia content is designated as Material under the [SpaceXSI Community License Agreement](https://huggingface.co/xai-org/grok-2/blob/main/LICENSE).
- Some Grokipedia articles are also under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
- The current service terms are the [SpaceXSI Terms of Service](https://spacexsi.com/legal/terms-of-service).
- This repository contains code only. Do not treat a ZIM you build as something you may freely republish. Check the licenses above, and the license printed on each article, before you share an archive.
- Keep the fetcher polite. It requests public article pages, backs off on errors, and can be stopped and resumed.

You are responsible for using the tool and any archive you build in line with those terms and the law.

## Install

Python 3.12 or newer, and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/proto-joe/grokipedia2zim.git
cd grokipedia2zim
uv sync
```

## Build an archive

Sync the sitemap, fetch a small test batch, then build.

```bash
uv run grokipedia2zim sync-urls
uv run grokipedia2zim fetch --limit 200 --rate 2.0
uv run grokipedia2zim status
uv run grokipedia2zim build --limit 200 --output output/grokipedia_test.zim
```

For a full archive, run the fetch without `--limit`. `Ctrl+C` is safe. Progress stays in the local database, and the next `fetch` continues where it stopped.

```bash
uv run grokipedia2zim fetch --rate 3.0 --concurrency 4
uv run grokipedia2zim build --output output/grokipedia_en.zim --workers 8
```

`build` reads articles already saved on disk. It does not fetch again. The ZIM keeps article blobs uncompressed so Project NOMAD's Kiwix can open pages throughout a large archive. The homepage is a landing page with a featured article, widely read articles, and category links.

Useful flags:

| Command | Flag | Purpose |
| --- | --- | --- |
| `fetch` | `--limit` | Stop after N articles |
| `fetch` | `--rate` | Starting requests per second |
| `fetch` | `--retry-errors` | Retry URLs that failed earlier |
| `build` | `--limit` | Pack only the first N saved articles |
| `build` | `--no-index` | Skip the full-text index for a quicker test build |
| `status` | | Show queue counts and storage use |

## Load it on Project NOMAD

Copy the `.zim` into NOMAD's ZIM folder. On a default install that folder is `/opt/project-nomad/storage/zim/`. If storage was moved, use the `zim` folder under the storage root shown in NOMAD.

Then open the NOMAD Content Manager and use **Rescan Library**. The Information Library should list Grokipedia.

If you replace a ZIM that Kiwix already has open, rescan and then restart the Information Library so Kiwix opens the new file. A browser can also keep an old homepage until the archive ID changes or the page is hard-refreshed.

The same file also opens in desktop [Kiwix](https://kiwix.org/).

## Sitemap URLs with raw `%`, `?`, or `/`

Some sitemap entries leave those characters unescaped. A raw `%` returns HTTP 400. A raw `?` or `/` returns HTTP 404 even when the article exists. The fetcher encodes those characters before each request, and it does not encode a URL that is already escaped. Details are in [docs/sitemap-unescaped-percent.md](docs/sitemap-unescaped-percent.md).

## Code license

The toolkit source is under the [MIT License](LICENSE). That license covers this code only. It does not relicense Grokipedia articles, images, or any ZIM built from them.

## Credits

This project exists so people running Project NOMAD can keep an encyclopedia offline, in the same library that already holds Wikipedia ZIMs. The articles, the model that wrote them, and the offline server are other people's work. Please use the links below and follow the licenses.

- [Project NOMAD](https://www.projectnomad.us/) is the offline knowledge server this archive is built for. Source and install notes are on [GitHub](https://github.com/Crosstalk-Solutions/project-nomad). NOMAD is open source under Apache 2.0. Thank you to Crosstalk Solutions and the NOMAD contributors for the Information Library, the ZIM folder, and Rescan Library.
- [Grokipedia](https://grokipedia.com/) is the encyclopedia this toolkit archives. The articles are written and fact-checked by Grok, and readers can propose edits. Please read Grokipedia on its own site, and respect the license on each article.
- [SpaceXAI](https://spacexsi.com/) builds and operates Grok and Grokipedia. Grokipedia content is under the [SpaceXSI Community License Agreement](https://huggingface.co/xai-org/grok-2/blob/main/LICENSE), and some articles are also under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The service terms are at [spacexsi.com/legal/terms-of-service](https://spacexsi.com/legal/terms-of-service).
- [Kiwix](https://kiwix.org/) is the reader that opens the ZIM, on NOMAD and on its own. The public ZIM library is [library.kiwix.org](https://library.kiwix.org/).
- [Wikipedia](https://www.wikipedia.org/) is the offline encyclopedia NOMAD already ships, and the model for keeping a large reference work readable without a network. Wikipedia text is available under [CC BY-SA](https://creativecommons.org/licenses/by-sa/4.0/).
- [Grok](https://grok.com/) helped write and revise this toolkit. The archive itself is Grokipedia's work, not a substitute for the live site.

If you distribute a ZIM built with this tool, keep the article attributions, include the SpaceXSI Community License notice required by that agreement, and follow CC BY-SA wherever an article uses it.
