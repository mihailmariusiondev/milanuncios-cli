"""Chaos matrix: every failure mode ends in its documented exit code (3 auth, 4 upstream/drift, 5 STOP), never in a false ok.
Rows that already live elsewhere: no session (test_login::test_no_credentials_and_no_jar_is_exit_3), 403/429/captcha stop and next-read block
(test_tasks::test_stop_tells_agent_to_wait_and_blocks_the_next_read), network down (test_network_error_next_step_and_retry), required-field
drift (test_required_fields_fail_at_their_path), 401 renewal (test_401_read_renews_once)."""
import json
import os
import signal
import time
import types

import pytest
import requests

from test_cli import ROOT, SESSION, Resp, cli, fixture, load, run  # noqa: F401  (cli is a fixture)

ADS = ["--json", "ads-count"]


def test_401_that_cannot_be_renewed_ends_in_auth_not_ok(cli, capsys, monkeypatch):
    # Nothing is patched: the refresh-token call is refused like a dead refresh cookie.
    cli.reply = lambda *_: Resp(401)
    code, env = run(cli, capsys, monkeypatch, *ADS)
    assert (code, env["ok"], env["outcome"], env["error"]["write_happened"]) == (3, False, "auth", False)
    assert [m for m, _ in cli.calls].count("GET") == 1  # the unrenewed read was not retried


def test_cool_down_on_disk_stops_before_any_request(cli, capsys, monkeypatch, tmp_path):
    (tmp_path / "halt").write_text(str(time.time() + 600))
    code, env = run(cli, capsys, monkeypatch, *ADS)
    assert (code, env["outcome"], cli.calls) == (5, "halted", [])
    assert not env["error"]["retryable"] and "wait until" in env["error"]["next_step"]


def test_an_expired_cool_down_lets_one_read_through(cli, capsys, monkeypatch, tmp_path):
    (tmp_path / "halt").write_text(str(time.time() - 5))
    cli.reply = lambda *_: Resp(body={"classifiedsCount": {"active": 1, "paused": 0, "soldOnSite": 0}})
    assert run(cli, capsys, monkeypatch, *ADS)[0] == 0 and len(cli.calls) == 1


def test_json_answer_mentioning_captcha_is_not_a_stop(cli, capsys, monkeypatch, tmp_path):
    # incident: a captcha word inside a JSON body halted every later command for an hour
    cli.reply = lambda *_: Resp(body={"classifiedsCount": {"active": 1, "paused": 0, "soldOnSite": 0}, "note": "captcha"})
    code, env = run(cli, capsys, monkeypatch, *ADS)
    assert code == 0 and not (tmp_path / "halt").exists()


def test_html_instead_of_json_is_never_ok(cli, capsys, monkeypatch):
    response = Resp(200, headers={"content-type": "text/html"})
    response.text, response.content = "<html>mantenimiento</html>", b"<html>mantenimiento</html>"
    response.json = lambda: (_ for _ in ()).throw(ValueError("not json"))
    cli.reply = lambda *_: response
    code, env = run(cli, capsys, monkeypatch, *ADS)
    assert code in (1, 4) and env["ok"] is False


@pytest.mark.parametrize("failure", ["503", "timeout"])
def test_write_that_may_have_landed_is_unconfirmed_never_ok(cli, capsys, monkeypatch, failure):
    import requests

    def reply(method, url):
        if method == "GET":
            return Resp(body=fixture("ads.json")) if "ads" in url else Resp()
        if failure == "timeout":
            raise requests.Timeout()
        return Resp(503)
    cli.reply = reply
    code, env = run(cli, capsys, monkeypatch, "--json", "listing", "pause", "123", "--confirm")
    assert (code, env["ok"], env["outcome"], env["error"]["write_happened"]) == (6, False, "unconfirmed", "unknown")
    assert [method for method, _ in cli.calls].count("PUT") == 1  # sent once, never retried


def page(text, status=200, ctype="text/html"):
    r = Resp(status, headers={"content-type": ctype})
    r.text, r.content = text, text.encode()
    r.json = lambda: (_ for _ in ()).throw(ValueError("not json"))
    return r


