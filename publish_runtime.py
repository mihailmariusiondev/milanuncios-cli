"""The logged-in Chrome (CDP) transport for ad creation."""

import base64
import os
import json
import re
import time
import urllib.parse
import urllib.request

from websockets.sync.client import connect


CDP = f"http://127.0.0.1:{os.environ.get('MILANUNCIOS_CDP_PORT', '9222')}"


class RuntimeFailure(RuntimeError):
    def __init__(self, message, code=1, http=None, retry_after=None):
        super().__init__(message)
        self.code, self.http, self.retry_after = code, http, retry_after  # retry_after: raw Retry-After header of a STOP, if Chrome saw one


class Response:
    def __init__(self, status, headers, text, url=None):
        self.status_code, self.headers, self.text = status, headers, text
        self.content = text.encode()
        self.url = url

    def json(self):
        return json.loads(self.text)


class BrowserSession:
    browser = True
    """One own tab and paced requests through its Chrome session."""

    def __init__(self):
        self.tab = None
        self.ws = None
        self.seq = 0
        self.stopped = False
        self.requests = {}
        self.extra_status = {}
        self.request_target = None
        self.request_details = {}

    def __enter__(self):
        try:
            req = urllib.request.Request(f"{CDP}/json/new?about:blank", method="PUT")
            with urllib.request.urlopen(req, timeout=10) as response:
                self.tab = json.load(response)
            self.ws = connect(self.tab["webSocketDebuggerUrl"], max_size=None, open_timeout=10, proxy=None)
            self._command("Network.enable")
            self._command("Page.enable")
            self._command("Page.navigate", {"url": "https://www.milanuncios.com/mis-anuncios/"})
            self._wait(4)
            self._check_challenge()
            ck = self._command("Network.getCookies", {"urls": ["https://www.milanuncios.com/"]})["cookies"]
            self.uid = next((c["value"] for c in ck if c["name"] == "ma_uid"), None)
            if not self.uid:
                raise RuntimeFailure("no Milanuncios session in Chrome", 3)
            self.hdr = {"X-MA-User-Id": self.uid, "X-MA-Client": "WEB", "X-Adevinta-Channel": "web-desktop",
                        "x-adevinta-skip-csrf": "true", "Accept": "application/json, application/hal+json"}
            return self
        except RuntimeFailure:
            self.close()
            raise
        except Exception as exc:
            self.close()
            raise RuntimeFailure(f"Chrome unavailable ({type(exc).__name__})", 3) from None

    def __exit__(self, _exc_type, _exc, _traceback):
        self.close()

    def close(self):
        if self.ws is not None:
            try:
                self.ws.close()
            except Exception:
                pass
            self.ws = None
        if self.tab is not None:
            try:
                with urllib.request.urlopen(f"{CDP}/json/close/{self.tab['id']}", timeout=5):
                    pass
            except Exception:
                pass
            self.tab = None

    def _event(self, event):
        method = event.get("method")
        params = event.get("params", {})
        rid = params.get("requestId")
        if method == "Network.requestWillBeSent" and rid:
            url = params.get("request", {}).get("url", "")
            self.requests[rid] = url
            if len(self.requests) > 1024:
                self.requests.pop(next(iter(self.requests)))
            if rid in self.extra_status:
                self._status(url, self.extra_status.pop(rid))
        elif method == "Network.responseReceived":
            response = params.get("response", {})
            headers = {k.lower(): v for k, v in (response.get("headers") or {}).items()}
            self._status(response.get("url", ""), response.get("status"), headers.get("retry-after"))
        elif method == "Network.responseReceivedExtraInfo" and rid:
            status = params.get("statusCode")
            if rid in self.requests:
                self._status(self.requests[rid], status)
            else:
                self.extra_status[rid] = status
                if len(self.extra_status) > 1024:
                    self.extra_status.pop(next(iter(self.extra_status)))
        elif method == "Network.loadingFailed" and rid in self.requests and self.requests[rid] == self.request_target:
            cors = (params.get("corsErrorStatus") or {}).get("corsError", "")
            error = params.get("errorText", "")
            if re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,100}", cors):
                self.request_details["cors"] = cors
            if re.fullmatch(r"net::ERR_[A-Z0-9_]+", error):
                self.request_details["network"] = error

    def _status(self, url, status, retry_after=None):
        host = urllib.parse.urlsplit(url).hostname or ""
        if not (host == "milanuncios.com" or host.endswith(".milanuncios.com")):
            return
        if url == self.request_target and isinstance(status, (int, float)):
            self.request_details["http"] = int(status)
        if status in (403, 429):
            self.stopped = True
            raise RuntimeFailure(f"STOP: Milanuncios returned HTTP {int(status)}", 5, int(status), retry_after)

    def _command(self, method, params=None, timeout=30):
        if self.stopped:
            raise RuntimeFailure("STOP: Milanuncios session halted", 5)
        self.seq += 1
        seq = self.seq
        self.ws.send(json.dumps({"id": seq, "method": method, "params": params or {}}))
        deadline = time.monotonic() + timeout
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise RuntimeFailure("Chrome request timed out")
            try:
                event = json.loads(self.ws.recv(timeout=remaining))
            except TimeoutError:
                raise RuntimeFailure("Chrome request timed out") from None
            except Exception as exc:
                raise RuntimeFailure(f"Chrome connection failed ({type(exc).__name__})") from None
            self._event(event)
            if event.get("id") == seq:
                if "error" in event:
                    raise RuntimeFailure("Chrome DevTools command failed")
                return event.get("result", {})

    def _wait(self, seconds):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            try:
                event = json.loads(self.ws.recv(timeout=deadline - time.monotonic()))
            except TimeoutError:
                return
            self._event(event)

    def evaluate(self, expression, await_promise=True, timeout=30):
        result = self._command("Runtime.evaluate", {"expression": expression, "awaitPromise": await_promise,
                                                     "returnByValue": True}, timeout=timeout)
        if "exceptionDetails" in result or result.get("result", {}).get("subtype") == "error":
            error = result.get("exceptionDetails", {}).get("exception") or result.get("result", {})
            name = error.get("className", "")
            description = error.get("description", "")
            name = name if name in {"TypeError", "AbortError", "Error"} else "Error"
            detail = next((text for text in ("Failed to fetch", "The user aborted a request", "The operation was aborted")
                           if text in description), None)
            raise RuntimeFailure(f"Chrome page evaluation failed ({name}{': ' + detail if detail else ''})")
        return result.get("result", {}).get("value")

    def _check_challenge(self):
        challenge = self.evaluate("""(() => {
          const text = (document.body?.innerText || '').toLowerCase();
          const visible = e => !!(e.offsetWidth || e.offsetHeight || e.getClientRects().length);
          return /verifica que eres humano|verificar que eres humano|prove you are human|verify you are human/.test(text)
            || [...document.querySelectorAll('iframe[src*="captcha" i]')].some(visible);
        })()""")
        if challenge:
            self.stopped = True
            raise RuntimeFailure("STOP: visible captcha or human verification in Chrome", 5)

    def request(self, method, url, timeout=30, headers=None, json=None, data=None, files=None, *, allow_redirects=True):
        parsed = urllib.parse.urlsplit(url)
        host = parsed.hostname or ""
        if (parsed.scheme != "https" or parsed.username or parsed.password or parsed.port not in (None, 443)
                or not (host.endswith(".gw.milanuncios.com") or (host == "www.milanuncios.com" and method.upper() == "GET"))):
            raise RuntimeFailure("Chrome request destination is not permitted", 2)
        self._check_challenge()
        clean_headers = {k: v for k, v in (headers or {}).items()
                         if k.lower() not in {"origin", "referer", "cookie", "content-length", "host"}}
        if not isinstance(timeout, (int, float)) or timeout <= 0:
            raise RuntimeFailure("invalid Chrome request timeout", 2)
        self.request_target = url
        self.request_details = {}
        payload = {"method": method.upper(), "url": url, "headers": clean_headers, "json": json, "data": data,
                   "timeout_ms": max(1, int(timeout * 1000)), "follow_redirects": method.upper() == "GET" and allow_redirects,
                   "files": {}}
        for key, value in (files or {}).items():
            name, stream, mime = value
            payload["files"][key] = {"name": name, "mime": mime,
                                     "base64": base64.b64encode(stream.read()).decode("ascii")}
        expression = """(async p => {
          // only GETs follow redirects: a 307/308 would replay a write; a manual redirect answers status 0 = write unverified
          const options = {method: p.method, headers: p.headers, credentials: 'include', redirect: p.follow_redirects ? 'follow' : 'manual'};
          if (Object.keys(p.files).length) {
            const body = new FormData();
            for (const [key, value] of Object.entries(p.data || {})) body.append(key, String(value));
            for (const [key, file] of Object.entries(p.files)) {
              const bytes = Uint8Array.from(atob(file.base64), c => c.charCodeAt(0));
              let blob = new Blob([bytes], {type: file.mime});
              // The live photo widget uses a 1080px bound, JPEG .8, and preserves the aspect ratio.
              if (file.mime.startsWith('image/')) {
                const image = await createImageBitmap(blob);
                try {
                  const scale = Math.min(1, 1080 / image.width, 1080 / image.height);
                  const canvas = document.createElement('canvas');
                  canvas.width = Math.max(1, Math.round(image.width * scale));
                  canvas.height = Math.max(1, Math.round(image.height * scale));
                  canvas.getContext('2d').drawImage(image, 0, 0, canvas.width, canvas.height);
                  blob = await new Promise(resolve => canvas.toBlob(resolve, 'image/jpeg', .8));
                  if (!blob) throw new Error('Photo encoding failed');
                } finally { image.close(); }
              }
              body.append(key, blob, file.name);
            }
            options.body = body;
          } else if (p.json !== null) {
            options.headers['Content-Type'] = 'application/json';
            options.body = JSON.stringify(p.json);
          }
          const controller = new AbortController();
          options.signal = controller.signal;
          const timer = setTimeout(() => controller.abort(), p.timeout_ms);
          try {
            const r = await fetch(p.url, options);
            return {status: r.status, url: r.url, headers: {'content-type': r.headers.get('content-type') || '', 'retry-after': r.headers.get('retry-after') || ''}, text: await r.text()};
          } finally { clearTimeout(timer); }
        })(""" + __import__("json").dumps(payload) + ")"
        try:
            value = self.evaluate(expression, timeout=timeout + 2)
        except RuntimeFailure as exc:
            if exc.code == 5:
                raise
            self._wait(1)  # loadingFailed/extraInfo may follow the rejected fetch promise
            details = ", ".join(f"{key}={value}" for key, value in self.request_details.items())
            safe_path = re.sub(r"[A-Za-z0-9_-]{32,}", "[REDACTED]", parsed.path)
            endpoint = f"{parsed.scheme}://{host}{safe_path}"
            raise RuntimeFailure(f"{exc}; endpoint={endpoint}" + (f" ({details})" if details else ""),
                                 exc.code, self.request_details.get("http", exc.http)) from None
        if not isinstance(value, dict):
            raise RuntimeFailure("Chrome returned an invalid response")
        ctype = (value.get("headers") or {}).get("content-type", "")
        if value.get("status") in (403, 429) or "captcha" in ctype or ("html" in ctype and re.search(r"<title[^>]*>[^<]*captcha", value.get("text", "")[:3000], re.I)):
            self.stopped = True
            raise RuntimeFailure(f"STOP: Milanuncios response HTTP {value.get('status')}", 5, value.get("status"), (value.get("headers") or {}).get("retry-after") or None)
        self._check_challenge()
        return Response(value["status"], value["headers"], value["text"], value.get("url"))
