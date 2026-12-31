# Alibaba Cloud ActionTrail -> Simple Log Service (SLS) -> Function Compute 3.0 (SLS trigger) -> Falcon NG-SIEM HEC

data "alicloud_account" "current" {}

locals {
  account = data.alicloud_account.current.id
  project = lower("${var.name_prefix}-${local.account}")
  trail   = replace("${var.name_prefix}trail", "-", "")
  # Partner mode: the customer's trail creates actiontrail_<customer_trail_name> in this project.
  trail_ls = var.create_trail ? "actiontrail_${local.trail}" : "actiontrail_${var.customer_trail_name}"
  partner  = length(var.trail_source_account_ids) > 0
  function = "${var.name_prefix}-sls-to-falcon"
  tags     = merge({ "managed-by" = "terraform", "purpose" = "falcon-ngsiem" }, var.tags)

  project_arn  = "acs:log:${var.region}:${local.account}:project/${local.project}"
  function_arn = "acs:fc:${var.region}:${local.account}:functions/${local.function}"
  # FC 3.0 authorizes SLS-trigger invocations against the legacy services/__FC3 ARN as well.
  function_legacy_arn = "acs:fc:${var.region}:${local.account}:services/__FC3/functions/${local.function}"
}

# ---------------------------------------------------------------------------
# SLS project + a Logstore for the function and trigger logs.
# ActionTrail creates its own Logstore (actiontrail_<trail>) in this project.
# SLS rejects some punctuation in descriptions: keep them to letters, digits, spaces, hyphens.
# ---------------------------------------------------------------------------

resource "alicloud_log_project" "this" {
  project_name = local.project
  description  = "ActionTrail to Falcon NG-SIEM"
  tags         = local.tags

  lifecycle {
    precondition {
      condition     = var.create_trail || var.customer_trail_name != ""
      error_message = "With create_trail = false (partner mode), set customer_trail_name to the customer's trail name."
    }
  }
}

resource "alicloud_log_store" "fc_logs" {
  project_name     = alicloud_log_project.this.project_name
  logstore_name    = "fc-logs"
  retention_period = var.logstore_retention_days
  shard_count      = 1
}

resource "alicloud_log_store_index" "fc_logs" {
  project  = alicloud_log_project.this.project_name
  logstore = alicloud_log_store.fc_logs.logstore_name
  full_text {
    case_sensitive = false
    token          = ", '\";=()[]{}?@&<>/:\n\t\r"
  }
}

# ---------------------------------------------------------------------------
# ActionTrail
# ---------------------------------------------------------------------------

resource "alicloud_resource_manager_service_linked_role" "actiontrail" {
  count        = var.create_trail && var.create_actiontrail_slr ? 1 : 0
  service_name = "actiontrail.aliyuncs.com"
}

resource "alicloud_actiontrail_trail" "this" {
  count           = var.create_trail ? 1 : 0
  trail_name      = local.trail
  event_rw        = var.event_rw
  trail_region    = var.trail_region
  sls_project_arn = local.project_arn
  status          = "Enable"

  depends_on = [alicloud_log_project.this, alicloud_resource_manager_service_linked_role.actiontrail]
}

# ---------------------------------------------------------------------------
# Partner mode: role that lets the customers' ActionTrail write into this project.
# Per ActionTrail "Deliver events from multiple Alibaba Cloud accounts to one account":
# trusted by <customer-account-id>@actiontrail.aliyuncs.com, with AliyunActionTrailDeliveryPolicy.
# Not tested end to end across two accounts. See mssp/architecture.md.
# ---------------------------------------------------------------------------

resource "alicloud_ram_role" "delivery" {
  count       = local.partner ? 1 : 0
  role_name   = "${var.name_prefix}-trail-delivery"
  description = "ActionTrail cross-account delivery into this SLS project"
  assume_role_policy_document = jsonencode({
    Version = "1"
    Statement = [{
      Action    = "sts:AssumeRole"
      Effect    = "Allow"
      Principal = { Service = [for id in var.trail_source_account_ids : "${id}@actiontrail.aliyuncs.com"] }
    }]
  })
  force = true
}

resource "alicloud_ram_role_policy_attachment" "delivery" {
  count       = local.partner ? 1 : 0
  role_name   = alicloud_ram_role.delivery[0].role_name
  policy_name = "AliyunActionTrailDeliveryPolicy"
  policy_type = "System"
}

# ---------------------------------------------------------------------------
# RAM: function execution role
# ---------------------------------------------------------------------------

resource "alicloud_ram_role" "fc" {
  role_name   = "${var.name_prefix}-fc-exec"
  description = "Function Compute role for ActionTrail to Falcon NG-SIEM"
  assume_role_policy_document = jsonencode({
    Version = "1"
    Statement = [{
      Action    = "sts:AssumeRole"
      Effect    = "Allow"
      Principal = { Service = ["fc.aliyuncs.com"] }
    }]
  })
  force = true
}

