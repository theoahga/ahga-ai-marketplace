---
name: ahga-platform-security-review
description: Reviews a service, a change or the manifests of the ahga platform for security problems. Use before merging platform changes, after adding a service or a route, or when the user asks for a security review of the platform.
---

# Platform security review

Review against the `ahga-platform-architecture` skill. Report findings; change code only when asked.

## Steps

1. **Set the scope.** A change, a service or the whole platform. For a change, read the whole diff and the code it touches.
2. **Check each area** below that the scope concerns.
3. **Confirm each finding.** Give the file, the input or situation that triggers it and the effect. Run a test when possible. Separate confirmed findings from suspicions.
4. **Report** findings from the most to the least severe, each with a proposed fix. List the areas that were not checked.

## Checklist

- **Authentication:** every route checks the internal token (signature, issuer, audience, expiry, module); no route trusts a plain header; the sign-in flow checks state, nonce, PKCE and a verified email; redirects stay on the platform.
- **Sessions and browser:** `__Host-` session cookie without a `Domain` attribute; session token stored hashed; sign-out and user removal revoke access; no cross-origin headers; exact origin check on state changes; content security policy on the web app.
- **Isolation:** every user query filters on the owner; identifiers from the request never replace the owner; tests use two users.
- **Input:** validated at the boundary; parameterized queries; size and rate limits; imported files and external content treated as untrusted and escaped.
- **Outbound requests:** only configured sources; user addresses validated after name resolution and redirects; timeouts and size limits.
- **Assistant connector:** each operation checks the user and the module; external text returned to an assistant is marked as data; write operations are limited and traceable.
- **Secrets and personal data:** none in the repository, history, images or logs; encrypted secret files really are encrypted.
- **Supply chain:** lockfile committed, dependency audit, pinned base images and build actions.
- **Cluster:** workload baseline, default-deny network, only needed flows, no public health, metrics or internal routes, as in the `ahga-platform-kubernetes` skill.
- **Public sites:** no flow to or from the portal, no cookie with a `Domain` attribute, administration pages not reachable from the Internet, origin reachable only through its content delivery network when it has one.
- **Recovery:** backups run, are encrypted, leave the cluster and have been restored in a test.
