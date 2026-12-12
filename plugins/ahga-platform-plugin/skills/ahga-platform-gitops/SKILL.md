---
name: ahga-platform-gitops
description: Manages deployment of the ahga platform with Flux and secrets encrypted with SOPS. Use when bootstrapping the cluster, registering a service, releasing or rolling back a version, or creating, rotating or fixing an encrypted secret.
---

# Platform GitOps

The repositories describe the cluster. Flux applies them. A change reaches the cluster through a reviewed commit, not through a manual command.

## Layout

Flux is installed from `ahga-infra`, which declares one Git source per application repository and the Flux `Kustomization` objects that apply them.

```text
ahga-infra
  clusters/<cluster>/flux-system/          Written by the Flux bootstrap
  clusters/<cluster>/infrastructure.yaml   Cluster-wide configuration: issuer, operators, backup destination
  clusters/<cluster>/<application>.yaml    Git source of one application repository and its Kustomizations
  infrastructure/                          The cluster-wide manifests
  .sops.yaml                               Encryption rules, public key only

ahga-portal, ahga-<site>
  deploy/infrastructure/                   Namespace and resources of the application
  deploy/apps/<service>/base/
  deploy/apps/<service>/production/        Image version and environment values
  .sops.yaml                               Encryption rules, public key only
```

Each Flux `Kustomization` sets `prune: true`, waits for health and declares what it depends on. The infrastructure of an application depends on the cluster-wide infrastructure, and each service depends on the infrastructure of its application. A service that uses secrets sets SOPS decryption. Each Git source uses its own read-only deploy key.

To register an application, add its file in `ahga-infra/clusters/<cluster>/`, with a Git source and one Kustomization for its infrastructure and one per service.

## Bootstrap (once)

1. Check that the cluster is the intended one and show its name before changing it.
2. Install Flux from `ahga-infra` with a read-only deploy key, then give each application repository its own read-only deploy key.
3. Create an age key outside the repository. Store the private key in the cluster as the decryption secret of Flux, and keep an offline copy. Losing it makes every encrypted secret unreadable.
4. Put only the public key in `.sops.yaml`, encrypting the `data` and `stringData` fields of files named `*.sops.yaml`.

## Secrets

- Create the secret file outside the working tree or encrypt it before it can be staged. A plain secret MUST never be committed.
- Before a commit, check that every `*.sops.yaml` file is encrypted.
- Do not print secret values in a terminal output, a log or a report.
- A secret that reached the repository history is compromised: rotate it. Removing the commit is not enough.

## Release

1. Build and publish the image from a commit of the main branch, with an immutable version tag.
2. Change the image version in `deploy/apps/<service>/production/`, one service per commit.
3. After the merge, check that Flux reconciled the change and that the pods are ready.
4. Report the version, the commit and the observed state.

## Roll back

Revert the commit that changed the version, then check reconciliation. A migration is not reverted automatically; this is why migrations keep the previous version working.

## Rules

- Read-only inspection of the cluster is allowed. Ask before any command that changes it.
- Do not suspend reconciliation without saying so, and resume it afterwards.
- Do not commit, push or deploy unless the user asks.
