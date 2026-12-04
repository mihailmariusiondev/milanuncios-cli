#!/usr/bin/env -S python3 -I
"""Execute every hand-written command of a CLI against a simulated transport and print the HTTP contracts it really sends.
usage: tools/probe-contracts.py CLI_PATH > docs/contracts.tsv      columns: command, method, service, route ({} = any id)
       tools/probe-contracts.py CLI_PATH --secrets                 redaction test: every command (hand-written + actions), --dry-run or not, answered 200 or 500 with synthetic
                                                                   secrets in the response, the --param query and the --data body; exit 1 if any marker reaches stdout/stderr
No network, no cookies: requests.Session.request (and the Chrome transport) is replaced, the session cookie is faked, state goes to a temp dir; every command runs
as a preview and with --confirm against the fake transport (previews are network-free, so the reads a write needs show up only when executing).
This is what docs/inventory.tsv trusts instead of reading command names or route text out of the source."""
import json, os, re, sys, types, tempfile, io, contextlib, argparse

cli = os.path.realpath(sys.argv[1]); SECRETS = "--secrets" in sys.argv
if not SECRETS: os.environ["CLI_NO_ACTIONS"] = "1"
sys.argv = [cli]
sys.path.insert(0, os.path.dirname(cli))
SENT = "ZZID"
os.environ["MILANUNCIOS_STATE"] = tempfile.mkdtemp(prefix="ma-probe-")  # publish receipts and the clock never touch the real state
m = types.ModuleType("probe_cli"); m.__file__ = cli
exec(compile(open(cli, encoding="utf-8").read(), cli, "exec"), m.__dict__)
site = "ma" if hasattr(m, "GWS") else "wp"
calls = []


class Any(dict):  # answers every lookup so commands get as far as their request
    def __missing__(self, k): return Any()
    def get(self, k, d=None): return self[k] if k in self else Any()
    def __iter__(self): return iter(())
    def __str__(self): return "OWNER"
    __int__ = lambda self: 0


AD = {"id": "ZZID", "legacyId": "123456", "title": "t", "description": "d", "price": 1, "status": "ACTIVE", "category": 1, "location": {"locality": {"id": 1}, "province": {"id": 1}},
      "media": {"images": [{"id": "ZZID", "sorting": 1}]}}
CH = {"channel": {"id": "ZZID", "extra_data": {"name": "zzid"}, "config": {"max_message_length": 5000}}, "members": [{"user_id": "OTHER", "user": {"name": "o"}}], "messages": [], "read": []}


MARK = "SYNTHSECRET"
HDRS = "Authorization: Basic " + MARK + "T" + "\nCookie: uid=12; cf_clearance=" + MARK + "U; x=" + MARK + "V\nSet-Cookie: sid=" + MARK + "W; Path=/; HttpOnly\nproxy-authorization: Digest " + MARK + "X\nsent Bearer " + MARK + "Y0123456789abcdef"  # whole-header credentials in plain text (not JSON)
LEAK = {"apiToken": MARK + "A", "accessToken": MARK + "B", "nested": {"password": MARK + "C", "refresh_token": MARK + "D"}, "link": "https://x.test/cb?token=" + MARK + "E&ok=1", "tokens": [MARK + "F"], "apiToken2": {"value": MARK + "G"}, "short": {"token": "abc12"}, "link2": "https://x.test/?token=abc12", "hdr": HDRS, "jwt": "eyJ" + MARK + "aaaa.eyJ" + MARK + "bbbbbb.sig" + MARK}
FIRST = {"tokens": [MARK + "H"], "apiToken": {"value": MARK + "I"}, "session": [{"id": MARK + "J"}]}  # composite secrets at the START of the body (survive a [:200] cut if not redacted first)
FAIL = [0]


def canned(method, url):
    r = canned0(method, url)
    if SECRETS: r.update(LEAK)
    return r


