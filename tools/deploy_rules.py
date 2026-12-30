#!/usr/bin/env python3
"""
Create NG-SIEM correlation rules from detections/*.yaml with the Falcon API.

  export FALCON_CLIENT_ID=... FALCON_CLIENT_SECRET=... FALCON_BASE_URL=https://api.crowdstrike.com
  python tools/deploy_rules.py --cid <customer_id> [--dry-run] [--status inactive|active] [detections/ali-001-*.yaml ...]

API client scope: Correlation Rules: Read + Write. Rules are created inactive by default.
Uses POST /correlation-rules/entities/rules/v1. Credentials come from the environment and are never printed.
"""

import argparse
import datetime
import glob
import http.client
import json
import os
import sys
import urllib.parse

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def api(method, path, token=None, body=None, form=None):
    base = os.environ.get("FALCON_BASE_URL", "https://api.crowdstrike.com")
    host = urllib.parse.urlparse(base if "://" in base else "https://" + base).netloc
    hdrs = {"Accept": "application/json"}
    data = None
    if form is not None:
        data = urllib.parse.urlencode(form).encode()
        hdrs["Content-Type"] = "application/x-www-form-urlencoded"
    elif body is not None:
        data = json.dumps(body).encode()
        hdrs["Content-Type"] = "application/json"
    if token:
        hdrs["Authorization"] = f"Bearer {token}"
    conn = http.client.HTTPSConnection(host, timeout=60)
    conn.request(method, path, body=data, headers=hdrs)
    r = conn.getresponse()
    raw = r.read()
    conn.close()
    try:
        return r.status, json.loads(raw.decode() or "{}")
    except ValueError:
        return r.status, {"raw": raw[:300].decode(errors="replace")}


def to_api_body(rule, cid, status):
    s = rule["search"]
    start = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=20)).strftime("%Y-%m-%dT%H:%M:%SZ")
    body = {
        "name": rule["name"],
        "description": rule["description"].strip(),
        "customer_id": cid,
        "severity": rule["severity"],
        "status": status,
        "search": {
            "filter": s["filter"],
            "outcome": s.get("outcome", "detection"),
            "trigger_mode": s.get("trigger_mode", "summary"),
            "execution_mode": s.get("execution_mode", "scheduled"),
        },
        "operation": {"start_on": start},
    }
    if s.get("execution_mode", "scheduled") == "scheduled":
        body["search"]["lookback"] = s["lookback"]
        body["operation"]["schedule"] = {"definition": rule["operation"]["schedule"]["definition"]}
    mitre = rule.get("mitre") or {}
    if mitre.get("tactic"):
        body["tactic"] = mitre["tactic"]
    if mitre.get("technique"):
        body["technique"] = mitre["technique"]
    return body


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cid", required=True, help="Falcon customer ID (CID) without checksum")
    ap.add_argument("--status", default="inactive", choices=["inactive", "active"])
    ap.add_argument("--dry-run", action="store_true", help="print the API bodies, call nothing")
    ap.add_argument("files", nargs="*")
    a = ap.parse_args()
    files = a.files or sorted(glob.glob(os.path.join(ROOT, "detections", "*.yaml")))
    rules = [yaml.safe_load(open(f)) for f in files]
    bodies = [to_api_body(r, a.cid, a.status) for r in rules]
    if a.dry_run:
        print(json.dumps(bodies, indent=2))
        return
    st, js = api("POST", "/oauth2/token", form={"client_id": os.environ["FALCON_CLIENT_ID"],
                                                "client_secret": os.environ["FALCON_CLIENT_SECRET"]})
    if st not in (200, 201):
        sys.exit(f"OAuth2 failed: HTTP {st}")
    tok = js["access_token"]
    failed = 0
    for r, b in zip(rules, bodies):
        st, js = api("POST", "/correlation-rules/entities/rules/v1", tok, body=b)
        ok = st in (200, 201)
        failed += not ok
        detail = "" if ok else " " + json.dumps(js.get("errors") or js)[:300]
        print(f"{'created' if ok else 'FAILED '} {r['id']}: HTTP {st}{detail}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
