# Setup

## Requirements

- Falcon Next-Gen SIEM, and a role that can manage data connectors, parsers, and correlation rules.
- An Alibaba Cloud **international** account (alibabacloud.com) with Simple Log Service and Function Compute activated.
- Terraform >= 1.6.

## 1. Falcon Next-Gen SIEM

### Parser

Console: **Next-Gen SIEM > Data onboarding > Parsers > Add new parser > Import**, then upload [`parser/alibaba-cloud-actiontrail.yaml`](../parser/alibaba-cloud-actiontrail.yaml).

API: `POST /ngsiem-content/entities/parsers-template/v1` (multipart, `repository=parsers-repository`, `yaml_template=@file`), scope **NGSIEM Parsers: Write**. You can dry-run it first with `POST /ngsiem-content/entities/parsers-template-test/v1`.

Falcon prefixes custom parser names with `custom-`, so the saved name is **`custom-alibaba-cloud-actiontrail`**. Use that name when you create the connection. The detections do not depend on the name: they match `#Vendor="alibaba" #event.module="actiontrail"`.

### HEC connection

Console: **Data connectors > + Add connection > HEC / HTTP Event Connector**. Choose the parser above, save, then **Generate API key**. Copy the API URL and key; the key is shown once.

API (scope **NGSIEM Data Connections: Read + Write**):

1. `GET /ngsiem/combined/connectors/v1` to find the HEC / HTTP Event Connector ID.
2. `POST /ngsiem/entities/connections/v1` with `connector_id`, `name`, `parser` (`custom-alibaba-cloud-actiontrail`), `vendor_name` `Generic`, `vendor_product_name` `HEC`.
3. `GET /ngsiem/entities/connections/token/v1?ids=<id>`. A new connection is `Pending` for a few minutes and returns HTTP 202 `ConnectionNotReady`; retry until it returns the token and `ingest_url`. The token can be read only once.

The Terraform variable `falcon_hec_url` must end in `/services/collector`.

## 2. Alibaba Cloud

1. RAM console > **Policies > Create policy > JSON**: paste [`ingestion/ram/deployer-policy.json`](../ingestion/ram/deployer-policy.json). It is scoped to resources named `falcon-ngsiem-*`; change the prefix in it if you change `name_prefix`.
2. RAM console > **Users > Create user**, OpenAPI access only. Attach the policy and create an AccessKey. Don't use the root account's AccessKey.
3. Deploy:

```bash
cd ingestion/terraform
cp terraform.tfvars.example terraform.tfvars
export ALIBABA_CLOUD_ACCESS_KEY_ID=... ALIBABA_CLOUD_ACCESS_KEY_SECRET=...
export TF_VAR_falcon_hec_api_key=...
terraform init
terraform plan -out=tfplan
terraform apply tfplan
```

If the account already has the ActionTrail service-linked role (`AliyunServiceRoleForActionTrail`), add `-var=create_actiontrail_slr=false`.

### Variables

| Variable | Default | Notes |
|---|---|---|
| `region` | (required) | Region for the SLS project and function |
| `falcon_hec_url` | (required) | NG-SIEM ingest URL, ending in `/services/collector` |
| `falcon_hec_api_key` | (required) | Use `TF_VAR_falcon_hec_api_key`; don't commit it |
| `name_prefix` | `falcon-ngsiem` | Prefix for all resource names |
| `trail_region` | `All` | `All` also captures global services (RAM, STS). See below |
| `event_rw` | `All` | `Write` reduces volume; most detections need only Write events and sign-ins |
| `create_actiontrail_slr` | `true` | Set `false` if the role already exists |
| `trigger_interval` | `60` | Seconds between SLS trigger polls |
| `create_trail` | `true` | Partner model: `false`, the customer's trail delivers here. See [mssp/](../mssp/) |
| `customer_trail_name` | `""` | Partner model: the customer's trail name (its Logstore is `actiontrail_<name>`) |
| `trail_source_account_ids` | `[]` | Partner model: customer account IDs; creates the ActionTrail delivery role |
| `create_trigger` | `true` | Partner model: `false` on the first apply, before the customer's trail exists |

**Why `trail_region = "All"`:** RAM and STS are global services. Their events are stored in the global-events storage region (Singapore by default), whatever their `acsRegion`. A trail limited to another region probably won't receive them, and most of the detections here are RAM events.

## 3. Verify

1. Invoke the function once with the event `{"egress_test": true}` (Function Compute console > Test, or the API). It sends one marker event and returns the HEC status; expect 200. This separates network problems from trigger problems.
2. In NG-SIEM, search `#Vendor="alibaba" #event.module="actiontrail" | groupBy([Vendor.eventType, event.action])`. ActionTrail usually delivers to SLS within 10 minutes, and the trigger forwards within a minute after that.
3. Optional: send the synthetic samples with `tools/send_test_events.py` to check parsing and detections without touching your cloud.

## 4. Detections

Each file in [`detections/`](../detections/) holds one rule: name, description, severity, MITRE mapping, and the CQL search. Rules ship `status: inactive`.

- **Console:** Next-Gen SIEM > Rules > Create rule, and paste the `search.filter` CQL and settings.
- **API:** `python tools/deploy_rules.py --cid <CID>` creates them with `POST /correlation-rules/entities/rules/v1`. API scope **Correlation Rules: Read + Write**. Use `--dry-run` to see the request bodies first.

Run each query in Advanced event search first, then enable the rule.

## Teardown

```bash
terraform plan -destroy -out=destroy.tfplan && terraform apply destroy.tfplan
```

Then delete the NG-SIEM connection and disable the RAM user's AccessKey.