def canned0(method, url):
    """Minimal bodies so a command reaches the request it exists for (an own ad, one chat, its photos)."""
    if "/v2/form/pta/" in url: return {"form": {"fields": []}}
    if re.search(r"/v3/users/[^/]+/classifieds$", url.split("?")[0]): return Any(ads=[AD] if "status=ACTIVE" in url or "status=" not in url else [])
    if url.split("?")[0].endswith("/media"): return Any(media={"images": AD["media"]["images"]})
    if url.endswith("/v1/chat/session-token") or "session-token" in url: return Any(sessionToken="x")
    if url.split("?")[0].endswith("/channels"): return Any(channels=[CH])
    if "/query" in url: return Any(CH)
    if url.endswith("/classifieds/draft"): return Any(id="ZZID")
    if "ad-media/draft" in url: return Any(mediaId="ZZID")
    return Any()


class Resp:
    def __init__(self, body):
        self.body = body; self.status_code = 500 if FAIL[0] else 200
        self.headers = {"content-type": "text/plain" if FAIL[0] == 3 else "application/json"}
        self.text = {0: "{}", 1: json.dumps({**FIRST, **LEAK}), 2: "upstream error " + json.dumps(FIRST) + " tail", 3: "upstream error\n" + HDRS}[int(FAIL[0])]; self.content = self.text.encode()
    def json(self): return self.body


import requests
def fake_request(self, method, url, **kw):
    calls.append((method.upper(), url)); return Resp(canned(method, url))
requests.Session.request = fake_request
m.pace = lambda **kwargs: contextlib.nullcontext()
m.time = types.SimpleNamespace(sleep=lambda seconds: None, time=__import__("time").time)  # read-back waits
if site == "ma":
    m.chrome_cookies = lambda: {"ma_uid": types.SimpleNamespace(value="OWNER", expires=None)}
    # The Chrome path must remain offline too; never open a real tab or ask Telegram in a probe.
    runtime = types.ModuleType("publish_runtime")
    class RuntimeFailure(Exception):
        code, http = 2, None
    class BrowserSession(requests.Session):
        browser = True
        def __init__(self): super().__init__(); self.uid, self.hdr = "OWNER", {}
        def __enter__(self): return self
    runtime.BrowserSession, runtime.RuntimeFailure = BrowserSession, RuntimeFailure
    def approval(*args): raise RuntimeFailure("offline probe: approval not granted")
    runtime.approval = approval
    sys.modules["publish_runtime"] = runtime
else:  # wallapop: skip the cookie export / token mint, hand every command a session whose transport is the fake
    def fake_login():
        s = requests.Session(); s.headers["Authorization"] = "Bearer x"; return s
    m.login = fake_login

tmp = tempfile.NamedTemporaryFile(suffix=".jpg", delete=False); tmp.write(b"x"); tmp.close()


def argv_for(name, q):
    out = []
    if name in getattr(m, "ACTIONS", {}):  # auto action: one value per {} of its route (a trailing users/{} may be left out; give all)
        out = [SENT] * m.ACTIONS[name][2].split("/").count("{}")
        q = type("Q", (), {"_actions": [a for a in q._actions if a.option_strings]})
    for a in q._actions:
        if isinstance(a, argparse._HelpAction): continue
        val = None
        if a.choices: val = str(list(a.choices)[0])
        elif a.type is int: val = "1"
        elif a.type is float: val = "1"
        elif a.dest in ("file", "files", "photo"): val = tmp.name
        elif a.dest == "category": val = "1"
        else: val = SENT
        if a.option_strings:
            if a.dest == "data": out += ["--data", json.dumps({"password": MARK + "P", "a": {"token": MARK + "N"}, "tokens": [MARK + "R"], "apiToken": {"value": MARK + "S"}, "secret": "abc12"}) if SECRETS else "{}"]
            elif a.required: out += [a.option_strings[0], val]
        elif isinstance(a, argparse._SubParsersAction): continue
        elif a.nargs in (None, "+", 1, "*") and not (a.nargs == "*" and False):
            if a.nargs == "?" : continue
            out.append(val)
        elif a.nargs == "?": pass
    if SECRETS and any("--param" in a.option_strings for a in q._actions): out += ["--param", "token=" + MARK + "Q", "--param", "token=abc12"]
    return out



def norm(path):
    path = re.sub(r"https?://[^/]+", "", path).split("?")[0]
    path = re.sub(r"<[^/>]*>", "{}", path)  # network-free preview placeholder (`<legacy-id-of:KEY>`)
    path = re.sub(rf"OWNER|{SENT}|[0-9]{{4,}}|[0-9a-f]{{8}}-[0-9a-f-]{{27}}", "{}", path)
    path = re.sub(r"(?<=/)(?:api/)?(?=api/)", "", path)
    return path.strip("/")