@pytest.mark.parametrize("argv", [["contact", "555", "hola, sigue disponible?"], ["listing", "renew", "123"]])
@pytest.mark.parametrize("answer", ["interruption", "captcha", "maintenance", "timeout", "503"])
def test_contact_and_renew_without_a_clear_answer_are_unconfirmed(cli, capsys, monkeypatch, argv, answer):
    """A bot wall or an error page with HTTP 200 counted as a completed write."""
    import requests
    answers = {"interruption": page("<html><title>x</title><body>Pardon Our Interruption</body></html>"), "captcha": page("<title>captcha</title>"),
               "maintenance": page("<html>mantenimiento</html>"), "503": Resp(503)}

    def reply(method, url):
        if method == "POST" and answer == "timeout":
            raise requests.Timeout()
        return answers[answer] if method == "POST" else Resp()
    cli.reply = reply
    code, env = run(cli, capsys, monkeypatch, "--json", *argv, "--confirm")
    assert (code, env["exit_code"], env["ok"], env["outcome"], env["error"]["write_happened"]) == (6, 6, False, "unconfirmed", "unknown")
    assert not env["error"]["retryable"] and env["error"]["next_step"].startswith("not confirmed")
    assert [method for method, _ in cli.calls].count("POST") == 1
    assert (cli.halt_until() > cli.time.time()) == (answer == "captcha")  # the captcha's cool-down is still stored


@pytest.mark.parametrize("answer", ["403", "429", "captcha-405"])
def test_a_write_the_site_blocks_is_unconfirmed_and_stores_the_cool_down(cli, capsys, monkeypatch, answer):
    """A 403 has come back for a change that was applied."""
    answers = {"403": Resp(403), "429": Resp(429), "captcha-405": page("<title>captcha</title>", 405)}
    cli.reply = lambda method, url: answers[answer] if method == "POST" else Resp()
    code, env = run(cli, capsys, monkeypatch, "--json", "listing", "renew", "123", "--confirm")
    error = env["error"]
    assert (code, env["outcome"], error["code"], error["write_happened"], error["retryable"]) == (6, "unconfirmed", "upstream", "unknown", False)
    assert "cool-down" in error["next_step"] and "milanuncios listing show ID" in error["next_step"]
    sent = len(cli.calls)
    code, env = run(cli, capsys, monkeypatch, "--json", "listing", "renew", "123", "--confirm")
    assert (code, env["error"]["write_happened"], len(cli.calls)) == (5, False, sent)  # the cool-down was already running: nothing was sent


@pytest.mark.parametrize("argv", [["contact", "555", "hola, sigue disponible?"], ["listing", "renew", "123"]])
@pytest.mark.parametrize("answer", ["json", "empty"])
def test_contact_and_renew_answered_by_the_api_are_ok(cli, capsys, monkeypatch, argv, answer):
    cli.reply = lambda method, url: Resp(body={"id": "x"}) if answer == "json" else page("", 204, "")
    code, env = run(cli, capsys, monkeypatch, "--json", *argv, "--confirm")
    assert (code, env["ok"], cli.write_happened()) == (0, True, True)


@pytest.mark.parametrize("data, code, landed", [(None, 0, True), ("synthetic-picture-key", 4, False)])
def test_the_contact_form_tells_a_sent_message_from_a_picture_to_copy(cli, capsys, monkeypatch, data, code, landed):
    seen = []
    cli.reply = lambda method, url: seen.append(url) or Resp(body={"status": "ok", "data": data})
    got, env = run(cli, capsys, monkeypatch, "--json", "mensajes-contactaranunciante-post", "--data", '{"id": "555", "nombre": "Ana", "email": "ana@example.com", "mensaje": "hola"}', "--confirm")
    assert (got, env["ok"], cli.write_happened(), len(seen)) == (code, code == 0, landed, 1), env


@pytest.mark.parametrize("stop", ["bug", "interrupt", "sigterm"])
def test_whatever_stops_the_command_once_the_write_left_is_unconfirmed(cli, capsys, monkeypatch, stop):
    def reply(method, url):
        if stop == "sigterm": os.kill(os.getpid(), signal.SIGTERM)
        raise ZeroDivisionError if stop == "bug" else KeyboardInterrupt
    cli.reply = reply
    old = signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(RuntimeError("nobody turned SIGTERM into an envelope")))
    try:
        code, env = run(cli, capsys, monkeypatch, "--json", "listing", "renew", "123", "--confirm")
        assert (code, env["outcome"], env["error"]["write_happened"], len(cli.calls)) == (6, "unconfirmed", "unknown", 1), env
        cli.STAGES.clear()  # a new process: the same stop in a read wrote nothing
        code, env = run(cli, capsys, monkeypatch, "--json", "ads-count")
        assert (code, env["outcome"], env["error"]["write_happened"]) == (1, "local_error", False)
    finally:
        signal.signal(signal.SIGTERM, old)


