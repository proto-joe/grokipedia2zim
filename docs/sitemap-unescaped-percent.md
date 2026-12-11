# Grokipedia sitemap: literal percent signs in article URLs

Note for this repo, and the report to send to xAI.
This repository still contains code only. No article HTML is included here.

## What is wrong

Public sitemap files under `https://assets.grokipedia.com/sitemap/sitemap-index.xml` list some article URLs with a raw `%` character in `<loc>`. That is not a valid URL. Requesting the sitemap string returns **HTTP 400**. The same article returns **HTTP 200** when the percent sign is encoded as `%25`.

Example:

- Sitemap / broken: `https://grokipedia.com/page/99%_Invisible` returns HTTP 400
- Working: `https://grokipedia.com/page/99%25_Invisible` returns HTTP 200

There is no site-wide technical feedback form for this. Article "Suggest edit" does not apply to sitemap URLs.

## What this toolkit does

`article_request_url()` in `src/grokipedia2zim/fetcher.py` keeps the decoded slug from the sitemap and percent-encodes it before the request (`%` becomes `%25`). `/`, `()`, `$`, and `&` are left as-is, which matches URLs Grokipedia actually serves. Future `sync-urls` and `fetch` runs apply this automatically. The raw sitemap `<loc>` stays in `state.db` so the bad URL is still visible.

## Pages affected in the December 2026 sitemap

34 slugs contained a literal `%`. After the encoding fix, on 10 December 2026:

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

Still HTTP 404 after encoding (not the percent-sign bug):

- `99_and_44/100%_Dead`
- `Who_the_$&%_Is_Jackson_Pollock`

## Question marks and slashes in the same sitemap URLs

`<loc>` values also leave `?` and `/` raw inside the article title. Those are not query strings or extra path segments. Requesting them raw returns HTTP 404. Encoding them returns HTTP 200.

- `https://grokipedia.com/page/(How_Much_Is)_That_Doggie_in_the_Window?` returns HTTP 404
- `https://grokipedia.com/page/(How_Much_Is)_That_Doggie_in_the_Window%3F` returns HTTP 200
- `https://grokipedia.com/page/0_to_100_/_The_Catch_Up` returns HTTP 404
- `https://grokipedia.com/page/0_to_100_%2F_The_Catch_Up` returns HTTP 200
- `https://grokipedia.com/page//dev/random` returns HTTP 404
- `https://grokipedia.com/page/%2Fdev%2Frandom` returns HTTP 200

Parsing the sitemap loc with a normal URL parser also drops everything after `?`, so the stored slug was only the text before the question mark. The fetcher now takes the raw title from the sitemap loc and percent-encodes `%`, `?`, `#`, and `/`.

On 10 December 2026, 2,337 not-found rows whose raw sitemap title contained `?`, `/`, `#`, or `%` were requested again with that encoding. 2,239 fetched. 98 still return HTTP 404 with the encoded URL, including `"Ain't_I_right?"_colloquial_expression` and some slash titles that also contain an en dash.

## Separate from this bug

The first full fetch also recorded 1,176 HTTP 525 responses and 8 read timeouts, none of them on percent-sign titles. A single retry on 10 December 2026 saved all 1,184 of those pages. They were transient and are not part of the sitemap report.