def svc_of(url):
    host = re.match(r"https?://([^/]+)", url).group(1)
    if site == "ma":
        if host.endswith(".gw.milanuncios.com"): return host.split(".")[0]
        if host == "www.milanuncios.com": return "monolith"
    return host


parsers = m.command_parsers() if site == "ma" else m.sub.choices
names = [n for n in parsers if n not in ("drift", "selftest") and (SECRETS or n not in ("doctor", "request", "inbox", "item", "deliveries", "listing options"))]  # drift: a version check, not an endpoint
leaks = []
if os.environ.get("PROBE_ONLY"): names = [n for n in names if n == os.environ["PROBE_ONLY"]]
rows = set()
for n in names:
    calls.clear()
    argv = n.split() + argv_for(n, parsers[n])
    if n == "email-verify": argv = [n, "--data-stdin"]
    for dry, fail, js in [(d, f, j) for d in (["--dry-run"], [], ["--confirm"]) for f in ((0, 1, 2, 3) if SECRETS else (0,)) for j in ((["--json"], []) if SECRETS else ([],))]:
        sys.argv = [cli] + js + dry + argv; FAIL[0] = fail
        if n == "email-verify": sys.stdin = io.StringIO(json.dumps({"token": MARK + "W" if SECRETS else "synthetic"}))
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            try: m.main()
            except SystemExit: pass
            except Exception: pass
        if SECRETS:
            leaks += [(n, " ".join(js + dry), "HTTP200" if not fail else f"HTTP500/{fail}", mk) for mk in sorted(set(re.findall(MARK + r"\w", buf.getvalue())))]
            leaks += [(n, " ".join(js + dry), "HTTP200" if not fail else f"HTTP500/{fail}", "abc12") for _ in [0] if "abc12" in buf.getvalue()]
            if "eyJ" + MARK in buf.getvalue(): leaks.append((n, " ".join(js + dry), "jwt", "eyJ"))
        # a --dry-run preview names the request it would send: `[dry-run] METHOD URL ...`
        calls += [(mm.group(1), mm.group(2)) for mm in re.finditer(r"^\[dry-run\] (GET|POST|PUT|PATCH|DELETE) ((?:https?://)?/?\S+)", buf.getvalue(), re.M)]
        calls[:] = [(a, b if b.startswith("http") else "https://api.wallapop.com/" + b.lstrip("/")) for a, b in calls]
    FAIL[0] = 0
    # live attempt (no --dry-run) of a write is refused before the transport or sent to the fake one: both recorded, nothing leaves this process
    for meth, url in calls: rows.add((n, meth, svc_of(url), norm(url) if site == "wp" else norm(re.sub(r"^https://[^/]+", "", url))))
os.unlink(tmp.name)
if SECRETS:
    sink = "HTTP 500 " + json.dumps(FIRST) + " ?token=abc12 and " + json.dumps({"a": [{"password": MARK + "K"}]}) + "\n" + HDRS
    for js in (True, False):
        m.JSON = js; buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            m.note(sink); m.out({"x": sink}, [sink]); m.out(FIRST, [json.dumps(FIRST)]); m.note(json.dumps({"error": HDRS})); m.note("HTTP 500 Cookie: uid=12; cf_clearance=" + MARK + "U"); m.note("page=2&token=abc12&page=3")
        v = buf.getvalue()
        leaks += [("note/out", "json" if js else "text", "sink", "over-redaction") for _ in [0] if "page=3" not in v]  # a short token must not swallow what follows it
        leaks += [("note/out", "json" if js else "text", "sink", mk) for mk in sorted(set(re.findall(MARK + r"\w", v)))] + [("note/out", "json" if js else "text", "sink", "abc12") for _ in [0] if "abc12" in v]
    for l in leaks: print("LEAK", *l)
    print(f"{len(names)} commands x dry/live x 200/500 x text/json: {len(leaks)} leaks"); sys.exit(1 if leaks else 0)
for r in sorted(rows): print("\t".join(r))
