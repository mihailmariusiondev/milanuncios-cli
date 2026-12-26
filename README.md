# milanuncios

A command-line tool for Milanuncios, made for agents and scripts: search, your ads, chats, favourites and saved searches through the web app's own gateways (`*.gw.milanuncios.com`) and Stream Chat, logged in with your email and password over plain HTTP, no browser (one-time import of an existing Chrome session from disk is optional). Public reads (`search`, `profile`, `item`) work without a login. Every change previews offline until you add `--confirm`. Version 2.2.0 ([changelog](CHANGELOG.md)), MIT licence.

> Unofficial tool, not affiliated with or endorsed by Milanuncios or Adevinta. It talks to the site's own web API, on your own account.

## Install

With [mise](https://mise.jdx.dev) and [uv](https://docs.astral.sh/uv/):

```sh
mise use -g "pipx:git+https://github.com/mihailmariusiondev/milanuncios-cli.git"
```

Commands that contact Milanuncios run only from this install, in mise's default data directory (`~/.local/share/mise`). Every other copy refuses them before anything is sent (exit 1) and runs only what is offline: `--help`, `doctor`, `drift`, `selftest` and the previews of writes.

For that offline use uv runs the file of a checkout in place:

```sh
git clone https://github.com/mihailmariusiondev/milanuncios-cli.git && cd milanuncios-cli
./milanuncios --help
```

`python3 -m pip install .` in a virtual environment (Python 3.11 or later) gives the same offline copy.

## Commands

The task names align with wallapop-cli where both tools perform the same operation. The companion skill is in `skill/`.

<!-- command-inventory:start -->
```text
usage: milanuncios [-h] [--json] [--confirm] [--dry-run] [--version] COMMAND ...

Milanuncios for agents and scripts: the web app's own gateways and chat, logged in with your email and password over plain HTTP, paced like a person (15-20 s between requests).

Start:
  doctor [--live]
      check setup offline or verify the session against the server (--live: one paced read, retry on renewal)
  me
      my profile, ad counts and balance

Find and buy:
  search [TEXT] [--min-price N] [--max-price N] [--category ID] [--province ID] [--shippable] [--order date|relevance] [--page P]
      search all ads (pages of 30; --param limit=100 reads 100 in one request); quote multiword TEXT and use the specified amount as --max-price
  item AD_ID
      full public detail of any ad
  profile USER_ID
      any user's public profile
  favorites
      my favourite ads
  favorite AD_ID
      add an ad to my favourites
  unfavorite AD_ID
      remove an ad from my favourites (Spanish: quitar de favoritos)
  saved-searches
      my saved search alerts
  search-save TEXT --category ID [--province ID]
      save a search alert (the site requires a category for keyword alerts)
  search-delete SEARCH_ID
      delete a saved search
  contact AD_ID TEXT
      first message to a seller about an ad (starts the chat)

Chats:
  inbox [--unread] [-n N] [--page P]
      one page of my chats with its unread messages counted; ids for chat/reply
  chat CONVERSATION [-n N]
      messages of one chat (id, or part of the ad title or person)
  reply CONVERSATION "TEXT" [--attach FILE]
      send a message (and one jpg, png, gif or pdf) and read it back (quote the text)
  mark-read CONVERSATION
      mark a chat as read (sends the read receipt)
  hide CONVERSATION
      hide a chat from my inbox
  show CONVERSATION
      show a hidden chat again
  blocked
      users I blocked in the chat
  block USER_ID | unblock USER_ID
      block or unblock a chat counterpart (the numeric id in `inbox` `with`)

My listings (AD_ID = legacy id, uuid or part of the title, from `listings`):
  listings [--status ACTIVE|PAUSED] [--keyword K] [-n N]
      my ads (active by default) with legacy id, status, reservation, photos
  listing show AD_ID
      one ad with its photos (ad.media.images)
  listing stats AD_ID
      its visit statistics
  listing renew AD_ID
      renew it (the web’s «renovar» for a live ad; the site may refuse)
  listing edit AD_ID [--price EUR] [--title T] [--description D] [--condition C]
      change it; other fields keep their value
  listing pause AD_ID
      hide the ad
  listing resume AD_ID
      publish a paused ad again (Spanish: volver a publicar un anuncio pausado)
  listing reserve AD_ID
      set a new reservation
  listing unreserve AD_ID
      clear/remove the reservation and make the ad available again (Spanish: quitar la reserva)
  listing delete AD_ID
      delete it for good
  listing photos AD_ID
      its photos
  listing photo-add AD_ID FILE...
      add photos
  listing photo-delete AD_ID PHOTO
      remove a photo (position or id)
  listing options --category CAT
      fields and allowed values before publishing
  listing create --category CAT --title T --description D --price EUR --condition C --photo FILE...
      publish a new ad (preview prints content_sha256)

Shipping:
  deliveries [--buyer]
      my Milanuncios Express shipments as seller; --buyer: the ones I am receiving

Maintenance:
  selftest [--live]
      run CLI checks offline or against live read tasks
  drift [--live]
      has the site changed since the saved reference

Writes (reply, contact, listing edit/renew/pause/resume/reserve/delete/create, favorite...) only preview: add --confirm to execute.
Advanced endpoint help (267 commands): `milanuncios api --help`; run one as `milanuncios api NAME` (or plain `milanuncios NAME`). Arguments: `milanuncios COMMAND --help`.

positional arguments:
  COMMAND

options:
  -h, --help  show this help message and exit
  --json      machine output: {"schema_version":2,"ok":true,"outcome":"ok|preview","exit_code":0,"
              data":..,"error":null}, and "truncated" and "next_cursor" with a list; errors {"ok":
              false,"outcome":SLUG,"exit_code":N,"data":null,"error":{code:SLUG,message,retryable,
              write_happened,writes,next_step,http,hint}}; accepted before or after the command
  --confirm   execute writes; without it every write only previews (method, URL, body)
  --dry-run   explicit preview (the default); wins over --confirm
  --version   show program's version number and exit

Exit codes: 0 ok or offline preview; 1 local failure (bad local input, unexpected response shape); 2 usage; 3 authentication: not logged in or session expired; 4 response drift, upstream unavailable or rejected; 5 STOP: HTTP 403/429 or captcha; cool-down stored, every later command halts; 6 a write that may have landed (unconfirmed: read it back, never retry). Every write previews offline unless --confirm (abbreviated flags are rejected). Pagination: -n/--limit N, --page P (= --cursor, next_cursor of the previous page).
```
<!-- command-inventory:end -->

## Examples

The ad ID shown in the edit preview is fictional.

```bash
milanuncios --json doctor            # offline; `doctor --live` checks the private profile
milanuncios search bicicleta --max-price 100        # works logged out, even without a Chrome profile
milanuncios --json inbox --unread
milanuncios --json reply CONVERSATION "si, sigue disponible"      # preview; add --confirm to send
milanuncios --json listings --status PAUSED
milanuncios --json listing edit 910030001 --price 90             # preview
```

## Advanced commands

`milanuncios api --help` lists endpoint commands for more specialized tasks. Run one as `milanuncios api NAME ...`. Existing seller workflows can still use `ads`, `pause`, `activate`, `ad-edit` and `ad-create`. `chats` and `chat` keep their JSON keys.

## Configuration

Every setting is read in this order: the environment variable, then the optional file `${XDG_CONFIG_HOME:-~/.config}/milanuncios-cli/config` ([example](config.example)), then the generic default. That file holds non-secret settings only, one `KEY=VALUE` per line (`#` starts a comment, surrounding quotes are dropped). A process started with a bare environment (a service, a scheduler, an agent gateway) therefore still finds your setup.

Settings are optional; the credentials are secrets and come only from the environment or the file `MILANUNCIOS_ENV_FILE` names (`KEY=VALUE` lines), never the config file or argv.

| Variable | Default | Meaning |
|---|---|---|
| `MILANUNCIOS_EMAIL`, `MILANUNCIOS_PASSWORD` | none | the account's login (environment or `MILANUNCIOS_ENV_FILE`); with `MILANUNCIOS_ACCOUNT=NAME` they become `MILANUNCIOS_NAME_EMAIL` / `MILANUNCIOS_NAME_PASSWORD` and the account gets its own cookie jar, whose login never comes from the user's Chrome |
| `MILANUNCIOS_ENV_FILE` | unset | `KEY=VALUE` file read for the two credential variables when the environment lacks them |
| `MILANUNCIOS_COOKIE_FILE` | `$XDG_DATA_HOME/milanuncios-cli/cookies[-name].json` | the CLI's own cookie jar (0600): refresh cookie, id and the session cookies |
| `MILANUNCIOS_CHROME_PROFILE` | `~/.config/google-chrome` | read from its files on disk (no browser is started) when there is no cookie jar yet, and again once when the session is refused |
| `MILANUNCIOS_USER_AGENT` | the user's own Chrome (version from its profile) | overrides the User-Agent header of every request |
| `MILANUNCIOS_STATE` | `~/.local/state/milanuncios` | shared request clock, cool-down, last bundle seen, publish receipts |
| `MILANUNCIOS_BROWSER_CMD` | unset | command that starts the Chrome you import from, only shown in the login hint |

## Auth
Login is the web app's own: `POST authentication.gw.milanuncios.com/v4/auth/token` with `{"loginIdentifier", "password", "clientId": "all-ma--web", "grantType": "password"}`. The answer sets the `ma_refresh_token` cookie and carries the user id and a JWT that lives about 30 seconds. The CLI keeps the refresh cookie and the id in its own cookie jar and renews like the web app: `grantType: refresh_token` with that cookie, the JWT sent as `X-Adevinta-Bearer` on every gateway call, renewed before it expires and once after an HTTP 401 on a read; if the refresh cookie is rejected it logs in again with the password. A login refused with 401 stops further logins of that account (only) for an hour. Writes are never renewed or replayed. Gateways also take `X-MA-User-Id`, `X-MA-Client: WEB`, `X-Adevinta-Channel: web-desktop`, `x-adevinta-skip-csrf`. Chat: `POST contact.../v1/chat/session-token` -> Stream Chat JWT (public api key from the bundle, `stream-auth-type: jwt`). Passwords are never stored, printed or sent as arguments. `doctor` says what is missing.

**Session start.** The session starts from the user's signed-in Chrome cookies: the CLI copies the cookie set from the Chrome profile's files on disk once, when no cookie jar exists (no browser is started), and reuses it from the jar afterwards. When the site stops accepting the session the command exits 5 with that explanation, and deleting the cookie jar makes the next run import a fresh one from the profile. The gateway calls (reads, writes, chat, publishing) use the jar.

## Pacing and halt
Every list command reads the one page you ask for (`--page P`); in text mode a cut list says so in a `hint:` line on stderr, with the flag that reads more. The lookups that walk pages (an ad by title or uuid, a chat by name) read at most **20 pages per run** (50 rows each) and then stop with exit 4 and a `next_step` that names the exact id to use (`milanuncios ads --page P`, `milanuncios inbox`); a chat id is queried directly and walks nothing.
One request at a time, **15-20 s apart** (jittered); the token renewal a request needs goes right before it, in the same turn. The clock is shared by every process (`clock` in the state dir); its `flock` is held through the request and the cool-down is checked while holding it. The first 403, 429 or captcha (a captcha content type, or an HTML page mentioning it; a JSON answer that contains the word is not a STOP), stops the command with exit 5 (6 when it answers a write, which may have landed) and writes a cool-down (`Retry-After` as sent but 60 s at least, else 1 h; no 6 h cap) that refuses every later request, from any process, until it ends; `doctor` shows it (`data.halt`) and `doctor --live` exits 5 while it runs. After it ends try ONE read; if blocked again, report it. Never retry or loop; no parallel Milanuncios automation; writes are never retried (session renewal applies to reads only).

## Output contract
`--json` and `--confirm`/`--dry-run` work before or after the command; abbreviated flags (`--conf`) are usage errors. Family envelope, schema 2: `{"schema_version":2,"ok":true,"outcome":"ok|preview","exit_code":0,"data":...,"error":null}` (`truncated` and `next_cursor` beside a `data` that is a list, inside it in `inbox` and `chat`; `--cursor` = `--page` takes `next_cursor`; `next_page`, `total` on paged reads; a preview's `data.requests[]` holds `{method, url, body}` objects, `body` parsed when it is JSON, else the printed note). Errors, usage errors included: `"ok":false,"data":null,"error":{"code","message","retryable","write_happened","writes","next_step","http","hint"}`; `code` is the outcome slug (`local_error`, `usage`, `auth`, `upstream_error`, `halted`; exit 6 has outcome `unconfirmed` and code `upstream`). Schema 1 had `error.code` = the exit code and no `data`/`error` keys on some envelopes. `write_happened` is `"unknown"` (a write was sent and its result is unknown, even if an earlier one landed), `true` (an earlier write landed and the last one was refused) or `false`; `writes[]` lists each write request with its own `landed`, so a later failure never hides an earlier landed write.

Exit codes (family table of 28/11/2026, also in `doctor --json` `data.exit_codes`): 0 ok or preview · 1 local failure (bad local input, unexpected response shape) · 2 usage · 3 auth (not logged in) · 4 upstream unavailable or rejected · 5 STOP (403/429/captcha on a read, or a running cool-down) · 6 `unconfirmed` (a write was sent and then got a 5xx, 408, 403, 429, captcha, interrupt, JSON error, network error, timeout, a redirect it did not follow or a page instead of the API's answer, or a read-back that does not show the change: read it back, never retry). Before it, 1 also covered API and network errors. `-n/--limit` (1-50) and `--page` on paged reads; `chat -n` 1-300. `chats`/`chat` keep their keys (`id, with, ad, last_at, last_from, last, last_id`; messages `id, at, from, text`).

`milanuncios --json doctor` is offline and exits 0: version, exit table, `auth_source` (`cookie-jar`, `chrome-session` or `none`), the credential names it reads (never values), whether the credentials are set, whether the login cookies are present (`ma_uid`, refresh cookie), state paths, any cool-down, and `data.next_step` when something is missing. With `--live`, the CLI reads the private profile without following redirects. If the server returns 401, the CLI uses the shared renewal and can retry the read once. If recovery fails, exit 3 includes a `next_step` naming the credential variables. 403/429/captcha exits 5, and other failures exit 4.

The named task routes with a schema in `docs/read-schemas.json` validate every JSON response before parsing it. A missing or changed required field returns exit 4 with `outcome: "drift"` and the command and field path. A changed optional field adds a warning when the command can still return data. Advanced routes without a schema retain their existing behavior.

`milanuncios --json drift` is offline. It compares commands that use a fixed route with `docs/inventory.tsv` and checks that a saved search response shape exists. A mismatch is `data.drift: true`. Missing or empty reference files cause exit 1. `drift --live` (two paced anonymous GETs) compares the home page's `main.*.js` and webpack chunk map with the last one seen (stored in the state dir) and the key shape of a public `search` with `docs/drift-shape.json` (missing snapshot keys outside the task schema are listed as optional); a home page without its bundle markers is also `data.drift: true` (not an upstream error); Required search fields are checked by the task schema before the shape comparison. `data.drift` true means rebuild the inventory (`tools/fetch-bundles.py ma DIR`, then COVERAGE.md "Reproduce"). `drift --live --record` rewrites the reference after a deliberate update.

## Writes are previews until `--confirm`
Every write (listing changes, favourites, saved searches, `hide/show`, `mark-read`, `delete-message`, `reply`, profile and identity changes, generated action writes) prints its method, full URL (query included) and whole body (form fields and file names for uploads) and sends nothing (`outcome: "preview"`, `data.requests[]`); secret fields show as `[REDACTED]`, and the session headers (cookies, `X-MA-*`) are added only when executing. Previews are network-free and need no login or Chrome profile (a placeholder stands in for your user id): no Stream session, no lookup read; values only a read can supply print as `<legacy-id-of:KEY>` or "read when executing". Only `--confirm` sends; `--dry-run` forces the preview and wins. `activate` and `ad-create --confirm` publish publicly: approve that exact content first.

## Endpoint commands
`docs/inventory.tsv` maps commands to the service routes they use. Generated commands in `docs/actions.tsv` accept `milanuncios api NAME [ID...] [--param K=V] [--data JSON]`. Writes preview unless `--confirm`. Run `milanuncios api --help` for the advanced inventory.

Secrets never go in process arguments: a write whose `--data`, `--param`, `--target` or `--attr` carries a secret-looking key (password, token, authorization, cookie, secret, card, cvv, iban, api_key, at any JSON depth) or a bearer/JWT value is refused with exit 2 before anything is built. Pipe such a body with `--data-stdin` (every `--data` write accepts it). `email-verify` requires its verification token in a JSON object on stdin.

Ad ids: `ads` shows the uuid and the legacy id; management commands take the legacy id, the uuid or a title fragment. Check each command's help for its specific ID and pagination requirements.

## Checks (no network unless stated)

`milanuncios selftest` checks diagnostics, drift references and offline previews. `milanuncios selftest --live` checks the read tasks, discovers IDs from search, your listings and inbox, and uses the shared request clock. It stops probing on a service block and returns a nonzero exit when any check fails. Use `--json` for per-command results (`data.checks` on success, `checks` alongside the failure envelope).
- `uv run --with requests --with yt-dlp python tools/probe-contracts.py ./milanuncios > docs/contracts.tsv` : the requests every hand-written command really sends (what `docs/inventory.tsv` trusts).
- `uv run --with requests --with yt-dlp python tools/probe-contracts.py ./milanuncios --secrets` : leak test, exit 1 if a synthetic token/password reaches any output, preview or error (dry-run and live, HTTP 200 and 500, text and `--json`).

## Publish one ad

`listing create` and `listing options` run over plain HTTP like every other command. Start with `listing options --category phones/Xiaomi` to read current fields/choices, then preview: `listing create --title ... --description ... --price 130 --category phones/Xiaomi --condition ALMOST_NEW --photo /absolute/back.jpg --photo /absolute/front.jpg` (network-free; it prints `content_sha256`, which binds every input, the photo bytes and the CLI code). Numeric category IDs work too; the brand selector is read from the site. The Xiaomi form requires condition, title (max 40), description (15-3000), price, private seller and location; no separate model/storage fields (put them in title/description). `--location TEXT` (an address or town, resolved with the web form's own search) replaces `--like` for an account without ads. `--attr KEY=VALUE` takes the supported fields of the category; `--weight NONE` = hand delivery; shipping creation is unverified. The `listing create` preview needs no login or Chrome. `listing options` and `listing create --confirm` stop offline with exit 3 and a `next_step` when the Chrome profile has no Milanuncios login.

`--confirm` needs `--approval-digest <content_sha256>` of the approved preview (anything changed: exit 2, nothing written). It then reads the form and your ads, validates the fields, refuses duplicates, creates one draft, uploads every photo (`POST /v3/ad-media/draft`, `userId` + multipart `media`), then creates the ad with `images: {images: [{id, sorting}]}`, and reads back the ids, listing fields, photo ids and public URL. Durable result: `publish-evidence/<hash>.json` in the state dir (UUID, legacy ID, URL, photos or the precise incomplete stage). Partial/uncertain writes exit nonzero: inspect before retrying. A failed attempt that only created a draft resumes with `--draft-id UUID` (never a second draft; matching existing ads are refused). Never publish several ads in a row.

Uploads use the web widget's 1080px bound, JPEG quality .8 and original aspect ratio; source files stay untouched.

## Tests and packaging

Run `uv run --locked pytest` for the offline tests. The wheel includes the CLI and the files used for route and response validation. See [Route coverage](COVERAGE.md) for regeneration.

## Release

Version 2.2.0. See the [changelog](CHANGELOG.md), [MIT licence](LICENSE) and [security reporting instructions](SECURITY.md).

## Troubleshooting
- Exit 3 `auth`: no session and no credentials, or the gateway named the credentials invalid (1 h cool-down, retrying could lock the account; any other login 401, such as a blocked account, exits 3 with the gateway's message and no cool-down): set the two credential variables (`doctor` lists their names).
- Exit 5 with "interruption page": the saved session is stale and the user's Chrome profile holds no newer one (a newer one is copied by itself, with one repeat and no cool-down); open milanuncios.com once in the user's Chrome, wait out the cool-down, then try one read.
- Exit 5 `halted`: Milanuncios answered 403, 429 or a captcha; wait for the cool-down (`doctor` shows it), then try ONE read.
- Commands feel slow: requests are paced 15-20 s apart on purpose (a token renewal adds no wait).
- Exit 4 `drift`: inspect the reported field and run offline `milanuncios drift` to check the route inventory.
- Exit 6 `unconfirmed`: a write may have landed; read the ad or chat back, never resend.
