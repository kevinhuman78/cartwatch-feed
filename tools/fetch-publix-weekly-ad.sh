#!/usr/bin/env bash
# Fetch one Publix store's weekly ad and digital coupons, trim them to the fields the
# Cartwatch adapter reads, and write the snapshots plus provenance into feed/.
#
#   tools/fetch-publix-weekly-ad.sh [storeNumber]
#
# Store numbers for Knoxville: 1418 University Commons, 1416 Northshore Town Center,
# 1415 Turkey Creek. Find others with the store locator:
#   https://services.publix.com/storelocator/api/v1/stores/?types=R&count=30&isWebsite=true&zip=37919
#
# Runs daily from .github/workflows/refresh.yml. The Android app never calls Publix; it reads
# the files this script writes.
set -euo pipefail

STORE="${1:-1418}"
case "$STORE" in
  1418) STORE_NAME="University Commons" ;;
  1416) STORE_NAME="Northshore Town Center" ;;
  1415) STORE_NAME="Publix at Turkey Creek" ;;
  *)    STORE_NAME="${STORE_NAME:-Publix $STORE}" ;;
esac
export STORE_NAME

UA='Cartwatch/0.1 (weekly ad snapshot; +https://github.com/kevinhuman78/cartwatch-feed)'
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="${OUT_DIR:-$ROOT/feed}"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

BASE='https://services.publix.com/api/v4/savings?smImg=235&enImg=368&fallbackImg=false&isMobile=false&page=1&pageSize=0&includePersonalizedDeals=false&languageID=1&isWeb=true'

echo "== store $STORE: weekly ad =="
curl -sS --fail --max-time 90 \
  -H 'Accept: application/json' -H "User-Agent: $UA" -H "publixstore: $STORE" \
  "$BASE&getSavingType=WeeklyAd" -o "$TMP/ad.json" -w 'http=%{http_code} bytes=%{size_download}\n'

echo "== store $STORE: digital coupons =="
curl -sS --fail --max-time 90 \
  -H 'Accept: application/json' -H "User-Agent: $UA" -H "publixstore: $STORE" \
  "$BASE&getSavingType=DigitalCoupon" -o "$TMP/coupons.json" -w 'http=%{http_code} bytes=%{size_download}\n'

mkdir -p "$OUT"
STORE="$STORE" TMP="$TMP" OUT="$OUT" python3 - <<'PY'
import datetime, json, os

tmp, out = os.environ["TMP"], os.environ["OUT"]
store = os.environ["STORE"]

ad = json.load(open(f"{tmp}/ad.json"))
cp = json.load(open(f"{tmp}/coupons.json"))

AD_KEYS = ["id", "dcId", "waId", "savings", "title", "description", "additionalDealInfo",
           "minimumPurchase", "brand", "savingType", "dc_endDate", "enhancedImageUrl", "imageUrl"]
CP_KEYS = ["dcId", "title", "description", "savings", "brand", "minimumPurchase",
           "redemptionsPerTransaction", "dc_endDate"]
# ad lines carry the same record shape, so the key list is shared; coupon-only fields default.

raw_ads = ad.get("Savings", [])
ads = [{k: x.get(k) for k in AD_KEYS} for x in raw_ads]
cps = [{k: c.get(k) for k in CP_KEYS} for c in cp.get("Savings", [])]
if not ads:
    raise SystemExit("No weekly-ad lines returned; store number or endpoint changed")
if not isinstance(cp.get("Savings"), list):
    raise SystemExit("Coupon payload has no Savings list; endpoint changed")

def dump(path, obj):
    text = json.dumps(obj, separators=(",", ":"), ensure_ascii=False)
    open(path, "w").write(text)
    return len(text)

ad_path = f"{out}/publix-{store}-weeklyad.json"
cp_path = f"{out}/publix-{store}-coupons.json"
# The endpoint's shape is {"Savings": [...]}; keeping it means the asset cannot drift from the DTO.
ad_bytes = dump(ad_path, {"Savings": ads})
cp_bytes = dump(cp_path, {"Savings": cps})

first = raw_ads[0]
prov = {
    "chain": "publix",
    "storeNumber": store,
    "storeName": os.environ.get("STORE_NAME", ""),
    "fetchedAt": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "validFrom": (first.get("wa_startDate") or "")[:10],
    "validTo": (first.get("wa_endDate") or "")[:10],
    "kind": "SNAPSHOT",
}
try:
    start = datetime.date.fromisoformat(prov["validFrom"])
    end = datetime.date.fromisoformat(prov["validTo"])
except ValueError:
    raise SystemExit(f"Ad dates unreadable: {prov['validFrom']!r} to {prov['validTo']!r}")
if end < start:
    raise SystemExit(f"Ad ends before it starts: {start} to {end}")
dump(f"{out}/provenance.json", prov)

joined = sum(1 for x in ads if (x.get("dcId") or 0) != 0)
coupon_ids = {c.get("dcId") for c in cps}
unresolved = sum(1 for x in ads if (x.get("dcId") or 0) != 0 and x["dcId"] not in coupon_ids)
print(f"store {store}: {len(ads)} ad lines, {len(cps)} coupons, {joined} coupon joins, {unresolved} unresolved")
print(f"valid {prov['validFrom']} to {prov['validTo']}")
print(f"wrote {ad_path} ({ad_bytes} bytes) and {cp_path} ({cp_bytes} bytes)")
PY
