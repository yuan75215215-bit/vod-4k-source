#!/usr/bin/env python3
"""Generate an OK影视 / TVBox JSON config from a list of VOD API sources.

Same idea as the iptv-api live playlist project: a config file lists the
upstream sources, GitHub Actions re-checks them, and the generated
config.json is the subscription URL you paste into the player.

Only add sources you have the right to use. This script does not fetch or
host any video; it only checks whether an API endpoint answers and whether
its catalogue mentions 4K / UHD / 2160p in titles or remarks.
"""
import argparse
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FOUR_K = re.compile(r"4\s*k|uhd|2160p|超高清", re.IGNORECASE)
UA = "Mozilla/5.0 (compatible; vod-4k-source/1.0)"


def load_json(path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default


def probe_url(api: str) -> str:
    parts = urllib.parse.urlsplit(api)
    query = dict(urllib.parse.parse_qsl(parts.query))
    query.setdefault("ac", "list")
    return urllib.parse.urlunsplit(parts._replace(query=urllib.parse.urlencode(query)))


def fetch(url: str, timeout: float) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json,text/xml,*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read(2_000_000)


def probe(source: dict, timeout: float) -> dict:
    """Return {ok, latency_ms, items, four_k_hits, error} for one source."""
    started = time.monotonic()
    try:
        body = fetch(probe_url(source["api"]), timeout)
    except Exception as exc:  # network, HTTP, TLS, timeout
        return {"ok": False, "latency_ms": None, "items": 0, "four_k_hits": 0, "error": str(exc)[:200]}
    latency = round((time.monotonic() - started) * 1000)
    if int(source.get("type", 1)) == 0:  # XML API
        text = body.decode("utf-8", "ignore")
        ok = "<rss" in text or "<video" in text or "<class" in text
        return {
            "ok": ok,
            "latency_ms": latency,
            "items": text.count("<video>"),
            "four_k_hits": len(FOUR_K.findall(text)),
            "error": None if ok else "response is not a VOD XML catalogue",
        }
    try:
        data = json.loads(body.decode("utf-8", "ignore"))
    except json.JSONDecodeError:
        return {"ok": False, "latency_ms": latency, "items": 0, "four_k_hits": 0,
                "error": "response is not JSON"}
    items = data.get("list") or []
    classes = data.get("class") or []
    if not isinstance(items, list) or (not items and not classes):
        return {"ok": False, "latency_ms": latency, "items": 0, "four_k_hits": 0,
                "error": "JSON has no list/class catalogue"}
    hits = 0
    for item in items:
        if isinstance(item, dict) and FOUR_K.search(
            f"{item.get('vod_name', '')} {item.get('vod_remarks', '')} {item.get('vod_quality', '')}"
        ):
            hits += 1
    return {"ok": True, "latency_ms": latency, "items": len(items), "four_k_hits": hits, "error": None}


def normalise(source: dict) -> dict | None:
    api = str(source.get("api", "")).strip()
    if not api.startswith(("http://", "https://")):
        return None
    key = str(source.get("key") or urllib.parse.urlsplit(api).netloc).strip()
    return {
        "key": key,
        "name": str(source.get("name") or key).strip(),
        "type": int(source.get("type", 1)),
        "api": api,
        "searchable": int(source.get("searchable", 1)),
        "quickSearch": int(source.get("quickSearch", 1)),
        "changeable": int(source.get("changeable", 1)),
    }


def build(sources, settings, offline=False):
    timeout = float(settings.get("timeout_seconds", 8))
    keep_failed = bool(settings.get("keep_failed", False))
    seen, sites, report = set(), [], []
    for raw in sources:
        if raw.get("enabled", True) is False:
            continue
        site = normalise(raw)
        if site is None or site["api"].rstrip("/") in seen:
            continue
        seen.add(site["api"].rstrip("/"))
        result = ({"ok": True, "latency_ms": None, "items": 0, "four_k_hits": 0, "error": None}
                  if offline else probe(site, timeout))
        report.append({"key": site["key"], "name": site["name"], "api": site["api"], **result})
        if result["ok"] or keep_failed:
            sites.append((site, result))
    # Most 4K mentions first, then fastest.
    sites.sort(key=lambda pair: (-pair[1]["four_k_hits"], pair[1]["latency_ms"] or 10**9))
    config = {
        "sites": [site for site, _ in sites],
        "lives": settings.get("lives", []),
        "parses": [],
        "flags": [],
        "rules": [],
    }
    status = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "sources_total": len(report),
        "sources_ok": sum(1 for r in report if r["ok"]),
        "sites_published": len(config["sites"]),
        "sources": report,
    }
    return config, status


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="skip probing (tests / first run)")
    parser.add_argument("--sources", default=str(ROOT / "config" / "sources.json"))
    parser.add_argument("--settings", default=str(ROOT / "config" / "settings.json"))
    parser.add_argument("--out", default=str(ROOT / "config.json"))
    parser.add_argument("--status", default=str(ROOT / "status.json"))
    args = parser.parse_args(argv)

    sources = load_json(args.sources, [])
    if isinstance(sources, dict):
        sources = sources.get("sources", [])
    settings = load_json(args.settings, {})
    config, status = build(sources, settings, offline=args.offline)
    Path(args.out).write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    Path(args.status).write_text(json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"sites published: {status['sites_published']} / sources checked: {status['sources_total']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
