---
name: ahga-platform-new-service
description: Creates a new microservice or module of the ahga platform, with its contract, tests, container image and manifests. Use when the user wants to add, create or scaffold a service or a module of the platform.
---

# New platform service

Follow the `ahga-platform-architecture` skill throughout.

## Steps

1. **Confirm that a service is needed.** It must own data or a lifecycle that no existing service owns. Otherwise extend the owner and stop here. A public site is not a portal service: it gets its own repository, as the architecture skill describes.
2. **Collect the inputs.** Ask for whatever is missing: the name (lowercase kebab-case), its purpose, the data it owns, the services it calls and the external sources it reaches.
3. **Specify the behavior.** Write or update the capability specifications in `spec/`, following the `ahga-specbook` agent when it is available.
4. **Write the contract** in `services/<name>/openapi.yaml` before the code.
5. **Create the service** in `services/<name>/`, reusing the structure of an existing service when there is one:
   - configuration read from the environment and validated at startup;
   - internal token check from `packages/service-kit` on every route except health and metrics;
   - owner filtering on every query for user data;
   - health, metrics and structured logs;
   - clean shutdown on the termination signal;
   - migrations in `services/<name>/migrations/`.
6. **Test.** Cover at least: a request without a token, with an expired token, with a token for another service and without the module are all rejected; one user cannot read or change another user's data; each acceptance item of the specification.
7. **Build the image.** Use a multi-stage `Dockerfile` with a pinned base image, a lockfile install, production dependencies only and a numeric non-root user.
8. **Add the manifests** by following the `ahga-platform-kubernetes` skill, under the path `/api/<name>/v1` of the portal host, then register them as described by the `ahga-platform-gitops` skill. Add the service to the list of `identity`, so that it issues tokens for that path.
9. **Connect the interface.** Add `apps/web/src/modules/<name>/` and hide the module from users who do not have it.
10. **Review** with the `ahga-platform-security-review` skill.
11. **Report.** List what was created, the commands run with their results, and what remains unverified.

Do not commit, push or deploy unless the user asks.
