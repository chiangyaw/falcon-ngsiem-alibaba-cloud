# How MSSP-owned ingestion works

> **Not tested end to end across two accounts.** This design follows the Alibaba Cloud documentation linked below
> (read 2026-12-31). Validate it in a pilot before you rely on it.

![Partner / MSSP-owned ingestion: each customer's ActionTrail trail delivers cross-account into the MSSP's SLS project, where a per-customer Function Compute forwarder sends the events to that customer's Falcon Next-Gen SIEM](../docs/images/mssp-architecture.png)

Each customer gets its own path: its own trail in its own account, and its own SLS project, delivery role, function
and HEC connector on the MSSP side. Nothing is shared between customers.

## Why there is no relay in the customer account

An ActionTrail trail can deliver to an SLS project (or OSS bucket) **in another Alibaba Cloud account**. The trail
console has a "deliver to another account" option for SLS, OSS and MaxCompute, and the target account must first
create the SLS project and a RAM role that lets ActionTrail write into it
([create a single-account trail](https://www.alibabacloud.com/help/en/actiontrail/user-guide/create-a-single-account-trail),
[Chinese version](https://help.aliyun.com/zh/actiontrail/user-guide/create-a-single-account-trail)).

Alibaba Cloud documents this for **independent accounts with no organization relationship**, which is how an MSSP
and its customers are normally set up
([deliver events from multiple Alibaba Cloud accounts to one account](https://www.alibabacloud.com/help/en/actiontrail/user-guide/aggregate-events-across-alibaba-cloud-accounts)).
So the customer does not need its own SLS project or a second forwarding step.

Once the events are in the MSSP's SLS project, the rest is the single-account pipeline: an SLS trigger invokes a
Function Compute function in the same account, which posts to Falcon HEC.

| | Customer trail delivers to the MSSP (this design) | MSSP reads the customer's SLS (alternative) |
|---|---|---|
| Customer account holds | One trail | Trail, SLS project and Logstore, read-only RAM role |
| Customer's Alibaba cost | About zero (ActionTrail delivery; assumed free, see [cost.md](cost.md)) | SLS ingest and storage |
| MSSP access into the customer account | None | Read on one Logstore, through STS AssumeRole |
| MSSP forwarder | The tested SLS trigger, same account | Consumer-group reader on a timer (SLS triggers are same-account) |
| Documented by Alibaba | Yes, trail cross-account delivery | Yes, SLS consumer groups and RAM roles |

Fallback if your accounts are in a [Resource Directory](https://www.alibabacloud.com/help/en/resource-management/resource-directory/)
that the MSSP manages: a multi-account trail (`is_organization_trail`) in the management account covers every
member account. This only fits MSSPs that are also the customer's Alibaba Cloud reseller.

## Cross-account delivery role

Per the ActionTrail guide above, the account that **owns the target SLS project** (the MSSP) creates the role:

1. **MSSP:** create the SLS project in the region the customer agrees to.
2. **MSSP:** create a RAM role (the guide's example name is `ActionTrailDeliveryRole`) whose trust policy lists the
   customer's ActionTrail service principal:
   ```json
   {
     "Version": "1",
     "Statement": [{
       "Action": "sts:AssumeRole",
       "Effect": "Allow",
       "Principal": { "Service": ["<customer-account-id>@actiontrail.aliyuncs.com"] }
     }]
   }
   ```
3. **MSSP:** attach the system policy **`AliyunActionTrailDeliveryPolicy`** to the role.
4. **MSSP → customer:** send the SLS project ARN (`acs:log:<region>:<MSSP account ID>:project/<project>`), the role
   ARN (`acs:ram::<MSSP account ID>:role/<role>`), and the agreed trail name.
5. **Customer:** create a single-account trail that delivers to that project, with that role ARN
   (`SlsProjectArn` and `SlsWriteRoleArn` in the
   [CreateTrail API](https://www.alibabacloud.com/help/en/actiontrail/developer-reference/api-actiontrail-2020-07-06-createtrail)).

[`ingestion/terraform`](../ingestion/terraform) creates steps 1–3 when you set `trail_source_account_ids`, and outputs
the two ARNs for step 4. [`ingestion/customer-trail`](../ingestion/customer-trail) is step 5.

**Keep one role per customer.** The guide's example lists several source accounts in one role. That would let any
listed customer's trail write into any project the role can write to, so this repo creates a role (and a project)
per customer instead.

## Onboarding a customer

1. **MSSP, Falcon console:** in the customer's tenant, create the parser from
   [`parser/alibaba-cloud-actiontrail.yaml`](../parser/alibaba-cloud-actiontrail.yaml), an HEC connection that uses
   it, and import the [detections](../detections).
2. **MSSP, Alibaba Cloud account:** deploy [`ingestion/terraform`](../ingestion/terraform) for the customer, with a
   separate Terraform state (or workspace) per customer. First apply, **without the trigger**, because the
   customer's Logstore doesn't exist yet:
   ```hcl
   region                   = "ap-southeast-1"
   name_prefix              = "cust-a"
   create_trail             = false            # the trail lives in the customer account
   customer_trail_name      = "falconcusta"    # agreed with the customer
   trail_source_account_ids = ["<customer-account-id>"]
   create_trigger           = false            # second apply, after step 4
   falcon_hec_url           = "https://<customer-a-connection>.ingest.<cloud>.crowdstrike.com/services/collector"
   tags                     = { tenant = "cust-a" }
   ```
   Send the customer `terraform output sls_project_arn` and `terraform output delivery_role_arn`.
3. **Customer, Alibaba Cloud account:** deploy [`ingestion/customer-trail`](../ingestion/customer-trail) with those
   two ARNs and the agreed trail name. ActionTrail creates the Logstore `actiontrail_<trail name>` in the MSSP's
   project.
4. **MSSP:** check the Logstore exists in the project, then apply again with `create_trigger = true`.
5. **MSSP:** run the [egress test](../docs/setup.md#3-verify), then check events arrive:
   `#Vendor="alibaba" #event.module="actiontrail" | groupBy(cloud.account.id)`. ActionTrail usually delivers within
   10 minutes, and only events after the trail is created.

## Off-boarding

1. Customer deletes the trail (`terraform destroy` in `ingestion/customer-trail`).
2. MSSP runs `terraform destroy` for that customer: the trigger, function, delivery role and SLS project with its
   Logstores. Then the MSSP deletes the customer's HEC connection and parser in Falcon.

A trail deletion is itself an ActionTrail event, but it may never reach Falcon once delivery stops. Rely on the
"no events" alert in [Security](#security), not on detection rules, to notice it.

## Responsibilities

| Task | Customer | MSSP |
|---|---|---|
| ActionTrail trail (create, keep enabled, choose All or Write events) | **Owns** | Provides project ARN, role ARN, trail name |
| SLS project, delivery role, function, trigger: deploy, patch, monitor | — | **Owns** |
| HEC connection, parser, detections in the Falcon console | — | **Owns** |
| HEC key rotation | — | **Owns** |
| Alibaba Cloud bill | Trail only (about zero) | SLS, Function Compute, egress (see [cost.md](cost.md)) |

## Security

- **One SLS project, one delivery role and one HEC key per customer.** Never share them between customers.
- The delivery role trusts only that customer's `<account-id>@actiontrail.aliyuncs.com` principal.
- The MSSP gets **no access into the customer's account**. ActionTrail pushes events out; the customer can stop it
  at any time by deleting or disabling the trail.
- Store HEC keys in **KMS Secrets Manager** rather than function environment variables, and limit who can read
  function configuration in the MSSP account.
- **Tag every resource** with `tenant`, and use tag-based RAM policies so operators only reach the customers they
  serve. Tags also split the MSSP's Alibaba Cloud bill per customer.
- The customer's audit logs leave its account for the MSSP's. Record this, and the SLS region, in the contract.
- **Monitor** function errors per customer, and alert in Falcon when a customer's events stop arriving.

## Open questions (not answered by the documentation)

| Question | Why it matters | Assumption in this repo |
|---|---|---|
| What exactly does `AliyunActionTrailDeliveryPolicy` allow? | Least privilege; whether it is limited to `actiontrail_*` Logstores | Its policy page was not available; a role per customer limits the impact |
| Must the SLS project be in the trail's home region? | Data residency, multi-region customers | Use the same region for both |
| Who pays for the SLS write? | The cost split | The SLS project owner (the MSSP), as for any SLS project |
| Does the MSSP's deployer policy cover attaching a system policy? | [`deployer-policy.json`](../ingestion/ram/deployer-policy.json) limits `ram:AttachPolicyToRole` to `falcon-ngsiem-*` custom policies | Probably not: attach `AliyunActionTrailDeliveryPolicy` with an admin user, or extend the policy for it |
| Does the customer's deployer need extra RAM permissions (for example `ram:PassRole`) to name another account's role? | Customer onboarding | Not stated; the console flow only asks for the role ARN |
| Alibaba Cloud China site customers | China and international are separate sites | Cross-site delivery is not expected to work |

## References (read 2026-12-31)

- ActionTrail: [Deliver events from multiple Alibaba Cloud accounts to one account](https://www.alibabacloud.com/help/en/actiontrail/user-guide/aggregate-events-across-alibaba-cloud-accounts)
  ([Chinese](https://help.aliyun.com/zh/actiontrail/user-guide/aggregate-events-across-alibaba-cloud-accounts)),
  [Create a single-account trail](https://www.alibabacloud.com/help/en/actiontrail/user-guide/create-a-single-account-trail)
  ([Chinese](https://help.aliyun.com/zh/actiontrail/user-guide/create-a-single-account-trail)),
  [CreateTrail API](https://www.alibabacloud.com/help/en/actiontrail/developer-reference/api-actiontrail-2020-07-06-createtrail)
- SLS: [Consumer groups](https://www.alibabacloud.com/help/en/sls/user-guide/use-consumer-groups-to-consume-data) (alternative design)
