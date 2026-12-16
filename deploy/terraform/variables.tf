variable "region" {
  type    = string
  default = "eu-west-2" # London: the clinic's callers, low latency to the phone network
}
variable "env" {
  type    = string
  default = "prod"
}
variable "image" {
  description = "ECR image of the agent worker and API"
  type        = string
}
variable "certificate_arn" {
  type = string
}
variable "livekit_domain" {
  description = "DNS name for the LiveKit server (TLS for WebRTC signalling)"
  type        = string
}
variable "alarm_email" {
  type = string
}
