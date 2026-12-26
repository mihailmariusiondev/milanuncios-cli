# Route coverage

The [route inventory](docs/inventory.tsv) links public web routes to CLI commands. When the method or host is still uncertain, the route is listed as unmapped.

Every route is a row of [docs/inventory.tsv](docs/inventory.tsv); the last column, `api`, names the command generated from the row, and `class` says why a route is excluded or unmapped.

## When the site changes

`milanuncios --json drift --live` says the web bundle changed. This prints each method and route the new bundle calls and the inventory lacks (keep the bundles outside the checkout):

```sh
python3 -I tools/fetch-bundles.py ma BUNDLE_DIR
node tools/resolve-routes.mjs ma BUNDLE_DIR > /tmp/calls.jsonl   # needs acorn
python3 -I - /tmp/calls.jsonl docs/inventory.tsv <<'EOF'
import csv, json, re, sys
norm = lambda u: re.sub(r"(?<=\w)\{\}.*$", "", re.sub(r"\{[^{}]*\}|:\w+|(?<=/)(\d{5,}|[0-9a-f-]{36})(?![^/?])", "{}", re.sub(r"^https?://[^/{]+/?", "", u)).split("?")[0]).strip("/")
known = {(r["method"], norm(r["route"])) for r in csv.DictReader(open(sys.argv[2]), delimiter="\t")}
calls = [r for r in map(json.loads, open(sys.argv[1])) if r.get("kind") != "lit" and r["method"] != "?"]
print(*sorted({(r["method"], norm(r["url"])) for r in calls} - known), sep="\n")
EOF
```

It compares paths without the host, because the newest build names no host. Add a row of class `site` for each new route. `cli` holds the commands that call it; without a hand-written one, put a new name in `cli` and in `api` and the CLI has that command. `mode` is `live` for a read and `dry-run` for a write or a call never run.

With the last list of calls resolved for this inventory it prints these 24, left out on purpose:

- `GET {}/listing`, `GET {}/classifieds`, `GET v` (`v{}/pta-form/{}`), and in shipping `GET api/{}/classifieds/{}`, `GET api/{}/users/{}/addresses` and `PUT api/{}/` + `offers|buyer-offers|seller-offers` + `/{}/status/{}` or `/{}/order-status/{}`: the page sets the version or the state at run time; the rows hold the real values.
- `GET api/v3/highlight-prices`, `GET v2/stores/{}/ads`, `POST api/v1/users/{}/savedsearches`: a newer route replaces each one.
- `POST v4/auth/token`, `POST v1/tmx-session-id/generate`, `POST api/v3/auto-logins`, `POST api/v1/token`: session handling, not a page operation.
- `GET v1/banners/fotocasa`, `GET v1/search-tracking`, `PUT v1/maps/signature`: an ad banner, tracking and the signature of the map widget.
- `DELETE api/{}`: the link of a saved search (`search-delete`). `GET api/api/profile/sdrn`: `trust-profile`, with `api/` twice in the bundle. `GET v1/classifieds/{}/phone*`: a test pattern in the bundle (`contact-classifieds-phone`).
