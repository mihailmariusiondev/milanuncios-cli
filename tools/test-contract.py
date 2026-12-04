#!/usr/bin/env -S uv run --quiet --with requests --with yt-dlp --with websockets python
"""Offline proof of the CLI contract: envelope, flags after the command, doctor and write previews send nothing, 403/429 start a cool-down that refuses every later request, a rejected write is not 'happened'. No network."""
import contextlib, json, os, runpy, subprocess, tempfile, time
from pathlib import Path
from types import SimpleNamespace

root = Path(__file__).resolve().parents[1]; cli = str(root / "milanuncios")
state = tempfile.mkdtemp(prefix="ma-contract-", dir="/tmp")
env = {**os.environ, "MILANUNCIOS_STATE": state, "HTTPS_PROXY": "http://127.0.0.1:9", "HTTP_PROXY": "http://127.0.0.1:9", "NO_PROXY": ""}  # a dead proxy: any request fails loudly


def run(*a):
    r = subprocess.run([cli, *a], capture_output=True, text=True, env=env, timeout=60)
    return r.returncode, (json.loads(r.stdout) if r.stdout.startswith("{") else r.stdout)

code, d = run("doctor", "--json")  # --json after the command
assert code in (0, 3) and d["schema_version"] == 2 and d["outcome"] in ("ok", "auth") and "error" in d and d["data"]["exit_codes"] and d["exit_code"] == code and d["data"]["live"] is None, d
assert "ASC" in d["data"]["credential_names"] and not __import__("re").search(r"[A-Za-z0-9_.-]{40,}", json.dumps(d)), "names only, never a cookie value"
code, d = run("--json", "bogus")
assert code == 2 and d["ok"] is False and d["data"] is None and d["error"]["code"] == "usage" and {"retryable", "write_happened", "next_step", "http", "code", "message", "hint"} <= set(d["error"]), d
for flag in ("--con", "--conf", "--sen", "--com"):  # abbreviations are usage errors so an approval hook can match full flags
    for argv in ((flag, "--json", "pause", "1"), ("--json", "pause", "1", flag)):
        code, d = run(*argv); assert code == 2 and d["error"]["code"] == "usage", (argv, code, d)
code, d = run("pause", "123", "--json")  # preview needs no login and no network
assert code == 0 and d["outcome"] == "preview" and d["data"]["requests"][0]["method"] == "PUT", d
code, d = run("--json", "reply", "x", "hola", "--confirm", "--dry-run")  # --dry-run wins over --confirm; the chat preview is network-free (dead proxy)
assert code == 0 and d["outcome"] == "preview", (code, d)

def load(**kw):
    ns = runpy.run_path(cli)["send"].__globals__  # the live module namespace, not run_path's copy
    ns.update(kw); return ns


g = load(STATE=state, pace=contextlib.nullcontext); send = g["send"]
s = SimpleNamespace(uid="1", request=lambda m, u, **kw: SimpleNamespace(status_code=403, headers={"Retry-After": "120"}, text="", content=b""))
try: send(s, "GET", "https://classifieds.gw.milanuncios.com/x")
except g["CliError"] as e: assert e.code == 5 and e.http == 403
else: raise AssertionError("403 must STOP")
until = float(Path(state, "halt").read_text()); assert 100 < until - time.time() <= 120, "Retry-After is the cool-down"
g2 = load(STATE=state); real_pace = g2["pace"]
try:
    with real_pace(): pass
except g2["CliError"] as e: assert e.code == 5 and "cool-down" in str(e)
else: raise AssertionError("a cool-down must refuse later requests")
g3 = load(STATE=state + "-2", pace=contextlib.nullcontext, DRY=False)
s = SimpleNamespace(uid="1", request=lambda m, u, **kw: SimpleNamespace(status_code=422, headers={}, text="no", content=b"no"))
try: g3["send"](s, "PUT", "https://classifieds.gw.milanuncios.com/x", write=True, json={})
except g3["CliError"]: assert g3["write_happened"]() is False, "a 4xx rejected the write"
s = SimpleNamespace(uid="1", request=lambda m, u, **kw: SimpleNamespace(status_code=200 if u.endswith("/a") else 503, headers={}, text="{}", content=b"{}", json=lambda: {}))
g3["send"](s, "PUT", "https://classifieds.gw.milanuncios.com/a", write=True, json={})
try: g3["send"](s, "PUT", "https://classifieds.gw.milanuncios.com/b", write=True, json={})
except g3["CliError"] as e: assert e.code == 4 and g3["write_happened"]() is True, "a later 5xx never hides a landed write"
s = SimpleNamespace(uid="1", request=lambda m, u, **kw: SimpleNamespace(status_code=200, headers={"content-type": "application/json"}, text='{"title":"captcha solver"}', content=b"x", json=lambda: {"title": "captcha solver"}))
assert g3["send"](s, "GET", "https://classifieds.gw.milanuncios.com/c") == {"title": "captcha solver"}, "a JSON body with the word captcha is not a STOP"
seen = {}
s = SimpleNamespace(uid="1", request=lambda m, u, **kw: seen.update(kw) or SimpleNamespace(status_code=200, headers={}, text="{}", content=b"{}", json=lambda: {}))
g3["send"](s, "POST", "https://classifieds.gw.milanuncios.com/d", write=True, json={}); assert seen["allow_redirects"] is False, "writes never follow redirects"
print("PASS: v2 envelope, abbreviations rejected, flags after the command, offline doctor, network-free previews, STOP cool-down blocks the next process, write stages, JSON captcha word, no write redirects")
