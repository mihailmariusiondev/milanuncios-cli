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


@pytest.fixture(autouse=True)
def own_counts(monkeypatch, tmp_path):
    """The shared request count and its caps live under the real home: a test has its own."""
    from cli_session import pacing
    monkeypatch.setattr(pacing, "COUNTS", tmp_path / "counts")
    monkeypatch.setattr(pacing, "CAPS", tmp_path / "caps.json")
