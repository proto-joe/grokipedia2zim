# grokipedia2zim

A self-hosted toolkit for building offline [Kiwix](https://kiwix.org/) / [Project NOMAD](https://github.com/Crosstalk-Solutions/project-nomad) `.zim` archives from Grokipedia articles.

## Important Legal & Terms of Service Notice

> **Read this before using this tool.**
>
> Unlike Wikipedia — which is openly licensed under CC BY-SA and publishes official database dumps for public mirroring — **Grokipedia is governed by xAI's Terms of Service**, which restrict automated scraping, bulk extraction, and redistribution of content.
>
> - **This repository contains code only.** No Grokipedia content, dumps, or `.zim` files are hosted or distributed here.
> - **Do not redistribute or publicly share** any `.zim` archives you generate with this tool.
> - **Respect rate limits and `robots.txt`.** The built-in fetcher only requests public `/page/` URLs (never `/api/`), defaults to polite request rates, and automatically backs off on `429`/`5xx` responses.
> - You are solely responsible for ensuring your use complies with applicable laws and xAI's Terms of Service.

## Features

- **Resumable URL queue (`sync-urls`)**: Indexes Grokipedia's public XML sitemaps into a local SQLite database.
- **Slow & steady fetcher (`fetch`)**: Polite, rate-limited async fetcher with exponential backoff, automatic resume, and compact Zstandard-compressed local storage.
- **Kiwix ZIM builder (`build`)**: Streams your local archive into a clean, self-contained `.zim` file using `python-libzim` with:
  - Clean offline HTML/CSS (light & dark mode)
  - Working internal article links
  - Title autocomplete & Xapian full-text search index
  - Multi-threaded compression & indexing
- **NDJSON converter (`build-from-ndjson`)**: Also supports converting an existing `grokipedia_scrape.ndjson` file directly into a `.zim` without any network requests.
- **Live progress dashboard (`status`)**: Check counts, errors, and storage size anytime.

## Installation

Requires Python 3.12+ and [uv](https://docs.astral.sh/uv/):

```bash
git clone https://github.com/<your-username>/grokipedia2zim.git
cd grokipedia2zim
uv sync
```

## Quick Start

### 1. Sync the sitemap URL list
```bash
uv run grokipedia2zim sync-urls
```

### 2. Fetch articles (slow & steady, fully resumable)
Start with a small test batch (e.g. 200 articles) to verify everything end-to-end:
```bash
uv run grokipedia2zim fetch --limit 200 --rate 2.0
```
For long unattended runs (e.g. inside `tmux` or `systemd`), omit `--limit` and tune `--rate` politely:
```bash
uv run grokipedia2zim fetch --rate 3.0 --concurrency 4
```
You can press `Ctrl+C` at any time — progress is saved continuously to SQLite and resumes cleanly.

### 3. Check progress
```bash
uv run grokipedia2zim status
```

### 4. Build a Kiwix `.zim` file
You can build a `.zim` at any time (even while testing on a partial subset):
```bash
uv run grokipedia2zim build --output output/grokipedia_en_nopic.zim --workers 8
```

### 5. Load into Kiwix or Project NOMAD
Drop the generated `.zim` file into your Kiwix library folder (or Project NOMAD's `/opt/project-nomad/storage/zim/` directory and recreate the `nomad_kiwix_server` container).

### Alternative: Convert an existing NDJSON dump
If you already have a local `grokipedia_scrape.ndjson` file (e.g. from an academic dataset):
```bash
uv run grokipedia2zim build-from-ndjson /path/to/grokipedia_scrape.ndjson --output output/grokipedia_v0.1.zim
```

## Known issue: unescaped percent signs in sitemaps

Grokipedia sitemap loc values sometimes contain a raw percent sign, question mark, or slash in the article title. A raw `%` returns HTTP 400. A raw `?` or `/` is read as a query string or extra path segment and returns HTTP 404, even when the article exists (`Window?` needs `Window%3F`, and `0_to_100_/_The_Catch_Up` needs `%2F`). The fetcher encodes those characters before each request. The affected titles and the note to send xAI are in docs/sitemap-unescaped-percent.md.

## License

MIT — applies to this toolkit's source code only.
