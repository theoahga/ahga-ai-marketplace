---
name: ahga-platform-architecture
description: Defines the architecture rules of the ahga platform - services, ownership, authentication, data, network exposure and domains. Use before designing, building or reviewing anything in the platform, or to change one of these rules.
---

# ahga platform architecture

The ahga platform is a self-hosted personal portal for a few invited users. Its name is always written in lowercase: ahga. It runs in a browser and installs on a phone home screen. Features are modules (job search, news, later personal finance) that are enabled user by user.

These rules apply to every change. To change a rule, update this skill in its own pull request and give the reason.

## Foundations

- TypeScript on the servers and in the interface, on an active Node.js LTS release.
- One PostgreSQL instance.
- Containers on a self-hosted k3s cluster, deployed with Flux.
- One private monorepo for the platform code and its manifests.

## Repository layout

```text
apps/web/                  Installable web app, one folder per module in src/modules/<module>
services/<service>/        Source, tests, migrations, openapi.yaml, Dockerfile, README
packages/service-kit/      Cross-cutting code only: token checks, configuration, logging, health
deploy/apps/<name>/        base/ and production/ manifests
deploy/infrastructure/     Namespace, ingress middlewares, certificates, database, backups
clusters/<cluster>/        Flux entry points
spec/                      Required behavior and acceptance
```

## Services

| Service | Public host | Owns |
| --- | --- | --- |
| `web` | `app.<platform-domain>` | Static web app, no data |
| `identity` | `auth.<platform-domain>` | Sign-in, sessions, allowed users, module activation, internal tokens |
| `jobs` | `jobs.api.<platform-domain>` | Job offers, search criteria, scoring, application tracking, collection |
| `news` | `news.api.<platform-domain>` | News sources and items |
| `notifications` | `notifications.api.<platform-domain>` | Push subscriptions and delivery |
| `assistant` | `mcp.<platform-domain>` | Connector (Model Context Protocol) between a user's AI assistant and the service APIs |

A new module gets its own service and the host `<module>.api.<platform-domain>`. Scheduled work runs as a scheduled job that uses the image of the owning service.

## Service independence

- Each service MUST have its own folder, container image, version, manifests and migrations, and MUST be deployable and revertible alone.
- Each service that stores data MUST use its own database and database role. It MUST NOT read or write the data of another service; it calls that service's API.
- A service MUST NOT import the code of another service. Shared packages MUST NOT hold business logic.
- Each API MUST be described by the `openapi.yaml` of its service. A breaking change MUST use a new version prefix, and the old one stays until every caller has moved.
- Public routes MUST start with a version prefix such as `/v1`. Health and metrics routes MUST NOT be public.
- The failure of one service MUST NOT make unrelated modules unusable: use timeouts and bounded retries, and show the module as unavailable.
- Services communicate over HTTP. Add a message broker only for a concrete need that HTTP cannot meet.
- Each service MUST expose `/healthz/live`, `/healthz/ready` and `/metrics`, and write structured logs.

## Users and authentication

- Sign-in MUST use OpenID Connect with Google: authorization code flow with PKCE, state and nonce. The email MUST be verified and listed as allowed.
- An account MUST be keyed on the issuer and subject of the identity, not on the email.
- Removing a user or a module MUST take effect on the next request, apart from the short life of an already issued internal token.
- Sessions MUST be stored on the server, with only a hash of the session token. The cookie MUST be `HttpOnly`, `Secure`, `SameSite=Lax`, use the `__Secure-` prefix and be scoped to the platform domain so that API hosts receive it.
- Because the cookie covers every subdomain, a subdomain MUST NOT serve untrusted or third-party content.
- Before forwarding an API request, the ingress MUST ask `identity`. On success `identity` returns an internal token: a signed JWT with the user as subject, the target service as audience, the enabled modules and a life of five minutes at most.
- Each service MUST check the signature, issuer, audience, expiry and module of that token itself. It MUST NOT trust a plain identity header.
- The session cookie MUST be removed from a request before it reaches any service other than `identity`.
- Cross-origin requests MUST be accepted only from `https://app.<platform-domain>`, never from a wildcard.
- A request that changes state MUST be rejected when its origin is not the web app.
- A call between services without a user MUST carry a short-lived token signed with the caller's own key. The receiver MUST list the allowed callers and operations. Such calls stay inside the cluster.

## Data

- Every record that belongs to a user MUST carry its owner, taken from the token, and every query MUST filter on it. A user MUST NOT see another user's data.
- Salaries, finances, résumés, tokens and other personal data MUST live only in the databases and their backups. They MUST NOT appear in a repository, an image, a log or a test fixture.
- Databases MUST be backed up on a schedule, encrypted, copied outside the cluster, and restored in a test.
- Migrations MUST keep the previous version of the service working (add first, remove in a later release).

## External sources

- Use official APIs and public feeds, within their terms of use. Do not collect pages from a site that forbids it.
- A service MUST fetch only from configured sources. An address typed by a user MUST be validated and MUST NOT reach private networks.

## AI

- A service MUST NOT use credentials of a personal AI subscription. Analysis happens in the user's own AI assistant through the `assistant` connector. A paid API key MAY be added later as an explicit choice.
- The authentication of the connector MUST be specified before it is built.

## Domains and configuration

- The platform domain is configuration. Source code and shared files MUST use a variable or the placeholder `<platform-domain>`.
- Each service MUST validate its configuration at startup and stop with a clear message when it is wrong.
