variable "region" {
  type        = string
  description = "Alibaba Cloud region for the SLS project and the function, e.g. ap-southeast-1."
}

variable "name_prefix" {
  type        = string
  description = "Prefix for every resource name. Lowercase letters, digits, hyphens."
  default     = "falcon-ngsiem"

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,20}$", var.name_prefix))
    error_message = "name_prefix: 3-21 chars, lowercase letters, digits, hyphens, starting with a letter."
  }
}

variable "falcon_hec_url" {
  type        = string
  description = "NG-SIEM HEC ingest URL, ending in /services/collector."

  validation {
    condition     = can(regex("^https://.+/services/collector$", var.falcon_hec_url))
    error_message = "falcon_hec_url must be https://... ending in /services/collector."
  }
}

variable "falcon_hec_api_key" {
  type        = string
  description = "NG-SIEM HEC API key (Bearer token)."
  sensitive   = true
}

variable "trail_region" {
  type        = string
  description = "ActionTrail scope. \"All\" (recommended) also captures global services such as RAM and STS. Or a single region ID."
  default     = "All"
}

variable "event_rw" {
  type        = string
  description = "Management events to record: All, Write, or Read. Write-only cuts volume; detections here need Write plus console sign-ins."
  default     = "All"

  validation {
    condition     = contains(["All", "Write", "Read"], var.event_rw)
    error_message = "event_rw must be All, Write, or Read."
  }
}

variable "create_actiontrail_slr" {
  type        = bool
  description = "Create the ActionTrail service-linked role (AliyunServiceRoleForActionTrail). Set false if it already exists in the account."
  default     = true
}

variable "logstore_retention_days" {
  type        = number
  description = "Retention of the function/trigger log Logstore."
  default     = 7
}

variable "trigger_interval" {
  type        = number
  description = "Seconds between SLS trigger polls (3-600)."
  default     = 60

  validation {
    condition     = var.trigger_interval >= 3 && var.trigger_interval <= 600
    error_message = "trigger_interval must be 3-600."
  }
}

variable "tags" {
  type        = map(string)
  description = "Extra tags for taggable resources."
  default     = {}
}

# ---------------------------------------------------------------------------
# Partner / MSSP mode (see mssp/). Leave the defaults for a single-account deployment.
# ---------------------------------------------------------------------------

variable "create_trail" {
  type        = bool
  description = "Create the ActionTrail trail in this account. Set false in the partner account: the customer's own trail delivers here (see ingestion/customer-trail)."
  default     = true
}

variable "trail_source_account_ids" {
  type        = list(string)
  description = "Partner mode: customer account IDs whose trails deliver into this account. Creates the ActionTrail delivery role trusted by them."
  default     = []

  validation {
    condition     = alltrue([for id in var.trail_source_account_ids : can(regex("^[0-9]{10,20}$", id))])
    error_message = "trail_source_account_ids must be numeric Alibaba Cloud account IDs."
  }
}

variable "customer_trail_name" {
  type        = string
  description = "Partner mode: the trail name the customer uses. ActionTrail creates the Logstore actiontrail_<name> in this project; the trigger reads it."
  default     = ""

  validation {
    condition     = var.customer_trail_name == "" || can(regex("^[a-z][a-z0-9_]{5,35}$", var.customer_trail_name))
    error_message = "customer_trail_name: 6-36 chars, lowercase letters, digits, underscores, starting with a letter."
  }
}

variable "create_trigger" {
  type        = bool
  description = "Create the SLS trigger. Partner mode: false on the first apply, because the customer's trail creates the Logstore only after it is pointed here; true on the second apply."
  default     = true
}
