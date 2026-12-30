# Troubleshooting

Find the broken hop: ActionTrail → SLS → trigger → function → HEC → parser.

| Symptom | Check | Likely cause / fix |
|---|---|---|
| No events in NG-SIEM at all | Invoke the function with `{"egress_test": true}` | Not 200: network egress, a wrong `falcon_hec_url`, or the key. 401/403: regenerate the HEC key |
| Egress test OK, no ActionTrail events | SLS console: `actiontrail_<trail>` Logstore has rows? | Empty: trail not delivering yet (allow 10 min) or the trail is single-region (use `All`) |
| Logstore has rows, still nothing in Falcon | SLS console: `fc-logs` Logstore, trigger task rows, `task_status` and `error_message` | `403 AccessDenied ... fc:InvokeFunction ... services/__FC3/functions/...`: the trigger role needs the legacy `services/__FC3` ARN. The Terraform here includes it |
| `terraform apply` fails on the SLS project | `Invalid project description` | SLS rejects some punctuation (for example `->`) and long descriptions. Keep descriptions plain |
| Connection create fails: `parser '...' is not a valid value` | Parser name | Use the saved name, including the `custom-` prefix |
| Token request returns HTTP 202 `ConnectionNotReady` | Connection status | New connections are `Pending` for a few minutes. Retry |
| RAM events missing | Trail `TrailRegion` | Global events go to the global-events storage region. Use `trail_region = "All"` |
| Events arrive with `@error=true` | `@error_msg` | Usually a missing `eventTime` (only on test events). Otherwise open an issue with a redacted sample |
| TLS handshake timeouts to `*.aliyuncs.com` from your workstation | Proxy / SASE | Some corporate proxies interrupt Alibaba Cloud endpoints. Run Terraform from another network |
