"""Offline suite: pytest-socket blocks the network (pyproject addopts), and the HTTP transport is replaced by a recorder."""
import argparse
import csv
import os
import io
import json
import sys
import tomllib
import types
from pathlib import Path

import pytest
import requests

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "milanuncios"
CODE = compile(CLI.read_text(encoding="utf-8"), str(CLI), "exec")  # once: compiling per command was a quarter of the suite
FIXTURES = Path(__file__).resolve().parent / "fixtures"
SENT = "ZZID"
SESSION = {"ma_uid": "1000001", "ASC": "synthetic"}


class Resp:
    def __init__(self, status=200, body=None, headers=None):
        self.status_code, self.body = status, {} if body is None else body
        self.headers = {"content-type": "application/json", **(headers or {})}
        self.text = json.dumps(self.body); self.content = self.text.encode()

    def json(self):
        return self.body


def load(calls, logged_in=True):
    m = types.ModuleType("milanuncios_under_test"); m.__file__ = str(CLI)
    exec(CODE, m.__dict__)
    if logged_in:
        m.chrome_cookies = lambda: {
            name: types.SimpleNamespace(value=value, expires=None) for name, value in SESSION.items()
        }  # else the real reader, on a profile with no cookie DB (a fresh HOME)
    m.time = types.SimpleNamespace(sleep=lambda s: None, time=__import__("time").time)  # keep the real pace and cool-down, skip its waits
    m.calls = calls
    return m


@pytest.fixture
def cli(tmp_path, monkeypatch):
    monkeypatch.setenv("MILANUNCIOS_STATE", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))  # never the real user config
    monkeypatch.setenv("MILANUNCIOS_CHROME_PROFILE", str(tmp_path / "no-chrome"))
    calls = []
    m = load(calls)
    m.reply = lambda method, url: Resp()

    def request(self, method, url, **kw):
        calls.append((method.upper(), url))
        return m.reply(method.upper(), url)
    monkeypatch.setattr(requests.Session, "request", request)
    return m


def run(m, capsys, monkeypatch, *argv):
    monkeypatch.setattr(sys, "argv", ["milanuncios", *argv])
    code = m.main()
    return code, json.loads(capsys.readouterr().out)


def argv_for(m, name):
    """Placeholder arguments that satisfy one command's parser."""
    sub = m.command_parsers()[name]
    out = [SENT] * m.ACTIONS[name][2].split("/").count("{}") if name in m.ACTIONS else []
    for a in sub._actions:
        if isinstance(a, argparse._HelpAction) or (name in m.ACTIONS and not a.option_strings):
            continue
        val = str(next(iter(a.choices))) if a.choices else "1" if a.type in (int, float, m.price) else str(CLI) if a.dest in ("file", "files", "photo") else SENT
        if a.option_strings:
            if a.dest == "data" and name != "email-verify": out += ["--data", "{}"]
            elif a.required: out += [a.option_strings[0]] + ([] if a.nargs == 0 else [val])
        elif a.nargs != "?":
            out.append(val)
    return out + {"email-verify": ["--data-stdin"], "ad-edit": ["--price", "1"], "listing edit": ["--price", "1"]}.get(name, [])


def preview_commands():
    with (ROOT / "docs" / "inventory.tsv").open(encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f, delimiter="\t") if r["mode"] == "dry-run" and not r["route"].endswith("chat/session-token")]  # chat token: transport setup of the chat reads
    return sorted({n for r in rows for n in r["cli"].split(",") if n not in ("", "-")})


@pytest.mark.parametrize("logged_in", [True, False])
def test_every_write_previews_without_sending(cli, capsys, monkeypatch, logged_in):
    names = preview_commands()
    assert len(names) > 50
    for name in names:
        if name == "email-verify":
            monkeypatch.setattr(sys, "stdin", io.StringIO('{"token": "synthetic"}'))
        code, env = run(load(cli.calls) if logged_in else load(cli.calls, logged_in=False), capsys, monkeypatch, "--json", *name.split(), *argv_for(cli, name))
        assert (code, env["outcome"]) == (0, "preview"), (name, env)
        assert all({"method", "url", "body"} <= set(r) for r in env["data"]["requests"]), name
    assert cli.calls == []


