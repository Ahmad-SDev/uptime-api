output "namespaces" {
  description = "Namespace created for each environment."
  value       = { for env, ns in kubernetes_namespace_v1.env : env => ns.metadata[0].name }
}
