variable "region" {
  description = "AWS region to deploy the application into."
  type        = string
  default     = "eu-west-1"
}

variable "name_prefix" {
  description = "Short lowercase prefix used to name AWS resources."
  type        = string
  default     = "sailaway2-logger"

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9-]{1,20}$", var.name_prefix))
    error_message = "name_prefix must be 2 to 21 lowercase letters, digits, or hyphens, and start with a letter or digit."
  }
}

variable "boat_numbers" {
  description = "Comma-separated boat numbers to scan every ten minutes."
  type        = string
  default     = "29996"

  validation {
    condition     = can(regex("^[0-9]{1,10}(,[0-9]{1,10})*$", var.boat_numbers))
    error_message = "boat_numbers must be comma-separated numbers containing 1 to 10 digits each."
  }
}

variable "history_limit" {
  description = "Maximum distinct position readings retained for each boat."
  type        = number
  default     = 1000

  validation {
    condition     = var.history_limit >= 1 && var.history_limit <= 10000 && floor(var.history_limit) == var.history_limit
    error_message = "history_limit must be an integer between 1 and 10000."
  }
}

variable "collector_enabled" {
  description = "Whether the collector schedule is enabled."
  type        = bool
  default     = true
}
