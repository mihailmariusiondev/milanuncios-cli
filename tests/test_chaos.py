"""Chaos matrix: every failure mode ends in its documented exit code (3 auth, 4 upstream/drift/unverified, 5 STOP), never in a false ok.
Rows that already live elsewhere: no session (test_cli::test_auth_error_without_session), 403/429/captcha stop and next-read block
(test_tasks::test_stop_tells_agent_to_wait_and_blocks_the_next_read), network down (test_network_error_next_step_and_retry), required-field
drift (test_required_fields_fail_at_their_path), 401 renewal (test_401_read_renews_once)."""
import json
import time

import pytest

from test_cli import ROOT, Resp, cli, fixture, run  # noqa: F401  (cli is a fixture)

ADS = ["--json", "ads-count"]


def test_401_that_cannot_be_renewed_ends_in_auth_not_ok(cli, capsys, monkeypatch):
    # Nothing is patched: the renewal (Chrome tab or refresh-token call, whichever the CLI uses) is refused like a closed Chrome or a dead refresh cookie.
    monkeypatch.syspath_prepend(str(ROOT))  # the script is exec'd outside its package: find publish_runtime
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
def test_write_that_may_have_landed_is_unverified_never_ok(cli, capsys, monkeypatch, failure):
    import requests

    def reply(method, url):
        if method == "GET":
            return Resp(body=fixture("ads.json")) if "ads" in url else Resp()
        if failure == "timeout":
            raise requests.Timeout()
        return Resp(503)
    cli.reply = reply
    code, env = run(cli, capsys, monkeypatch, "--json", "listing", "pause", "123", "--confirm")
    assert (code, env["ok"], env["outcome"], env["error"]["write_happened"]) == (4, False, "write_unverified", None)
    assert [method for method, _ in cli.calls].count("PUT") == 1  # sent once, never retried
