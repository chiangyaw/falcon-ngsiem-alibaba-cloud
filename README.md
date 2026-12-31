# Falcon Next-Gen SIEM: Alibaba Cloud Integration

Send **Alibaba Cloud** logs to **CrowdStrike Falcon Next-Gen SIEM** through Simple Log Service (SLS): audit, network,
security, host, container and application logs. Ready-made content (a CPS parser and 11 detections for common
cloud-control-plane threats) is included for **ActionTrail**, the Alibaba Cloud audit log.

> [!NOTE]
> Community project. Not an official CrowdStrike or Alibaba Cloud product. See [NOTICE](NOTICE).

## How it works

![Alibaba Cloud logs (audit, network, security, host, container, application) → Simple Log Service → Function Compute → Falcon Next-Gen SIEM HEC](docs/images/architecture.png)

1. Alibaba Cloud services send their logs to **Simple Log Service (SLS)**, much as AWS services send logs to CloudWatch Logs.
2. An **SLS trigger** passes new logs to a **Function Compute** function every 60 seconds, which posts them to a Falcon
   **HEC data connector** over HTTPS.
3. A **parser** maps the events to CPS fields, and **Next-Gen SIEM** searches and correlation rules run on them.

There is no native NG-SIEM connector for Alibaba Cloud, so this repo uses the generic HEC / HTTP Event connector.

This repo ships everything for **ActionTrail** (the audit log): Terraform, a parser, and 11 detections. The forwarder
passes on any SLS log unchanged, so other logs in SLS can use the same path. Each log format usually needs its own HEC
connector with a parser for that format, and its own copy of the forwarder and trigger on that Logstore.

| Log type | Examples shipped to SLS |
|---|---|
| Audit | ActionTrail operation events, Cloud Config audit logs |
| Network | VPC and CEN flow logs, CLB Layer 7 access logs, Cloud-native API Gateway, DCDN, Global Accelerator |
| Security | WAF, Cloud Firewall traffic logs, Security Center, Anti-DDoS |
| Host and container | ECS host logs via LoongCollector (formerly Logtail), ACK container, audit and Kubernetes event logs |
| Storage and database | OSS and NAS access logs, ApsaraDB RDS audit logs, Tair and MongoDB audit logs |
| Application | SLS SDKs and API, Kafka protocol (Beats, Fluentd, Logstash, Vector), Function Compute access logs |

