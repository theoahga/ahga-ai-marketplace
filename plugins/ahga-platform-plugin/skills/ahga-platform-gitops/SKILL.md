---
name: ahga-platform-gitops
description: Manages deployment of the AHGA platform with Flux and secrets encrypted with SOPS. Use when bootstrapping the cluster, registering a service, releasing or rolling back a version, or creating, rotating or fixing an encrypted secret.
---

# Platform GitOps

The repository describes the cluster. Flux applies it. A change reaches the cluster through a reviewed commit, not through a manual command.

## Layout

```text
clusters/<cluster>/infrastructure.yaml   Flux Kustomization for deploy/infrastructure
clusters/<cluster>/apps.yaml             Flux Kustomization for the services, depends on infrastructure
deploy/apps/<service>/base/
deploy/apps/<service>/production/        Image version and environment values
.sops.yaml                               Encryption rules, public key only
```

Each Flux `Kustomization` sets `prune: true`, waits for health and declares what it depends on. A service that uses secrets sets SOPS decryption.

## Bootstrap (once)

1. Check that the cluster is the intended one and show its name before changing it.
2. Install Flux with a read-only deploy key on the repository.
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
