"""Task layer (the front door): help, the `api` layer, composites on synthetic fixtures, write tasks previewing without sending."""
import base64
import json
from contextlib import contextmanager
from types import SimpleNamespace
from urllib.parse import parse_qsl, urlsplit

import pytest
import requests

from test_cli import Resp, cli, fixture, run  # noqa: F401  (cli is a fixture)


def test_top_help_lists_only_tasks(cli):
    text = cli.p.format_help()
    for name in ("inbox", "listing edit", "listing create", "item AD_ID", "milanuncios api --help"):
        assert name in text
    for advanced in ("wallet-movements", "c2b-instant-offer", "profile-name", "ads-count"):
        assert advanced not in text
    sub = next(a for a in cli.p._actions if a.__class__.__name__ == "_SubParsersAction")
    verbs = next(a for a in sub.choices["listing"]._actions if a.__class__.__name__ == "_SubParsersAction").choices
    for _, rows in cli.TASK_GROUPS:  # every advertised command exists
        for usage, _ in rows:
            words = usage.split()
            assert set(words[0].split("|")) <= set(sub.choices), usage
            if words[0] == "listing": assert set(words[1].split("|")) <= set(verbs), usage


def test_api_layer_lists_and_runs_endpoint_commands(cli, capsys, monkeypatch):
    code, env = run(cli, capsys, monkeypatch, "--json", "api", "--help")
    assert code == 0 and "wallet-movements" in env["data"] and "inbox" not in env["data"] and len(env["data"]) > 200
    assert {"pause", "ad-edit", "ad-create", "activate", "ads"}.isdisjoint(env["data"])
    code, env = run(cli, capsys, monkeypatch, "--json", "api", "pause", "123")
    old = env["data"]["requests"][-1]
    code2, env = run(cli, capsys, monkeypatch, "--json", "listing", "pause", "123")
    assert code == code2 == 0 and env["data"]["requests"][-1] == old and cli.calls == []


@pytest.mark.parametrize("argv,method,tail", [(["pause", "123"], "PUT", "/123/status/PAUSED"), (["resume", "123"], "PUT", "/123/status/ACTIVE"), (["reserve", "123"], "POST", "/123/status/reserve"),
                                              (["unreserve", "123"], "POST", "/123/status/release"), (["delete", "123"], "DELETE", "/123?reason=OTHER"),
                                              (["renew", "123"], "POST", "products.gw.milanuncios.com/v3/classifieds/123/renew"),
                                              (["edit", "123", "--price", "40"], "PUT", None), (["photo-delete", "123", "1"], None, None)])
def test_listing_write_verbs_preview(cli, capsys, monkeypatch, argv, method, tail):
    code, env = run(cli, capsys, monkeypatch, "--json", "listing", *argv)
    assert (code, env["outcome"]) == (0, "preview") and env["data"]["requests"], argv
    if method: assert env["data"]["requests"][-1]["method"] == method
    if tail: assert env["data"]["requests"][-1]["url"].endswith(tail)
    assert cli.calls == []


def test_listing_edit_on_an_ad_without_price_or_condition(cli, capsys, monkeypatch):
    """A service ad has neither field: the edit sends neither, and the read-back does not ask for them."""
    ads, sent = fixture("ads.json"), []
    ad = ads["ads"][0]
    ad.pop("price"); ad.pop("itemCondition", None)
    ad.update(location={"locality": {"id": 1}, "province": {"id": 1}}, description="old", category=254)
    monkeypatch.setattr(cli.time, "sleep", lambda _: None)
    real = cli.gw

    def gw(s, method, *args, **kw):
        if method == "PUT":
            sent.append(kw["json"]); ad["description"] = kw["json"]["description"]
        return real(s, method, *args, **kw)
    monkeypatch.setattr(cli, "gw", gw)
    cli.reply = lambda method, url: Resp(200, {"media": {"images": []}} if url.endswith("/media") else ads if method != "GET" or "status=ACTIVE" in url else {"ads": []})
    code, env = run(cli, capsys, monkeypatch, "--json", "listing", "edit", "910030001", "--description", "new", "--confirm")
    assert (code, env["outcome"]) == (0, "ok"), env
    assert len(sent) == 1 and sent[0]["description"] == "new" and sent[0]["title"] == ad["title"] and not {"price", "itemCondition"} & set(sent[0])


@pytest.mark.parametrize("lost", [False, True])
def test_listing_edit_keeps_the_photos(cli, capsys, monkeypatch, lost):
    """The PUT replaces the ad: without its photos they went, and the edit still said ok. The ads list may not show them yet: the media route does."""
    ads, sent = fixture("ads.json"), []
    media = {"images": [{"id": "b", "sorting": 2}, {"id": "a", "sorting": 1}]}
    ad = ads["ads"][0]
    ad.update(location={"locality": {"id": 1}, "province": {"id": 1}}, description="old", category=254, media={"images": []})
    monkeypatch.setattr(cli.time, "sleep", lambda _: None)
    real = cli.gw

    def gw(s, method, *args, **kw):
        if method == "PUT":
            sent.append(kw["json"]); ad["description"] = "new"
            media["images"] = [] if lost else kw["json"].get("images", {}).get("images", [])
        return real(s, method, *args, **kw)
    monkeypatch.setattr(cli, "gw", gw)
    cli.reply = lambda method, url: Resp(200, {"media": media} if url.endswith("/media") else ads if method != "GET" or "status=ACTIVE" in url else {"ads": []})
    code, env = run(cli, capsys, monkeypatch, "--json", "listing", "edit", "910030001", "--description", "new", "--confirm")
    assert sent[0]["images"] == {"images": [{"id": "a", "sorting": 1}, {"id": "b", "sorting": 2}]}
    assert (code == 0) != lost and (not lost or "photos" in env["error"]["message"]), env


def test_listing_create_preview_is_network_free(cli, capsys, monkeypatch, tmp_path):
    photo = tmp_path / "a.jpg"; photo.write_bytes(b"x")
    code, env = run(cli, capsys, monkeypatch, "--json", "listing", "create", "--category", "1", "--title", "t", "--description", "d" * 20, "--price", "5", "--condition", "NEW", "--photo", str(photo))
    assert (code, env["outcome"]) == (0, "preview") and env["data"]["content_sha256"] and cli.calls == []
    assert env["data"]["body"]["userId"] == "<me>"
    assert env["data"]["body"]["transactionType"] == "OFFER"
    assert env["data"]["body"]["category"] == 1


