#!/usr/bin/env -S uv run --quiet --with requests --with yt-dlp --with websockets python
"""Focused offline smoke: real create builder, preview gate and Chrome STOP, no account writes."""
import argparse
import contextlib
import io
import json
from pathlib import Path
import runpy
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
import publish_runtime as runtime
cli = runpy.run_path(str(root / "milanuncios"))
g = cli["ad_create"].__globals__
g["JSON"] = True
fields = {"title": {"required": True}, "description": {"required": True}, "price": {"required": True},
          "itemCondition": {"required": True, "datalist": [{"value": "GOOD_CONDITION"}]}}
row = {"id": "draft-id", "category": 2217, "title": "Phone", "description": "Phone description", "price": 10,
       "location": {"locality": {"id": 1}, "province": {"id": 2}}}

with tempfile.TemporaryDirectory(prefix="ma-create-", dir="/tmp") as temp:
    temp = Path(temp)
    photos = [temp / f"{i}.jpg" for i in range(3)]
    for photo in photos: photo.write_bytes(b"fixture")
    args = argparse.Namespace(category="2217", title="Phone", description="Phone description", price=10.0,
        condition="GOOD_CONDITION", weight="NONE", like="location-source", photo=[str(p) for p in photos], attr=[], approval_digest=None, draft_id=None)
    g["create_fields"] = lambda *_: fields
    g["iter_ads"] = lambda *_: iter([{**row, "id": "location-source", "title": "Location source", "status": "ACTIVE"}])
    state = {"calls": [], "drop": False, "upload_fail": False}
    def gateway(s, method, service, path, **kw):
        state["calls"].append((method, path, kw))
        if path == "/api/v2/classifieds/draft": return {"id": "draft-id"}
        if path == "/v3/ad-media/draft":
            if state["upload_fail"]: raise cli["CliError"]("upload failed", 1)
            return {"mediaId": f"image-{len([c for c in state['calls'] if 'ad-media/draft' in c[1]])}"}
        if path == "/api/v2/classifieds":
            assert kw["json"]["images"] == {"images": [{"id": f"image-{i}", "sorting": i} for i in range(1, 4)]}
            return {"id": "draft-id"}
        if path.endswith("/identifiers"): return {"ad": {"id": "draft-id", "legacyId": 123}}
        if path == "/api/v2/classifieds/draft-id": return {"title": "Phone", "description": "Phone description", "category": 2217, "price": 10, "itemCondition": "GOOD_CONDITION"}
        if path.endswith("/media"):
            return {"media": {"images": [{"id": f"image-{i}", "sorting": i} for i in range(1, 3 if state["drop"] else 4)]}}
        raise AssertionError(path)
    g["gw"] = gateway
    g["send"] = lambda *_args, **_kw: argparse.Namespace(url="https://www.milanuncios.com/moviles-xiaomi/phone-123.htm")
    session = argparse.Namespace(uid="owner")
    def approve():
        """Run the network-free preview and approve its content_sha256, as the user would."""
        g["DRY"] = True; output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(io.StringIO()): g["ad_create"](None, args)
        g["DRY"] = False; data = json.loads(output.getvalue())["data"]
        args.approval_digest = data["content_sha256"]; return data
    assert len(approve()["body"]["images"]["images"]) == 3
    assert not state["calls"], "the preview makes no request and needs no session"
    args.approval_digest = None
    try: g["ad_create"](session, args)
    except cli["CliError"] as error: assert error.code == 2
    else: raise AssertionError("--confirm without --approval-digest must refuse")
    assert not state["calls"]
    for name in ("milanuncios", "publish_runtime.py"): (temp / name).write_bytes((root / name).read_bytes())
    g["__file__"] = str(temp / "milanuncios")  # the evidence file lands in the temp dir, not in the repo
    g["STATE"] = str(temp / "state")  # pace() writes its clock here; sleeps are patched out
    g["pace"] = contextlib.nullcontext
    approve()
    loc = {**row, "id": "location-source", "title": "Location source", "status": "ACTIVE"}
    lag = {"left": 1}  # first listing after the create has no legacyId yet: this was the KeyError 'legacyId'
    def listing(*_):
        if not state["calls"] or not any(c[1] == "/api/v2/classifieds" for c in state["calls"]): return iter([loc])
        if lag["left"]: lag["left"] -= 1; return iter([loc, {k: v for k, v in row.items()}])
        return iter([loc, {**row, "legacyId": 123}])
    g["iter_ads"] = listing
    with contextlib.redirect_stdout(io.StringIO()) as buf: g["ad_create"](session, args)
    result = json.loads(buf.getvalue())["data"]
    assert result["state"] == "verified" and result["photos"] == 3 and result["legacy_id"] == 123, result
    assert len([c for c in state["calls"] if c[0] == "POST" and c[1] == "/api/v2/classifieds"]) == 1
    assert all(c[2].get("write") for c in state["calls"] if c[0] == "POST"), "every create-flow POST is flagged as a write"
    for failure in ("drop", "upload_fail"):
        state["calls"] = []; state[failure] = True; lag["left"] = 0
        try: g["ad_create"](session, args)
        except cli["CliError"]: pass
        else: raise AssertionError("partial upload/read-back must fail")
        if failure == "upload_fail": assert not any(c[1] == "/api/v2/classifieds" for c in state["calls"])
        state[failure] = False
    args.draft_id = "draft-id"; approve()
    state["calls"] = []; lag["left"] = 0
    g["iter_ads"] = lambda *_: iter([loc] if not any(c[1] == "/api/v2/classifieds" for c in state["calls"]) else [loc, {**row, "legacyId": 123}])
    with contextlib.redirect_stdout(io.StringIO()): g["ad_create"](session, args)
    assert not any(c[1] == "/api/v2/classifieds/draft" for c in state["calls"]), "resume never creates another draft"
    g["iter_ads"] = lambda *_: iter([{**row, "legacyId": 123, "status": "ACTIVE"}])
    state["calls"] = []
    try: g["ad_create"](session, args)
    except cli["CliError"] as error: assert error.code == 4
    else: raise AssertionError("existing published ad must block duplicate creation")
    assert not state["calls"]
    g["iter_ads"] = lambda *_: iter([loc])
    args.draft_id = None; approve(); args.title = "Phone 2"  # content changed after the approval
    state["calls"] = []
    try: g["ad_create"](session, args)
    except cli["CliError"] as error: assert error.code == 2
    else: raise AssertionError("changed content must fail")
    assert not state["calls"]

