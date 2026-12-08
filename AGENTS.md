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
- Python 3.11+, uv. Account commands need a Chrome profile holding the Milanuncios login.

## Gotchas
- `milanuncios` is one executable file at the repo root; `publish_runtime.py` is its Chrome transport.
- Config is optional `KEY=VALUE` lines in `$XDG_CONFIG_HOME/milanuncios-cli/config` (template: `config.example`); the environment wins. Keys: `MILANUNCIOS_CHROME_PROFILE`, `MILANUNCIOS_CDP_PORT`, `MILANUNCIOS_STATE`, `MILANUNCIOS_BROWSER_CMD`.
- `MILANUNCIOS_STATE` holds the shared request clock and the cool-down file: one command at a time, never loop a live command.
- `--live` commands (`doctor --live`, `drift --live`) hit the real site: run by hand only. Tests are offline (sockets disabled, fictional fixtures).
- `docs/` (route inventories, response schemas) is read by the CLI at runtime and packaged into the wheel; `COVERAGE.md` says how `tools/` rebuilds it.
