# Milanuncios CLI

Search classifieds and work with the listings and chats of an authenticated account.

- `milanuncios` contains the CLI. `publish_runtime.py` provides the Chrome transport.
- `docs/` contains route inventories and response schemas. `tests/` uses fictional data.
- Run `uv sync --locked --group dev`, then `uv run --locked pytest` for offline tests.
- Run `uv run --locked python scripts/command-inventory.py` after changing CLI help.
- Honor the shared request clock and cooldown. Keep writes behind the preview and confirmation gate.
- Never commit personal data. Keep local settings in `$XDG_CONFIG_HOME/milanuncios-cli/config` or environment variables and raw captures outside the checkout.
