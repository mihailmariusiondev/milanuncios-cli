import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(("old", "new"), [
    (None, None),
    ('"[REDACTED]" if SECRET.search(str(k)) else ', ""),
    ('o.append(s[pos:m.end()] + "[REDACTED]")', "o.append(s[pos:_span(s, m.end(), bool(HEADER.search(m.group())))])"),
], ids=["as it is", "fields not masked", "text not masked"])
def test_no_command_prints_a_secret(tmp_path, old, new):
    """The check passes on the CLI and fails on a copy that masks nothing: a check that cannot fail proves nothing."""
    code = (ROOT / "milanuncios").read_text()
    if old:
        assert code.count(old) == 1
        code = code.replace(old, new)
    (tmp_path / "milanuncios").write_text(code)
    shutil.copytree(ROOT / "docs", tmp_path / "docs")
    done = subprocess.run([sys.executable, str(ROOT / "tools" / "check-secrets.py"), str(tmp_path / "milanuncios")], capture_output=True, text=True, timeout=100)
    assert done.returncode == (1 if old else 0), done.stdout[-2000:] + done.stderr[-2000:]
    assert ("LEAK" in done.stdout) == bool(old) and " leaks" in done.stdout
