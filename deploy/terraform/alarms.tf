resource "aws_sns_topic" "alarms" {
  name = "vr-alarms-${var.env}"
}

resource "aws_sns_topic_subscription" "email" {
  topic_arn = aws_sns_topic.alarms.arn
  protocol  = "email"
  endpoint  = var.alarm_email
}

# The services log JSON; these filters turn log lines into metrics for alarms.
resource "aws_cloudwatch_log_metric_filter" "summary_failed" {
  name           = "vr-record-failed"
  log_group_name = aws_cloudwatch_log_group.app.name
  pattern        = "\"summary failed\""
  metric_transformation {
    name      = "SummaryFailed"
    namespace = "VoiceReceptionist"
    value     = "1"
  }
}

resource "aws_cloudwatch_metric_alarm" "summary_failed" {
  alarm_name          = "vr-record-failed-${var.env}"
  namespace           = "VoiceReceptionist"
  metric_name         = "SummaryFailed"
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 0
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alarms.arn]
}

resource "aws_cloudwatch_metric_alarm" "api_5xx" {
  alarm_name          = "vr-api-5xx-${var.env}"
  namespace           = "AWS/ApplicationELB"
  metric_name         = "HTTPCode_Target_5XX_Count"
  dimensions          = { LoadBalancer = aws_lb.main.arn_suffix }
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 10
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alarms.arn]
}
