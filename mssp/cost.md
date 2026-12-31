# Alibaba Cloud cost for MSSP-owned ingestion

> **Disclaimer: this is a simulation, not a quote.** Alibaba Cloud international pay-as-you-go **list prices**, read
> on **2026-12-31**. Real cost varies by **region**, **data volume**, event size, retention, discounts and taxes.
> Only Alibaba Cloud cost is covered. Unit prices and assumptions are in [`docs/cost.md`](../docs/cost.md). The design
> itself is [not yet tested end to end](architecture.md).

## Who pays

| Item | Paid by |
|---|---|
| ActionTrail trail and its delivery to SLS | Customer, **assumed free**: no ActionTrail charge was found, but the pricing page was not available. Confirm before you quote |
| SLS ingest and storage of the customer's events (in the MSSP's project) | MSSP, as the project owner (assumed, see [open questions](architecture.md#open-questions-not-answered-by-the-documentation)) |
| Function Compute invocations, memory, vCPU | MSSP |
| Internet egress from Function Compute to Falcon | MSSP |

## Per customer

| Customer size | Events/day | GB/month | Customer account | MSSP account |
|---|---:|---:|---:|---:|
| Small | 20,000 | ~1.1 | ~USD 0 | ~USD 0.40 |
| Medium | 250,000 | ~14 | ~USD 0 | ~USD 3.20 |
| Large | 2,000,000 | ~114 | ~USD 0 | ~USD 24 |

MSSP figures ignore the Function Compute free tier, because one partner account shares it across every customer.

```sh
python3 tools/cost_estimate.py --mssp
python3 tools/cost_estimate.py --mssp --events-per-day 250000
```

## Across the MSSP

The MSSP's side grows linearly with the number of customers, since each one has its own project and function:

| Customers | Events/day each | MSSP account cost/month |
|---:|---:|---:|
| 10 | 250,000 | ~USD 32 |
| 50 | 250,000 | ~USD 160 |

```sh
python3 tools/cost_estimate.py --mssp --customers 50 --events-per-day 250000
```

## A simple recharge basis for the MSSP side

- **Fixed per customer:** about **USD 0.20/month**, covering the forwarder's polling (one invocation per shard per
  trigger interval) outside the free tier.
- **Plus per GB:** about **USD 0.21/GB**, covering SLS ingest (0.061), 7 days of hot storage (~0.020) and egress to
  Falcon (~0.129, including ~10% HEC envelope).

Function Compute 3.0 also bills **vCPU time**. Its unit price wasn't on the public pricing page, so it is not in
these figures. Add it with `--fc-vcpu-price`. It is small at these volumes because the forwarder runs for well
under a second per batch.

Use each customer's measured GB/month (the Logstore's ingest statistics in SLS after a week) for the per-GB part.

## Keeping it down

- Ask customers whether a write-only trail (`event_rw = "Write"`) is enough. Read events are usually most of the
  volume. All 11 detections in this repo use write events or console sign-ins.
- Keep SLS retention short: the MSSP's Logstores are a buffer, and Falcon holds the long-term copy.
- Egress to Falcon is over half of the MSSP's cost. Compressing the HEC requests would cut it, but the forwarder
  doesn't do that yet.
