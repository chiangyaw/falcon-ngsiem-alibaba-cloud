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
  value = alicloud_actiontrail_trail.this.trail_name
}

output "function_name" {
  value = alicloud_fcv3_function.forwarder.function_name
}
