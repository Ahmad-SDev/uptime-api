variable "kubeconfig_path" {
  description = "Kubeconfig with admin access to the cluster."
  type        = string
  default     = "/etc/rancher/k3s/k3s.yaml"
}

variable "environments" {
  description = "One namespace per environment, with its resource budget."
  type = map(object({
    cpu_requests    = string
    memory_requests = string
    memory_limits   = string
    max_pods        = number
  }))
  default = {
    staging = {
      cpu_requests    = "1"
      memory_requests = "1Gi"
      memory_limits   = "2Gi"
      max_pods        = 10
    }
    production = {
      cpu_requests    = "2"
      memory_requests = "2Gi"
      memory_limits   = "4Gi"
      max_pods        = 20
    }
  }
}
