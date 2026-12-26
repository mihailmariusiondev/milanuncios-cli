"""Password login over plain HTTP: no Chrome, the cookie jar keeps the session, the failures end in the documented exits."""
import json
import os
import stat
import time
from types import SimpleNamespace

import pytest
import requests

from test_cli import Resp, cli, load, run  # noqa: F401  (cli is a fixture)
from test_tasks import synthetic_jwt


def logged_out(cli, monkeypatch, bot_check=True):
    cli.chrome_cookies = lambda: {"reese84": SimpleNamespace(value="session", expires=None)} if bot_check else {}
    monkeypatch.setenv("MILANUNCIOS_EMAIL", "someone@example.invalid")
    monkeypatch.setenv("MILANUNCIOS_PASSWORD", "synthetic-password")


def transport(monkeypatch, auth, sent):
    bearer = synthetic_jwt(int(time.time()) + 30)

    def request(session, method, url, **kw):
        sent.append((method, url, kw.get("json"), {c.name for c in session.cookies}, kw.get("headers", {}).get("X-Adevinta-Bearer")))
        if url.endswith("/v4/auth/token"):
            if auth.status_code == 200:
                session.cookies.set("ma_refresh_token", "refresh-synthetic", domain=".milanuncios.com")
                return Resp(body={"userId": "1000009", "session": {"accessToken": {"token": bearer}}})
            return auth
        return Resp(body={"id": "1000009", "name": "Example"})

    monkeypatch.setattr(requests.Session, "request", request)
    return bearer


def test_password_login_sends_the_grant_keeps_the_jar_and_never_opens_chrome(cli, capsys, monkeypatch):
    logged_out(cli, monkeypatch)
    sent = []
    bearer = transport(monkeypatch, Resp(), sent)
    code, env = run(cli, capsys, monkeypatch, "--json", "doctor", "--live")
    assert (code, env["outcome"]) == (0, "ok")
    method, url, body, cookies, _ = sent[0]
    assert url.endswith("/v4/auth/token") and body == {"loginIdentifier": "someone@example.invalid", "password": "synthetic-password", "clientId": "all-ma--web", "grantType": "password"}
    assert cookies == {"reese84"}  # the session cookie of the bootstrap rides along
    assert sent[1][4] == bearer and sent[1][1].endswith("/users/1000009/profiles/private")  # the answer's bearer and id are used at once
    jar = json.loads(open(cli.COOKIE_FILE).read())
    assert {"reese84", "ma_refresh_token", "ma_uid"} <= set(jar) and jar["ma_uid"]["value"] == "1000009"
    assert stat.S_IMODE(os.stat(cli.COOKIE_FILE).st_mode) == 0o600
    assert "synthetic-password" not in json.dumps(env) and "synthetic-password" not in open(cli.COOKIE_FILE).read()
    cli.chrome_cookies = lambda: pytest.fail("the next run reads the jar, not Chrome")
    assert set(cli.stored_cookies()) >= {"ma_uid", "ma_refresh_token"}


def test_wrong_password_is_exit_3_and_stops_this_accounts_logins_for_an_hour(cli, capsys, monkeypatch):
    logged_out(cli, monkeypatch)
    sent = []
    transport(monkeypatch, Resp(401, {"errors": [{"code": "ms-ma--authentication.invalid-login-credentials"}]}), sent)
    code, env = run(cli, capsys, monkeypatch, "--json", "doctor", "--live")
    assert (code, env["outcome"]) == (3, "auth") and 3500 < cli.login_halt_until() - time.time() <= 3600 and cli.halt_until() == 0
    assert len(sent) == 1 and "synthetic-password" not in json.dumps(env)


def test_interruption_page_is_exit_5_and_says_what_to_do(cli, capsys, monkeypatch):
    logged_out(cli, monkeypatch, bot_check=False)
    page = Resp(403, headers={"content-type": "text/html; charset=utf-8"})
    page.text = "<html><noscript><title>Pardon Our Interruption</title></noscript></html>"
    transport(monkeypatch, page, [])
    code, env = run(cli, capsys, monkeypatch, "--json", "doctor", "--live")
    assert (code, env["outcome"]) == (5, "halted")
    assert "session" in env["error"]["message"] and "cookie jar" in env["error"]["next_step"]


