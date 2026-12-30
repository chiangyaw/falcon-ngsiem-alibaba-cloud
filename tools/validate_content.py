#!/usr/bin/env python3
"""Validate repo content: parser YAML structure, sample NDJSON, detection rule fields. Used by CI."""

import glob
import json
import os
import sys

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEVERITIES = {10, 30, 50, 70, 90}
REQUIRED_TAGS = {"Cps.version", "Vendor", "ecs.version", "event.dataset", "event.kind", "event.module", "event.outcome", "observer.type"}
errors = []


def err(path, msg):
    errors.append(f"{os.path.relpath(path, ROOT)}: {msg}")


for path in glob.glob(os.path.join(ROOT, "parser", "*.yaml")):
    p = yaml.safe_load(open(path))
    for key in ("name", "$schema", "script", "tagFields", "testCases"):
        if key not in p:
            err(path, f"missing {key}")
    missing = REQUIRED_TAGS - set(p.get("tagFields", []))
    if missing:
        err(path, f"tagFields missing {sorted(missing)}")
    for i, tc in enumerate(p.get("testCases", []), 1):
        try:
            json.loads(tc["event"]["rawString"])
        except (KeyError, ValueError) as e:
            err(path, f"test case {i} rawString is not JSON: {e}")
        if len(tc.get("assertions", [])) > 1:
            err(path, f"test case {i}: NG-SIEM allows one assertions block per output event")

for path in glob.glob(os.path.join(ROOT, "parser", "samples", "*.ndjson")):
    for n, line in enumerate(open(path), 1):
        if line.strip():
            try:
                json.loads(line)
            except ValueError as e:
                err(path, f"line {n}: {e}")

ids = set()
for path in sorted(glob.glob(os.path.join(ROOT, "detections", "*.yaml"))):
    r = yaml.safe_load(open(path))
    for key in ("id", "name", "description", "severity", "mitre", "status", "search"):
        if key not in r:
            err(path, f"missing {key}")
    if r.get("id") in ids:
        err(path, f"duplicate id {r.get('id')}")
    ids.add(r.get("id"))
    if os.path.basename(path) != f"{r.get('id')}.yaml":
        err(path, "file name must be <id>.yaml")
    if r.get("severity") not in SEVERITIES:
        err(path, f"severity must be one of {sorted(SEVERITIES)}")
    s = r.get("search", {})
    if s.get("execution_mode") not in ("scheduled", "real_time"):
        err(path, "search.execution_mode must be scheduled or real_time")
    if s.get("trigger_mode") not in ("summary", "per_event"):
        err(path, "search.trigger_mode must be summary or per_event")
    if s.get("execution_mode") == "scheduled" and not s.get("lookback"):
        err(path, "scheduled rules need search.lookback")
    if '#Vendor="alibaba"' not in s.get("filter", ""):
        err(path, 'filter must start from #Vendor="alibaba" #event.module="actiontrail"')
    if len(r.get("name", "")) > 100:
        err(path, "name too long")

if errors:
    print("\n".join(errors))
    sys.exit(1)
print(f"OK: {len(ids)} detection rule(s), parser and samples valid")
