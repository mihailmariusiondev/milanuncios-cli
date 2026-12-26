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
- Python 3.11+, uv. Account commands log in over plain HTTP with `MILANUNCIOS_EMAIL`/`MILANUNCIOS_PASSWORD` (environment or `MILANUNCIOS_ENV_FILE`; `MILANUNCIOS_ACCOUNT=NAME` selects `MILANUNCIOS_NAME_*`); no browser is ever started. Live requests are refused outside a mise install.

## Gotchas
- The session starts from the user's signed-in Chrome cookies: the first run copies them from the profile files into the cookie jar, a refused session once more (`recopy`). A named account starts with its password, never Chrome's login.
- Optional config: `KEY=VALUE` lines in `$XDG_CONFIG_HOME/milanuncios-cli/config` (template: `config.example`); the environment wins. Keys: `MILANUNCIOS_CHROME_PROFILE`, `MILANUNCIOS_STATE`, `MILANUNCIOS_BROWSER_CMD`, `MILANUNCIOS_ACCOUNT`, `MILANUNCIOS_COOKIE_FILE`, `MILANUNCIOS_ENV_FILE`, `MILANUNCIOS_USER_AGENT`.
- `MILANUNCIOS_STATE` holds the shared request clock and the cool-down file: one command at a time, never loop a live command.
- `--live` commands (`doctor`, `drift`) hit the real site: run by hand or a scheduled health probe only. Tests are offline (sockets disabled, fictional fixtures).
- `docs/` is read by the CLI at runtime and packaged into the wheel; `COVERAGE.md` says how `tools/` finds the routes the inventory lacks.
