# CloudWatch log group, error metric filters, and operational alarms.

variable "name" {
  type = string
}

variable "log_retention_days" {
  type    = number
  default = 30
}

variable "alb_arn_suffix" {
  description = "ALB ARN suffix for HTTPCode metrics"
  type        = string
}

variable "target_group_arn_suffix" {
  description = "Target group ARN suffix for UnHealthyHostCount"
  type        = string
}

variable "alarm_sns_topic_arn" {
  description = "SNS topic for alarm notifications; empty = alarms without actions"
  type        = string
  default     = ""
}

resource "aws_cloudwatch_log_group" "this" {
  name              = "/ecs/${var.name}"
  retention_in_days = var.log_retention_days
}

# Structured JSON logs make metric filters trivial.
resource "aws_cloudwatch_log_metric_filter" "error_logs" {
  name           = "${var.name}-error-logs"
  log_group_name = aws_cloudwatch_log_group.this.name
  pattern        = "{ $.level = \"error\" }"

  metric_transformation {
    name          = "${var.name}ErrorLogs"
    namespace     = "ResumeService"
    value         = "1"
    default_value = "0"
  }
}

resource "aws_cloudwatch_log_metric_filter" "validation_failures" {
  name           = "${var.name}-validation-failures"
  log_group_name = aws_cloudwatch_log_group.this.name
  pattern        = "{ $.error_code = \"DOCUMENT_VALIDATION_FAILED\" }"

  metric_transformation {
    name          = "${var.name}ValidationFailures"
    namespace     = "ResumeService"
    value         = "1"
    default_value = "0"
  }
}

locals {
  alarm_actions = var.alarm_sns_topic_arn != "" ? [var.alarm_sns_topic_arn] : []
}

resource "aws_cloudwatch_metric_alarm" "http_5xx" {
  alarm_name          = "${var.name}-alb-5xx"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 2
  metric_name         = "HTTPCode_Target_5XX_Count"
  namespace           = "AWS/ApplicationELB"
  period              = 300
  statistic           = "Sum"
  threshold           = 10
  treat_missing_data  = "notBreaching"
  alarm_description   = "Backend returned >10 5xx responses in 5 minutes"
  alarm_actions       = local.alarm_actions

  dimensions = {
    LoadBalancer = var.alb_arn_suffix
  }
}

resource "aws_cloudwatch_metric_alarm" "unhealthy_hosts" {
  alarm_name          = "${var.name}-unhealthy-hosts"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 2
  metric_name         = "UnHealthyHostCount"
  namespace           = "AWS/ApplicationELB"
  period              = 60
  statistic           = "Maximum"
  threshold           = 0
  treat_missing_data  = "notBreaching"
  alarm_description   = "One or more ECS tasks failing ALB health checks"
  alarm_actions       = local.alarm_actions

  dimensions = {
    TargetGroup  = var.target_group_arn_suffix
    LoadBalancer = var.alb_arn_suffix
  }
}

resource "aws_cloudwatch_metric_alarm" "error_log_spike" {
  alarm_name          = "${var.name}-error-log-spike"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 1
  metric_name         = "${var.name}ErrorLogs"
  namespace           = "ResumeService"
  period              = 300
  statistic           = "Sum"
  threshold           = 25
  treat_missing_data  = "notBreaching"
  alarm_description   = "Spike in application error logs"
  alarm_actions       = local.alarm_actions
}

output "log_group_name" {
  value = aws_cloudwatch_log_group.this.name
}
