# milanuncios-cli
Unofficial CLI for Milanuncios search, listings and chats; writes are previews until `--confirm`.
Skill: `skill/SKILL.md`

## Commands
| Task | Command |
|------|---------|
| Install | `uv sync --locked --group dev` |
| Test | `uv run --locked pytest` |
| Test one | `uv run --locked pytest tests/test_cli.py -k NAME` |
| Command inventory | `uv run --locked python scripts/command-inventory.py` (CI runs it with `--check`) |

## Runtime
- Python 3.11+, uv. Account commands log in over plain HTTP with `MILANUNCIOS_EMAIL`/`MILANUNCIOS_PASSWORD` (environment or `MILANUNCIOS_ENV_FILE`; `MILANUNCIOS_ACCOUNT=NAME` selects `MILANUNCIOS_NAME_*`); no browser is ever started.

## Gotchas
- `milanuncios` is one executable file at the repo root. The session starts from the user's signed-in Chrome cookies: the first run copies them from the Chrome profile files on disk into the CLI's cookie jar, and a refused session is re-copied once the same way (`recopy`). Nothing else uses a browser.
- Config is optional `KEY=VALUE` lines in `$XDG_CONFIG_HOME/milanuncios-cli/config` (template: `config.example`); the environment wins. Keys: `MILANUNCIOS_CHROME_PROFILE`, `MILANUNCIOS_STATE`, `MILANUNCIOS_BROWSER_CMD`, `MILANUNCIOS_ACCOUNT`, `MILANUNCIOS_COOKIE_FILE`, `MILANUNCIOS_ENV_FILE`.
- `MILANUNCIOS_STATE` holds the shared request clock and the cool-down file: one command at a time, never loop a live command.
- `--live` commands (`doctor --live`, `drift --live`) hit the real site: run by hand or a scheduled health probe only. Tests are offline (sockets disabled, fictional fixtures).
- `docs/` (route inventories, response schemas) is read by the CLI at runtime and packaged into the wheel; `COVERAGE.md` says how `tools/` rebuilds it.
