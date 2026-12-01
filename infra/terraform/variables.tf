variable "aws_region" {
  type        = string
  description = "Primary AWS region (default ap-south-1 Mumbai for Indian DPDP residency)"
  default     = "ap-south-1"
}

variable "environment" {
  type        = string
  description = "Target environment: development | staging | uat | production"
}

variable "vpc_cidr" {
  type    = string
  default = "10.40.0.0/16"
}

variable "account_suffix" {
  type        = string
  description = "Unique suffix for globally unique S3 bucket naming"
}

variable "artifact_retention_days" {
  type    = number
  default = 30
}
