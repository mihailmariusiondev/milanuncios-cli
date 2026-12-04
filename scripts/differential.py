#!/usr/bin/env python3
"""Compare read-only CLI results to page fields, using a local JSON manifest.

Each manifest entry has command (argv), url, selector (one DOM row per item),
rows (path to the CLI array, omitted for a single object) and fields (at least
three). Each field has cli (dot-delimited path), selector (relative to the DOM
row, omitted to use the row itself), and optional attr, regex (capture group),
number. The first field joins CLI and DOM rows. Raw snapshots stay in memory.
"""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import time
from urllib.parse import urlsplit

CLI = Path(__file__).resolve().parents[1] / "milanuncios"
VALUE = r"[^\x00-\x1f-][^\x00-\x1f]*"
READ_COMMAND = re.compile(
    rf"(?:me|favorites|saved-searches|listings(?: --status (?:ACTIVE|PAUSED))?|"
    rf"listing (?:show|stats|photos) \d+|(?:item|profile) \d+|search {VALUE}(?: --max-price \d+)?"
    rf"|deliveries(?: --buyer)?)"
)
PAGE = re.compile(r"/(?:mis-anuncios|seleccion|perfil/[\w-]+|anuncios/[\w-]+\.htm|stats/\d+|[\w-]+/[\w-]+-\d+\.htm)/?")


def cli_rows(data, path):
    if path is None:
        return [data]
    result = lookup(data, path)
    if not isinstance(result, list):
        raise ValueError("CLI rows are missing or are not an array")
    return result


def lookup(value, path):
    for part in path.split("."):
        if part:
            value = value[int(part)] if isinstance(value, list) else value[part]
    return value


def normalize(value, field):
    if value is None:
        raise ValueError("field value is absent")
    text = " ".join(str(value).split())
    if field.get("number"):
        return float(text.replace(",", "."))
    return text.casefold()


LOCK, SESSION = "/tmp/milanuncios-cli-differential.lock", "milanuncios-cli-differential"  # overridden by --lock and --session


def browser(port, *command):
    out = subprocess.run(["flock", "-o", "-E", "75", "-w", "40", LOCK,
                          "timeout", "24", "agent-browser", "--session", SESSION,
                          "--cdp", str(port), *command, "--json"], capture_output=True, text=True)
    if out.returncode:
        raise RuntimeError(f"browser {command[0]} exited {out.returncode}")
    return json.loads(out.stdout)["data"]


def compare(case, port, cli):
    command, url, fields = case["command"], case["url"], case["fields"]
    parsed = urlsplit(url)
    if (not READ_COMMAND.fullmatch(" ".join(command)) or any(x.startswith("--") and x not in
        {"--status", "--max-price", "--buyer"} for x in command)
        or parsed.scheme != "https" or parsed.netloc != "www.milanuncios.com"
        or parsed.query or parsed.fragment
        or not PAGE.fullmatch(parsed.path) or len(fields) < 3):
        raise ValueError("manifest requires a supported read command, a read-only page and three fields")
    cfg = json.dumps({"selector": case["selector"], "fields": fields})
    js = """(cfg => {
      const status = performance.getEntriesByType('navigation')[0]?.responseStatus;
      if ([403, 429].includes(status) ||
          /captcha|access denied|acceso denegado|forbidden|too many requests|verifica que eres/i.test(
            document.title + ' ' + document.body.innerText.slice(0,400)))
        return {block:true};
      return {rows:Array.from(document.querySelectorAll(cfg.selector), row => cfg.fields.map(field => {
        const node = field.selector ? row.querySelector(field.selector) : row;
        const v = node && (field.attr ? node.getAttribute(field.attr) : node.textContent);
        if (!v || !field.regex) return v;
        return v.match(new RegExp(field.regex))?.[1] ?? null;
      }))};
    })(""" + cfg + ")"
    with cli["pace"]():
        try:
            tab = browser(port, "tab", "new", url)
        finally:
            os.utime(Path(cli["STATE"]) / "clock")
    try:
        first = browser(port, "eval", js)
        if first["result"].get("block"):
            cli["halt"](3600)
            return {"outcome": "halted", "reason": "challenge on web page; 1 h cool-down"}
        run = subprocess.run([sys.executable, str(CLI), "--json", *command], capture_output=True,
                             text=True, env={**os.environ, "MILANUNCIOS_CDP_PORT": "1"})
        completed = time.monotonic()
        result = json.loads(run.stdout)
        if run.returncode:
            return {"outcome": result["outcome"], "reason": f"CLI exit {run.returncode}"}
        fresh = browser(port, "eval", js)["result"]
        if fresh.get("block"):
            cli["halt"](3600)
            return {"outcome": "halted", "reason": "challenge on web page; 1 h cool-down"}
        elapsed = time.monotonic() - completed
        if elapsed > 60:
            return {"outcome": "unproven", "reason": "website and CLI reads took more than 60 seconds"}
        left = cli_rows(result["data"], case.get("rows"))
        if not left or not fresh["rows"]:
            return {"outcome": "unproven", "reason": "no item appeared in both reads"}
        right = {normalize(row[0], fields[0]): row for row in fresh["rows"] if row[0] is not None}
        counts = Counter()
        for item in left:
            values = [normalize(lookup(item, field["cli"]), field) for field in fields]
            row = right.get(values[0])
            if row is None:
                counts["missing_items"] += 1
                continue
            counts["items"] += 1
            for value, observed, field in zip(values, row, fields):
                counts["matches" if observed is not None and value == normalize(observed, field)
                       else "mismatches"] += 1
        counts["unmatched_page_items"] = len(right) - counts["items"]
        return {"outcome": "compared", "seconds": round(elapsed, 2),
                "fields": [field["cli"] for field in fields], **counts}
    finally:
        listed = browser(port, "tab", "list")["tabs"]
        if any(t["targetId"] == tab["targetId"] for t in listed):
            browser(port, "tab", "close", tab["targetId"])


def main():
    global LOCK, SESSION
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--cdp", type=int, choices=[9222, 9223], default=9222)
    parser.add_argument("--session", default=SESSION)
    parser.add_argument("--lock", default=LOCK)
    args = parser.parse_args()
    LOCK, SESSION = args.lock, args.session
    cli = runpy.run_path(str(CLI))
    reports = []
    for case in json.loads(args.manifest.read_text()):
        try:
            report = compare(case, args.cdp, cli)
        except cli["CliError"] as error:
            report = {"outcome": "halted" if error.code == 5 else "unproven", "reason": str(error)}
        except RuntimeError as error:
            report = {"outcome": "unproven", "reason": str(error)}
        except (KeyError, ValueError, IndexError) as error:
            report = {"outcome": "unproven", "reason": type(error).__name__}
        reports.append({"name": case["name"], **report})
        if report["outcome"] == "halted":
            break
    print(json.dumps(reports, ensure_ascii=False, indent=2))
    return int(any(r["outcome"] != "compared" or not r.get("items") or r.get("mismatches")
                   or r.get("missing_items") or r.get("unmatched_page_items") for r in reports))


if __name__ == "__main__":
    sys.exit(main())
