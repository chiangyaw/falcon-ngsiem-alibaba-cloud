#!/usr/bin/env python3
"""
cost_estimate.py: rough monthly Alibaba Cloud cost for this pipeline.

SIMULATION ONLY. Unit prices are Alibaba Cloud international pay-as-you-go list prices, read from the
public pricing pages on 2026-12-31 (Singapore is not listed as a region with different SLS prices).
Prices differ by region and change over time; discounts, taxes, and Falcon NG-SIEM licensing are not
included. Check the Alibaba Cloud pricing calculator for your region.

Function Compute: the public pricing page lists memory and invocation prices only. FC 3.0 also bills
vCPU time; that price was not found, so it is a parameter (--fc-vcpu-price, default 0 = not counted).

Usage:
  python3 tools/cost_estimate.py                           # built-in scenarios
  python3 tools/cost_estimate.py --events-per-day 250000   # your own volume
  python3 tools/cost_estimate.py --mssp                    # customer vs partner account
  python3 tools/cost_estimate.py --mssp --customers 50 --events-per-day 250000
"""

import argparse

# Alibaba Cloud international list prices, USD.
# SLS: alibabacloud.com/product/log-service/pricing (pay-by-ingested-data mode)
# FC:  alibabacloud.com/product/function-compute/pricing
PRICE = {
    "sls_ingest_gb": 0.061,            # raw data ingested (pay-by-ingested-data); covers index, read/write, shards
    "sls_hot_storage_gb_day": 0.002875,
    "fc_invocations_million": 0.20,
    "fc_gbs": 0.00001668,              # memory, per GB-second
    "fc_egress_gb_singapore": 0.117,   # internet outbound from ap-southeast-1
}
FC_FREE = {"invocations": 1_000_000, "gbs": 400_000}  # per month, shared by the whole account
DAYS = 30

SCENARIOS = [
    ("Small (single account, light use)", 20_000),
    ("Medium (busy account, automation)", 250_000),
    ("Large (many teams, heavy automation)", 2_000_000),
]


def pipeline(events_per_day, avg_event_kb=2.0, retention_days=7, trigger_interval=60, shards=1,
             mem_gb=0.5, avg_ms=500, vcpu=0.35, vcpu_price=0.0, free_tier=True, hec_overhead=1.10):
    """The SLS project + Function Compute forwarder (one per account, or one per customer in the partner model)."""
    ev_month = events_per_day * DAYS
    gb_month = ev_month * avg_event_kb / 1024 / 1024
    stored_gb = events_per_day * avg_event_kb / 1024 / 1024 * retention_days

    # The SLS trigger checks each shard every trigger_interval seconds and invokes the function only
    # when there is new data. Upper bound: one invocation per shard per interval.
    polls = DAYS * 86400 / trigger_interval * shards
    invocations = min(polls, ev_month)
    seconds = invocations * avg_ms / 1000
    gbs = seconds * mem_gb
    egress_gb = gb_month * hec_overhead  # HEC JSON envelope adds ~10%

    free_inv = FC_FREE["invocations"] if free_tier else 0
    free_gbs = FC_FREE["gbs"] if free_tier else 0
    c = {
        "ActionTrail": 0.0,
        "SLS ingest": gb_month * PRICE["sls_ingest_gb"],
        "SLS storage": stored_gb * PRICE["sls_hot_storage_gb_day"] * DAYS,
        "FC invocations": max(0.0, invocations - free_inv) / 1e6 * PRICE["fc_invocations_million"],
        "FC memory": max(0.0, gbs - free_gbs) * PRICE["fc_gbs"],
        "FC vCPU (price not found)": seconds * vcpu * vcpu_price,
        "FC egress to Falcon": egress_gb * PRICE["fc_egress_gb_singapore"],
    }
    return {"events_month": ev_month, "gb_month": gb_month, "invocations": invocations,
            "costs": c, "total": sum(c.values())}


def customer_side():
    """Partner model: the customer's account holds only a trail that delivers into the partner's SLS project."""
    return {"events_month": 0, "gb_month": 0, "invocations": 0,
            "costs": {"ActionTrail trail": 0.0}, "total": 0.0}


def show(title, r):
    print(f"\n{title}")
    if r["events_month"]:
        print(f"  {r['events_month']:,.0f} events/month, {r['gb_month']:.2f} GB/month, "
              f"<= {r['invocations']:,.0f} FC invocations/month")
    for k, v in r["costs"].items():
        print(f"    {k:<26} USD {v:8.2f}")
    print(f"    {'TOTAL':<26} USD {r['total']:8.2f} /month")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--events-per-day", type=int)
    ap.add_argument("--avg-event-kb", type=float, default=2.0)
    ap.add_argument("--retention-days", type=int, default=7)
    ap.add_argument("--trigger-interval", type=int, default=60)
    ap.add_argument("--fc-vcpu-price", type=float, default=0.0,
                    help="FC 3.0 vCPU price, USD per vCPU-second (not found on the public page; default 0)")
    ap.add_argument("--mssp", action="store_true",
                    help="partner model: customer account (trail only) vs partner account (SLS + FC per customer)")
    ap.add_argument("--customers", type=int, default=1, help="partner model: number of customers")
    a = ap.parse_args()
    print("SIMULATION ONLY: Alibaba Cloud international list prices, 2026-12-31. Varies by region and volume.")
    kw = dict(avg_event_kb=a.avg_event_kb, retention_days=a.retention_days,
              trigger_interval=a.trigger_interval, vcpu_price=a.fc_vcpu_price)
    runs = [("Custom", a.events_per_day)] if a.events_per_day else SCENARIOS
    if a.mssp:
        for title, epd in runs:
            show(f"{title}: {epd:,} events/day - CUSTOMER account (trail only)", customer_side())
            # The FC free tier is per account: the partner shares it across all customers.
            one = pipeline(epd, free_tier=(a.customers == 1), **kw)
            show(f"{title}: {epd:,} events/day - PARTNER account, per customer", one)
            if a.customers > 1:
                print(f"    x {a.customers} customers: USD {one['total'] * a.customers:,.2f} /month "
                      "(FC free tier ignored; it is shared across the partner account)")
    else:
        for title, epd in runs:
            show(f"{title}: {epd:,} events/day", pipeline(epd, **kw))


if __name__ == "__main__":
    main()
