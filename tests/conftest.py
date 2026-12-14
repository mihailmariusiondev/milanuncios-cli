import pytest


@pytest.fixture(autouse=True)
def private_data_home(tmp_path, monkeypatch):
    """The cookie jar lives under XDG_DATA_HOME: never the real one, and no credentials from the host."""
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    for name in ("MILANUNCIOS_ACCOUNT", "MILANUNCIOS_COOKIE_FILE", "MILANUNCIOS_ENV_FILE", "MILANUNCIOS_EMAIL", "MILANUNCIOS_PASSWORD"):
        monkeypatch.delenv(name, raising=False)