Source: Alibaba Cloud SLS docs, [Log collection for Alibaba Cloud services](https://www.alibabacloud.com/help/en/sls/collection-of-alibaba-cloud-service-logs/)
and [Data collection overview](https://www.alibabacloud.com/help/en/sls/user-guide/data-collection-overview).
Only ActionTrail is tested with this repo.

## What's here

| Path | What |
|---|---|
| [`ingestion/terraform/`](ingestion/terraform/) | Terraform: SLS project, ActionTrail trail, least-privilege RAM roles, Function Compute forwarder, SLS trigger |
| [`ingestion/ram/deployer-policy.json`](ingestion/ram/deployer-policy.json) | Least-privilege RAM policy for the user that runs Terraform |
| [`parser/alibaba-cloud-actiontrail.yaml`](parser/alibaba-cloud-actiontrail.yaml) | NG-SIEM parser (CPS 1.1.0) with test cases |
| [`parser/samples/`](parser/samples/) | Synthetic ActionTrail events (no real account data) |
| [`detections/`](detections/) | 11 correlation rules, one YAML file each |
| [`ingestion/customer-trail/`](ingestion/customer-trail/) | Partner model: the customer's trail that delivers into the partner's account |
| [`tools/`](tools/) | Deploy rules via API, send test events, cost estimate, validate content |
| [`docs/`](docs/) | Setup guide, [cost estimate](docs/cost.md), field mapping, detection notes, troubleshooting |
| [`mssp/`](mssp/) | Partner / MSSP-owned ingestion: cross-account design and Alibaba Cloud cost (documented, not yet tested) |

## Quick start

1. **Falcon:** create the parser and an HEC connection. See [docs/setup.md](docs/setup.md#1-falcon-next-gen-siem).
2. **Alibaba Cloud:** create a RAM user with [`deployer-policy.json`](ingestion/ram/deployer-policy.json), then:
   ```bash
   cd ingestion/terraform
   cp terraform.tfvars.example terraform.tfvars   # set region and falcon_hec_url
   export ALIBABA_CLOUD_ACCESS_KEY_ID=... ALIBABA_CLOUD_ACCESS_KEY_SECRET=...
   export TF_VAR_falcon_hec_api_key=...
   terraform init && terraform plan -out=tfplan && terraform apply tfplan
   ```
3. **Verify:** in NG-SIEM, search `#Vendor="alibaba" #event.module="actiontrail"`. Events normally arrive within 5-10 minutes.
4. **Detections:** import the rules (console or `tools/deploy_rules.py`), test, then enable.

Cost: SLS and Function Compute are pay-as-you-go. A busy account (250,000 events a day) is about USD 3 a month at list
price; see [docs/cost.md](docs/cost.md) and `tools/cost_estimate.py`. A partner or MSSP can own the whole pipeline
instead, leaving the customer with only a trail: see [mssp/](mssp/).

## Detections

| ID | Rule | Severity | MITRE | Confidence |
|---|---|---|---|---|
| ali-001 | ActionTrail logging stopped or trail deleted | High | T1562 | confirmed |
| ali-002 | Root account used | High | T1078.004 | confirmed |
| ali-003 | Console sign-in without MFA | Medium | T1078.004 | unreliable |
| ali-004 | Repeated console sign-in failures | Medium | T1110 | confirmed |
| ali-005 | RAM access key created | Medium | T1098.001 | confirmed |
| ali-006 | AdministratorAccess attached | Critical | T1098 | confirmed |
| ali-007 | RAM user created or given console access | Low | T1136.003 | confirmed |
| ali-008 | MFA device removed | High | T1556.006 | confirmed |
| ali-009 | Security group opened to 0.0.0.0/0 | Medium | T1562.007 | partial |
| ali-010 | KMS key scheduled for deletion | High | T1485 | confirmed |
| ali-011 | Sensitive action by a human identity | Low | T1078.004 | confirmed |

*Confidence* reflects how well the event name and fields are documented by Alibaba Cloud. *Partial* rules are worth checking against your own events first; *unreliable* rules are known to misfire and are for hunting only. See [docs/detections.md](docs/detections.md).

## Tested

- End to end on Alibaba Cloud international (`ap-southeast-1`) with Falcon US-1, December 2026: ActionTrail events reached NG-SIEM with exact timestamps.
- Parser test cases pass the NG-SIEM parser test API (`parsers-template-test`).
- Parser verified on live ActionTrail events (STS, RAM, ActionTrail, Function Compute, SLS): `user.name`, `source.ip`, `cloud.*`, `event.action` and `Vendor.requestParameters.*` filled, 0 parse errors. Global RAM events arrive even with a single-region trail in `ap-southeast-1`, the default global-events storage region.
- All 11 detection queries parse and run on live data.
- Matched live activity (rule queries run as searches): ali-005 (access key created) and ali-007 (RAM user created), one row each for a create/delete cycle on a test user.
- Matched live activity, with a test policy name in place of `AdministratorAccess`: ali-006 on both a console attach (logged as Resource Manager `AttachPolicy`) and the RAM API `AttachPolicyToRole`.
- Matched live activity: ali-001 (StopLogging on a trail).
- Matched live activity: ali-002 (root account activity) and ali-011 (sensitive actions such as CreateUser, CreateAccessKey, CreateRole and AttachPolicy).
- Matched live activity: ali-004 (failed console sign-ins, after a fix: failures are logged as `eventType=ApiCall`). The parser (1.1.0) now classifies failed sign-ins as authentication.
- ali-003 is **unreliable** for root-account sign-ins: a live sign-in that used MFA still reported `mfaAuthenticated="false"`. See [docs/detections.md](docs/detections.md).
- The other rules have not been triggered by real activity yet. Please report results.
- Not yet verified on live data: `user_agent.original`, RAM-user console sign-ins, ali-009 and ali-010.
- The partner / MSSP model in [mssp/](mssp/) follows the Alibaba Cloud documentation and is not tested across two accounts.

## Contributing

Issues and pull requests are welcome, especially real-world event samples (redacted), new detections, and tuning notes. Run `python tools/validate_content.py` before opening a PR. Never include real account IDs, access keys, IPs, or user names.

## License

[Apache-2.0](LICENSE)