READ_POSTS = ("/v1/chat/session-token", "/channels")  # chat transport setup and Stream channel queries: reads sent as POST


def test_no_command_writes_without_confirm(cli, capsys, monkeypatch):
    """Every command the parser knows, run without --confirm: only GET reads (and READ_POSTS) reach the transport."""
    cli.reply = lambda method, url: Resp(200, {"sessionToken": "synthetic"} if url.endswith("/session-token") else {"ads": []} if "/listing?" in url else {})
    bad = []
    for name in sorted(set(cli.command_parsers()) - {"drift", "ad-create", "listing create", "listing options"}):  # drift --live is not passed; the create commands are below
        before = len(cli.calls)
        if name == "email-verify":
            monkeypatch.setattr(sys, "stdin", io.StringIO('{"token": "synthetic"}'))
        monkeypatch.setattr(sys, "argv", ["milanuncios", "--json", *name.split(), *argv_for(cli, name)])
        m = load(cli.calls); m.refresh_session = lambda s: False
        m.main(); capsys.readouterr()
        bad += [(name, *c) for c in cli.calls[before:] if c[0] != "GET" and not c[1].endswith(READ_POSTS)]
    assert bad == []


def test_create_options_without_login_is_auth_without_chrome(cli, capsys, monkeypatch):
    code, env = run(load(cli.calls, logged_in=False), capsys, monkeypatch, "--json", "listing", "options", "--category", "1")
    assert code == 3 and env["outcome"] == "auth" and env["error"]["next_step"] and cli.calls == []


def test_public_search_works_without_chrome(cli, capsys, monkeypatch):
    cli.reply = lambda method, url: Resp(200, fixture("search.json"))
    m = load(cli.calls, logged_in=False); m.reply = cli.reply
    code, env = run(m, capsys, monkeypatch, "--json", "search", "bicicleta")
    assert code == 0 and len(cli.calls) == 1


def test_offline_doctor_without_chrome_reports_missing_login(cli, capsys, monkeypatch):
    cli.chrome_cookies = lambda: {}
    code, env = run(cli, capsys, monkeypatch, "doctor", "--json")
    assert code == 0 and env["outcome"] == "ok" and env["data"]["next_step"] and env["schema_version"] == 2 and cli.calls == []
    assert set(env["data"]["exit_codes"]) == {"0", "1", "2", "3", "4", "5", "6"}


def test_doctor_live_healthy_makes_one_request_without_redirect(cli, capsys, monkeypatch):
    sent = []

    def request(self, method, url, **kw):
        sent.append(kw["allow_redirects"])
        return Resp(200, {"id": "1000001", "name": "Example"})

    monkeypatch.setattr(requests.Session, "request", request)
    cli.refresh_session = lambda s: pytest.fail("healthy reads do not renew")
    code, env = run(cli, capsys, monkeypatch, "--json", "doctor", "--live")
    assert code == 0 and env["data"]["live"] == "reachable" and sent == [False]


def test_usage_error_envelope(cli, capsys, monkeypatch):
    code, env = run(cli, capsys, monkeypatch, "--json", "no-such-command")
    assert code == 2 and env["outcome"] == "usage"
    assert set(env["error"]) >= {"code", "message", "retryable", "write_happened", "next_step"}


@pytest.mark.parametrize("argv, word, fix", [
    (["doctr"], "doctr", "Did you mean `milanuncios doctor --json`?"),
    (["doctor", "--liev"], "--liev", "Did you mean `milanuncios doctor --live --json`?"),
    (["doctor", "--zzz"], "--zzz", "Run `milanuncios doctor --help`."),
])
def test_usage_errors_name_the_fix(cli, capsys, monkeypatch, argv, word, fix):
    code, env = run(cli, capsys, monkeypatch, *argv, "--json")
    assert code == 2 and word in env["error"]["message"] and env["error"]["next_step"] == fix and cli.calls == []