@pytest.mark.parametrize("answer", [Resp(200, {"errors": [{"code": "x"}]}), Resp(302), Resp(200, {}, {"content-type": "application/captcha+json"})])
def test_only_the_expected_answer_counts_as_done(cli, capsys, monkeypatch, answer):
    cli.reply = lambda *_: answer
    code, env = run(cli, capsys, monkeypatch, "--json", "listing", "renew", "123", "--confirm")
    assert (code, env["outcome"], env["error"]["writes"][0]["landed"]) == (6, "unconfirmed", None)
    assert "milanuncios listings" in env["error"]["next_step"]


@pytest.mark.parametrize(("argv", "after"), [(["listing", *argv], after) for argv in (["pause", "910030001"], ["edit", "910030001", "--price", "7"], ["delete", "910030001"])
                                            for after in ("unchanged", "gone", "blocked") if (argv[0], after) != ("delete", "gone")])  # a deleted ad that is gone is the success
def test_a_change_accepted_but_not_shown_is_unconfirmed(cli, capsys, monkeypatch, argv, after):
    ads, wrote = fixture("ads.json"), []
    ads["ads"][0].update(location={"locality": {"id": 1}, "province": {"id": 1}}, description="d", price=5, category=507)

    def reply(method, url):
        if method != "GET":
            wrote.append(method)
            return Resp()
        if wrote and after == "blocked": return Resp(403)
        if url.endswith("/media"): return Resp(body={"media": {"images": []}})
        return Resp(body={"ads": []} if "status=ACTIVE" not in url or wrote and after == "gone" else ads)
    cli.reply = reply
    code, env = run(cli, capsys, monkeypatch, "--json", *argv, "--confirm")
    error = env["error"]
    assert (code, env["outcome"], error["code"], error["write_happened"], error["retryable"], len(wrote)) == (6, "unconfirmed", "upstream", "unknown", False, 1)
    assert "milanuncios listing show ID" in error["next_step"] and ("cool-down" in error["next_step"]) == (after == "blocked")


def test_an_unclear_message_is_not_hidden_by_the_attachment_that_landed(cli, capsys, monkeypatch, tmp_path):
    photo = tmp_path / "a.jpg"; photo.write_bytes(b"\xff\xd8\xff")
    chats = fixture("channels.json")
    chats["channels"][0]["channel"]["config"] = {"max_message_length": 500}

    def reply(method, url):
        if url.endswith("/session-token"): return Resp(body={"sessionToken": "synthetic"})
        if url.endswith("/image"): return Resp(body={"file": "https://example.invalid/a.jpg"})
        if url.endswith("/message"): return Resp(503)
        return Resp(body=chats if url.endswith("/channels") else chats["channels"][0])
    cli.reply = reply
    key = chats["channels"][0]["channel"]["id"]
    code, env = run(cli, capsys, monkeypatch, "--json", "reply", key, "hola", "--attach", str(photo), "--confirm")
    assert [w["landed"] for w in env["error"]["writes"] or []] == [True, None], env
    assert (code, env["outcome"]) == (6, "unconfirmed") and env["error"]["write_happened"] == "unknown"


def chrome_with(cli, **cookies):
    cli.chrome_cookies = lambda: {k: types.SimpleNamespace(value=v, expires=None) for k, v in {**SESSION, **cookies}.items()}


def test_a_stale_bot_check_cookie_is_replaced_from_the_user_chrome_and_the_read_repeats_once(cli, capsys, monkeypatch):
    seen = []

    def send(session, method, url, **kw):
        seen.append(session.cookies.get("reese84"))
        if session.cookies.get("reese84") != "newer":
            return interruption()
        return Resp(200, {"id": "1000001", "name": "Example"})
    chrome_with(cli, reese84="stale")
    cli.stored_cookies()  # the first copy seeds the jar with the stale token
    chrome_with(cli, reese84="newer")
    monkeypatch.setattr(requests.Session, "request", send)
    code, env = run(cli, capsys, monkeypatch, "--json", "doctor", "--live")
    assert seen == ["stale", "newer"] and not os.path.exists(os.path.join(cli.STATE, "halt"))


