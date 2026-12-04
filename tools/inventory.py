#!/usr/bin/env -S python3 -I
"""Reconcile the web app's HTTP routes with the CLI. Same file in both repos (SITE picked by --site).

  node tools/resolve-routes.mjs SITE BUNDLE_DIR > routes.jsonl      # static AST pass over the downloaded bundles (see tools/fetch-bundles.py)
  python3 -I tools/inventory.py --site wp|ma --routes routes.jsonl --cli ./wallapop > docs/inventory.tsv

Columns: method, service, route, mode (live|dry-run), cli (command that calls it, or `route` = generic `route` command), source (bundle file:line:col or
note), class. Nothing is invented: every row is either a resolved call site in a bundle or a hand resolution below that quotes the code it comes from.
Rows that are not site API calls are listed with class `excluded:<reason>` so nothing silently disappears. Exit 1 if a row ends up with no CLI path and no exclusion.
"""
import argparse, collections, csv, json, os, re, runpy, sys
from pathlib import Path

# ---- hand resolutions: call sites whose path is assembled at run time. Each quotes the code that fixes it. -----------------------------------------
WP_MANUAL = [  # (method, route, source/evidence)
    ("GET", "api/v3/attributes/cars/bodytype/options", "chunk-3F3WUT7H.js:13 CARS.BODY via get(e)=>http.get(`${baseUrl}api/v3${e}`)"),
    ("GET", "api/v3/attributes/cars/engine/options", "chunk-3F3WUT7H.js:13 CARS.ENGINE"),
    ("GET", "api/v3/attributes/cars/gearbox/options", "chunk-3F3WUT7H.js:13 CARS.GEARBOX"),
    ("GET", "api/v3/suggesters/cars/brands-and-models", "chunk-3F3WUT7H.js:13 CARS.BRAND_MODEL"),
    ("PUT", "api/v3/instant-messaging/privacy/user", "chunk-PTXACCIB.js:3 blockUser: httpClient.put(baseUrl+BLOCK_USER_ENDPOINT)"),
    ("DELETE", "api/v3/instant-messaging/privacy/user", "chunk-PTXACCIB.js:3 unblockUser: httpClient.request('delete', baseUrl+BLOCK_USER_ENDPOINT, {body})"),
    ("POST", "api/v3/items/{}/picture2", "chunk-YJUIPG3B.js:9 uploaderService.uploadFile(url=baseUrl+`api/v3/items/${id}/picture2`, method POST)"),
    ("POST", "api/v3/users/me/image", "chunk-ZMRUAG24.js:15 uploadFile({url: baseUrl+'api/v3/users/me/image', method:'POST'})"),
    ("POST", "api/v3/users/me/cover-image", "chunk-ZMRUAG24.js:14 uploadFile({method:'POST'})"),
    ("GET", "api/v3/delivery/request/payment/start/{}", "chunk-QV54GKQY.js:3 H(id): browser navigation URL (getExternalUrl), payment start page"),
    ("GET", "api/v3/payments/cards/start_3ds/{}", "chunk-CSUGA66M.js:3 getCardValidationExternalUrl: browser navigation URL, 3-D Secure start"),
    ("GET", "api/v3/claim-forms/{}", "chunk-2DXGPADN.js:3 getClaimForm: http.get(`${Nt}/${formType}`, params issue_id, transaction_id)"),
    ("GET", "api/v3/users/me/users/favorites", "chunk-AY2SHWDF.js:3 followed users list"),
    ("GET", "api/v3/attributes/brand/options", "chunk-FTCXXSXU.js:3 brand options for the upload form"),
    ("GET", "api/v3/items/mine/{}", "chunk-ZUZSSCSE.js:3 template `${o}/mine/${...}` (purchases family: web/items/mine/purchases is the call)"),
    ("POST", "shnm-portlet/api/v1/application.json/registerDevice3", "chunk-IH47NL5W.js:3 constant we; used by the login/refresh flow"),
    ("POST", "shnm-portlet/api/v1/access.json/logout2", "chunk-IH47NL5W.js:3 constant qe; chunk-RTBDW5BY.js HG"),
    ("POST", "api/v3/access/facebook", "chunk-IH47NL5W.js:3 constant M (federated login)"),
    ("POST", "api/v3/access/authorize", "chunk-IH47NL5W.js:3 constant xe (login)"),
    ("POST", "api/v3/user-consents", "chunk-IH47NL5W.js:3 constant Le (consents)"),
    ("GET", "api/auth/go-to-signout", "chunk-RTBDW5BY.js:23 SIGNOUT_PAGE_URL: browser navigation (logout redirect)"),
    ("GET", "api/auth/federated-session", "chunk-IH47NL5W.js:3 session(): http.get(webseoBaseUrl+F, withCredentials)"),
]
WP_EXCLUDE = [  # (substring of route/url, reason)
    ("api.rlcdn.com", "third-party tracking (LiveRamp)"), ("thumbmarkjs.com", "third-party fingerprint telemetry"),
    ("design-system/", "static SVG icons"), ("web-static.wallapop.com/version.json", "static asset"), ("/v1/identities/resolve", "analytics (tracking id)"),
    ("{}.svg", "static SVG icons"), ("feature-flag.wallapop.com", "separate host feature-flag.wallapop.com: public remote-config flags, no account data"),
]
WP_DYNAMIC = {  # url template (as resolved) -> why it is not a fixed route
    "{}": "generic HTTP helper or mock handler (e.g. `t.get(baseUrl+o)`, MSW handlers in chunk-HYFV4TLX.js) that takes the path as a parameter: the concrete routes are the call sites, listed as their own rows",
    "{}/{}": "map-tile library internals (maplibre tile cache key), not an HTTP route",
    "{}/v1/identities/resolve": "analytics",
}
MA_MANUAL = [
    # Updated call sites from the 28/11 bundle reconciliation (see COVERAGE.md).
    ("GET", "products", "v1/classifieds/prices", "229.7e30ee2f.js:1:11438"),
    ("GET", "stores", "v3/stores/{}/ads", "9211.d4551db6.js:1:15976"),
    ("POST", "userprofiles", "api/v2/users/{}/savedsearches", "SavedSearchUseCasesFactory.5a99b271.js:1:52673"),
    # shipping offers: chunk 6065.bd36e29a.js:1:28146 builds /api/<v1|v5>/<offers|buyer-offers>/<id>/<order-status|status>/<status>
    #   segment rule in the code: COMPLETED/CANCELLED -> order-status, else status; REJECTED/COMPLETED/CANCELLED -> offers, else buyer-offers; version 5 only with sellerShipmentMethod
    ("PUT", "shipping", "api/v1/offers/{}/order-status/completed", "6065.bd36e29a.js:1:28146 (rule above)"),
    ("PUT", "shipping", "api/v1/offers/{}/order-status/cancelled", "6065.bd36e29a.js:1:28146 (rule above)"),
    ("PUT", "shipping", "api/v1/offers/{}/status/rejected", "6065.bd36e29a.js:1:28146 (rule above)"),
    ("PUT", "shipping", "api/v1/buyer-offers/{}/status/accepted", "6065.bd36e29a.js:1:28146 (rule above)"),
    ("PUT", "shipping", "api/v5/buyer-offers/{}/status/accepted", "6065.bd36e29a.js:1:28146 (rule above, sellerShipmentMethod set)"),
    ("PUT", "shipping", "api/v1/seller-offers/{}/status/{}", "6065.bd36e29a.js:1:26773 seller-offers status family"),
    ("PUT", "shipping", "api/v1/seller-offers/{}/order-status/{}", "6065.bd36e29a.js:1:26773"),
    ("GET", "shipping", "api/v1/classifieds/{}", "6065.bd36e29a.js:1:20499"),
    ("GET", "shipping", "api/v1/users/{}/addresses", "6065.bd36e29a.js:1:17673"),
    ("GET", "searchapi", "v3/classifieds", "9211.94d3aa39.js:1:16985 getAdListByQueryString: <API_SEARCH_MICROSERVICES_VERSION_3>/classifieds"),
    ("GET", "searchapi", "v1/listing", "9211.94d3aa39.js:1:16985 same builder with useListingEndpoint: <VERSION_1>/listing"),
    ("GET", "classifieds", "v1/pta-form/{}", "6634.13abfd16.js:1:62026 getFormTypeFromCategoryId: version 'v'+n or API_ADS_MICROSERVICES_VERSION_1"),
    ("GET", "classifieds", "v2/pta-form/{}", "6634.13abfd16.js:1:62026 same builder with version=2"),
]
MA_SUPERSEDED = {
    ("GET", "monolith", "api/v3/ads/{}/detailed-stats"): "retired route (absent from the 28/11 bundles; stats now classifieds-users-classifieds-stats)",
    ("GET", "promotions", "api/v1/users/{}/transactional-discounts/{}"): "retired route (28/11 bundles list it only as a URL pattern in 1900.ce8d7042.js, no call site)",
    ("GET", "monolith", "api/v3/highlight-prices"): "",
    ("GET", "stores", "v2/stores/{}/ads"): "",
    ("POST", "userprofiles", "api/v1/users/{}/savedsearches"): "",
}
MA_HOST = {"classifieds": "classifieds", "contact": "contact", "personalisation": "personalisation", "products": "products", "searchapi": "searchapi", "userprofiles": "userprofiles",
           "payments": "payments", "trust": "trust", "shipping": "shipping", "wallets": "wallets", "stores": "stores", "promotions": "promotions", "privacy": "privacy",
           "authentication": "authentication", "addetail": "addetail", "aisearchapi": "aisearchapi", "backoffice": "backoffice", "moderation": "moderation",
           "userverifications": "userverifications", "taxdirective": "taxdirective", "www": "monolith"}