def test_inbox_composes_unread_total_and_filter(cli, capsys, monkeypatch):
    cli.reply = lambda method, url: Resp(200, {"sessionToken": "synthetic"} if url.endswith("/session-token") else fixture("channels.json"))
    code, env = run(cli, capsys, monkeypatch, "--json", "inbox", "--unread")
    assert code == 0 and env["data"]["unread"] == 1 and env["data"]["chats"][0]["id"] == "fixture-thread"
    monkeypatch.setattr("sys.argv", ["milanuncios", "inbox", "--page", "2"])
    assert cli.main() == 0 and "1 unread messages on page 2, 1 of its chats shown" in capsys.readouterr().out
    code, env = run(cli, capsys, monkeypatch, "--json", "chats")
    assert isinstance(env["data"], list) and set(env["data"][0]) == {"id", "with", "ad", "unread", "last_at", "last_from", "last", "last_id"}


def test_listing_show_and_deliveries_and_item_read(cli, capsys, monkeypatch):
    ads = fixture("ads.json")
    cli.reply = lambda method, url: Resp(200, ads if "status=ACTIVE" in url else {"ads": []} if "/classifieds?" in url else {"images": []} if url.endswith("/media") else {"views": 1, "favorites": 0, "shares": 0})
    code, env = run(cli, capsys, monkeypatch, "--json", "listing", "show", "Bicicleta")
    assert code == 0 and env["data"]["ad"]["legacyId"] == 910030001 and set(env["data"]) == {"ad"} and not any(u.endswith("/media") for _, u in cli.calls)
    code, env = run(cli, capsys, monkeypatch, "--json", "listing", "stats", "910030001")
    assert code == 0 and cli.calls[-1][1].endswith("/v2/users/" + cli.calls[-1][1].split("/users/")[1].split("/")[0] + "/classifieds/910030001/stats")
    run(cli, capsys, monkeypatch, "--json", "deliveries", "--buyer")
    run(cli, capsys, monkeypatch, "--json", "item", "555")
    urls = [u for _, u in cli.calls]
    assert any("buyerId=" in u for u in urls) and any("anuncio.php?id=555" in u for u in urls)
    assert {m for m, _ in cli.calls} == {"GET"}


def test_an_exact_uuid_stops_the_lookup(cli, capsys, monkeypatch):
    cli.reply = lambda _, url: Resp(body=fixture("ads.json") if "status=" in url else {"media": {"images": []}})
    assert run(cli, capsys, monkeypatch, "--json", "listing", "photos", "fixture-owned-ad")[0] == 0
    assert [url.split("?")[0].rsplit("/", 1)[1] for _, url in cli.calls] == ["classifieds", "media"]


def test_an_empty_id_never_picks_the_only_ad_or_chat(cli, capsys, monkeypatch):
    cli.reply = lambda _, url: Resp(body=fixture("ads.json") if "status=ACTIVE" in url else {"ads": []})
    for argv in (["listing", "delete", ""], ["listing", "pause", " "], ["listing", "edit", "", "--price", "5"], ["reply", "", "hola"], ["hide", " "], ["mark-read", ""]):
        for confirm in ([], ["--confirm"]):
            assert run(cli, capsys, monkeypatch, "--json", *argv, *confirm)[0] == 2 and cli.calls == []


def test_an_id_never_changes_the_route(cli, capsys, monkeypatch):
    cli.reply = lambda _, url: Resp(body={"sessionToken": "synthetic"} if url.endswith("/session-token") else {})
    commands = (["profile"], ["item"], ["unfavorite"], ["saved-searches"], ["search-delete"], ["search-update", "--title", "t"], ["delete-message"], ["c2b-offer-update", "--data", "{}"],
                ["products-classifieds-renew-post"], ["addetail-classifieds"])
    for name, *rest in commands:
        for bad in ("", ".", "..", " . ", "\t", "\n", "\u00a0"):
            assert run(cli, capsys, monkeypatch, "--json", name, bad, *rest, "--confirm")[0] == 2 and cli.calls == [], (name, bad)
        for odd, quoted in (("1/..", "1%2F.."), ("%2e%2e", "%252e%252e"), ("1?x=1", "1%3Fx%3D1")):
            env = run(cli, capsys, monkeypatch, "--json", name, odd, *rest)[1]
            urls = [r["url"] for r in (env.get("data") or {}).get("requests", [])] if env["outcome"] == "preview" else [u for _, u in cli.calls]
            run(cli, capsys, monkeypatch, "--json", name, odd, *rest, "--confirm")
            urls += [u for _, u in cli.calls if not u.endswith(("/token", "/session-token"))]; cli.calls.clear()
            assert len(urls) > 1 and all(quoted in u and requests.Request("GET", u).prepare().url == u for u in urls), (name, urls)


def test_a_title_with_slashes_or_dots_still_names_an_ad_or_a_chat(cli, capsys, monkeypatch):
    ads, chats = fixture("ads.json"), fixture("channels.json")
    ads["ads"][0]["title"] = "Mesa 1/2 ... roble"; chats["channels"][0]["channel"]["extra_data"]["name"] = "Mesa 1/2 ... roble"
    cli.reply = lambda _, url: Resp(body=ads if "status=ACTIVE" in url else {"ads": []} if "status=" in url else {"sessionToken": "synthetic"} if url.endswith("/session-token") else chats)
    assert run(cli, capsys, monkeypatch, "--json", "listing", "show", "1/2 ...")[1]["data"]["ad"]["legacyId"] == 910030001
    assert run(cli, capsys, monkeypatch, "--json", "chat", "1/2 ...")[1]["data"]["id"] == "fixture-thread"


def test_search_save_requires_category_before_any_request(cli, capsys, monkeypatch):
    code, env = run(cli, capsys, monkeypatch, "--json", "search-save", "bicicleta", "--province", "28")
    assert (code, env["outcome"]) == (2, "usage")
    assert "--category" in env["error"]["message"]
    assert cli.calls == []

    code, env = run(cli, capsys, monkeypatch, "--json", "search-save", "bicicleta",
                    "--province", "28", "--category", "507")
    assert (code, env["outcome"]) == (0, "preview")
    assert env["data"]["requests"][0]["body"]["targeting"] == {
        "type": "miscelanea", "category": {"id": "507"}, "location": {"province": {"id": "28"}},
    }
    assert cli.calls == []


