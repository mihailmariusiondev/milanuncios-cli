---
name: milanuncios-cli
description: Read Milanuncios (Spanish classifieds) search results, public profiles, and the user's own ads, chats, favourites and saved searches through the milanuncios CLI, or prepare an exact preview of an ad change or a new ad. Use it for any work on Milanuncios, and read the cool-down state first because the site blocks fast clients.
---
# Milanuncios CLI

Use the installed `milanuncios` command. `milanuncios --help` lists the task commands grouped by job; `milanuncios COMMAND --help` gives the arguments. Specialized commands are listed by `milanuncios api --help` and run with `milanuncios api NAME`. The repo maps fixed routes to the commands that use them in `docs/inventory.tsv` and holds the contract in `README.md`.

## Task commands first

- Inbox: `milanuncios --json inbox --unread` (unread total plus the chats), then `chat CONVERSATION -n 20`; `reply CONVERSATION "TEXT"` previews the message (quote the text). `chats` and `chat` keep their stable keys for scripts.
- My ads: `listings` (or `listings --status PAUSED`) shows uuid and legacy id; `listing show AD_ID` is the ad (photos in `ad.media.images`); `listing stats AD_ID` its views, favourites and shares; `listing renew AD_ID` previews the web's «renovar» (a write). Changes: `listing edit AD_ID --price 90` (other fields keep their value), `listing pause|resume|reserve|unreserve|delete AD_ID`, `listing photo-add|photo-delete`. AD_ID is the legacy id, the uuid or a unique part of the title.
- New ad: `listing options --category phones/BRAND`, then `listing create ... --photo ...` as a preview (it prints `content_sha256`), then once `--confirm --approval-digest <content_sha256>`.
- Buying: `search TEXT --max-price N`, `item AD_ID` (public detail), `profile USER_ID`, `favorites`, `saved-searches`, `contact AD_ID "TEXT"` (first message to a seller, a write).
- Shipping: `deliveries` (as seller) or `deliveries --buyer`.

## Start with doctor

`milanuncios --json doctor` is offline. It reports whether the credentials are set, whether the cookie jar holds the login, the state paths and any cool-down. If `data.halt.active` is true, stop: Milanuncios blocked us (403/429/captcha) and every command refuses until `data.halt.until`. If `data.next_step` asks for a login, set `MILANUNCIOS_EMAIL` and `MILANUNCIOS_PASSWORD` (or the `MILANUNCIOS_<ACCOUNT>_` pair) in the environment; the CLI logs in over HTTP by itself and never needs a browser. `doctor --live` checks the private profile without following redirects. Like other account reads, it renews the session over HTTP (refresh cookie, no browser) and retries once after HTTP 401. When recovery fails, follow `data.next_step` or `error.next_step`.

## Pace is the safety

- One request every 15-20 s across all processes; a command with several requests (`me`, `ads` over pages) takes minutes. Run one Milanuncios command at a time, never in parallel or in a loop.
- Exit 5 (STOP) means 403, 429 or captcha and starts a cool-down (`doctor` shows it in `data.halt`). Report it and wait; after it ends try ONE read, and if it blocks again report it. An Imperva interruption page on login means the bot-check cookie went stale: delete the cookie jar and the `halt` file (paths in `doctor`) so the next run imports a fresh one from the Chrome profile's files.

## Read

- `search TEXT`, `profile ID` and `item AD_ID` work logged out. Everything about the account (`me`, `listings`, `inbox`, `chat`, `favorites`, `saved-searches`) needs the login (exit 3 otherwise).
- `ads` shows uuid and legacy id; management commands accept the legacy id, the uuid or a unique title fragment. `chats` and `chat` keep the keys the inbox consumers read (`id, with, ad, last_at, last_from, last, last_id`).
- `request SERVICE PATH` is a GET-only escape hatch; named reads (`milanuncios api --help | grep NAME`) come first.
- `milanuncios --json drift --live` says whether the web bundle or the search shape changed since the last check; on drift rebuild the inventory (COVERAGE.md) before trusting old routes.

## Writes are previews until `--confirm`

- Every write prints its method, full URL (query included) and whole body and sends nothing (session headers are added only when executing; secrets show as `[REDACTED]`) (`outcome: "preview"`, `data.requests[]`), without touching the network; a partial id or title shows as `<legacy-id-of:KEY>` and resolves only when executing. Show the user the preview; add `--confirm` only for a change they approved for that exact content (`reply`, `mark-read`, `delete-message` and `listing delete` included). Flags are never abbreviated. Secret-looking keys or bearer values in `--data`/`--param`/`--target`/`--attr` are refused (exit 2): pipe the body with `--data-stdin`.
- A write is never retried: on exit 4 with `outcome: "write_unverified"` (`error.write_happened: null`) read the ad or chat back first; `error.writes[]` lists each request and whether it landed.
- `listing resume` (`activate`) and `listing create --confirm` (`ad-create`) publish publicly: only on the user's yes. Never mass-publish. Check `milanuncios listings` before repeating any create.

```bash
milanuncios --json doctor
milanuncios --json search "bicicleta" --max-price 100
milanuncios --json inbox --unread
milanuncios --json listings --status PAUSED
milanuncios --json listing pause 910030001    # fictional ID, preview only
```
