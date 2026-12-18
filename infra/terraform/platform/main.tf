resource "kubernetes_namespace_v1" "env" {
  for_each = var.environments

  metadata {
    name = "uptime-${each.key}"
    labels = {
      "app.kubernetes.io/part-of" = "uptime-api"
      environment                 = each.key
      # PostgreSQL's image starts as root, so enforce "baseline" and warn on "restricted".
      "pod-security.kubernetes.io/enforce" = "baseline"
      "pod-security.kubernetes.io/warn"    = "restricted"
    }
  }
}

resource "kubernetes_resource_quota_v1" "env" {
  for_each = var.environments

  metadata {
    name      = "budget"
    namespace = kubernetes_namespace_v1.env[each.key].metadata[0].name
  }

  spec {
    hard = {
      "requests.cpu"    = each.value.cpu_requests
      "requests.memory" = each.value.memory_requests
      "limits.memory"   = each.value.memory_limits
      pods              = each.value.max_pods
    }
  }
}

# Containers that set no resources get these, so the quota above never rejects them.
resource "kubernetes_limit_range_v1" "env" {
  for_each = var.environments

  metadata {
    name      = "defaults"
    namespace = kubernetes_namespace_v1.env[each.key].metadata[0].name
  }

  spec {
    limit {
      type = "Container"
      default_request = {
        cpu    = "25m"
        memory = "64Mi"
      }
      default = {
        memory = "128Mi"
      }
    }
  }
}

resource "random_password" "postgres" {
  for_each = var.environments

  length  = 32
  special = false
}

resource "kubernetes_secret_v1" "database" {
  for_each = var.environments

  metadata {
    name      = "uptime-api-db"
    namespace = kubernetes_namespace_v1.env[each.key].metadata[0].name
  }

  data = {
    POSTGRES_PASSWORD = random_password.postgres[each.key].result
    DATABASE_URL      = "postgresql+psycopg://uptime:${random_password.postgres[each.key].result}@uptime-api-postgres:5432/uptime"
  }
}