def test_chat_queries_an_existing_channel_without_watching_or_read_receipt(cli, capsys, monkeypatch):
    channels = fixture("channels.json")
    channel = channels["channels"][0]
    channel["channel"]["id"] = "synthetic-existing-channel"
    bodies = []

    def request(session, method, url, **kwargs):
        if url.endswith("/session-token"):
            return Resp(body={"sessionToken": "synthetic"})
        assert (method, url) == ("POST", f"{cli.STREAM}/channels")
        bodies.append(kwargs["json"])
        return Resp(body=channels)

    monkeypatch.setattr("requests.Session.request", request)
    code, env = run(cli, capsys, monkeypatch, "--json", "chat", "synthetic-existing-channel", "-n", "3")
    assert code == 0 and env["data"]["messages"][0]["id"] == "fixture-message"
    for body in bodies:
        assert body["filter_conditions"]["cid"] == {"$eq": "messaging:synthetic-existing-channel"}
        assert body["watch"] is False and body["presence"] is False
    assert bodies[-1]["message_limit"] == 4  # one more than shown: is the chat cut?


@pytest.mark.parametrize(("fixture_name", "command", "path"), [
    ("search.json", ("search", "bici"), "$.ads[0].title"),
    ("ads.json", ("listings",), "$.ads[0].status"),
    ("channels.json", ("inbox",), "$.channels[0].channel.id"),
])
def test_required_fields_fail_at_their_path(cli, capsys, monkeypatch, fixture_name, command, path):
    import re

    body = fixture(fixture_name)
    parts = re.findall(r"\w+", path)
    d = body
    for part in parts[:-1]:
        d = d[int(part)] if isinstance(d, list) else d[part]
    d.pop(parts[-1])
    cli.reply = lambda _, url: Resp(body={"sessionToken": "synthetic"} if url.endswith("/session-token") else body)
    code, env = run(cli, capsys, monkeypatch, "--json", *command)
    assert (code, env["outcome"]) == (4, "drift")
    assert f"{command[0]}: response drift at {path}" == env["error"]["message"]
    assert "milanuncios drift" in env["error"]["next_step"] and not env["error"]["retryable"]


def test_optional_field_change_returns_data_and_warning(cli, capsys, monkeypatch):
    body = fixture("search.json")
    body["ads"][0]["authorId"] = []
    body["ads"][0]["price"] = True
    cli.reply = lambda *_: Resp(body=body)
    code, env = run(cli, capsys, monkeypatch, "--json", "search", "bici")
    assert (code, env["outcome"]) == (0, "ok")
    assert env["data"][0]["price"] is None
    assert set(env["warnings"]) >= {
        "search: response drift at $.ads[0].authorId", "search: response drift at $.ads[0].price",
    }


@pytest.mark.parametrize("variant", [None, {}, "bad", "missing"])
def test_optional_pagination_keeps_search_data(cli, capsys, monkeypatch, variant):
    body = fixture("search.json")
    body["ads"][0]["extra"] = True
    if variant == "missing":
        body.pop("pagination", None)
    else:
        body["pagination"] = variant
    cli.reply = lambda *_: Resp(body=body)
    code, env = run(cli, capsys, monkeypatch, "--json", "search")
    assert (code, env["outcome"], len(env["data"])) == (0, "ok", len(body["ads"]))
    assert "search: response drift at $.pagination" in env["warnings"]


def test_the_word_captcha_in_a_normal_page_is_not_a_captcha(cli):
    page = Resp(200, headers={"content-type": "text/html"})
    page.text = "<html><head><link rel='stylesheet' href='/captcha.css'><title>Anuncios</title></head></html>"
    assert not cli.captcha(page)
    page.text = "<html><head><title>Captcha</title></head></html>"
    assert cli.captcha(page)


@pytest.mark.parametrize(("status", "challenge"), [(403, False), (429, False), (200, True)])
def test_stop_tells_agent_to_wait_and_blocks_the_next_read(cli, capsys, monkeypatch, status, challenge):
    response = Resp(status, headers={"Retry-After": "120"})
    if challenge:
        response.headers["content-type"] = "text/html"
        response.text = "<title>captcha</title>"
    cli.reply = lambda *_: response
    code, env = run(cli, capsys, monkeypatch, "--json", "search")
    assert (code, env["outcome"]) == (5, "halted")
    assert "wait" in env["error"]["next_step"] and not env["error"]["retryable"]
    assert 110 <= cli.halt_until() - cli.time.time() <= 120
    code, env = run(cli, capsys, monkeypatch, "--json", "search")
    assert (code, env["outcome"]) == (5, "halted") and len(cli.calls) == 1


def synthetic_jwt(exp):
    payload = base64.urlsafe_b64encode(json.dumps({"exp": exp}).encode()).decode().rstrip("=")
    return f"synthetic.{payload}.signature"


def renewal_transport(monkeypatch, retry_status, body, timeline):
    """The gateway: a stale ASC cookie gets 401; the refresh POST hands out a bearer; a request carrying it gets retry_status."""
    bearer = synthetic_jwt(int(__import__("time").time()) + 30)

    def request(session, method, url, **kw):
        if url.endswith("/channels"):
            return Resp(body=fixture("channels.json"))
        if url.endswith("/v4/auth/token"):
            assert kw["json"] == {"clientId": "all-ma--web", "grantType": "refresh_token"}
            timeline.append("refresh")
            return Resp(body={"session": {"accessToken": {"token": bearer}}})
        has = kw.get("headers", {}).get("X-Adevinta-Bearer")
        timeline.append("bearer" if has == bearer else session.cookies.get("ASC"))
        return Resp(retry_status, body) if has == bearer else Resp(401)

    monkeypatch.setattr(requests.Session, "request", request)
    return bearer


@pytest.mark.parametrize(("command", "body"), [
    (["doctor", "--live"], {"id": "1000001", "name": "Example"}),
    (["ads-count"], {"classifiedsCount": {"active": 1, "paused": 0, "soldOnSite": 0}}),
    (["inbox"], {"sessionToken": "synthetic"}),
])
@pytest.mark.parametrize("retry_status", [200, 401])
def test_401_read_renews_once_over_http(cli, capsys, monkeypatch, command, body, retry_status):
    timeline = []
    bearer = renewal_transport(monkeypatch, retry_status, body, timeline)
    cli.chrome_session = lambda: pytest.fail("renewal never opens Chrome")
    code, env = run(cli, capsys, monkeypatch, "--json", *command)
    assert (code, env["outcome"]) == ((0, "ok") if retry_status == 200 else (3, "auth"))
    assert timeline[:3] == ["synthetic", "refresh", "bearer"]
    assert bearer not in json.dumps(env)


