---
name: ahga-platform-architecture
description: Defines the architecture rules of the ahga platform - its private portal and public sites, services, ownership, authentication, data, network exposure and domains. Use before designing, building or reviewing anything in the platform, or to change one of these rules.
---

# ahga platform architecture

ahga is a self-hosted setup made of two parts that share one cluster and one domain. Its name is always written in lowercase: ahga.

- The **portal** is private. It serves a few invited users, who sign in with Google. It runs in a browser and installs on a phone home screen. Features are modules (job search, news, later personal finance) that are enabled user by user.
- The **public sites** are open to everyone, without an account. Each one is a separate application with its own audience and rules.

These rules apply to every change. To change a rule, update this skill in its own pull request and give the reason.

## Foundations

- TypeScript on the servers and in the interface, on an active Node.js LTS release.
- PostgreSQL. The portal has one instance; a public site MUST NOT share a database instance with the portal.
- Containers on a self-hosted k3s cluster, deployed with Flux.
- Private repositories:

| Repository | Holds |
| --- | --- |
| `ahga-infra` | Cluster-wide configuration: Flux entry points, certificate issuer, shared operators, backup destination. One Flux source per application repository. |
| `ahga-portal` | The portal: code, specification and manifests, in one monorepo |
| `ahga-<site>` | One public site: code, specification and manifests |

## Domains and hosts

The platform has one domain. It is configuration: source code and shared files MUST use a variable or the placeholder `<platform-domain>`.

| Host | Serves |
| --- | --- |
| `app.<platform-domain>` | The whole portal, as one origin (see below) |
| `mcp.<platform-domain>` | The assistant connector of the portal |
| `<site>.<platform-domain>` | One public site |
| `<platform-domain>` | Optional public home page |

The portal is one origin. Its paths are:

| Path | Service |
| --- | --- |
| `/` | `web`, the installable web app |
| `/auth/` | `identity` |
| `/api/<module>/` | The service of the module |

The ingress removes the prefix (`/auth`, `/api/<module>`) before the request reaches the service, so each service keeps its own versioned routes such as `/v1/...`.

## Portal repository layout

```text
apps/web/                  Installable web app, one folder per module in src/modules/<module>
services/<service>/        Source, tests, migrations, openapi.yaml, Dockerfile, README
packages/service-kit/      Cross-cutting code only: token checks, configuration, logging, health
deploy/apps/<name>/        base/ and production/ manifests
deploy/infrastructure/     Namespace, ingress middlewares, certificates, database, backups of the portal
spec/                      Required behavior and acceptance
```

## Portal services

| Service | Path on `app.<platform-domain>` | Owns |
| --- | --- | --- |
| `web` | `/` | Static web app, no data |
| `identity` | `/auth/` | Sign-in, sessions, allowed users, module activation, internal tokens |
| `jobs` | `/api/jobs/` | Job offers, search criteria, scoring, application tracking, collection |
| `news` | `/api/news/` | News sources and items |
| `notifications` | `/api/notifications/` | Push subscriptions and delivery |
| `assistant` | host `mcp.<platform-domain>` | Connector (Model Context Protocol) between a user's AI assistant and the service APIs |

A new module gets its own service and the path `/api/<module>/`. Scheduled work runs as a scheduled job that uses the image of the owning service.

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
- Sessions MUST be stored on the server, with only a hash of the session token. The cookie MUST be `HttpOnly`, `Secure`, `SameSite=Lax`, `Path=/`, use the `__Host-` prefix and carry no `Domain` attribute, so that it belongs to `app.<platform-domain>` alone. Public sites share the domain: a domain-wide cookie would reach them, and they could overwrite it.
- The portal MUST read only its `__Host-` session cookie.
- `app.<platform-domain>` MUST NOT serve untrusted or third-party content.
- Before forwarding an API request, the ingress MUST ask `identity`. `identity` finds the target service from the path prefix `/api/<module>/` of the original request. On success it returns an internal token: a signed JWT with the user as subject, the target service as audience, the enabled modules, the claim `admin: true` for an administrator, and a life of five minutes at most.
- Each service MUST check the signature, issuer, audience, expiry and module of that token itself. It MUST NOT trust a plain identity header.
- The session cookie MUST be removed from a request before it reaches any service other than `identity`.
- The portal MUST NOT send cross-origin headers: the web app and the APIs share one origin, and other origins get no access.
- A request that changes state MUST be rejected when its `Origin` is not exactly `https://app.<platform-domain>`. The public sites are on the same site, so `SameSite` alone does not stop them.
- A call between services without a user MUST carry a short-lived token signed with the caller's own key. The receiver MUST list the allowed callers and operations. Such calls stay inside the cluster.

## Public sites

- A public site MUST NOT use the portal's sign-in, cookies, tokens, databases or APIs. Nothing flows on the network between a public site and the portal.
- A public site MUST NOT set a cookie with a `Domain` attribute. Each site sets only the cookies its own specification allows.
- A public site runs in its own namespace, with its own manifests in its own repository, and is registered in `ahga-infra`.
- Its administration pages MUST NOT be reachable from the Internet, unless its specification defines an authentication for them.
- A public site MAY be served through a content delivery network. The origin then accepts only requests from that network.
- The rules below on data, external sources and AI apply to a public site as far as they concern it. Its own specification adds its product, privacy and legal rules.

## Data

- Every record that belongs to a user MUST carry its owner, taken from the token, and every query MUST filter on it. A user MUST NOT see another user's data.
- Salaries, finances, résumés, tokens and other personal data MUST live only in the databases and their backups. They MUST NOT appear in a repository, an image, a log or a test fixture.
- Databases MUST be backed up on a schedule, encrypted, copied outside the cluster, and restored in a test.
- Migrations MUST keep the previous version of the service working (add first, remove in a later release).

## External sources

- Use official APIs and public feeds, within their terms of use. Do not collect pages from a site that forbids it.
- A service MUST fetch only from configured sources. An address typed by a user MUST be validated and MUST NOT reach private networks.

## AI

- A service MUST NOT use credentials of a personal AI subscription. In the portal, analysis happens in the user's own AI assistant through the `assistant` connector. A paid API key MAY be used as an explicit choice, with a spending limit.
- The authentication of the connector MUST be specified before it is built.

## Configuration

- Each service MUST validate its configuration at startup and stop with a clear message when it is wrong.