@pytest.mark.parametrize("flag", ["--conf", "--con", "--dry"])
def test_abbreviated_flags_rejected(cli, capsys, monkeypatch, flag):
    code, env = run(cli, capsys, monkeypatch, "--json", "pause", SENT, flag)
    assert code == 2 and env["outcome"] == "usage"


def test_blocked_halts_and_stores_cooldown(cli, capsys, monkeypatch, tmp_path):
    cli.reply = lambda method, url: Resp(429, headers={"Retry-After": "120"})
    code, env = run(cli, capsys, monkeypatch, "--json", "ads-count")
    assert code == 5 and env["outcome"] == "halted" and (tmp_path / "halt").exists()
    sent = len(cli.calls)
    code, env = run(load(cli.calls), capsys, monkeypatch, "--json", "ads-count")
    assert code == 5 and len(cli.calls) == sent  # the cool-down stops the next command before it sends


def test_a_block_that_says_retry_after_0_still_waits_a_minute(cli, capsys, monkeypatch):
    cli.reply = lambda method, url: Resp(429, headers={"Retry-After": "0"})
    assert run(cli, capsys, monkeypatch, "--json", "ads-count")[0] == 5 and cli.halt_until() > cli.time.time() + 50


def test_upstream_error(cli, capsys, monkeypatch):
    cli.reply = lambda method, url: Resp(500, {"error": "boom"})
    code, env = run(cli, capsys, monkeypatch, "--json", "ads-count")
    assert code == 4 and env["outcome"] == "upstream_error" and env["error"]["write_happened"] is False


def test_writes_never_follow_redirects(cli):
    seen = {}
    s = types.SimpleNamespace(uid="1", request=lambda method, url, **kw: seen.update(kw) or Resp())
    cli.DRY = False
    cli.send(s, "POST", "https://classifieds.gw.milanuncios.com/x", write=True, json={})
    assert seen["allow_redirects"] is False


def fixture(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_ads_parser_on_fixture(cli, capsys, monkeypatch):
    cli.reply = lambda method, url: Resp(200, fixture("ads.json"))
    code, env = run(cli, capsys, monkeypatch, "--json", "ads")
    assert code == 0 and env["data"][0]["legacy_id"] == 910030001 and env["data"][0]["photos"] == 1


def test_search_parser_on_fixture(cli, capsys, monkeypatch):
    cli.reply = lambda method, url: Resp(200, fixture("search.json"))
    code, env = run(cli, capsys, monkeypatch, "--json", "search", "bicicleta")
    assert code == 0 and env["data"][0]["price"] == 83 and env["data"][0]["location"] == "Villa Ejemplo" and env["total"] == 1


def test_chats_parser_on_fixture(cli, capsys, monkeypatch):
    cli.reply = lambda method, url: Resp(200, {"sessionToken": "synthetic"} if url.endswith("/session-token") else fixture("channels.json"))
    code, env = run(cli, capsys, monkeypatch, "--json", "chats")
    row = env["data"][0]
    assert code == 0 and row["with"] == "Interlocutora ficticia" and row["last_from"] == "Interlocutora ficticia" and row["unread"] == 1 and row["last_id"] == "fixture-message"


def test_every_command_has_help(cli):
    parsers = cli.command_parsers()
    assert len(parsers) > 200
    assert [n for n, q in parsers.items() if not (q.description or "").strip()] == []


def test_drift_offline_checks_reference(cli, capsys, monkeypatch):
    code, env = run(cli, capsys, monkeypatch, "--json", "drift")
    assert code == 0 and env["ok"] and env["error"] is None and env["data"]["live"] is False and env["data"]["drift"] is False and cli.calls == []


@pytest.mark.filterwarnings("ignore::UserWarning")
def test_network_is_blocked():
    import socket
    with pytest.raises(Exception, match="(?i)socket"):
        socket.create_connection(("192.0.2.1", 443), timeout=1)


def test_config_example_uses_generic_paths(tmp_path, monkeypatch):
    folder = tmp_path / "milanuncios-cli"
    folder.mkdir()
    (folder / "config").write_text((ROOT / "config.example").read_text())
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    for name in ("MILANUNCIOS_STATE", "MILANUNCIOS_CHROME_PROFILE"):
        monkeypatch.delenv(name, raising=False)
    m = load([])
    assert (m.PROFILE, m.STATE) == (os.path.expanduser("~/.config/google-chrome"), os.path.expanduser("~/.local/state/milanuncios"))


def test_settings_env_then_config_file_then_default(tmp_path, monkeypatch):
    (tmp_path / "milanuncios-cli").mkdir()
    (tmp_path / "milanuncios-cli/config").write_text('# comment\nMILANUNCIOS_CHROME_PROFILE="/p/from-file"\nMILANUNCIOS_ACCOUNT=ab\n')
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    for name in ("MILANUNCIOS_CHROME_PROFILE", "MILANUNCIOS_BROWSER_CMD"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("MILANUNCIOS_BROWSER_CMD", "chrome-ensure me")
    m = load([])
    assert (m.PROFILE, m.ACCOUNT, m.BROWSER_CMD) == ("/p/from-file", "AB", "chrome-ensure me")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "none"))
    assert load([]).PROFILE.endswith("/.config/google-chrome")