def test_refresh_cookie_rejected_ends_in_login_hint(cli, capsys, monkeypatch):
    monkeypatch.setattr(requests.Session, "request", lambda session, method, url, **kw: Resp(401))
    code, env = run(cli, capsys, monkeypatch, "--json", "doctor", "--live")
    assert (code, env["outcome"]) == (3, "auth") and "credential variables" in env["error"]["next_step"]


def test_read_renews_before_known_expiry(cli, capsys, monkeypatch):
    jar = cli.chrome_cookies()
    expiry = int(cli.time.time()) + 45
    jar["ASC"] = SimpleNamespace(value="near-expiry", expires=expiry)
    cli.chrome_cookies = lambda: jar.copy()
    timeline = []
    renewal_transport(monkeypatch, 200, {"id": "1000001", "name": "Example"}, timeline)
    cli.chrome_session = lambda: pytest.fail("renewal never opens Chrome")
    code, env = run(cli, capsys, monkeypatch, "--json", "doctor", "--live")
    assert (code, env["outcome"], timeline) == (0, "ok", ["refresh", "bearer"])


def test_write_takes_a_fresh_bearer_before_it_is_sent(cli):
    session = cli.web_session()
    session.bearer_exp = cli.time.time() + 5  # about to lapse
    cli.DRY = False
    renewed = []
    cli.refresh_session = lambda s: renewed.append(1) or s.hdr.update({"X-Adevinta-Bearer": "fresh"}) or setattr(s, "bearer_exp", cli.time.time() + 30) or True
    cli.reply = lambda *_: Resp(200, {})
    cli.gw(session, "POST", "personalisation", "/v1/users/1000001/favorites", write=True)
    assert renewed == [1] and len(cli.calls) == 1


def test_bearer_that_lapses_in_the_pacing_queue_is_renewed_before_it_is_sent(cli, monkeypatch):
    """The 30 s bearer expired while the request waited behind other processes: Milanuncios answers 401 to it, so it is never sent."""
    session = cli.web_session()
    session.bearer_exp = cli.time.time() + 30
    session.hdr["X-Adevinta-Bearer"] = "old"
    queue = []
    real_pace = cli.pace

    @contextmanager
    def slow_pace(**kw):
        with real_pace(**kw):
            if not queue: queue.append(1); session.bearer_exp = cli.time.time() - 1  # the first wait outlasts the bearer
            yield
    cli.pace = slow_pace
    cli.refresh_session = lambda s: s.hdr.update({"X-Adevinta-Bearer": "fresh"}) or setattr(s, "bearer_exp", cli.time.time() + 30) or True
    sent = []
    cli.reply = lambda *_: Resp(200, {"sessionToken": "synthetic"})
    monkeypatch.setattr(requests.Session, "request", lambda self, method, url, **kw: sent.append(kw["headers"]["X-Adevinta-Bearer"]) or Resp(200, {"sessionToken": "synthetic"}))
    assert cli.gw(session, "POST", "contact", "/v1/chat/session-token", json={"userId": "1000001"}) == {"sessionToken": "synthetic"}
    assert sent == ["fresh"]  # the lapsed bearer never went out


@pytest.fixture
def timeline(cli, monkeypatch):
    """A gateway on a virtual clock that has just served somebody else: (seconds, what) of every request; the refresh cookie `dead` is refused."""
    skew, start, seen = [0.0], cli.time.time(), []
    now, utime = lambda: start + skew[0], cli.os.utime
    cli.time = SimpleNamespace(time=now, sleep=lambda s: skew.__setitem__(0, skew[0] + s))
    monkeypatch.setattr(cli.os, "utime", lambda path: utime(path, (now(), now())))
    clock = cli.os.path.join(cli.STATE, "clock")
    open(clock, "w").close(); cli.os.utime(clock)

    def request(session, method, url, **kw):
        with open(clock) as f, pytest.raises(BlockingIOError): cli.fcntl.flock(f, cli.fcntl.LOCK_EX | cli.fcntl.LOCK_NB)  # no other process gets in between
        grant = (kw.get("json") or {}).get("grantType")
        seen.append((skew[0], grant or method))
        if grant == "refresh_token" and session.cookies.get("ma_refresh_token") == "dead": return Resp(401)
        skew[0] += 1  # an answer takes a second
        if grant: return Resp(body={"userId": "1000001", "session": {"accessToken": {"token": synthetic_jwt(now() + 30)}}})
        return Resp(body={"id": "1000001", "name": "n", "available": 0, "locked": 0, "classifiedsCount": {"active": 1, "paused": 0, "soldOnSite": 0}})
    monkeypatch.setattr(requests.Session, "request", request)
    return seen


def test_a_token_renewal_shares_the_slot_of_its_request(cli, capsys, monkeypatch, timeline):
    cli.chrome_cookies = lambda: {k: SimpleNamespace(value=v, expires=None) for k, v in {"ma_uid": "1000001", "ma_refresh_token": "live", "ASC": synthetic_jwt(1)}.items()}
    assert run(cli, capsys, monkeypatch, "--json", "me")[0] == 0
    assert [what for _, what in timeline] == ["refresh_token", "GET", "GET", "refresh_token", "GET"]
    at = [t for t, _ in timeline]
    assert 15 <= at[0] <= 20 and at[1] == at[0] + 1 and at[4] == at[3] + 1  # no wait between a renewal and its request
    assert all(15 <= b - a <= 21 for a, b in ((at[1], at[2]), (at[2], at[3])))  # the next slot counts from the request, not from the renewal
    (cli.Path(cli.STATE) / "halt").write_text(str(cli.time.time() + 600))
    with pytest.raises(cli.CliError) as stop, cli.pace(held=True): pass
    assert stop.value.code == 5


