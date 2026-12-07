#!/usr/bin/env python3
"""Fetch Food City's Knoxville weekly ad and write it, trimmed, into feed/.

    tools/fetch-foodcity-weekly-ad.py [postalCode]

foodcity.com's own weekly-ad page is drawn by Flipp (circulars.foodcity.com loads Flipp's
wishabi.js), and Flipp publishes the same ad as JSON:

  1. backflipp.wishabi.com/flipp/data?postal_code=...  lists the flyers for a zip code;
  2. backflipp.wishabi.com/flipp/flyers/<id>           lists the flyer's items;
  3. backflipp.wishabi.com/flipp/items/<id>            has each item's ad wording
                                                        ("FINAL PRICE", "With Card", "Buy 4 SAVE MORE").

Step 3 is one request per item (about 225 a week), paced so the whole run takes a minute.
Food City prices one ad for all its Knoxville stores, so the feed is keyed by zip code, not store.

Writes foodcity-<zip>-provenance.json, foodcity-<zip>-weeklyad.json and foodcity-<zip>-coupons.json.
Food City's digital coupons are not in Flipp's feed, so the coupons file is an honest empty list
with a note; the app says the coupons are not included rather than showing zero.

Runs daily from .github/workflows/refresh.yml. The Android app never calls Flipp or Food City.
"""
import datetime
import json
import os
import sys
import time
import urllib.parse
import urllib.request

POSTAL = sys.argv[1] if len(sys.argv) > 1 else "37919"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.environ.get("OUT_DIR", os.path.join(ROOT, "feed"))
UA = "Cartwatch/0.1 (weekly ad snapshot; +https://github.com/kevinhuman78/cartwatch-feed)"
API = "https://backflipp.wishabi.com/flipp"
MERCHANT = "foodcity"  # Flipp spells it "FoodCity"; compared without spaces or case.
KEEP = ["id", "name", "brand", "description", "pre_price_text", "price_text", "current_price",
        "original_price", "sale_story", "disclaimer_text", "valid_from", "valid_to"]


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
        raise SystemExit(f"No Food City weekly ad for {POSTAL}; merchants seen: {names}")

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
    if len(listed) < 50:
        raise SystemExit(f"Flyer {flyer_id} has only {len(listed)} items; the endpoint may have changed")

    items = []
    for entry in listed:
        detail = get(f"items/{entry['id']}").get("item") or {}
        items.append({key: detail.get(key) for key in KEEP})
        time.sleep(0.25)
    if not any(item.get("current_price") for item in items):
        raise SystemExit("No item carries a price; the item endpoint may have changed")

    os.makedirs(OUT, exist_ok=True)
    ad_path, ad_bytes = dump(f"foodcity-{POSTAL}-weeklyad.json", {"flyerId": flyer_id, "items": items})
    cp_path, cp_bytes = dump(f"foodcity-{POSTAL}-coupons.json", {
        "coupons": [],
        "note": "Food City's digital coupons are not in this feed; ad lines that mention one say so.",
    })
    valid_from = flyer["valid_from"][:10]
    valid_to = flyer["valid_to"][:10]
    if datetime.date.fromisoformat(valid_to) < datetime.date.fromisoformat(valid_from):
        raise SystemExit(f"Ad ends before it starts: {valid_from} to {valid_to}")
    dump(f"foodcity-{POSTAL}-provenance.json", {
        "chain": "food_city",
        "storeNumber": POSTAL,
        "storeName": "Knoxville stores",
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
