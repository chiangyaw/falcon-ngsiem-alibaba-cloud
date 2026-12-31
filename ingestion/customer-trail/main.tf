# Customer side of the partner / MSSP model (see mssp/architecture.md).
#
# One ActionTrail trail in the CUSTOMER account that delivers straight into the partner's SLS project,
# using the cross-account delivery role the partner created ("Deliver events from multiple Alibaba Cloud
# accounts to one account" in the ActionTrail docs). Nothing else is created in the customer account:
# no SLS project, no function, no role that lets the partner in.
#
# Not tested end to end across two accounts.

terraform {
  required_version = ">= 1.6"
  required_providers {
    alicloud = {
      source  = "aliyun/alicloud"
      version = ">= 1.230.0"
    }
  }
}

# Customer credentials in the environment (ALIBABA_CLOUD_ACCESS_KEY_ID / _SECRET). Never put them here.
provider "alicloud" {
  region = var.region
}

variable "region" {
  type        = string
  description = "Home region for the trail. Use the partner's SLS project region."
}

variable "trail_name" {
  type        = string
  description = "Trail name agreed with the partner. ActionTrail creates the Logstore actiontrail_<trail_name> in the partner's project."

  validation {
    condition     = can(regex("^[a-z][a-z0-9_]{5,35}$", var.trail_name))
    error_message = "trail_name: 6-36 chars, lowercase letters, digits, underscores, starting with a letter."
  }
}

variable "partner_sls_project_arn" {
  type        = string
  description = "From the partner: acs:log:<region>:<partner-account-id>:project/<project>."

  validation {
    condition     = can(regex("^acs:log:[a-z0-9-]+:[0-9]+:project/[a-z0-9-]+$", var.partner_sls_project_arn))
    error_message = "partner_sls_project_arn must look like acs:log:<region>:<account-id>:project/<project>."
  }
}

variable "partner_delivery_role_arn" {
  type        = string
  description = "From the partner: acs:ram::<partner-account-id>:role/<role>."

  validation {
    condition     = can(regex("^acs:ram::[0-9]+:role/[A-Za-z0-9.-]+$", var.partner_delivery_role_arn))
    error_message = "partner_delivery_role_arn must look like acs:ram::<account-id>:role/<role-name>."
  }
}

variable "event_rw" {
  type        = string
  description = "All, Write, or Read. Write cuts volume, and so the partner's cost."
  default     = "All"

  validation {
    condition     = contains(["All", "Write", "Read"], var.event_rw)
    error_message = "event_rw must be All, Write, or Read."
  }
}

resource "alicloud_actiontrail_trail" "to_partner" {
  trail_name         = var.trail_name
  event_rw           = var.event_rw
  trail_region       = "All" # also captures global services such as RAM and STS
  sls_project_arn    = var.partner_sls_project_arn
  sls_write_role_arn = var.partner_delivery_role_arn
  status             = "Enable"
}

output "trail_name" {
  value = alicloud_actiontrail_trail.to_partner.trail_name
}