def test_a_second_renewal_or_a_login_waits_for_its_own_slot(cli, capsys, monkeypatch, timeline):
    jar = lambda refresh: {k: SimpleNamespace(value=v, expires=None) for k, v in {"ma_uid": "1000001", "ma_refresh_token": refresh, "ASC": synthetic_jwt(1)}.items()}
    cli.save_jar(jar("dead"))
    cli.chrome_cookies = lambda: jar("dead")
    monkeypatch.setenv("MILANUNCIOS_EMAIL", "someone@example.invalid"); monkeypatch.setenv("MILANUNCIOS_PASSWORD", "synthetic-password")
    assert run(cli, capsys, monkeypatch, "--json", "ads-count")[0] == 0
    assert [what for _, what in timeline] == ["refresh_token", "password", "GET"]
    timeline.clear(); cli.save_jar(jar("dead"))
    cli.chrome_cookies = lambda: jar("newer")
    assert run(cli, capsys, monkeypatch, "--json", "ads-count")[0] == 0
    assert [what for _, what in timeline] == ["refresh_token", "refresh_token", "GET"] and timeline[1][0] - timeline[0][0] >= 15


def test_write_401_never_renews_or_resends(cli):
    session = cli.web_session()
    session.asc_expires = cli.time.time() + 3600  # nothing to renew ahead of time
    cli.DRY = False
    cli.refresh_session = lambda s: pytest.fail("a 401 on a write must never renew and replay")
    cli.reply = lambda *_: Resp(401)
    with pytest.raises(cli.CliError) as exc:
        cli.gw(session, "POST", "personalisation", "/v1/users/1000001/favorites", write=True)
    assert exc.value.http == 401
    assert len(cli.calls) == 1
    assert cli.write_happened() is False


def test_selftest_drift_row_includes_command_and_field(cli, capsys, monkeypatch):
    def run_probe(argv, **kw):
        body = {"ok": True, "outcome": "ok", "data": {}}
        if argv[3:] == ["doctor", "--live"]:
            body = {"outcome": "drift", "error": {"message": "doctor: response drift at $.name"}}
        return SimpleNamespace(returncode=0 if body.get("ok") else 4, stdout=json.dumps(body))

    monkeypatch.setattr(cli.subprocess, "run", run_probe)
    code, env = run(cli, capsys, monkeypatch, "--json", "selftest", "--live")
    row = next(row for row in env["checks"] if row["command"] == "doctor --live")
    assert code == 4 and row["status"] == "fail" and "$.name" in row["reason"]


def test_network_error_next_step_and_retry(cli, capsys, monkeypatch):
    import requests

    def disconnected(*_):
        raise requests.ConnectionError()
    cli.reply = disconnected
    code, env = run(cli, capsys, monkeypatch, "--json", "search")
    assert (code, env["outcome"]) == (4, "upstream_error")
    assert env["error"]["retryable"] and "retry once later" in env["error"]["next_step"]
    assert env["error"]["message"].startswith("GET https://searchapi.")
    cli.reply = lambda *_: Resp(body=fixture("search.json"))
    code, env = run(cli, capsys, monkeypatch, "--json", "search")
    assert (code, env["outcome"]) == (0, "ok")
    assert env["data"][0]["id"].isdigit()
    assert env["data"][0]["url"] == "https://www.milanuncios.com/fixture-bicicleta.htm"