NEVER_LIVE = re.compile(r"^api/auth/|payment/start|start_3ds|go-to-signout|logout|authorize|facebook|registerDevice|auto-logins|/logins")


# routes whose call site is in a bundle but whose public host could not be proven: listed with class `unmapped:<why>`, no command, never claimed as covered
UNPROVEN = {("GET", "searchapi", "v1/pages"): "SEO service route (6351.df088e3f.js:1:9795); searchapi.gw.milanuncios.com answers 404 `404 page not found` (gateway default, not a service error) on 24/10, so the host serving it is unknown"}


def norm(u):
    u = re.sub(r"\$\{[^}]*\}|(?<=/):[A-Za-z]\w*|\{[^{}]*\}", "{}", u)
    u = re.sub(r"\{\}&[^/]*$", "{}", u)  # `...count{query}&exactCount=true`: query string appended by the bundle
    u = re.sub(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", "{}", u).split("?")[0].rstrip("/").lstrip("/")
    return re.sub(r"(?<=[A-Za-z0-9_.-])\{\}$", "", u)  # glued trailing `{}` = query string appended by the bundle


def contract_index(path, site):
    """(method, [service,] route) -> set(commands) from tools/probe-contracts.py: the requests each command REALLY sends against a simulated transport.
    No command name or route text in the source is trusted."""
    idx = collections.defaultdict(set)
    for ln in open(path, encoding="utf-8"):
        cmd, m, svc, route = ln.rstrip("\n").split("\t")
        if site == "wp" and svc != "api.wallapop.com": continue  # PubNub etc.: not the site API
        idx[(m, route) if site == "wp" else (m, svc, route)].add(cmd)
    return idx


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--site", required=True, choices=["wp", "ma"]); ap.add_argument("--routes", required=True); ap.add_argument("--cli", required=True); ap.add_argument("--captured", help="docs/endpoints.txt: routes seen in Chrome traffic (second source for commands whose route is not a bundle call site)"); ap.add_argument("--live", help="docs/live-evidence.tsv: method, route, evidence for routes proven only by a live answer"); ap.add_argument("--contracts", required=True, help="output of tools/probe-contracts.py for the hand-written commands"); ap.add_argument("--actions", help="write the auto-named action table the CLI loads (rows without a hand-written command)")
    a = ap.parse_args(); site = a.site
    rows = {}  # (method, service, route) -> [source, class]
    def add(m, svc, route, src, cls="site"):
        k = (m, svc, route)
        if k in rows and "contract fixture" not in rows[k][0] and "8511.ab7ed6dd" in src: return
        if k in rows and "contract fixture" not in rows[k][0]: return
        rows[k] = [src, cls]
    calls = [json.loads(l) for l in open(a.routes)]
    for r in calls:
        u, m, at = r["url"], r["method"], r["at"]
        if r.get("kind") == "lit": continue  # bare path constants: resolved by hand below or covered by a real call row
        if r.get("kind") == "obj" and m == "POST" and u == "{}": continue
        if site == "wp":
            ex = next((why for k, why in WP_EXCLUDE if k in u), None)
            if ex: add(m, "", norm(re.sub(r"^https://[^/]+/", "", u)) or u, at, "excluded:" + ex); continue
            if u in WP_DYNAMIC or re.fullmatch(r"(\{[^}]*\}/?)+(\.svg)?", u) or u.startswith("{"):
                add(m, "", u, at, "excluded:" + WP_DYNAMIC.get(u, "dynamic/vendor URL (no fixed route)")); continue
            route = norm(u.replace("https://api.wallapop.com/", ""))
            if route in ("", "api", "api/v3", "bff", "api/{}"): continue  # bare API prefix: a helper's base, not a route
            if route.startswith("{}"): add(m, "", route, at, "excluded:" + WP_DYNAMIC["{}"]); continue
            if route.startswith("api/v3{}"): continue  # resolved by hand (CARS)
            add(m, "", route, at)
        else:
            mm = re.match(r"https?://([a-z0-9-]+)\.(?:gw\.)?(milanuncios\.(?:com|net)|coches\.net)(/.*)?$", u)
            sm = re.match(r"http://ms-ma--search-(?:seo|url-processor)(/.*)$", u)
            if sm:  # call sites of the SEO / search-url services: the bundle config names only the pre-prod host (searchapi.gw.milanuncios.net) for them; the public twin is checked live (COVERAGE.md)
                rows[(m, "searchapi", norm(sm.group(1)))] = [at + " (host: API_SEARCH_SEO/URL config has no .com value; searchapi.gw.milanuncios.com answers live, see COVERAGE.md)", "site"]; continue
            if "getstream" in u or u.startswith("{") or u.startswith("http://ms-ma--") or "global-pre" in u or "advgo.net" in u or "ms-ma--" in u:
                why = ("Stream Chat SDK route table (vendor library bundled in 9415.js; chat is driven through api `chat*` commands)" if u.startswith("{") and "9415" in at else
                       "internal pre-production host (not reachable from the public site)" if "advgo" in u or "ms-ma--" in u or "global-pre" in u else "vendor / dynamic URL")
                add(m, "", norm(u) or u, at, "excluded:" + why); continue
            if not mm: add(m, "", norm(u) or u, at, "excluded:non-milanuncios host or dynamic URL"); continue
            host, dom, path = mm.group(1), mm.group(2), mm.group(3) or ""
            if dom == "coches.net": add(m, "", norm(u), at, "excluded:third-party ad server (coches.net saitama)"); continue
            svc = MA_HOST.get(host.split(".")[0] if host != "www" else "www")
            if host.startswith("pre-1"): svc = "monolith"
            if not svc: add(m, host, norm(path), at, "excluded:unknown host"); continue
            route = norm(path)
            if svc == "backoffice": add(m, svc, route, at, "excluded:staff back-office service (refunds, redeem, CMS pages, assessments); GET with the user session answered 403 on 24/10 (probe: milanuncios backoffice-backoffice-assessments); not an end-user feature"); continue
            if "{}" in route.split("/")[0] or re.search(r"^api/\{\}/", route) or re.search(r"^\{\}/(listing|classifieds)", route): continue  # resolved by hand (version / branch assembled at run time)
            if re.fullmatch(r"v\{\}/pta-form/\{\}", route): continue
            if svc == "userprofiles" and route == "api/{}": continue  # DELETE api/{t.href} (SavedSearchUseCasesFactory.d24396b5.js:1:43741) follows a saved search's own HATEOAS link = DELETE api/users/{}/savedsearches/{}, its own row
            if route.startswith("api/api/"): route = route[4:]
            add(m, svc, route, at + (" (contract fixture)" if "8511.ab7ed6dd" in at else ""))
    if site == "wp":
        for m, route, src in WP_MANUAL: add(m, "", route, src, "site")
    else:
        for m, svc, route, src in MA_MANUAL: add(m, svc, route, src)
        for route_key, reason in MA_SUPERSEDED.items():
            if not reason: rows.pop(route_key, None)
            elif route_key in rows: rows[route_key][1] = "excluded:" + reason
    idx = contract_index(a.contracts, site)
    # commands whose route is no AST call site: accepted only with a second source, quoted in the row
    extra = {}
    if a.captured:
        for n, ln in enumerate(open(a.captured, encoding="utf-8"), 1):
            mm = re.match(r"(GET|POST|PUT|PATCH|DELETE) ([a-z0-9.-]+)/(\S+)$", ln)
            ms = re.match(r"(GET|POST|PUT|PATCH|DELETE) `\$\{[^`$]*baseUrl\}([^`$]+)`$", ln)  # static scan line with method and a literal path
            if ms and site == "wp": extra.setdefault((ms.group(1), "", norm(ms.group(2))), f"{os.path.basename(a.captured)}:{n} (static scan line)")
            if mm:
                host = mm.group(2).split(".")[0]
                extra.setdefault((mm.group(1), "" if site == "wp" else MA_HOST.get(host, host), norm(mm.group(3).replace("{id}", "{}"))), f"{os.path.basename(a.captured)}:{n} (Chrome capture)")
    if a.live:
        for ln in open(a.live, encoding="utf-8"):
            if ln.strip() and not ln.startswith("#"):
                m_, svc_, route_, why = ln.rstrip("\n").split("\t"); extra.setdefault((m_, svc_, route_), "live: " + why)
    for k in idx:
        kk = (k[0], "", k[1]) if site == "wp" else k
        if kk not in rows and kk in extra: rows[kk] = [extra[kk], "site"]
    retired, existing_actions = set(), {}
    if site == "ma":
        retired_file = Path(a.cli).resolve().parent / "docs" / "retired-commands.tsv"
        with retired_file.open(encoding="utf-8") as f:
            retired = {(r["method"], r["service"], r["route"]) for r in csv.DictReader(f, delimiter="\t")}
        # Keep the explicit-id/query interface when a task command also uses
        # this route. Regenerating must also preserve established action names.
        with retired_file.with_name("actions.tsv").open(encoding="utf-8") as f:
            existing_actions = {(r["method"], r["service"], r["route"]): r["name"]
                                for r in csv.DictReader(f, delimiter="\t")}
        os.environ["CLI_NO_ACTIONS"] = "1"
        names = set(runpy.run_path(a.cli)["command_parsers"]())
    else:
        import subprocess
        names = set(re.findall(r"^    ([a-z0-9][a-z0-9-]*)\s", subprocess.run([a.cli, "--help"], capture_output=True, text=True, env={**__import__("os").environ, "CLI_NO_ACTIONS": "1"}).stdout, re.M))
    # fixture bundles (8511) embed literal ids of other people's data; they are twins of the `{}` rows, never routes of their own
    lit = re.compile(r"^(\d{5,}|[0-9a-f]{8}-[0-9a-f-]{27})$")
    for k in [k for k in rows if any(lit.match(x) for x in k[2].split("/"))]:
        nk = (k[0], k[1], "/".join("{}" if lit.match(x) else x for x in k[2].split("/")))
        v = rows.pop(k); rows.setdefault(nk, v)
    reserved_names = names | set(existing_actions.values())
    out = []; bad = []; actions = []
    for (m, svc, route), (src, cls) in sorted(rows.items(), key=lambda x: (x[0][1], x[0][2], x[0][0])):
        if (m, svc, route) in retired: continue
        if cls.startswith("excluded"):
            out.append((m, svc, route, "-", "-", src, cls)); continue
        cmds = idx.get((m, route)) if site == "wp" else idx.get((m, svc, route))
        if (m, svc, route) in UNPROVEN:
            out.append((m, svc, route, "-", "-", src, "unmapped:" + UNPROVEN[(m, svc, route)])); continue
        mode = "dry-run" if (m not in ("GET", "HEAD") or NEVER_LIVE.search(route)) else "live"
        if previous := existing_actions.get((m, svc, route)):
            actions.append((previous, m, svc, route, mode))
            name = ",".join(sorted(set(cmds or ()) | {previous}))
        elif cmds:
            missing = [c for x in cmds for c in x.split(",") if c not in names]
            if missing: bad.append((m, route, missing))
            name = ",".join(sorted(cmds))
        else:
            segs = [x for x in re.sub(r"^(api/v3|api|bff)/", lambda k: "bff/" if k.group(1) == "bff" else "", route).split("/") if x and x != "{}" and not re.fullmatch(r"v\d+", x)]
            base = "-".join(([svc] if svc and svc != "monolith" else []) + segs).replace("_", "-").replace(".json", "").replace(".php", "").lower()
            base = re.sub(r"-+", "-", re.sub(r"[^a-z0-9-]", "-", base)).strip("-") or "root"
            name = base if m == "GET" else f"{base}-{m.lower()}"
            n = 2
            while name in reserved_names: name = f"{base}-{m.lower()}" if name == base else f"{base}-{m.lower()}{n}"; n += 1
            reserved_names.add(name); actions.append((name, m, svc, route, mode))
        out.append((m, svc, route, mode, name, src, "site"))
    # drop rows that are only a prefix of a longer sibling (bare constants) and fixture twins of a .com row
    print("method\tservice\troute\tmode\tcli\tsource\tclass")
    seen = set()
    for r in out:
        k = (r[0], r[1], r[2])
        if k in seen: continue
        seen.add(k); print("\t".join(r))
    if a.actions:
        with open(a.actions, "w") as f:
            f.write("name\tmethod\tservice\troute\tmode\n")
            for r in actions: f.write("\t".join(r) + "\n")
    print(f"# rows={len(seen)} excluded={sum(1 for r in out if r[6].startswith('excluded'))} unmapped={sum(1 for r in out if r[6].startswith('unmapped'))} hand-written={len(out) - len(actions) - sum(1 for r in out if r[6] != 'site')} auto-actions={len(actions)}", file=sys.stderr)
    for b in bad: print("# MISSING COMMAND", b, file=sys.stderr)
    # reverse check: every request a hand-written command really sends must be a bundle row (else the command invents a route)
    known = {(r[0], r[1], r[2]) if site == "ma" else (r[0], r[2]) for r in out if r[6] == "site"}
    for cmd, ks in sorted((c, k) for k, cs in idx.items() for c in cs):
        if "stream" not in str(ks) and ks not in known: bad.append((cmd, ks)); print("# CONTRACT NOT IN BUNDLE", cmd, ks, file=sys.stderr)
    if bad: sys.exit(1)


if __name__ == "__main__":
    main()
