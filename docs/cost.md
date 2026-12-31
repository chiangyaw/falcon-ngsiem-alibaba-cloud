# Cost estimate

> **Disclaimer: this is a simulation, not a quote.** Figures use Alibaba Cloud international pay-as-you-go **list
> prices**, read from Alibaba's public pricing pages on **2026-12-31**. Singapore is not listed as a region with
> different SLS prices. Your cost will differ by **region**, **data volume**, event size, retention, discounts, taxes,
> and future price changes. Falcon Next-Gen SIEM licensing is **not** included. Confirm with the Alibaba Cloud
> pricing calculator and your CrowdStrike account team.

## What you pay for

| Component | Billed by | Unit price | Notes |
|---|---|---|---|
| ActionTrail | — | assumed free | No ActionTrail charge found; the pricing page was not available. You pay for the SLS project it delivers to |
| SLS ingest (pay-by-ingested-data) | GB ingested | USD 0.061/GB | Covers indexing, read/write traffic and shards in this billing mode |
| SLS hot storage | GB × day | USD 0.002875/GB/day | 7-day retention assumed. SLS is a buffer; Falcon holds the long-term copy |
| Function Compute invocations | million calls | USD 0.20/million | 1 million free per month per account |
| Function Compute memory | GB-second | USD 0.00001668/GBs | 400,000 GBs free per month per account. 512 MB, ~0.5 s per batch assumed |
| Function Compute vCPU | vCPU-second | **not found** | FC 3.0 bills vCPU time; the public page doesn't list it. Pass it with `--fc-vcpu-price` |
| Function Compute egress to Falcon | GB sent | USD 0.117/GB (Singapore) | Biggest item. ~10% HEC envelope added |

SLS also has a **pay-by-feature** mode (storage, read/write traffic USD 0.045/GB, index traffic USD 0.0875/GB,
requests, shards; small free quotas). For this pipeline, pay-by-ingested-data is simpler and usually cheaper.

The SLS trigger checks each shard every `trigger_interval` seconds (60 by default) and calls the function only when
there is new data. So invocations are at most 43,200 per shard per month, whatever the event volume.

## Sample scenarios (one Alibaba Cloud account, 2 KB average event, 7-day SLS retention)

| Scenario | Events/day | GB/month | Alibaba Cloud cost/month |
|---|---:|---:|---:|
| Small: one account, light use | 20,000 | ~1.1 | **~USD 0.25** |
| Medium: busy account with automation | 250,000 | ~14 | **~USD 3** |
| Large: many teams, heavy automation | 2,000,000 | ~114 | **~USD 24** |

Breakdown for the medium scenario:

| Item | USD/month |
|---|---:|
| ActionTrail | 0.00 |
| SLS ingest | 0.87 |
| SLS storage | 0.29 |
| Function Compute invocations / memory | 0.00 (inside the free tier) |
| Function Compute vCPU | not included |
| Function Compute egress to Falcon | 1.84 |
| **Total** | **~3.00** |

Event size varies: console events with session context are larger than plain API calls. Measure yours from the
Logstore's ingest statistics in SLS after a week. As a rule of thumb, the pipeline costs about **USD 0.20 per GB**,
or **USD 0.40 per million events** at 2 KB.

## Run your own numbers

```sh
python3 tools/cost_estimate.py --events-per-day 250000 --avg-event-kb 2 --retention-days 7
python3 tools/cost_estimate.py --events-per-day 250000 --trigger-interval 15
python3 tools/cost_estimate.py --mssp --customers 10      # partner model, see mssp/cost.md
```

The script holds the unit prices at the top. Replace them with your region's prices for a better estimate.

## Ways to cut cost

- **Record write events only** (`event_rw = "Write"`). Read events are usually the bulk of ActionTrail volume. All 11
  detections here use write events or console sign-ins.
- **Keep SLS retention short.** Falcon holds the long-term copy.
- Egress to Falcon is over half the cost. Compressing the HEC requests would cut it; the forwarder doesn't yet.

## Falcon side

Data ingested into Next-Gen SIEM counts toward your Falcon NG-SIEM licence. A simple sizing number is the **GB/month**
column above. Ask your CrowdStrike account team how it maps to your licence.
