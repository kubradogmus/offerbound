variable "project" {
  description = "Name used for every resource."
  type        = string
  default     = "interview-ops"
}

variable "region" {
  description = "AWS region for the bucket. Data stays in the EU."
  type        = string
  default     = "eu-west-1"
}

variable "github_repo" {
  description = "GitHub repository allowed to deploy, as owner/name."
  type        = string
  default     = "kubradogmus/interview-ops"
}

variable "budget_email" {
  description = "Email that gets the monthly budget alert."
  type        = string
}

variable "monthly_budget_usd" {
  description = "Alert when forecast spend passes this amount."
  type        = string
  default     = "5"
}