resource "alicloud_ram_policy" "fc" {
  policy_name = "${var.name_prefix}-fc-exec"
  description = "Read the ActionTrail Logstore and write function logs"
  policy_document = jsonencode({
    Version = "1"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["log:GetCursorOrData", "log:PullLogs", "log:GetLogStore", "log:ListShards", "log:GetCursor"]
        Resource = ["${local.project_arn}/logstore/${local.trail_ls}"]
      },
      {
        Effect   = "Allow"
        Action   = ["log:PostLogStoreLogs"]
        Resource = ["${local.project_arn}/logstore/fc-logs"]
      }
    ]
  })
  force = true
}

resource "alicloud_ram_role_policy_attachment" "fc" {
  role_name   = alicloud_ram_role.fc.role_name
  policy_name = alicloud_ram_policy.fc.policy_name
  policy_type = "Custom"
}

# ---------------------------------------------------------------------------
# RAM: SLS trigger invocation role
# ---------------------------------------------------------------------------

resource "alicloud_ram_role" "trigger" {
  role_name   = "${var.name_prefix}-sls-trigger"
  description = "SLS trigger role for ActionTrail to Falcon NG-SIEM"
  assume_role_policy_document = jsonencode({
    Version = "1"
    Statement = [{
      Action    = "sts:AssumeRole"
      Effect    = "Allow"
      Principal = { Service = ["log.aliyuncs.com"] }
    }]
  })
  force = true
}

resource "alicloud_ram_policy" "trigger" {
  policy_name = "${var.name_prefix}-sls-trigger"
  description = "Invoke the forwarder function and write trigger logs"
  policy_document = jsonencode({
    Version = "1"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["log:GetCursorOrData", "log:PullLogs", "log:GetLogStore", "log:ListShards", "log:GetCursor"]
        Resource = ["${local.project_arn}/logstore/${local.trail_ls}"]
      },
      {
        Effect = "Allow"
        Action = ["fc:InvokeFunction"]
        Resource = [
          local.function_arn, "${local.function_arn}/*",
          local.function_legacy_arn, "${local.function_legacy_arn}/*",
        ]
      },
      {
        Effect   = "Allow"
        Action   = ["log:PostLogStoreLogs"]
        Resource = ["${local.project_arn}/logstore/fc-logs"]
      }
    ]
  })
  force = true
}

resource "alicloud_ram_role_policy_attachment" "trigger" {
  role_name   = alicloud_ram_role.trigger.role_name
  policy_name = alicloud_ram_policy.trigger.policy_name
  policy_type = "Custom"
}

# ---------------------------------------------------------------------------
# Function Compute 3.0 forwarder
# ---------------------------------------------------------------------------

data "archive_file" "handler" {
  type        = "zip"
  source_file = "${path.module}/function/index.py"
  output_path = "${path.module}/function/handler.zip"
}

resource "alicloud_fcv3_function" "forwarder" {
  function_name   = local.function
  description     = "Forward ActionTrail events from SLS to Falcon NG-SIEM HEC"
  runtime         = "python3.10"
  handler         = "index.handler"
  cpu             = 0.35
  memory_size     = 512
  disk_size       = 512
  timeout         = 60
  internet_access = true
  role            = alicloud_ram_role.fc.arn

  code {
    zip_file = filebase64(data.archive_file.handler.output_path)
  }

  # The HEC key is visible to anyone who can read this function's configuration.
  # For production, store it in KMS Secrets Manager and read it at runtime.
  environment_variables = {
    FALCON_HEC_URL     = var.falcon_hec_url
    FALCON_HEC_API_KEY = var.falcon_hec_api_key
  }

  log_config {
    project                 = alicloud_log_project.this.project_name
    logstore                = alicloud_log_store.fc_logs.logstore_name
    enable_request_metrics  = false
    enable_instance_metrics = false
    log_begin_rule          = "None"
  }

  depends_on = [alicloud_ram_role_policy_attachment.fc, alicloud_log_store_index.fc_logs]
}

resource "alicloud_fcv3_trigger" "sls" {
  count           = var.create_trigger ? 1 : 0
  function_name   = alicloud_fcv3_function.forwarder.function_name
  trigger_name    = "actiontrail-sls"
  trigger_type    = "log"
  qualifier       = "LATEST"
  description     = "Poll the ActionTrail Logstore every ${var.trigger_interval} s"
  invocation_role = alicloud_ram_role.trigger.arn
  source_arn      = local.project_arn

  trigger_config = jsonencode({
    sourceConfig      = { logstore = local.trail_ls }
    jobConfig         = { maxRetryTime = 3, triggerInterval = var.trigger_interval }
    functionParameter = {}
    logConfig         = { project = alicloud_log_project.this.project_name, logstore = alicloud_log_store.fc_logs.logstore_name }
    enable            = true
  })

  depends_on = [alicloud_actiontrail_trail.this, alicloud_ram_role_policy_attachment.trigger]
}

# Existing single-account deployments: keep the trail and trigger in place after count was added.
moved {
  from = alicloud_actiontrail_trail.this
  to   = alicloud_actiontrail_trail.this[0]
}

moved {
  from = alicloud_fcv3_trigger.sls
  to   = alicloud_fcv3_trigger.sls[0]
}
