# cartwatch-feed

The weekly-ad feed the [Cartwatch](https://github.com/kevinhuman78) Android app reads. Four
chains: **Publix 1418, University Commons, Knoxville, TN**, and the Knoxville weekly ads of
**Food City**, **Kroger** and **Aldi** (zip 37919; each prices one ad for its Knoxville stores).

Each chain has three files in `feed/`, replaced together once a day when that ad changes.

Publix:

| File | What it is |
|---|---|
| `provenance.json` | chain, store, fetch time (UTC) and the ad's validity dates; `validTo` is the last day, inclusive |
| `publix-1418-weeklyad.json` | the weekly ad, trimmed to the fields the app's adapter reads, in the endpoint's own `{"Savings": [...]}` shape |
| `publix-1418-coupons.json` | the digital coupons, trimmed the same way |

Food City, Kroger and Aldi (`foodcity-`, `kroger-` and `aldi-37919-*`), all the same shape:

| File | What it is |
|---|---|
| `foodcity-37919-provenance.json` | same fields as Publix's `provenance.json` |
| `foodcity-37919-weeklyad.json` | `{"flyerId": ..., "items": [...]}`: each ad line's name, brand, sizes, price and the ad's own wording ("FINAL PRICE", "With Card", "Buy 4 SAVE MORE"), with the dates that line runs |
| `foodcity-37919-coupons.json` | an empty list: Food City's digital coupons are not in this feed, and the app says so |

The app reads them from
`https://raw.githubusercontent.com/kevinhuman78/cartwatch-feed/main/feed/`. It parses a
download through its real adapter before saving it, so a broken file here cannot replace a
good copy on a phone; the app keeps showing what it had, labelled with its dates.

## How it is made

`.github/workflows/refresh.yml` runs both scripts daily; one chain failing does not stop the
other from publishing.

- `tools/fetch-publix-weekly-ad.sh 1418` calls the same JSON endpoint publix.com's own
  weekly-ad page uses.
- `tools/fetch-flipp-weekly-ad.py <merchant> 37919 <prefix> <chain>` reads Food City's,
  Kroger's and Aldi's ads from Flipp, the service that draws those chains' own weekly-ad pages,
  one request per ad line, paced.

Both send a user agent that names this repository, trim the payload and write the dates. They
never log in and never touch anything personal.

## Not affiliated with Publix, Food City, Kroger, Aldi or Flipp

This is an unofficial, best-effort copy of published weekly ads for one household's use.
Prices, dates and coupons belong to the stores and can change; the store's own ad and shelf
prices are what count. If a store or Flipp asks for its part of this feed to come down, it
comes down.

## Privacy

The Cartwatch app's privacy policy: [PRIVACY.md](PRIVACY.md).
