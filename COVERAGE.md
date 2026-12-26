# Coverage: Milanuncios web features against the CLI

Every page and operation of the Milanuncios web app (www.milanuncios.com) and the command that does it, from the route list of the web bundles (`docs/inventory.tsv`) plus the Stream Chat calls of the Messaging page. Nothing on the site needs a browser except two steps: the first session (copied from the user's signed-in Chrome profile files) and a card payment.

Status words: **done** = the command exists. A read *verified* answered live or on a public page; a write previews offline and runs with `--confirm`. **Writes are verified live only where a row says so**; ad publishing, ads writes, wallet and payment writes are previews with no live run. **added now** = new on 15 Dec 2026 (unreleased). **impossible** = reason given.

Counts: 268 site routes (161 executable reads, 107 writes or reads that only preview); 210 bundle routes excluded as not site features (vendors, staff back-office, pre-production hosts, tracking); 1 unmapped; 12 commands or routes added now; every route has a command (`milanuncios api --help` lists them).

## Pages and tasks

| Site page / task | Command | Status |
|---|---|---|
| Search with filters, pages, saved filters | `search`, `search-form`, `search-classifieds`, `searchapi-search-count`, `searchapi-dictionaries-*`, `searchapi-locations` | done; search verified live |
| Ad page, seller profile, similar ads | `item`, `profile`, `related-ads`, `trust-profile`, `trust-signals`, `addetail-classifieds-tracking`, `products-transactions-classifieds-reservation-status` | done; tracking and the reservation status proven live on 15 Dec (added now) |
| Contact the seller (first message, WhatsApp, phone) | `contact`, `contact-classifieds-phone`, `addetail-classifieds-whatsapp-intent` | done; previews only (a first message reaches a stranger: never sent automatically) |
| Favourites and lead on a favourite | `favorites`, `favorite`, `unfavorite`, `favorites-clear`, `favorite-lead` | done; favourite and unfavourite verified live |
| Saved searches and alerts (rename, pause, counters) | `saved-searches`, `search-save`, `search-delete`, `search-update`, `searches`, `search-counter`, `userprofiles-users-savedsearches-put` | done; the v2 update route was added now (preview only) |
| Messages: inbox, open a chat, reply, read, hide, show, delete my message | `inbox`, `chat`, `reply`, `mark-read`, `hide`, `show`, `delete-message` | done; inbox, chat and reply verified live; hide, show, mark-read and delete-message preview-tested only |
| Messages: send a picture or PDF | `reply CHAT --attach FILE` | added now, verified live |
| Messages: block and unblock a person, blocked list | `block`, `unblock`, `blocked` | added now, verified live |
| Messages: report a person | `contact-moderation-api-users-reports-post`, `contact-moderation-api-reporting-reasons` | done (preview only: reports land with Milanuncios staff, never run live) |
| My ads: list, one ad, statistics | `listings`, `listing show`, `listing stats`, `ads-count`, `ad-detail` | done; not run in this pass  |
| Publish a new ad, edit, photos, delete | `listing create`, `listing options`, `listing edit`, `listing photo-add|photo-delete|photos`, `listing delete` | done, writes unproven here (an ad reaches the public) |
| Pause, resume, reserve, unreserve, renew | `listing pause|resume|reserve|unreserve|renew` | done, unproven writes |
| Promote an ad (highlight, schedule) and my purchases | `highlight-prices`, `purchases`, `products-classifieds-schedule*`, `product-ads` | done; buying a product needs a card (preview only) |
| Express shipping: offers, orders, addresses, pickup points | `deliveries`, `shipping-*` | done; not run in this pass (no order), writes preview only |
| Wallet: balance, movements, bank accounts, cards, withdrawals, KYC | `me` (balance), `wallet-movements`, `wallet-bank-accounts`, `wallets-users-payment-methods*`, `wallets-withdraws-post`, `wallets-users-kyc-*` | done; adding a card or a bank account and the KYC photo steps are browser steps (provider iframes): preview only |
| Profile: name, photo, location, seller type | `profile-name`, `profile-image`, `profile-location`, `seller-type` | done, unproven writes |
| Account: e-mail check, password reset, phone verification, 2-step, consents, data export, delete account | `email-verify*`, `password-reset`, `classifieds-users-verifyphone-post`, `userverifications-*`, `privacy-users-consents*`, `privacy-users-requests-export*`, `account-delete` | done, unproven writes |
| Cars: appraisal and instant offer (Vende tu coche) | `c2b-*`, `car-*` | done; appraisal requests reach dealers (preview only) |
| Shops (tiendas) | `stores-stores`, `stores-stores-get`, `stores-stores-ads` | done; not run in this pass |
| Log in and out | `logout`, automatic login from the stored jar or `MILANUNCIOS_*` credentials | done; the first session is copied from the user's Chrome profile files |
| Realtime chat events (typing, presence) |  | impossible, no use for a CLI |
| Chat: several conversations selected at once | `hide` once per chat | done (the site's bulk button repeats the single call) |

Every route is a row of [docs/inventory.tsv](docs/inventory.tsv); the last column, `api`, names the command generated from the row, and `class` says why a route is excluded or unmapped.

Chat routes are not in the route list (Stream Chat is a vendor SDK, `chat.stream-io-api.com`): the CLI uses channel query, message, read, hide, show, delete message, block, unblock and the blocked list, and the image and file upload; these are the operations the Messaging page's menu and composer offer (conversation menu: report, block, delete conversation = hide; composer: text and attachments of jpeg, png, gif, pdf).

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