def test_a_dead_refresh_cookie_logs_in_again_with_the_password(cli, capsys, monkeypatch):
    monkeypatch.setenv("MILANUNCIOS_EMAIL", "someone@example.invalid")
    monkeypatch.setenv("MILANUNCIOS_PASSWORD", "synthetic-password")
    bearer = synthetic_jwt(int(time.time()) + 30)
    grants = []

    def request(session, method, url, **kw):
        if url.endswith("/v4/auth/token"):
            grants.append(kw["json"]["grantType"])
            return Resp(401) if kw["json"]["grantType"] == "refresh_token" else Resp(body={"userId": "1000001", "session": {"accessToken": {"token": bearer}}})
        return Resp(body={"id": "1000001", "name": "Example"}) if kw.get("headers", {}).get("X-Adevinta-Bearer") == bearer else Resp(401)

    monkeypatch.setattr(requests.Session, "request", request)
    code, env = run(cli, capsys, monkeypatch, "--json", "doctor", "--live")
    assert (code, env["outcome"], grants) == (0, "ok", ["refresh_token", "password"])


@pytest.mark.parametrize(("refusal", "code", "grants"), [
    (503, 4, ["refresh_token"]), (408, 4, ["refresh_token"]), (requests.ConnectionError, 4, ["refresh_token"]),
    (400, 0, ["refresh_token", "password"]), ("another Chrome login", 0, ["refresh_token", "password"])])
def test_a_gateway_that_is_down_never_gets_the_password(cli, capsys, monkeypatch, refusal, code, grants):
    """Only a refused refresh cookie logs in again; a named account whose Chrome holds another login counts as refused."""
    jar = {k: SimpleNamespace(value=v, expires=None) for k, v in {"ma_uid": "1000009", "ma_refresh_token": "r", "ASC": synthetic_jwt(1)}.items()}
    if refusal == "another Chrome login":
        monkeypatch.setattr(cli, "ACCOUNT", "ALT"); refusal = 401
        cli.save_jar(jar)
    else: cli.chrome_cookies = lambda: jar
    prefix = f"MILANUNCIOS_{'ALT_' if cli.ACCOUNT else ''}"
    monkeypatch.setenv(prefix + "EMAIL", "someone@example.invalid"); monkeypatch.setenv(prefix + "PASSWORD", "synthetic-password")
    sent = []
    transport(monkeypatch, Resp(), [])
    working = requests.Session.request

    def request(session, method, url, **kw):
        if url.endswith("/v4/auth/token"): sent.append(kw["json"]["grantType"])
        if sent[-1:] != ["refresh_token"] or not url.endswith("/v4/auth/token"): return working(session, method, url, **kw)
        if refusal is requests.ConnectionError: raise refusal
        return Resp(refusal)
    monkeypatch.setattr(requests.Session, "request", request)
    assert (run(cli, capsys, monkeypatch, "--json", "doctor", "--live")[0], sent) == (code, grants)


def test_credentials_come_from_the_environment_then_the_named_file(cli, monkeypatch, tmp_path):
    file = tmp_path / "secrets.env"
    file.write_text("OTHER=1\nMILANUNCIOS_ALT_EMAIL='me@example.invalid'\nMILANUNCIOS_ALT_PASSWORD='p w'\n")
    monkeypatch.setenv("MILANUNCIOS_ACCOUNT", "alt")
    monkeypatch.setenv("MILANUNCIOS_ENV_FILE", str(file))
    m = load([])
    assert m.credentials() == ("me@example.invalid", "p w") and m.COOKIE_FILE.endswith("cookies-alt.json")
    monkeypatch.setenv("MILANUNCIOS_ALT_PASSWORD", "from-env")
    assert m.credentials() == ("me@example.invalid", "from-env")


