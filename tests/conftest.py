import pytest


@pytest.fixture(autouse=True)
def private_data_home(tmp_path, monkeypatch):
    """The cookie jar lives under XDG_DATA_HOME: never the real one, and no credentials from the host."""
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    for name in ("MILANUNCIOS_ACCOUNT", "MILANUNCIOS_COOKIE_FILE", "MILANUNCIOS_ENV_FILE", "MILANUNCIOS_EMAIL", "MILANUNCIOS_PASSWORD"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture(autouse=True)
def checkout_counts_as_installed(monkeypatch):
    """cli_session refuses live traffic outside a mise install; the suite never has any (sockets are disabled), so its checkout venv counts as one."""
    from pathlib import Path

    from cli_session import installed
    monkeypatch.setattr(installed, "INSTALLS", Path(installed.__file__).resolve().parent.parent)
