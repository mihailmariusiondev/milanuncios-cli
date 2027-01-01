# Changelog

## Unreleased

- A full count answers with `error.reason` «busy», is waited for up to 150 s with no lock held, and starts no cool-down (it halted the account for an hour).
- Every request is added to the account's shared count (`cli_session.pacing.Count`); a cap written for it that has no room in time ends the command with `busy` (exit 5), nothing sent.
- The Chrome cookies are read by cli-session 0.2.0; `yt-dlp` is its dependency now.
- A credentials file that cannot be read is said on stderr.
- `mensajes-contactaranunciante-post`, the contact form of an ad without chat (`contactable: false` in `item`), sends the version header the web sends: the site answered `client too old`. When the site asks for the letters of a picture, the command says so and that nothing was sent.
- `chat` also shows what the chat's moderation still holds, marked `held` (only you see it): it showed the released messages alone, so a message just sent looked lost.
- `listing edit` keeps the photos and checks them when it reads the ad back, both from the ad's photo list (`listing photos`): the list of ads can miss a new photo for an hour. It sent the ad without them, the site removed them, and the command said `ok`.
- `ads` no longer warns about an ad without price (a service ad).
- The scripts and lists that rebuilt the inventory are gone: `docs/routes.jsonl`, `docs/actions.tsv`, `docs/contracts.tsv`, `docs/retired-commands.tsv`, `tools/inventory.py` and `tools/probe-contracts.py`; its `--secrets` check is now `tools/check-secrets.py`, and the tests run it. `docs/COVERAGE.md` is now part of `COVERAGE.md`, which also says how to find new routes. The commands and their output are the same. In `docs/inventory.tsv` a new last column, `api`, holds the name of the command generated from that row.
- `listing edit` works on an ad without price or condition (a service ad): it stopped with `KeyError: 'price'` before writing. The request leaves out what the ad does not have.
- A token renewal goes in the turn of the request that needs it, right before it, instead of taking a 15-20 s turn of its own: `me` takes about half the time. The password login keeps its own turn.
- A network error, 408 or 5xx in the token renewal ends the command (exit 4). It sent the password.
- `listing edit ID` without a field is a usage error (exit 2), in the preview too. It sent the whole live ad again.
- `listing pause` looks for the ad among the paused ones first when it reads it back, and `listing edit` first in the ad's own status: fewer requests.
- `inbox` says that its unread count covers only the page read. The JSON keys are the same.
- An id never changes the route: an id of only dots or spaces is refused (exit 2), in the generated actions too, and `1/..` or `1?x=1` is sent as one quoted segment.
- A command builds only the parser it needs: less CPU at every start.
- A repeated `--param` sends every value (`--param a=1 --param a=2`): only the last one reached the request.
- In text mode a cut list (`listings`, `ads`, `search`, `inbox`, `chats`, `chat`) says so in one `hint:` line on stderr, with the flag that reads more. JSON output is the same.
- The README gives the install live commands need (mise), and the `milanuncios` file runs in place again: its uv header lacked `cli-session`.
- `search`, `profile` and `drift --live` leave the login out, so they send no token renewal first.
- `search --page P` reads page P: the site ignores the `page` it was sent and answered page 1 to every page. `--param limit=100` reads 100 ads in one paced request; a limit that is not 1 to 100 is a usage error.
- `search` without TEXT (only `--category`, `--province`, prices) finds ads: it sent an empty `text`, for which the site answers 0 results.
- `chat`, with a conversation id, and `reply` read the conversation once instead of twice before they show it or send: one paced request less.
- A preview of `contact` and of the other advanced writes no longer logs in: without a stored session it sent the password login before it printed the preview.
- An empty id is refused (exit 2), in a preview too. `listing delete ""` acted on the only ad, and `reply ""` or `hide ""` on the only chat.
- `listing edit --price` refuses a negative number, `nan` and `inf` (exit 2).
- `--json api --help` shows the help of every command; 11 came out as `[REDACTED]`.
- A failed token request says why: `network error (...)` or `HTTP 401` came out as `[REDACTED]`.
- `contact`, `favorite-lead`, `profile-name`, `seller-type`, `email-verify-request` and `logout` no longer accept a `--data` they ignored.
- A block that says `Retry-After: 0` (or a date already past) still starts a cool-down of one minute at least (it was one second).
- A message that only carries a photo or a file shows it: `attachments` (type, url, name) in `chat`, `[image]` as `last` in `inbox` and `chats`. It read as an empty message.
- Messages, titles and descriptions are printed as written: "card: 128GB" came out as "card: [REDACTED]". Tokens and session values stay hidden.
- `listing show`, `edit`, `delete`, `photo-add` and `photo-delete` with an exact id stop at the page that has the ad, and the read-back after a delete reads only that status: up to four paced requests less.