for status in (403, 429):
    browser = runtime.BrowserSession()
    try: browser._event({"method": "Network.responseReceived", "params": {"response": {"url": "https://classifieds.gw.milanuncios.com/test", "status": status}}})
    except runtime.RuntimeFailure as error: assert error.code == 5 and browser.stopped
    else: raise AssertionError("must stop on first block")
    try: browser._command("Network.enable")
    except runtime.RuntimeFailure as error: assert error.code == 5
    else: raise AssertionError("no command after STOP")
for status in (403, 429):
    for info_first in (False, True):
        browser = runtime.BrowserSession()
        request = {"method": "Network.requestWillBeSent", "params": {"requestId": "upload", "request": {"url": "https://classifieds.gw.milanuncios.com/upload"}}}
        info = {"method": "Network.responseReceivedExtraInfo", "params": {"requestId": "upload", "statusCode": status}}
        try:
            for event in ([info, request] if info_first else [request, info]): browser._event(event)
        except runtime.RuntimeFailure as error: assert error.code == 5 and error.http == status
        else: raise AssertionError("CORS-hidden block must STOP in either CDP event order")
print("PASS: network-free preview, digest required on --confirm, create with a lagging legacyId, draft resume, duplicate refusal, CORS-hidden STOP, three photos, final IDs/read-back, partial failures, changed digest, first-block STOP")