def test_no_credentials_and_no_jar_is_exit_3(cli, capsys, monkeypatch):
    cli.chrome_cookies = lambda: {}
    code, env = run(cli, capsys, monkeypatch, "--json", "ads-count")
    assert (code, env["outcome"], cli.calls) == (3, "auth", [])
    assert "email and password" in env["error"]["next_step"]


def test_a_named_account_logs_in_with_its_password_and_only_chromes_bot_check_cookie(cli, capsys, monkeypatch):
    monkeypatch.setattr(cli, "ACCOUNT", "ALT")
    cli.chrome_cookies = lambda: {k: SimpleNamespace(value=v, expires=None) for k, v in
                                  {"reese84": "session", "ma_uid": "1000001", "ma_refresh_token": "user-refresh"}.items()}
    monkeypatch.setenv("MILANUNCIOS_ALT_EMAIL", "someone@example.invalid")
    monkeypatch.setenv("MILANUNCIOS_ALT_PASSWORD", "synthetic-password")
    sent = []
    transport(monkeypatch, Resp(), sent)
    code, env = run(cli, capsys, monkeypatch, "--json", "doctor", "--live")
    assert code == 0 and sent[0][1].endswith("/v4/auth/token") and sent[0][3] == {"reese84"}
    jar = json.loads(open(cli.COOKIE_FILE).read())
    assert jar["ma_uid"]["value"] == "1000009" and jar["ma_refresh_token"]["value"] == "refresh-synthetic"


@pytest.mark.parametrize("body", [{"errors": [{"code": "ms-ma--authentication.login-blocked", "message": "No se ha podido entrar en la cuenta."}]}, {}])
def test_a_blocked_login_names_its_reason_and_stops_only_this_accounts_logins(cli, capsys, monkeypatch, body):
    logged_out(cli, monkeypatch)
    sent = []
    transport(monkeypatch, Resp(401, body), sent)
    code, env = run(cli, capsys, monkeypatch, "--json", "doctor", "--live")
    assert (code, env["outcome"]) == (3, "auth") and cli.halt_until() == 0 and cli.login_halt_until() > time.time()
    assert "email or password" not in env["error"]["message"] and len(sent) == 1
    assert ("No se ha podido" in env["error"]["message"]) == bool(body)
    code, env = run(cli, capsys, monkeypatch, "--json", "doctor", "--live")  # the next command does not try again
    assert (code, env["outcome"]) == (3, "auth") and len(sent) == 1 and "cool-down" in env["error"]["message"]
    code, env = run(cli, capsys, monkeypatch, "--json", "doctor")  # offline doctor shows it
    assert env["data"]["login_halt"]["active"] is True and env["data"]["halt"]["active"] is False
    monkeypatch.setattr(cli, "ACCOUNT", "TEST_OTHER")  # another account is not stopped
    assert cli.login_halt_until() == 0


@pytest.mark.parametrize("argv", [["contact", "1", "hola"], ["listing", "delete", "1000009"]])
def test_a_write_preview_never_logs_in(cli, capsys, monkeypatch, argv):
    """Every advanced write, not only the task ones: `contact` without --confirm sent the password."""
    logged_out(cli, monkeypatch)
    sent = []
    transport(monkeypatch, Resp(), sent)
    code, env = run(cli, capsys, monkeypatch, "--json", *argv)
    assert (code, env["outcome"], sent) == (0, "preview", [])


def test_search_sends_no_login_and_no_token_renewal(cli, capsys, monkeypatch):
    cli.chrome_cookies = lambda: {k: SimpleNamespace(value=v, expires=None) for k, v in
                                  {"reese84": "session", "ma_uid": "1000001", "ma_refresh_token": "refresh", "ASC": synthetic_jwt(1)}.items()}
    sent = []
    transport(monkeypatch, Resp(), sent)
    run(cli, capsys, monkeypatch, "--json", "search", "bici")
    assert [(url.split("?")[0].rsplit("/", 1)[1], cookies) for _, url, _, cookies, _ in sent] == [("listing", {"reese84"})]
