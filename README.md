# uptime-api

Uptime monitoring for websites and servers, shipped through a full CI/CD and GitOps pipeline onto a k3s Kubernetes cluster.

The app is small on purpose. This repo is about what happens around it: how a change gets from a pull request to production, with tests, image scans, an approval step and rollback.

## What it does

- Stores HTTP and TCP check targets in PostgreSQL and exposes them through a REST API (FastAPI).
- A separate worker checks every target on an interval and records up/down and latency.
- Both expose Prometheus metrics: `uptime_target_up`, check latency, API request counts and durations.

```
            ┌──────────────┐      ┌──────────────┐
 HTTP ───▶  │  api (x2)    │ ───▶ │  PostgreSQL  │
            │  /targets    │      │  StatefulSet │
            │  /status     │      └──────▲───────┘
            │  /metrics    │             │
            └──────────────┘      ┌──────┴───────┐
                                  │  worker (x1) │ ───▶ checks websites / ports
                                  │  :9100       │
                                  └──────────────┘
```

## Pipeline

Every pull request runs, in parallel:

| Job | What it checks |
|---|---|
| lint | `ruff check` and `ruff format --check` |
| test | pytest against a real PostgreSQL 17 service container, coverage must stay above 85% |
| helm | `helm lint` and `kubeconform -strict` on the rendered chart, for staging and production values |
| image | hadolint on the Dockerfile, image build, Trivy scan that fails on fixable HIGH/CRITICAL CVEs |

Merging to `main` also pushes the image to GHCR, tagged with the commit SHA.

## Run it locally

```bash
docker compose up --build
curl -X POST localhost:8000/targets -H 'content-type: application/json' \
  -d '{"name": "github", "kind": "http", "address": "https://github.com"}'
curl localhost:8000/status
```

API docs: http://localhost:8000/docs · worker metrics: http://localhost:9100/metrics

## Design notes

- The API and the worker are separate deployments. The API scales out; the worker runs as a single replica with a `Recreate` strategy so no target gets checked twice.
- Schema migrations run in an init container and take a PostgreSQL advisory lock, so API pods that start together don't race each other.
- The chart reads `DATABASE_URL` and `POSTGRES_PASSWORD` from an existing Kubernetes Secret. No password is stored in Git.
- Pods run as a non-root user with a read-only root filesystem, all Linux capabilities dropped and the `RuntimeDefault` seccomp profile.
- The worker stops on `SIGTERM`, which Kubernetes sends before it kills a pod, so a rollout never cuts a check round in half.

## Infrastructure

`infra/ansible` configures the k3s host: packages and automatic security updates, ufw, fail2ban, SSH settings, Docker, k3s pinned to one version, Helm, Terraform and the CI runner. On the current server the first run changed 7 things and a second run changed nothing.

`infra/terraform/platform` creates what the chart expects inside the cluster: the `uptime-staging` and `uptime-production` namespaces with Pod Security labels, a ResourceQuota and LimitRange in each, and the `uptime-api-db` Secret with a generated password. Its state is kept in a Secret in `kube-system`.

Monitoring lives in its own repo, [k3s-observability](https://github.com/Ahmad-SDev/k3s-observability), and the same app on AWS in [aws-terraform-platform](https://github.com/Ahmad-SDev/aws-terraform-platform).

## Roadmap

- [x] App, tests, container image, CI
- [x] Terraform + Ansible: provision and harden the k3s host
- [ ] Argo CD GitOps: staging on every merge, production behind a manual approval, automatic rollback
- [ ] Prometheus, Grafana dashboards and alerting
