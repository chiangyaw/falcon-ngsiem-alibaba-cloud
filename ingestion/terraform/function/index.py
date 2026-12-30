"""
index.py: Function Compute 3.0 handler. SLS trigger -> Falcon NG-SIEM HEC.

SLS trigger event (JSON bytes):
  {"source": {"endpoint", "projectName", "logstoreName", "shardId", "beginCursor", "endCursor"}, ...}
Egress test event: {"egress_test": true}  -> POSTs one marker event and returns the HEC status.
Invoke it once after deploy to prove the function can reach Falcon before relying on the trigger.

Env: FALCON_HEC_URL (full ingest URL, .../services/collector), FALCON_HEC_API_KEY.
Never logs the API key or event payloads; logs HTTP status and counts only.
"""

import json
import os
import time
import urllib.error
import urllib.request

HEC_URL = os.environ.get("FALCON_HEC_URL", "")
HEC_KEY = os.environ.get("FALCON_HEC_API_KEY", "")
MAX_BATCH_BYTES = 8 * 1024 * 1024
RETRY_STATUS = {429, 500, 502, 503, 504}


def _post(lines):
    body = ("\n".join(lines)).encode("utf-8")
    last = None
    for attempt in range(3):
        req = urllib.request.Request(
            HEC_URL, data=body, method="POST",
            headers={"Authorization": f"Bearer {HEC_KEY}", "Content-Type": "application/json", "User-Agent": "falcon-ngsiem-alibaba-cloud/1.0"},
        )
        try:
            with urllib.request.urlopen(req, timeout=35) as r:
                return r.status, r.read(300).decode(errors="replace")
        except urllib.error.HTTPError as e:
            last = (e.code, e.read(300).decode(errors="replace"))
            if e.code not in RETRY_STATUS:
                return last
        except Exception as e:  # network errors: DNS, TLS, reset
            last = (0, f"{type(e).__name__}: {e}")
        time.sleep(2 ** attempt)
    return last


def _send(events):
    sent, batch, size = 0, [], 0
    for ev in events:
        line = json.dumps(ev, separators=(",", ":"))
        if batch and size + len(line) > MAX_BATCH_BYTES:
            status, text = _post(batch)
            print(f"HEC HTTP {status} batch={len(batch)} resp={text[:200]}")
            if status != 200:
                raise RuntimeError(f"HEC HTTP {status}")
            sent += len(batch)
            batch, size = [], 0
        batch.append(line)
        size += len(line) + 1
    if batch:
        status, text = _post(batch)
        print(f"HEC HTTP {status} batch={len(batch)} resp={text[:200]}")
        if status != 200:
            raise RuntimeError(f"HEC HTTP {status}")
        sent += len(batch)
    return sent


def _egress_test():
    ev = {
        "time": time.time(),
        "event": {"message": "falcon-ngsiem-alibaba-egress-test"},
        "fields": {"#source": "alibaba-fc-egress-test"},
    }
    status, text = _post([json.dumps(ev)])
    print(f"egress test HEC HTTP {status} resp={text[:200]}")
    return {"egress_test_status": status, "response": text[:200]}


def _to_hec(log, project, logstore):
    ts = float(log.get("__time__", time.time()))
    raw = log.get("event")
    try:
        ev = json.loads(raw) if isinstance(raw, str) else None
    except ValueError:
        ev = None
    if ev is None:
        ev = {k: v for k, v in log.items() if not k.startswith("__tag__")}
    return {
        "time": ts,
        "event": ev,
        "fields": {"#source": "alibaba-actiontrail", "sls_project": project, "sls_logstore": logstore},
    }


def handler(event, context):
    if not HEC_URL or not HEC_KEY:
        raise RuntimeError("FALCON_HEC_URL / FALCON_HEC_API_KEY not set")
    evt = json.loads(event) if isinstance(event, (bytes, str)) else event
    if evt.get("egress_test"):
        return json.dumps(_egress_test())

    src = evt["source"]
    begin, end = src["beginCursor"], src["endCursor"]
    if begin == end:
        print("empty cursor range, nothing to forward")
        return json.dumps({"forwarded": 0})

    from aliyun.log import LogClient  # built into the FC Python runtime

    creds = context.credentials
    client = LogClient(src["endpoint"], creds.access_key_id, creds.access_key_secret, creds.security_token)
    project, logstore, shard = src["projectName"], src["logstoreName"], src["shardId"]

    events, cursor = [], begin
    while True:
        res = client.pull_logs(project, logstore, shard, cursor, count=1000, end_cursor=end, compress=True)
        for log in res.get_flatten_logs_json():
            events.append(_to_hec(log, project, logstore))
        nxt = res.get_next_cursor()
        if nxt == cursor or nxt == end or res.get_log_count() == 0:
            break
        cursor = nxt

    sent = _send(events) if events else 0
    print(f"shard={shard} pulled={len(events)} forwarded={sent}")
    return json.dumps({"forwarded": sent})