RESET = "authentication-auth-reset-password-post"


@pytest.mark.parametrize("argv", [
    [RESET, "--data", '{"password": "SYNTHETIC_CANARY"}'],
    [RESET, "--data", '{"a": [{"refresh_token": "SYNTHETIC_CANARY"}]}'],
    [RESET, "--param", "token=SYNTHETIC_CANARY"],
    ["search-save", "x", "--category", "507", "--target", "api_key=SYNTHETIC_CANARY"],
])
def test_secrets_on_argv_are_refused(cli, capsys, monkeypatch, argv):
    code, env = run(cli, capsys, monkeypatch, "--json", *argv)
    assert (code, env["outcome"]) == (2, "usage") and "stdin" in env["error"]["next_step"] and cli.calls == []
    assert "SYNTHETIC_CANARY" not in json.dumps(env)


def test_data_stdin_carries_secret_bodies(cli, capsys, monkeypatch):
    monkeypatch.setattr(sys, "stdin", io.StringIO('{"password": "SYNTHETIC_CANARY"}'))
    code, env = run(cli, capsys, monkeypatch, "--json", RESET, "--data-stdin")
    assert (code, env["outcome"]) == (0, "preview") and "SYNTHETIC_CANARY" not in json.dumps(env) and cli.calls == []


def test_preview_shows_the_whole_request(cli, capsys, monkeypatch):
    """The approved preview is the exact request: query kept, long body not truncated."""
    long = "x" * 3000
    code, env = run(cli, capsys, monkeypatch, "--json", RESET, "--param", "page=2", "--data", json.dumps({"note": long}))
    req = env["data"]["requests"][0]
    assert code == 0 and req["url"].endswith("?page=2") and req["body"] == {"note": long} and cli.calls == []


def test_docs_name_the_way_to_pass_secret_bodies():
    assert all("--data-stdin" in (ROOT / name).read_text() for name in ("README.md", "skill/SKILL.md"))


def test_verification_token_comes_from_stdin(cli, capsys, monkeypatch):
    code, env = run(cli, capsys, monkeypatch, "--json", "email-verify", "a-token-on-argv")
    assert code == 2 and "a-token-on-argv" not in json.dumps(env)
    monkeypatch.setattr(sys, "stdin", io.StringIO('{"token": "verification-secret"}'))
    code, env = run(cli, capsys, monkeypatch, "--json", "email-verify", "--data-stdin")
    assert code == 0 and env["outcome"] == "preview"
    assert "verification-secret" not in json.dumps(env) and cli.calls == []


