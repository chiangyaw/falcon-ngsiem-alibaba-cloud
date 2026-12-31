output "sls_project" {
  value = alicloud_log_project.this.project_name
}

output "actiontrail_logstore" {
  value = local.trail_ls
}

output "fc_log_logstore" {
  value = alicloud_log_store.fc_logs.logstore_name
}

output "trail_name" {
  value = var.create_trail ? alicloud_actiontrail_trail.this[0].trail_name : var.customer_trail_name
}

output "function_name" {
  value = alicloud_fcv3_function.forwarder.function_name
}

# Partner mode: hand these to the customer for ingestion/customer-trail.
output "sls_project_arn" {
  value = local.project_arn
}

output "delivery_role_arn" {
  value = local.partner ? alicloud_ram_role.delivery[0].arn : null
}
