terraform {
  required_version = ">= 1.9"

  required_providers {
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.38"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }

  # State lives in a Secret inside the cluster, so it is never on a laptop or in Git.
  backend "kubernetes" {
    secret_suffix = "platform"
    namespace     = "kube-system"
    config_path   = "/etc/rancher/k3s/k3s.yaml"
  }
}

provider "kubernetes" {
  config_path = var.kubeconfig_path
}