- A write answered with HTTP 403, 429 or a captcha page is exit 6 (it was exit 5, `write_happened: false`): the change may have been applied. The cool-down is still stored, and one that was already running stays exit 5 (nothing was sent).
- A change the site accepted but the read-back does not show, or a read-back that fails or is blocked, is exit 6 (it was 4, 5 or even 2): pause, edit, delete, photos, `reply`, `block`, `listing create`, `favorites-clear`. So is an HTTP 200 whose JSON carries an error, and whatever stops the command once a write left (a bug, Ctrl+C, SIGTERM). The interrupts print the JSON envelope too (exit 1 when nothing was written).
- `ads -n N` (first page) and `chat -n N` ask for one row more, so a list that ends exactly at N is not `truncated`.
- Exit 6 is `outcome: "unconfirmed"`, `error.code: "upstream"`, `write_happened: "unknown"` (they were `write_unverified`, `write_unverified` and `null`).
- Every list has `truncated` and `next_cursor` beside `data` (`next_page` stays); `inbox` and `chat` carry them inside it. `--cursor` is `--page`.
- `cli-session` pin moved: a usage error suggests a word only when it is one slip away.
- An unclear last write is `write_unverified` even when an earlier one landed (`reply --attach`, `listing create`).
- Fix writes answered with HTTP 200 and a page (interruption, captcha, maintenance): `contact` and `listing renew`, like every write, said ok. They are `write_unverified` now.
- Exit 6 (was 4, or 5 after a captcha page) for `write_unverified`, a write that was sent and may have landed. `error.write_happened` stays `null`.

