variable "project" {
  description = "Name used for every resource."
  type        = string
  default     = "offerbound"
}

variable "region" {
  description = "AWS region for the bucket. Data stays in the EU."
  type        = string
  default     = "eu-west-1"
}

variable "github_repo" {
  description = "GitHub repository allowed to deploy, as owner/name."
  type        = string
  default     = "kubradogmus/offerbound"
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

variable "github_oidc_provider_arn" {
  description = "ARN of an existing GitHub Actions OIDC provider in this account. Leave empty to create one (an account can have only one)."
  type        = string
  default     = ""
}

variable "agent_schedule" {
  description = "When the daily application agent runs (EventBridge Scheduler syntax, Dublin time)."
  type        = string
  default     = "cron(41 8 * * ? *)"
}

variable "agent_enabled" {
  description = "Turn the daily agent on or off without deleting anything."
  type        = bool
  default     = true
}

variable "agent_max_apply" {
  description = "Most applications the agent may fill or send in one run."
  type        = number
  default     = 15
}
