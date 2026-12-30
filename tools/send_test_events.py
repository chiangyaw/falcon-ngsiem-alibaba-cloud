#!/usr/bin/env python3
"""
Send synthetic test events to a Falcon NG-SIEM HEC connection, to check parsing and detections end to end.

  export FALCON_HEC_URL=https://<id>.ingest.<cloud>.crowdstrike.com/services/collector
  export FALCON_HEC_API_KEY=...
  python tools/send_test_events.py [parser/samples/actiontrail-events.ndjson]

Event times are rewritten to now so they land in the default search window. The key is never printed.
"""

import datetime
import json
import os
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "parser", "samples", "actiontrail-events.ndjson")
    url, key = os.environ["FALCON_HEC_URL"], os.environ["FALCON_HEC_API_KEY"]
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    lines = []
    for line in open(path):
        if line.strip():
            ev = json.loads(line)
            ev["eventTime"] = now
            lines.append(json.dumps({"time": time.time(), "event": ev, "fields": {"#source": "alibaba-actiontrail-test"}}))
    req = urllib.request.Request(url, data="\n".join(lines).encode(), method="POST",
                                 headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=35) as r:
        print(f"HEC HTTP {r.status}: sent {len(lines)} event(s) with eventTime {now}")


if __name__ == "__main__":
    main()