def test_the_same_bot_check_cookie_in_the_user_chrome_is_a_stop_with_a_cool_down(cli, capsys, monkeypatch):
    chrome_with(cli, reese84="stale")
    cli.stored_cookies()
    seen = []
    monkeypatch.setattr(requests.Session, "request", lambda session, method, url, **kw: (seen.append(url), interruption())[1])
    code, env = run(cli, capsys, monkeypatch, "--json", "doctor", "--live")
    assert code == 5 and len(seen) == 1 and os.path.exists(os.path.join(cli.STATE, "halt"))


def interruption():
    r = Resp(403)
    r.headers["content-type"] = "text/html"
    r.text = "<html><title>x</title><body>Pardon Our Interruption</body></html>"
    return r


def test_user_agent_is_the_user_chromes_own(cli, tmp_path, monkeypatch):
    (tmp_path / "chrome").mkdir(); (tmp_path / "chrome/Last Version").write_text("188.0.1.2")
    monkeypatch.setattr(cli, "PROFILE", str(tmp_path / "chrome"))
    assert cli.chrome_major(cli.PROFILE) == 188
    monkeypatch.setattr(cli, "PROFILE", str(tmp_path / "no-chrome"))
    assert cli.chrome_major(cli.PROFILE) > 0  # no Last Version: the library fallback, not Chrome/0.0.0.0


def test_a_401_never_swaps_in_another_accounts_chrome_session(cli, capsys, monkeypatch):
    cli.stored_cookies()  # seeds the jar with ma_uid 1000001
    chrome_with(cli, ma_uid="2000002", ASC="other-account")
    cli.reply = lambda *_: Resp(401)
    code, env = run(cli, capsys, monkeypatch, *ADS)
    assert code == 3 and json.load(open(cli.COOKIE_FILE))["ma_uid"]["value"] == "1000001" and [m for m, _ in cli.calls].count("GET") == 1


def test_a_401_with_a_named_account_and_another_chrome_login_is_exit_3(cli, capsys, monkeypatch):
    cli.stored_cookies()
    monkeypatch.setattr(cli, "ACCOUNT", "AB")
    chrome_with(cli, ma_uid="2000002", ASC="other-account")
    cli.reply = lambda *_: Resp(401)
    code, env = run(cli, capsys, monkeypatch, *ADS)
    assert code == 3 and "another Milanuncios account" in env["error"]["message"] and json.load(open(cli.COOKIE_FILE))["ma_uid"]["value"] == "1000001"


def test_a_401_with_the_same_chrome_account_still_copies_its_newer_session(cli, capsys, monkeypatch):
    cli.stored_cookies()
    chrome_with(cli, ASC="newer")
    cli.reply = lambda method, url: Resp(401) if len(cli.calls) == 1 else Resp(body={"classifiedsCount": {"active": 1, "paused": 0, "soldOnSite": 0}})
    code, env = run(cli, capsys, monkeypatch, *ADS)
    assert code == 0 and json.load(open(cli.COOKIE_FILE))["ASC"]["value"] == "newer"


def test_any_yt_dlp_error_means_no_chrome_cookies_so_a_403_still_halts(cli, monkeypatch):
    module = types.ModuleType("yt_dlp.cookies")
    module.extract_cookies_from_browser = lambda browser, path: 1 / 0
    monkeypatch.setitem(__import__("sys").modules, "yt_dlp.cookies", module)
    assert load([], logged_in=False).chrome_cookies() == {}


def test_a_named_account_without_a_jar_never_takes_the_user_chromes_session(cli, capsys, monkeypatch):
    monkeypatch.setattr(cli, "ACCOUNT", "ALT")  # the user's Chrome (fixture) is signed in as ma_uid 1000001
    code, env = run(cli, capsys, monkeypatch, *ADS)
    assert code == 3 and cli.calls == []
    assert not os.path.exists(cli.COOKIE_FILE) or set(json.load(open(cli.COOKIE_FILE))) <= {"reese84"}  # never Chrome's login
    assert cli.recopy(cli.web_session(anon=True), ["ma_uid", "ma_refresh_token"]) is False
