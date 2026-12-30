# Detections

Rules live in [`detections/`](../detections/), one file per rule. Every query starts with `#Vendor="alibaba" #event.module="actiontrail"`, so it works whatever you named the parser.

## Rule file format

```yaml
id: ali-005-ram-access-key-created     # file name must be <id>.yaml
name: "Alibaba Cloud - RAM access key created"
description: >-
  ...
severity: 50          # NG-SIEM API values: 90 critical, 70 high, 50 medium, 30 low, 10 info
mitre:
  tactic: TA0003
  technique: T1098.001
status: inactive
search:
  execution_mode: scheduled   # or real_time
  trigger_mode: summary       # or per_event
  lookback: 1h0m
  outcome: detection
  filter: |
    <CQL>
operation:
  schedule:
    definition: "@every 1h0m"
```

The fields map one-to-one to `POST /correlation-rules/entities/rules/v1`. This is not the console's YAML export format, which isn't published.

## Confidence

- **confirmed:** the event name and the fields the rule uses are documented by Alibaba Cloud.
- **partial:** the event name is documented, but where a value sits in the event isn't. The rule makes a reasonable assumption, noted at the top of its file. Check it against one real event in your account.

## Notes per rule

- **ali-001 trail stopped/deleted:** `UpdateTrail` is also used for legitimate changes. Split it into its own lower-severity rule if it's noisy.
- **ali-002 root account:** excludes `AliyunServiceEvent`, which Alibaba Cloud services generate for you.
- **ali-003 / ali-004 console sign-ins:** Alibaba Cloud doesn't fully document the `ConsoleSignin` record. ali-003 uses `userIdentity.sessionContext.attributes.mfaAuthenticated`, verified on a live root sign-in (not `sessionContext.mfaAuthenticated`); `additionalEventData.isMFAChecked` carries the same information. A successful sign-in has no `errorCode`. ali-004 assumes a failed sign-in carries `errorCode`. Sign in once with and once without MFA, and once with a wrong password, then check which fields are set.
- **ali-006 admin policy:** an attach made in the console is logged as `AttachPolicy` by the Resource Manager API, not as RAM `AttachPolicyToUser`. The target is in `requestParameters.PrincipalName` and `PrincipalType` (for example `IMSUser`) instead of `UserName`/`RoleName`/`GroupName`. The policy name is in `requestParameters.PolicyName` on both paths (verified for console `AttachPolicy` and RAM API `AttachPolicyToRole`, where the role is in `requestParameters.RoleName`). Add other high-privilege policies to the list if you use them.
- **ali-009 security group:** matches the raw `requestParameterJson` string, because the API's `Permissions[]` array may be flattened differently by different clients.
- **ali-011 sensitive action:** a broad baseline. Use it for hunting before you enable it.

## Empty grouping fields

`groupBy()` drops events where a grouping field has no value. `source.ip` is empty when ActionTrail records a service name or `Internal` as the source, and `user.name` is absent for some service events. Rules that group set those fields with `default()` first so no event is silently dropped.

## Testing a rule

1. Run the `filter` query in **Advanced event search** over 7 days.
2. Trigger the activity in a test account, for example create and delete an AccessKey for ali-005.
3. Or send the synthetic samples with `tools/send_test_events.py`. Sample 1 matches ali-005.
