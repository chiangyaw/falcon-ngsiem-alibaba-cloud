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