- Live requests are refused outside a mise install (`cli-session`'s installed-copy check runs in the request pacer, which every network call goes through). New dependency `cli-session`.

- Fix chat reads failing with HTTP 401 on `contact` `session-token`: the 30 s bearer could lapse while the request waited in the shared pacing queue behind other runs (the gateway answers an expired one with 401, and the single 401 renewal queued again behind the same runs). A request now checks the bearer once it holds its slot and, when it has lapsed, renews and queues again (3 times) instead of sending it.
- Cap the page walks of one run at 20 pages: the ad lookup by uuid or title (`iter_ads`) and the chat lookup by name (`resolve`, `all_channels`) stop with exit 4 and a `next_step` naming the id to pass. A chat id is still queried directly. Page sizes unchanged (no capture records the web's).
- A mistyped command or flag is a usage envelope (exit 2) that names the bad word and puts the corrected full command in `next_step` (`Did you mean \`milanuncios doctor --live\`?`), else the `--help` to run.

- Chat: `block USER_ID`, `unblock USER_ID` and `blocked` (the web chat menu's block, through Stream Chat; the list is read back after a write), and `reply CHAT [TEXT] --attach FILE` (one jpg, png, gif or pdf, the types the web composer accepts).
- Add the routes the current web bundle calls and the inventory lacked: the reservation status of an ad (two routes), an ad's tracking data, the car makes dictionary, the SEO search-url variants and the v2 saved-search update (`milanuncios api --help`). `COVERAGE.md` lists every site feature against its command.
- A login answered 401 (wrong password, `login-blocked` or no reason) exits 3 with the gateway's reason and stops further logins of that account for an hour (`login-halt-<account>` in the state dir); other accounts and reads with a live session go on. «Wrong password» is said only when the gateway names invalid credentials.
- A named account (`MILANUNCIOS_ACCOUNT`) never takes its login from the user's Chrome: without its own jar it logs in with its password, and a renewal never copies Chrome's login into a jar without one. Before, its first run copied the user's Chrome login into its jar.
- A refused session (interruption page) is re-copied once from the user's Chrome profile files, with one repeat of the read and no cool-down when the profile holds a newer one (`MILANUNCIOS_USER_AGENT` overrides the User-Agent header).
- Log in over plain HTTP with the email and password (`POST /v4/auth/token`, grant `password`), keep the session in the CLI's own cookie jar and log in again when the refresh cookie dies. `listing create` and `listing options` no longer drive Chrome: the CDP transport (`publish_runtime.py`, `MILANUNCIOS_CDP_PORT`) is removed. The Chrome profile is read from disk once, to start the session.
- Add `listing create --location TEXT` for an account without ads.
- Account reads renew in `--confirm` runs too.
- Generate the command inventory from CLI help and add an example configuration.
- Use fictional ad and chat fixtures.

- Renew the session over HTTP (refresh cookie to a short-lived bearer) for account reads and `doctor --live`, with no Chrome tab; retry a rejected read once after a successful renewal.
- Include the drifting field in selftest failures and warn about missing or empty optional response fields.

- Added offline and live `selftest`. Chat reads look up existing channels through the filtered channel list.
- Validate JSON on task reads and report missing required fields as `drift`. Use the task schema to distinguish missing required fields from optional search snapshot keys.

- Keyword alerts require `search-save TEXT --category ID`. Use `--province ID` as an additional location filter.
- Show the publisher and transaction type in the offline listing creation preview, and show the image IDs and sort positions in photo previews.
- Allow at least 15 seconds between Milanuncios CLI requests.

- Breaking: removed seven internal commands: `authentication-auth-token-post`, `authentication-tmx-session-id-generate-post`, `auto-logins-post`, `classifieds-maps-signature-put`, `searchapi-banners-fotocasa`, `searchapi-search-tracking` and `trust-token-post`.
- Breaking: use `listing delete`, `listing options`, `listing photos`, `listing photo-add`, `listing photo-delete`, `listing unreserve` and `listing reserve` in place of `ad-delete`, `create-options`, `media`, `photo-add`, `photo-delete`, `release` and `reserve`. Use `contact-classifieds-phone` in place of the fixture-derived `contact-classifieds-phone-get`.
- Breaking: `email-verify` takes a JSON object containing the token through `--data-stdin`. The positional token was visible to other local processes.
- Kept working seller aliases `ads`, `pause`, `activate`, `ad-edit` and `ad-create` out of advanced help. Added a command audit and updated offline drift to check nested commands.

- `listing stats AD_ID`: the ad's visit statistics (views, favourites, shares) from the web's stats route; read once live to confirm it takes the legacy id.
- `listing renew AD_ID`: the web's «renovar» (POST products v3/classifieds/{id}/renew, no body); preview unless `--confirm`, never executed.
- `listing show` no longer repeats the photos: they are in `ad.media.images` (the extra `/media` request and the `media` key are gone).

## 2.2.0 (2026-11-29)

- Task layer as the front door: `milanuncios --help` lists only task commands grouped by job, with the same names as wallapop-cli where the job is the same.
- New task commands: `inbox [--unread]` (chats plus the unread total), `item AD_ID` (public ad detail), `listings` (same as `ads`), `deliveries [--buyer]`, and the `listing` group (`show`, `photos`, `edit`, `pause`, `resume`, `reserve`, `unreserve`, `delete`, `photo-add`, `photo-delete`, `options`, `create`).
- Advanced layer: `milanuncios api --help` lists every endpoint command; `milanuncios api NAME` runs one. Every old command name still works at the top level.
- MIT licence, security policy.

## 2.1.0 (2026-11-28)

- Family contract: JSON envelope v2, documented exit table, every write previews unless `--confirm`, 5-10 s shared pacing and cool-down on 403/429/captcha, offline `doctor` and `drift`, packaging and offline test suite.
