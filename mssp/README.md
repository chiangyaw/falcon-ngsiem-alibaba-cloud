# Partner / MSSP-owned ingestion

The main guide ([`docs/setup.md`](../docs/setup.md)) assumes the **customer** runs the whole pipeline in their own
Alibaba Cloud account. This folder covers the case where a **partner or MSSP already manages the customer's Falcon
console** and also **owns the Alibaba Cloud ingestion infrastructure**: the Simple Log Service (SLS) project that
receives the logs, the Function Compute forwarders, the Falcon HEC keys, and the Alibaba Cloud bill.

| File | What |
|---|---|
| [architecture.md](architecture.md) | How it works, cross-account delivery, onboarding and off-boarding, responsibilities, security |
| [cost.md](cost.md) | Alibaba Cloud cost, split between the customer and the MSSP |

![Partner / MSSP-owned ingestion: each customer's ActionTrail trail delivers cross-account into the MSSP's SLS project, where a per-customer Function Compute forwarder sends the events to that customer's Falcon Next-Gen SIEM](../docs/images/mssp-architecture.png)

The customer keeps the smallest possible footprint: **one ActionTrail trail**. No SLS project, no function, no Falcon
keys, and no role that lets the MSSP into the customer account. ActionTrail delivers the events straight into the
MSSP's SLS project, so the customer's Alibaba Cloud cost for this pipeline is about zero.

> **Status: based on Alibaba Cloud documentation, not tested end to end across two accounts.**
> Every step links to the Alibaba Cloud page it relies on (read 2026-12-31). The pipeline from the MSSP's SLS
> Logstore to Falcon is the same one proven in [`docs/setup.md`](../docs/setup.md). The cross-account delivery hop
> is not. Please open an issue with your results if you run it.
>
> Community guidance, not an official CrowdStrike or Alibaba Cloud offering.
