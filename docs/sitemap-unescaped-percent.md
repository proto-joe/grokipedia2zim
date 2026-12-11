# Grokipedia sitemap: reserved characters left raw in article URLs

Note for this repo, and the report to send to xAI.
This repository still contains code only. No article HTML is included here.

## What is wrong

Public sitemap files under `https://assets.grokipedia.com/sitemap/sitemap-index.xml` put characters in `<loc>` that are not safe to leave raw in a URL. There is no site-wide technical feedback form for this. Article "Suggest edit" does not apply to sitemap URLs.

Three characters showed up in the December 2026 sitemap:

- A raw `%` is not a valid escape. The origin returns **HTTP 400**. Encoding it as `%25` returns **HTTP 200**.
- A raw `?` is read as the start of a query string, and everything after it is dropped. The origin returns **HTTP 404** for an article that exists. Encoding it as `%3F` returns **HTTP 200**.
- A raw `/` is read as another path segment. The origin returns **HTTP 404**. Encoding it as `%2F` returns **HTTP 200**.

Examples:

- Broken: `https://grokipedia.com/page/99%_Invisible` returns HTTP 400
- Working: `https://grokipedia.com/page/99%25_Invisible` returns HTTP 200
- Broken: `https://grokipedia.com/page/(How_Much_Is)_That_Doggie_in_the_Window?` returns HTTP 404
- Working: `https://grokipedia.com/page/(How_Much_Is)_That_Doggie_in_the_Window%3F` returns HTTP 200
- Broken: `https://grokipedia.com/page/0_to_100_/_The_Catch_Up` returns HTTP 404
- Working: `https://grokipedia.com/page/0_to_100_%2F_The_Catch_Up` returns HTTP 200
- Broken: `https://grokipedia.com/page//dev/random` returns HTTP 404
- Working: `https://grokipedia.com/page/%2Fdev%2Frandom` returns HTTP 200

## What this toolkit does

`article_request_url()` in `src/grokipedia2zim/fetcher.py` takes the raw title from the sitemap `<loc>` and percent-encodes `%`, `?`, `#`, and `/` before the request. Parentheses, apostrophes, commas, and ampersands are left as written, because Grokipedia serves those literally. The raw sitemap `<loc>` stays in `state.db`.

This was fixed and tested on 10 December 2026. The code comment on `article_request_url()` records that. The counts below are the test.

## Percent-sign pages

34 slugs contained a literal `%`. After encoding `%` as `%25`:

- 32 fetched successfully
- 2 still return HTTP 404 with the encoded URL, so those sitemap entries do not currently resolve

Fetched:

- `%_Arabica`
- `1%Club`
- `1%_(South_Park)`
- `1%_(film)`
- `1%_rule`
- `100%_(Sonic_Youth_song)`
- `100%_(band)`
- `100%_Colombian`
- `100%_Fun`
- `100%_Ginuwine`
- `100%_Kadhal`
- `100%_Love_(2011_film)`
- `100%_Love_(2012_film)`
- `100%_Pure_Love`
- `100%_Wolf`
- `100%_renewable_energy`
- `107%_rule`
- `3%`
- `50%_Off`
- `99%_Invisible`
- `99.9%`
- `Alcohol_120%`
- `Asuka_120%`
- `Cotton_100%`
- `List_of_3%_episodes`
- `List_of_films_with_a_0%_rating_on_Rotten_Tomatoes`
- `List_of_films_with_a_100%_rating_on_Rotten_Tomatoes`
- `Something_About_1%`
- `Something_About_1%_(2016_TV_series)`
- `Strawberry_100%`
- `The_1%_Club`
- `Top_1%_of_earners`

Still HTTP 404 after encoding:

- `99_and_44/100%_Dead`
- `Who_the_$&%_Is_Jackson_Pollock`

## Question marks and slashes

These were stored as not-found, not as errors, because the origin returned HTTP 404 for the unencoded sitemap URL. A normal URL parser also cut the slug at `?`, so the saved name was only the text before the question mark.

2,337 not-found rows whose raw sitemap title contained `?`, `/`, `#`, or `%` were requested again with the encoding above. 2,239 fetched. 98 still return HTTP 404 with the encoded URL, including `"Ain't_I_right?"_colloquial_expression` and some slash titles that also contain an en dash.

## Separate from this bug

The first full fetch also recorded 1,176 HTTP 525 responses and 8 read timeouts, none of them on these titles. A single retry on 10 December 2026 saved all 1,184 of those pages. They were transient and are not part of this sitemap report.

## Remaining not-found audit

On 10 December 2026 the remaining 45,446 not-found sitemap titles were checked for another encoding miss.

- 38,578 are all-digit ids such as `07040003`. Sampled pages return HTTP 404.
- 933 end in `_(book)`. Sampled pages return HTTP 404.
- Titles that still contain `?`, `/`, `%2f`, or non-ASCII characters were requested again with the current encoder and with a stricter encoding. They still return HTTP 404, including `99_and_44/100%_Dead` and `Why_Does_E=mc²?`.
- One backslash title, `TBWA\Chiat\Day`, is a real article when `\` is encoded as `%5C`. The fetcher already does that. It is saved.
- Eight ordinary `2021_` / `2022_` titles and `Fine_Young_Cannibals_(album)` also exist and are saved. They are not an encoding bug. The sitemap URL was already plain, and the page was missing or returned 404 during the original fetch.

After that pass: 5,811,689 fetched, 45,436 not-found, 0 errors.