def test_search_pages_by_offset_and_sends_no_empty_text(cli, capsys, monkeypatch):
    """The site ignores `page` (page 1 again) and answers 0 ads to an empty `text`."""
    def site(_, url):
        query = dict(parse_qsl(urlsplit(url).query, keep_blank_values=True)); limit, offset = int(query["limit"]), int(query["offset"])
        assert "text" not in query
        return Resp(body={"ads": [{"id": i, "title": "t"} for i in range(offset, min(offset + limit, 130))], "pagination": {"page": offset // limit + 1, "totalHits": {"value": 130}}})
    cli.reply = site
    for argv, want, cursor in (((), range(30), 2), (("--page", "2"), range(30, 60), 3), (("--param", "limit=100", "--page", "2"), range(100, 130), None)):
        env = run(cli, capsys, monkeypatch, "--json", "search", "--category", "1", *argv)[1]
        assert [a["id"] for a in env["data"]] == list(want) and env["next_cursor"] == cursor
    cli.reply = lambda *_: Resp(body={"ads": [], "pagination": {"page": 1}})
    for param, code in (("size=1", 4), ("offset=30", 0), ("limit=200", 2), ("limit=0", 2), ("limit=abc", 2)):
        assert run(cli, capsys, monkeypatch, "--json", "search", "bici", "--page", "2", "--param", param)[0] == code


def test_every_list_says_whether_it_was_cut(cli, capsys, monkeypatch):
    cut = lambda env: (env["truncated"], env["next_cursor"])
    ads = [{"id": f"u{i}", "title": "t", "status": "ACTIVE"} for i in range(2)]
    cli.reply = lambda *_: Resp(body={"ads": ads})
    env = run(cli, capsys, monkeypatch, "--json", "ads", "-n", "2", "--cursor", "3")[1]
    assert cut(env) == (True, 4) and env["next_page"] == 4 and "page=3" in cli.calls[-1][1]
    assert cut(run(cli, capsys, monkeypatch, "--json", "ads", "-n", "2")[1]) == (False, None) and "resultsPerPage=3" in cli.calls[-1][1]  # ends exactly at the limit
    env = run(cli, capsys, monkeypatch, "--json", "ads", "-n", "1")[1]
    assert cut(env) == (True, 2) and [a["id"] for a in env["data"]] == ["u0"]
    assert cut(run(cli, capsys, monkeypatch, "--json", "favorites")[1]) == (False, None)
    search = fixture("search.json")
    for total, want in ((61, (True, 2)), (30, (False, None))):
        search["pagination"]["totalHits"]["value"] = total
        cli.reply = lambda *_: Resp(body=search)
        assert cut(run(cli, capsys, monkeypatch, "--json", "search")[1]) == want
    chats = fixture("channels.json")
    cli.reply = lambda _, url: Resp(body={"sessionToken": "synthetic"} if url.endswith("/session-token") else chats)
    n = len(chats["channels"])
    env = run(cli, capsys, monkeypatch, "--json", "inbox", "-n", str(n))[1]
    assert cut(env["data"]) == (True, 2) and env["next_page"] == 2
    assert cut(run(cli, capsys, monkeypatch, "--json", "inbox", "-n", str(n + 1))[1]["data"]) == (False, None)
    channel = chats["channels"][0]
    first = channel["messages"][0]
    channel["messages"] = [{**first, "id": "older"}, {**first, "id": "newer"}]
    env = run(cli, capsys, monkeypatch, "--json", "chat", channel["channel"]["id"], "-n", "1")[1]
    assert cut(env["data"]) == (True, None) and [m["id"] for m in env["data"]["messages"]] == ["newer"]
    assert cut(run(cli, capsys, monkeypatch, "--json", "chat", channel["channel"]["id"], "-n", "2")[1]["data"]) == (False, None)


def test_a_cut_list_says_so_in_text_mode_on_stderr_only(cli, capsys, monkeypatch):
    ads, chats, search = fixture("ads.json")["ads"][:1] * 2, fixture("channels.json"), fixture("search.json")
    channel = chats["channels"][0]
    channel["messages"] = [{**channel["messages"][0], "id": x} for x in ("older", "newer")]
    n = len(chats["channels"])
    search["pagination"]["totalHits"]["value"] = 61
    cli.reply = lambda _, url: Resp(body={"sessionToken": "synthetic"} if url.endswith("/session-token") else chats if "/channels" in url else search if "searchapi" in url else {"ads": ads})
    for argv, more in ((("ads", "-n", "1"), "add --page 2"), (("listings", "-n", "2", "--page", "3"), "add --page 4"), (("listings", "-n", "2"), None),
                       (("search", "bici"), "add --page 2"), (("search", "bici", "--param", "limit=61"), None), (("search", "bici", "--param", "offset=30"), None),
                       (("inbox", "-n", str(n)), "add --page 2"), (("inbox", "-n", str(n + 1)), None), (("chats", "-n", str(n)), "add --page 2"),
                       (("chat", channel["channel"]["id"], "-n", "1"), "add -n 300"), (("chat", channel["channel"]["id"], "-n", "2"), None)):
        monkeypatch.setattr("sys.argv", ["milanuncios", *argv])
        assert cli.main() == 0
        said = capsys.readouterr()
        assert said.err == (f"hint: list cut here; for more {more}\n" if more else "") and "hint:" not in said.out, argv
        monkeypatch.setattr("sys.argv", ["milanuncios", "--json", *argv])
        assert cli.main() == 0 and capsys.readouterr().err == ""


def test_a_repeated_param_sends_every_value(cli, capsys, monkeypatch):
    sent = lambda: [(k, v) for k, v in parse_qsl(urlsplit(cli.calls[-1][1]).query) if k in ("a", "b")]
    for argv in (("search", "bici"), ("transactions-latest",), ("addetail-classifieds", "1")):
        run(cli, capsys, monkeypatch, "--json", *argv, "--param", "a=1", "--param", "b=x y", "--param", "a=2")
        assert sorted(sent()) == [("a", "1"), ("a", "2"), ("b", "x y")]
    assert run(cli, capsys, monkeypatch, "--json", "search", "bici", "--param", "limit=10", "--param", "limit=20")[0] == 2


def test_explicit_preview_overrides_execute_flag(cli, capsys, monkeypatch):
    code, env = run(cli, capsys, monkeypatch, "--json", "--confirm", "favorite", "123",
                    "--dry-run")
    assert (code, env["outcome"], cli.calls) == (0, "preview", [])
    assert env["data"]["requests"][0]["body"] == {"adId": "123"}


def test_chat_write_previews_show_wire_fields(cli, capsys, monkeypatch):
    code, env = run(cli, capsys, monkeypatch, "--json", "reply", "synthetic-channel", "hello")
    assert (code, env["outcome"]) == (0, "preview")
    assert env["data"]["requests"][0]["body"] == {
        "message": {"id": "<generated-message-id>", "text": "hello"},
    }
    code, env = run(cli, capsys, monkeypatch, "--json", "mark-read", "synthetic-channel")
    assert (code, env["outcome"], cli.calls) == (0, "preview", [])
    assert env["data"]["requests"][0]["body"] == {}


def test_a_photo_is_not_an_empty_message_and_words_are_not_censored(cli, capsys, monkeypatch):
    channels = fixture("channels.json")
    channel = channels["channels"][0]
    first = channel["messages"][0]
    photo = {**first, "id": "photo-message", "text": "", "attachments": [{"type": "image", "image_url": "https://example.invalid/p.jpg"}]}
    channel["messages"] = [{**first, "text": "la micro sd card: 128GB?"}, photo]
    monkeypatch.setattr("requests.Session.request", lambda session, method, url, **kw: Resp(body={"sessionToken": "synthetic"} if url.endswith("/session-token") else channels))
    code, env = run(cli, capsys, monkeypatch, "--json", "chat", channel["channel"]["id"])
    words, image = env["data"]["messages"]
    assert code == 0 and words["text"] == "la micro sd card: 128GB?" and "attachments" not in words
    assert image["attachments"] == [{"type": "image", "url": "https://example.invalid/p.jpg", "name": None}]
    code, env = run(cli, capsys, monkeypatch, "--json", "inbox")
    assert code == 0 and env["data"]["chats"][0]["last"] == "[image]"
    assert cli.redact({"token": "abc", "url": "https://x.invalid/?token=abc"}) == {"token": "[REDACTED]", "url": "https://x.invalid/?token=[REDACTED]"}


def test_an_exact_id_stops_reading_at_its_page(cli, capsys, monkeypatch):
    ads, calls = fixture("ads.json"), []

    def wire(method, url):
        calls.append((method, url))
        return Resp(body={"ads": []} if any(m == "DELETE" for m, _ in calls) else ads)

    cli.reply = wire
    code, env = run(cli, capsys, monkeypatch, "--json", "listing", "delete", "910030001", "--confirm")
    assert code == 0 and [m for m, _ in calls if m != "POST"] == ["GET", "DELETE", "GET"]
    assert all("status=ACTIVE" in url for m, url in calls if m == "GET")


@pytest.mark.parametrize(("argv", "before", "after"), [(["pause"], "ACTIVE", "PAUSED"), (["edit", "--price", "0"], "PENDING_REVIEW", "PENDING_REVIEW"), (["edit", "--weight", "NONE"], "ACTIVE", "ACTIVE")])
def test_the_read_back_asks_first_for_the_status_the_ad_should_have(cli, capsys, monkeypatch, argv, before, after):
    ad, wrote, read = fixture("ads.json")["ads"][0], [], []
    ad.update(location={"locality": {"id": 1}, "province": {"id": 1}}, description="d", price=5, category=507, itemCondition="NEW", status=before)

    def site(session, method, url, **kw):
        if method == "PUT":
            wrote.append(kw["json"]); ad.update({k: v for k, v in kw["json"].items() if k in ("title", "price")}, status=after)
            return Resp()
        if "status=" not in url: return Resp(body={"media": {"images": []}})
        status = parse_qsl(urlsplit(url).query)[-1][1]
        if wrote: read.append(status)
        return Resp(body={"ads": [ad] if ad["status"].startswith(status) else []})
    monkeypatch.setattr(requests.Session, "request", site)
    code, env = run(cli, capsys, monkeypatch, "--json", "listing", argv[0], "910030001", *argv[1:], "--confirm")
    assert (code, len(wrote), read) == (0, 1, [after.partition("_")[0]]), env


@pytest.mark.parametrize("command", [["listing", "edit"], ["ad-edit"]])
def test_an_edit_that_changes_nothing_is_refused(cli, capsys, monkeypatch, command):
    """It sent the whole live ad again."""
    for confirm in ([], ["--confirm"]):
        code, env = run(cli, capsys, monkeypatch, "--json", *command, "910030001", *confirm)
        assert (code, env["outcome"]) == (2, "usage") and "--price" in env["error"]["message"] and cli.calls == []


def test_delete_readback_failure_does_not_claim_success(cli, capsys, monkeypatch):
    ads = fixture("ads.json")
    deleted = []

    def wire(method, url):
        if method == "DELETE":
            deleted.append(url)
            return Resp()
        if deleted:
            return Resp(503)
        return Resp(body=ads if "status=ACTIVE" in url else {"ads": []})

    cli.reply = wire
    code, env = run(cli, capsys, monkeypatch, "--json", "listing", "delete", "910030001",
                    "--confirm")
    assert len(deleted) == 1 and (code, env["outcome"]) == (6, "unconfirmed")
    assert env["error"]["write_happened"] == "unknown" and not env["error"]["retryable"]


def test_live_drift_uses_the_task_schema_for_sparse_search_results(cli, capsys, monkeypatch):
    class Home(Resp):
        def __init__(self):
            super().__init__()
            self.text = '/spa/main.a1.js {"1":"b2"}[e]+".js"'

    body = fixture("search.json")
    cli.reply = lambda _, url: Resp(body=body) if "/v1/listing?" in url else Home()
    code, env = run(cli, capsys, monkeypatch, "--json", "drift", "--live")
    assert code == 0 and env["data"]["drift"] is False
    assert {".ads[].providerInfo", ".ads[].extraLocations"} <= set(
        env["data"]["read"]["optional_missing_keys"])
    body["ads"][0].pop("title")
    code, env = run(cli, capsys, monkeypatch, "--json", "drift", "--live")
    assert (code, env["outcome"]) == (4, "drift")
    assert "$.ads[0].title" in env["error"]["message"]


def test_stream_401_tells_agent_to_mint_a_fresh_chat_token(cli, capsys, monkeypatch):
    cli.refresh_session = lambda _s: pytest.fail("Stream 401 must not renew Chrome")
    cli.reply = lambda _, url: Resp(body={"sessionToken": "synthetic"}) if url.endswith("/session-token") else Resp(401)
    code, env = run(cli, capsys, monkeypatch, "--json", "inbox")
    assert (code, env["outcome"]) == (3, "auth")
    assert "milanuncios inbox" in env["error"]["next_step"]
    cli.reply = lambda _, url: Resp(body={"sessionToken": "synthetic"} if url.endswith("/session-token") else fixture("channels.json"))
    code, env = run(cli, capsys, monkeypatch, "--json", "inbox")
    assert (code, env["outcome"]) == (0, "ok")


@pytest.mark.parametrize("verb", ["photo-add", "photo-delete"])
def test_photo_preview_shows_image_id_and_sorting(cli, capsys, monkeypatch, tmp_path, verb):
    photo = tmp_path / "example.jpg"
    photo.write_bytes(b"example")
    target = str(photo) if verb == "photo-add" else "1"
    code, env = run(cli, capsys, monkeypatch, "--json", "listing", verb, "123456", target)
    assert (code, env["outcome"], cli.calls) == (0, "preview", [])
    request = env["data"]["requests"][-1]
    assert request["method"] == "PUT" and request["url"].endswith("/123456/media")
    assert all(item.keys() == {"id", "sorting"} for item in request["body"]["media"]["images"])


def test_reply_held_by_moderation_is_reported_not_failed(cli, capsys, monkeypatch):
    """The chat keeps a new account's message in `pending_messages` (only the sender sees it): it was sent, so exit 0 with pending_moderation."""
    sent = []

    def request(session, method, url, **kw):
        if url.endswith("/session-token"):
            return Resp(body={"sessionToken": "synthetic"})
        if url.endswith("/message"):
            sent.append(kw["json"]["message"]["id"])
            return Resp(body={})
        pending = [{"message": {"id": sent[0], "type": "regular", "text": "hola", "created_at": "2026-12-14T10:00:00Z", "user": {"id": "1000001"}}}] if sent else []
        channel = {"channel": {"id": "synthetic-channel", "config": {"max_message_length": 300}, "extra_data": {}}, "messages": [], "pending_messages": pending, "members": []}
        return Resp(body={"channels": [channel]})

    monkeypatch.setattr(requests.Session, "request", request)
    code, env = run(cli, capsys, monkeypatch, "--json", "--confirm", "reply", "synthetic-channel", "hola")
    assert (code, env["outcome"], env["data"]["pending_moderation"]) == (0, "ok", True)


def test_chat_shows_what_moderation_holds_marked_as_held(cli, capsys, monkeypatch):
    def message(mid, text, minute, user):
        return {"id": mid, "type": "regular", "text": text, "created_at": f"2026-12-14T10:{minute:02}:00Z", "user": {"id": user}}

    def request(session, method, url, **kw):
        if url.endswith("/session-token"):
            return Resp(body={"sessionToken": "synthetic"})
        channel = {"channel": {"id": "synthetic-channel", "config": {}, "extra_data": {}}, "members": [], "messages": [message("a", "hola", 0, "2000002"), message("c", "sigue ahi?", 9, "2000002")],
                   "pending_messages": [{"message": message("b", "si", 5, "1000001")}]}
        return Resp(body={"channels": [channel]})

    monkeypatch.setattr(requests.Session, "request", request)
    code, env = run(cli, capsys, monkeypatch, "--json", "chat", "synthetic-channel")
    assert [(m["id"], m["from"], m.get("held", False)) for m in env["data"]["messages"]] == [("a", "2000002", False), ("b", "me", True), ("c", "2000002", False)]


def test_chat_block_unblock_and_attachment_previews_send_nothing(cli, capsys, monkeypatch, tmp_path):
    for verb in ("block", "unblock"):
        code, env = run(cli, capsys, monkeypatch, "--json", verb, "700123456")
        assert (code, env["outcome"]) == (0, "preview")
        assert env["data"]["requests"][0]["url"].endswith(f"/users/{verb}") and env["data"]["requests"][0]["body"] == {"blocked_user_id": "700123456"}
    for bad in ("12 34", "../x", "abc", ""):
        code, env = run(cli, capsys, monkeypatch, "--json", "block", bad)
        assert (code, env["outcome"]) == (2, "usage"), bad
    photo = tmp_path / "p.png"; photo.write_bytes(b"\x89PNG")
    code, env = run(cli, capsys, monkeypatch, "--json", "reply", "synthetic-channel", "--attach", str(photo))
    reqs = env["data"]["requests"]
    assert (code, env["outcome"]) == (0, "preview") and reqs[0]["url"].endswith("/channels/messaging/synthetic-channel/image")
    assert reqs[0]["body"] == {"file": "p.png", "mime": "image/png", "bytes": 4} and reqs[1]["body"]["message"]["attachments"][0]["name"] == "p.png"
    exe = tmp_path / "x.exe"; exe.write_bytes(b"MZ")
    code, env = run(cli, capsys, monkeypatch, "--json", "reply", "synthetic-channel", "--attach", str(exe))
    assert (code, env["outcome"]) == (2, "usage") and "image/png" in env["error"]["message"]
    code, env = run(cli, capsys, monkeypatch, "--json", "reply", "synthetic-channel")
    assert (code, env["outcome"]) == (2, "usage")
    assert cli.calls == []


def test_block_is_read_back_and_a_silent_failure_is_reported(cli, capsys, monkeypatch):
    blocked = []

    def request(session, method, url, **kw):
        if url.endswith("/session-token"):
            return Resp(body={"sessionToken": "synthetic"})
        if url.endswith("/users/block") and method == "POST":
            if not kw["json"]["blocked_user_id"].startswith("999"):  # a refusal that still answers 201: the list is the proof
                blocked.append(kw["json"]["blocked_user_id"])
            return Resp(body={})
        if url.endswith("/users/unblock"):
            blocked.remove(kw["json"]["blocked_user_id"])
            return Resp(body={})
        return Resp(body={"blocks": [{"blocked_user_id": b} for b in blocked]})

    monkeypatch.setattr(requests.Session, "request", request)
    code, env = run(cli, capsys, monkeypatch, "--json", "--confirm", "block", "700123456")
    assert (code, env["outcome"]) == (0, "ok") and blocked == ["700123456"]
    code, env = run(cli, capsys, monkeypatch, "--json", "blocked")
    assert code == 0 and env["data"]["blocked"] == ["700123456"]
    code, env = run(cli, capsys, monkeypatch, "--json", "--confirm", "unblock", "700123456")
    assert (code, env["outcome"]) == (0, "ok") and blocked == []
    code, env = run(cli, capsys, monkeypatch, "--json", "--confirm", "block", "999")
    assert code == 6 and "blocked list does not show it" in env["error"]["message"]


def test_reply_with_attachment_uploads_first_and_sends_the_url(cli, capsys, monkeypatch, tmp_path):
    seen = []

    def request(session, method, url, **kw):
        seen.append((method, url.rsplit("/", 1)[-1], kw))
        if url.endswith("/session-token"):
            return Resp(body={"sessionToken": "synthetic"})
        if url.endswith("/image"):
            return Resp(body={"file": "https://cdn.test/p.png"})
        if url.endswith("/message"):
            return Resp(body={})
        mid = next((k["json"]["message"]["id"] for _, u, k in seen if u == "message"), None)
        msgs = [{"id": mid, "type": "regular", "text": "", "created_at": "2026-12-14T10:00:00Z", "user": {"id": "1000001"}}] if mid else []
        channel = {"channel": {"id": "synthetic-channel", "config": {"max_message_length": 300}, "extra_data": {}}, "messages": msgs, "members": []}
        return Resp(body={"channels": [channel]})

    monkeypatch.setattr(requests.Session, "request", request)
    photo = tmp_path / "p.png"; photo.write_bytes(b"\x89PNG")
    code, env = run(cli, capsys, monkeypatch, "--json", "--confirm", "reply", "synthetic-channel", "--attach", str(photo))
    assert (code, env["outcome"], env["data"]["attachments"]) == (0, "ok", 1)
    upload = next(k for m, u, k in seen if u == "image")
    assert upload["files"]["file"][0] == "p.png" and upload["files"]["file"][2] == "image/png"
    body = next(k["json"]["message"] for m, u, k in seen if u == "message")
    assert body["attachments"] == [{"type": "image", "image_url": "https://cdn.test/p.png", "fallback": "p.png"}]


def test_ad_and_inbox_walks_stop_at_20_pages(cli, capsys, monkeypatch):
    """Rule 16: a lookup that walks pages sends at most 20 requests, whatever the account holds."""
    full = [{"id": f"a{i}", "title": "t", "status": "ACTIVE", "legacyId": i} for i in range(50)]
    cli.reply = lambda method, url: Resp(200, {"ads": full})
    code, env = run(cli, capsys, monkeypatch, "--json", "listing", "show", "no-such-ad")
    assert code == 4
    assert len(cli.calls) == 20 and "legacy id" in env["error"]["next_step"]
    cli.calls.clear(); cli.WALKED[0] = 0
    chan = fixture("channels.json")["channels"][0]
    cli.reply = lambda method, url: Resp(200, {"sessionToken": "t"} if url.endswith("/session-token") else {"channels": [chan] * 50})
    code, env = run(cli, capsys, monkeypatch, "--json", "chat", "zzz-no-such-name")
    assert code == 4 and len([u for _, u in cli.calls if u.split("?")[0].endswith("/channels")]) == 20 and "inbox" in env["error"]["next_step"]


def test_exact_chat_id_walks_nothing(cli, capsys, monkeypatch):
    chan = fixture("channels.json")["channels"][0]; cid = "a" * 24; chan["channel"]["id"] = cid
    cli.reply = lambda method, url: Resp(200, {"sessionToken": "t"} if url.endswith("/session-token") else {"channels": [chan]})
    run(cli, capsys, monkeypatch, "--json", "chat", cid)
    assert cli.WALKED[0] == 0 and len([u for _, u in cli.calls if u.split("?")[0].endswith("/channels")]) == 1  # one query finds it and reads it
