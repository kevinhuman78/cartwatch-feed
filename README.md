# cartwatch-feed

The weekly-ad feed the [Cartwatch](https://github.com/kevinhuman78) Android app reads. One
Publix store for now: **1418, University Commons, Knoxville, TN**.

`feed/` holds three files, replaced together once a day when the ad or coupons change:

| File | What it is |
|---|---|
| `provenance.json` | chain, store, fetch time (UTC) and the ad's validity dates; `validTo` is the last day, inclusive |
| `publix-1418-weeklyad.json` | the weekly ad, trimmed to the fields the app's adapter reads, in the endpoint's own `{"Savings": [...]}` shape |
| `publix-1418-coupons.json` | the digital coupons, trimmed the same way |

The app reads them from
`https://raw.githubusercontent.com/kevinhuman78/cartwatch-feed/main/feed/`. It parses a
download through its real adapter before saving it, so a broken file here cannot replace a
good copy on a phone; the app keeps showing what it had, labelled with its dates.

## How it is made

`.github/workflows/refresh.yml` runs `tools/fetch-publix-weekly-ad.sh 1418` daily. The script
calls the same JSON endpoint publix.com's own weekly-ad page uses, with a user agent that
names this repository, then trims the payload and writes the dates. It never logs in and
never touches anything personal.

## Not affiliated with Publix

This is an unofficial, best-effort copy of Publix's published weekly ad for one household's
use. Prices, dates and coupons are Publix's and can change; the store's own ad and shelf
prices are what count. If Publix asks for this feed to come down, it comes down.

## Privacy

The Cartwatch app's privacy policy: [PRIVACY.md](PRIVACY.md).
