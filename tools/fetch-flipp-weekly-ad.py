#!/usr/bin/env python3
"""Fetch one chain's Knoxville weekly ad from Flipp and write it, trimmed, into feed/.

    tools/fetch-flipp-weekly-ad.py <merchant> <postalCode> <filePrefix> <chainKey> [storeName]
    tools/fetch-flipp-weekly-ad.py FoodCity 37919 foodcity food_city "Knoxville stores"
    tools/fetch-flipp-weekly-ad.py Kroger   37919 kroger   kroger    "Knoxville stores"
    tools/fetch-flipp-weekly-ad.py ALDI     37919 aldi     aldi      "Knoxville stores"

Food City's, Kroger's and Aldi's own weekly-ad pages are drawn by Flipp, and Flipp publishes
the same ads as JSON:

  1. backflipp.wishabi.com/flipp/data?postal_code=...  lists the flyers for a zip code;
  2. backflipp.wishabi.com/flipp/flyers/<id>           lists the flyer's items;
  3. backflipp.wishabi.com/flipp/items/<id>            has each item's ad wording
                                                        ("FINAL PRICE", "With Card", "Buy 4 SAVE MORE").

Step 3 is one request per item (75 to 225 a week per chain), paced at four a second.
The ad is the one Flipp shows for the zip code, so the feed is keyed by zip, not store.

Writes <prefix>-<zip>-provenance.json, -weeklyad.json and -coupons.json. Digital coupons are
not in Flipp's feed, so the coupons file is an honest empty list with a note; the app says the
coupons are not included rather than showing zero.

Runs daily from .github/workflows/refresh.yml. The Android app never calls Flipp or the stores.
"""
import datetime
import json
import os
import sys
import time
import urllib.parse
import urllib.request

if len(sys.argv) < 5:
    raise SystemExit(__doc__)
MERCHANT_NAME, POSTAL, PREFIX, CHAIN_KEY = sys.argv[1:5]
STORE_NAME = sys.argv[5] if len(sys.argv) > 5 else "Knoxville stores"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.environ.get("OUT_DIR", os.path.join(ROOT, "feed"))
UA = "Cartwatch/0.1 (weekly ad snapshot; +https://github.com/kevinhuman78/cartwatch-feed)"
API = "https://backflipp.wishabi.com/flipp"
MERCHANT = MERCHANT_NAME.replace(" ", "").lower()  # compared without spaces or case
KEEP = ["id", "name", "brand", "description", "pre_price_text", "price_text", "current_price",
        "original_price", "sale_story", "disclaimer_text", "valid_from", "valid_to",
        "cutout_image_url"]


def get(path, **params):
    url = f"{API}/{path}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.load(response)
        except Exception as error:  # one flaky request should not lose the week
            if attempt == 2:
                raise SystemExit(f"{url}: {error}")
            time.sleep(2 * (attempt + 1))


def pick_flyer(flyers, now):
    """The weekly ad running now; with none running, the one that starts soonest."""
    ads = [f for f in flyers
           if (f.get("merchant") or "").replace(" ", "").lower() == MERCHANT
           and "weekly" in (f.get("name") or "").lower()]
    if not ads:
        names = sorted({f.get("merchant") for f in flyers})
        raise SystemExit(f"No {MERCHANT_NAME} weekly ad for {POSTAL}; merchants seen: {names}")

    def when(f, key):
        return datetime.datetime.fromisoformat(f[key])

    running = [f for f in ads if when(f, "valid_from") <= now <= when(f, "valid_to")]
    if running:
        return max(running, key=lambda f: when(f, "valid_from"))
    upcoming = [f for f in ads if when(f, "valid_from") > now]
    if upcoming:
        return min(upcoming, key=lambda f: when(f, "valid_from"))
    return max(ads, key=lambda f: when(f, "valid_to"))


def dump(name, obj):
    path = os.path.join(OUT, name)
    text = json.dumps(obj, separators=(",", ":"), ensure_ascii=False)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return path, len(text)


def main():
    now = datetime.datetime.now(datetime.timezone.utc)
    flyers = get("data", locale="en-us", postal_code=POSTAL).get("flyers") or []
    flyer = pick_flyer(flyers, now)
    flyer_id = flyer["id"]
    print(f"== flyer {flyer_id}: {flyer.get('name')} {flyer['valid_from']} to {flyer['valid_to']} ==")

    listed = get(f"flyers/{flyer_id}").get("items") or []
    if len(listed) < 30:
        raise SystemExit(f"Flyer {flyer_id} has only {len(listed)} items; the endpoint may have changed")

    items = []
    for entry in listed:
        detail = get(f"items/{entry['id']}").get("item") or {}
        items.append({key: detail.get(key) for key in KEEP})
        time.sleep(0.25)
    if not any(item.get("current_price") for item in items):
        raise SystemExit("No item carries a price; the item endpoint may have changed")

    os.makedirs(OUT, exist_ok=True)
    ad_path, ad_bytes = dump(f"{PREFIX}-{POSTAL}-weeklyad.json", {"flyerId": flyer_id, "items": items})
    cp_path, cp_bytes = dump(f"{PREFIX}-{POSTAL}-coupons.json", {
        "coupons": [],
        "note": "Digital coupons are not in this feed; ad lines that mention one say so.",
    })
    valid_from = flyer["valid_from"][:10]
    valid_to = flyer["valid_to"][:10]
    if datetime.date.fromisoformat(valid_to) < datetime.date.fromisoformat(valid_from):
        raise SystemExit(f"Ad ends before it starts: {valid_from} to {valid_to}")
    dump(f"{PREFIX}-{POSTAL}-provenance.json", {
        "chain": CHAIN_KEY,
        "storeNumber": POSTAL,
        "storeName": STORE_NAME,
        "fetchedAt": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "validFrom": valid_from,
        "validTo": valid_to,
        "kind": "SNAPSHOT",
    })
    priced = sum(1 for item in items if item.get("current_price"))
    print(f"{len(items)} ad lines, {priced} with a price; valid {valid_from} to {valid_to}")
    print(f"wrote {ad_path} ({ad_bytes} bytes) and {cp_path} ({cp_bytes} bytes)")


if __name__ == "__main__":
    main()