@pytest.mark.parametrize("command", ["favorites", "me", "listings", "inbox"])
def test_a_read_without_a_session_logs_in_with_the_password(cli, capsys, monkeypatch, command):
    monkeypatch.setenv("MILANUNCIOS_EMAIL", "user@example.test"); monkeypatch.setenv("MILANUNCIOS_PASSWORD", "synthetic")
    m = load(cli.calls, logged_in=False); m.reply = cli.reply
    run(m, capsys, monkeypatch, "--json", command)
    assert any(c[1].endswith("/v4/auth/token") for c in cli.calls)  # was exit 3 "no Milanuncios session" without a request


def test_the_uv_header_and_the_package_name_the_same_dependencies():
    header = CLI.read_text(encoding="utf-8").split("# dependencies = ", 1)[1].split("\n", 1)[0]
    assert json.loads(header) == tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["dependencies"]


def test_live_request_refused_outside_a_mise_install(cli, monkeypatch, capsys):
    from cli_session import NotInstalled, installed
    monkeypatch.setattr(installed, "INSTALLS", Path("/nonexistent"))
    with pytest.raises(NotInstalled), cli.pace():
        cli.requests.get("https://example.invalid")
    assert cli.calls == [] and "not from a mise install" in capsys.readouterr().err


def test_every_request_is_counted_and_a_full_count_says_busy_and_sends_nothing(tmp_path, capsys, monkeypatch):
    calls = []
    cli = load(calls)
    sent = []
    session = types.SimpleNamespace(uid=None, request=lambda method, url, **kw: sent.append(url) or Resp())
    assert cli.send(session, "GET", "https://example.invalid/x") == {}
    assert len(json.loads((tmp_path / "counts/milanuncios.json").read_text())) == len(sent) == 1
    (tmp_path / "caps.json").write_text(json.dumps({"milanuncios": {"hour": 1}}))
    with pytest.raises(cli.CliError) as stop:
        cli.send(session, "GET", "https://example.invalid/x")
    assert (stop.value.code, stop.value.outcome, len(sent)) == (5, "busy", 1)
    cli.STAGES.append({"request": "POST x", "landed": True})  # a write has left: the read that proves it goes
    assert cli.send(session, "GET", "https://example.invalid/x") == {} and len(sent) == 2


def test_a_full_count_says_busy_in_reason_and_waits_without_the_lock(cli, capsys, monkeypatch, tmp_path):
    import fcntl
    import json as js

    from cli_session import pacing

    pacing.CAPS.write_text(js.dumps({"milanuncios": {"hour": 1}}))
    pacing.Count("milanuncios", cli.ACCOUNT.lower()).take()
    code, out = run(cli, capsys, monkeypatch, "ads-count", "--json")
    assert (code, out["outcome"], out["error"]["reason"], out["error"]["write_happened"]) == (5, "busy", "busy", False)
    assert cli.calls == [] and not cli.halt_until()  # a full count halts nothing

    locked = []

    def nap(seconds):  # room appears during the wait: the clock file must be free meanwhile
        if locked:
            return  # the pause between two requests is taken inside the slot, as always
        with open(tmp_path / "clock", "a") as f:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        locked.append(seconds)
        pacing.CAPS.write_text("{}")

    pacing.CAPS.write_text(js.dumps({"milanuncios": {"30s": 1}}))
    cli.reply = lambda *_: Resp(body={"classifiedsCount": {"active": 1, "paused": 0, "soldOnSite": 0}})
    cli.time = types.SimpleNamespace(sleep=nap, time=__import__("time").time)
    code, out = run(cli, capsys, monkeypatch, "ads-count", "--json")
    assert code == 0 and locked and len(cli.calls) == 1
