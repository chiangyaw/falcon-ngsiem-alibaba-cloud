# Field mapping

Parser: [`parser/alibaba-cloud-actiontrail.yaml`](../parser/alibaba-cloud-actiontrail.yaml). CPS 1.1.0, ECS 9.2.0. Every raw field is kept under `Vendor.` (for example `Vendor.requestParameters.UserName`), as CPS requires.

## Tags

| Tag | Value |
|---|---|
| `#Vendor` | `alibaba` |
| `#event.module` | `actiontrail` |
| `#event.dataset` | `actiontrail.management` |
| `#event.kind` | `event` |
| `#event.outcome` | `failure` if `errorCode` is present, else `success` |
| `#observer.type` | `cloud` |
| `#Cps.version` / `#ecs.version` | `1.1.0` / `9.2.0` |

## Fields

| ECS field | From | Notes |
|---|---|---|
| `@timestamp` | `eventTime` | UTC ISO 8601 |
| `event.action` | `eventName` | API operation name for ApiCall events |
| `event.id` | `eventId` | |
| `event.category[]` / `event.type[]` | `eventType`, `serviceName`, `eventName`, `eventRW` | See below |
| `cloud.provider` | constant | `alibaba_cloud` |
| `cloud.region` | `acsRegion` | Global events carry a nominal region such as `cn-hangzhou` |
| `cloud.account.id` | `userIdentity.accountId`, else `recipientAccountId` | |
| `cloud.service.name` | `serviceName` | Lowercased (`ram`, `ecs`, `sts`) |
| `user.name` | `userIdentity.userName` | `root` for the root account; `RoleName:SessionName` for assumed roles |
| `user.id` | `userIdentity.principalId` | |
| `user.target.name` | `requestParameters.UserName` | The user acted on, for RAM user operations |
| `source.ip` | `sourceIpAddress` | Only when it is an IP. ActionTrail also uses service names and `Internal` |
| `user_agent.original` | `userAgent` | |
| `error.code` / `error.message` | `errorCode` / `errorMessage` | Failed requests only |

## Category and type

| Condition (first match wins) | `event.category` | `event.type` |
|---|---|---|
| `eventType = ConsoleSignin` | `authentication` | `start` |
| `eventType = ConsoleSignout` | `session` | `end` |
| RAM, `eventName` starts with `Create` | `iam` | `creation` |
| RAM, `eventName` starts with `Delete`, `Remove`, `Unbind`, `Detach` | `iam` | `deletion` |
| RAM, other Write | `iam` | `change` |
| RAM, Read | `iam` | `info` |
| Other service, Write | `configuration` | `change` |
| Other service, Read | `configuration` | `access` |

## Useful raw fields

| Field | Why |
|---|---|
| `Vendor.userIdentity.type` | `root-account`, `ram-user`, `assumed-role`, `system`, `cloudsso-user`, `saml-user`, `oidc-user`, `alibaba-cloud-account` |
| `Vendor.userIdentity.sessionContext.attributes.mfaAuthenticated` | MFA at console sign-in (`"true"`/`"false"` string). Seen as `"false"` on a root sign-in that used MFA; don't rely on it alone |
| `Vendor.additionalEventData.isMFAChecked` | MFA checked at console sign-in; same caveat |
| `Vendor.userIdentity.accessKeyId` | Present for SDK/API calls, absent for console |
| `Vendor.eventType` | `ApiCall`, `ConsoleOperation`, `ConsoleSignin`, `ConsoleSignout`, `AliyunServiceEvent` |
| `Vendor.eventRW` | `Read` / `Write` |
| `Vendor.isGlobal` | `true` for global services such as RAM |
| `Vendor.eventAttributes.SensitiveAction` | `"true"` for operations Alibaba Cloud marks as sensitive |
| `Vendor.requestParameterJson` | All request parameters as one JSON string; handy when nested parameters are flattened inconsistently |

## Sources

- Alibaba Cloud, *Management event structure*: https://www.alibabacloud.com/help/en/actiontrail/user-guide/management-event-structure
- CrowdStrike, Falcon NG-SIEM documentation: *CrowdStrike Parsing Standard (CPS)* and *Next-Gen SIEM events* (available in the Falcon console documentation).
