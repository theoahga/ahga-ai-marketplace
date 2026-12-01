---
name: ahga-platform-kubernetes
description: Writes and reviews the Kubernetes manifests of ahga platform services with a hardened baseline, network policies and ingress. Use when adding, changing or reviewing a Deployment, Service, Ingress, NetworkPolicy, scheduled job or Kustomize file of the platform.
---

# Platform Kubernetes manifests

The cluster is k3s with its bundled Traefik ingress and network policy enforcement. Manifests are plain files assembled with Kustomize.

## Templates

Copy the files of the `templates/` folder next to this skill, then replace every placeholder.

| Template | Destination |
| --- | --- |
| `templates/service/*.yaml` | `deploy/apps/<service>/base/` |
| `templates/infrastructure/*.yaml` | `deploy/infrastructure/` |

| Placeholder | Meaning |
| --- | --- |
| `<service>` | Service name |
| `<image>` | Full image reference with an immutable tag or a digest |
| `<platform-domain>` | Domain of the platform, set per environment |

The templates assume the namespace `ahga-platform` and Traefik in `kube-system`. Check both against the cluster before the first deployment. A network policy that selects the wrong ingress labels blocks all traffic.

The service templates describe a standard API service with a database. Create `secret.sops.yaml`, a `Secret` named after the service, with the `ahga-platform-gitops` skill, or remove it and every reference to it when the service has no secret.

The templates do not cover the database itself, the certificate issuer or the backup jobs. Write them in `deploy/infrastructure/` with the same baseline.

## Baseline

Every workload MUST:

- run as a numeric non-root user, with the runtime default seccomp profile;
- forbid privilege escalation, drop all capabilities and use a read-only root file system, with a size-limited volume for temporary files;
- not mount a service account token unless it calls the cluster API;
- declare CPU and memory requests and a memory limit;
- declare startup, readiness and liveness probes when it serves requests;
- use an immutable image tag or a digest, never `latest`;
- read secrets from a `Secret` that is committed only in encrypted form.

The namespace MUST enforce the `restricted` pod security standard and deny all traffic by default.

## Network

- Allow only the flows that exist. Start from the service template and remove what the service does not use.
- Database access needs the pod label `ahga.platform/db-client: "true"`.
- Outbound Internet access is limited to port 443 and excludes private ranges. Remove the rule for a service that calls nothing outside.
- A flow between two services needs both the outbound rule of the caller and the inbound rule of the receiver.

## Ingress

- One host per service, TLS only, certificates issued automatically.
- Route only versioned public paths. Never route health, metrics or internal paths.
- Keep the middleware order: cross-origin headers, rate limit, authentication, cookie removal. The first answers preflight requests, which carry no cookie.
- Three services are exceptions to the template:
  - `identity` uses host `auth.<platform-domain>`, routes its public sign-in paths and omits the authentication and cookie removal middlewares;
  - `web` uses host `app.<platform-domain>`, serves static files from `/` and omits the cross-origin, authentication and cookie removal middlewares;
  - `assistant` uses host `mcp.<platform-domain>` and its own specified authentication in place of the cookie-based one, and still removes cookies.

## Availability

- Default to one replica with a rolling update that starts the new pod before stopping the old one.
- Add a disruption budget only with two replicas or more; with one replica it blocks node maintenance.
- A scheduled job forbids concurrent runs, sets a deadline and keeps a short history.

## Check

1. Build every changed overlay with Kustomize.
2. Validate the result against the cluster schemas, with a server-side dry run when a cluster is reachable.
3. Search the result for leftover placeholders.
4. Report which checks ran. A manifest that was only read is not verified.

Do not apply manifests to a cluster by hand; deployment goes through the `ahga-platform-gitops` skill.
