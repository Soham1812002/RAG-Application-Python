# Security Policy

**Applies to:** every agent and every change. Security is a completion gate, not
a post-processing step.

## 1. Principles

- **Least privilege:** every process, token, user and query gets the minimum
  access required. No admin credentials for routine work.
- **Secure by default:** deny unauthenticated access, deny unknown fields, deny
  wildcard CORS, deny debug output in production.
- **Defense in depth:** validate at the edge, enforce invariants in the service
  and database, and do not rely on a single check.
- **Never trust the client:** IDs, roles, prices, tenant identifiers and URLs
  supplied by a caller are untrusted until verified server-side.
- **Fail closed:** an error in an authorization or validation path must deny,
  not allow.
- **No secrets in the repository or in model context:** use environment
  variables or a secret manager; never paste credentials into prompts or code.

## 2. Secrets and Configuration

- `.env` files are local only and must be git-ignored. Commit `.env.example`
  with names, types and safe placeholders — never real values.
- No credentials, tokens, private keys or connection strings in source, tests,
  fixtures, Dockerfiles, CI logs or generated docs.
- Configuration is loaded and validated at startup (`pydantic-settings` or the
  project equivalent). Fail fast on missing required values.
- Secrets must not have working defaults. Development defaults must be clearly
  non-production and harmless.
- If a secret is exposed, stop, report the location without echoing the value,
  and recommend rotation. Do not attempt to remove it from git history without
  explicit approval.
- Reading `.env` or credential stores requires approval. Use `.env.example` and
  documented variable names for normal work.

## 3. Authentication

- Use the project's existing identity mechanism; do not invent a parallel one.
- Passwords: Argon2id or bcrypt with a current cost factor. Never SHA/MD5 or
  reversible encryption. Never log or return password hashes.
- JWTs: verify signature, algorithm allow-list, `exp`, `nbf`, `iss`, `aud` and
  key id. Never accept `alg: none` or trust the header algorithm blindly.
  Reject tokens with unexpected claims.
- Sessions/cookies: `HttpOnly`, `Secure` (outside localhost), `SameSite=Lax` or
  `Strict`, narrow `Path`, bounded lifetime, rotation on privilege change.
- OAuth/OIDC: use a vetted library, validate `state` and PKCE, and pin redirect
  URIs. Do not implement the protocol by hand.
- Login, registration, password reset and token endpoints are rate-limited and
  return uniform responses to avoid account enumeration.
- MFA and recovery flows must not create a bypass (e.g. reset without proof).

## 4. Authorization

- Enforce authentication on every protected route through a dependency, not
  duplicated ad-hoc checks.
- Enforce **object-level** authorization on every read, update, delete, export
  and bulk operation. A valid session is not permission to access an object.
- Enforce tenant isolation in the query or repository layer. Never accept a
  tenant ID from the client without verifying membership.
- Do not trust role/plan/owner fields from request bodies. Derive them from the
  authenticated principal or an authorized admin action.
- Deny by default; allow-list roles and scopes. Test anonymous, wrong-role and
  wrong-tenant cases.
- Admin endpoints require explicit admin authorization and should be separately
  rate-limited and audited.

## 5. Input and Output

- Validate at the boundary with Pydantic schemas: types, ranges, lengths,
  formats, enums and unknown-field policy. Reject early with `422`.
- Bound payload and file sizes; enforce limits at the proxy and application.
- SQL: use ORM expressions or bound parameters. Never interpolate strings into
  `text()`, `ORDER BY`, identifiers or `LIKE` patterns. Allow-list dynamic
  columns and sort directions.
- Shell: avoid it. If unavoidable, pass argument arrays, never `shell=True` with
  user input.
- Templates: rely on Jinja auto-escaping. Ban `|safe`/`Markup` on untrusted data.
- JSON/HTML responses: set correct content types; do not reflect raw input into
  HTML, headers or redirects. Validate redirect targets against an allow-list.
- Mass assignment: use explicit create/update schemas; never bind a request body
  directly to a model or `**kwargs` that includes privileged fields.
- Deserialization: no `pickle`, `yaml.load` without `SafeLoader`, or eval of
  untrusted data.
- File paths: resolve and confine to an allowed directory; reject traversal.

## 6. Transport, Browser and API Surface

- TLS everywhere outside localhost. Do not disable certificate verification.
- CORS: explicit origins, methods and headers. Never `allow_origins=["*"]` with
  credentials. Do not reflect arbitrary origins.
- CSRF: cookie-authenticated state-changing requests require CSRF protection
  (token or SameSite strategy consistent with the frontend).
- Security headers: HSTS, `X-Content-Type-Options: nosniff`, frame-ancestors or
  `X-Frame-Options`, and a deliberate Content-Security-Policy where a frontend
  exists.
- Rate-limit login, token, upload, search and expensive endpoints. Return `429`
  with `Retry-After`.
- Interactive docs/OpenAPI: disable or protect in production if they expose
  internal detail. Never expose debug tracebacks.
- Error responses must not reveal stack traces, SQL, internal hostnames, file
  paths or whether an account exists (unless the product explicitly requires it).
- Webhooks: verify signatures, reject replays, and process idempotently.

## 7. Uploads and Outbound Requests

- Uploads: enforce size, count and content-type allow-lists; verify magic bytes;
  generate safe stored names; store outside the web root or in object storage;
  never execute uploaded content; scan if the project has a scanner.
- Serve downloads with `Content-Disposition: attachment` and a safe content type
  when the file is user-supplied.
- SSRF: outbound URLs must be allow-listed by scheme/host, block private/link-local
  /metadata ranges, disable redirects or re-validate them, and apply timeouts.
- External HTTP: TLS verification on, bounded timeouts, limited retries with
  backoff, response size limits, and no sensitive data in query strings.
- Do not send secrets or PII to third parties without an approved data-flow.

## 8. Data Protection and Logging

- Classify data (public/internal/PII/secret). Store only what is needed and
  define retention.
- Encrypt sensitive data at rest where the platform supports it; never invent
  custom cryptography.
- Logs must not contain passwords, tokens, cookies, authorization headers, full
  card numbers, or unnecessary PII. Redact at the logger/formatter boundary.
- Do not log entire request bodies by default. Use correlation IDs.
- Backups and dumps are production data: never copy them into development or
  into prompts without approval and anonymization.
- Database access uses least-privilege roles; migrations and runtime may need
  different permissions.

## 9. Dependencies and Supply Chain

- A new dependency needs a concrete justification, active maintenance, a
  compatible license and no known critical vulnerability.
- Check the lockfile diff. Do not install from untrusted indexes or URLs.
- Do not run unreviewed install scripts or binaries. Pin CI actions and images.
- Remove unused dependencies only after verification.
- Report suspected typosquatting or compromised packages immediately; do not
  "test" them.

## 10. Approval Gates

Explicit user approval is required before:

- changing authentication, authorization, session or crypto behavior;
- adding an auth, crypto, upload or outbound-request dependency;
- introducing a new external data flow or third-party service;
- running migrations or remediations that touch production/shared data;
- rotating, revoking or reading production secrets;
- disabling a security control (CORS, CSRF, headers, validation, rate limit),
  even temporarily;
- accessing production systems, logs or customer data.

## 11. Incident Handling

If a change may have exposed data or credentials:

1. Stop the change and do not deploy further.
2. Record what is exposed, where, and the affected window — without copying the
   secret or personal data into the report.
3. Recommend containment (rotate, revoke, disable) and require approval to act.
4. Preserve relevant logs; do not delete evidence.
5. Hand off to the user/security owner; do not attempt public disclosure.

## 12. Security Review Checklist

- [ ] Authentication required and correctly verified on every protected path.
- [ ] Object-level and tenant-level authorization enforced.
- [ ] Input validated; unknown/privileged fields rejected.
- [ ] SQL/shell/template/redirect sinks safe; output escaped.
- [ ] Secrets absent from code, logs, errors, client bundles and tests.
- [ ] CORS/CSRF/headers/rate limits appropriate for the change.
- [ ] Uploads and outbound requests bounded and allow-listed.
- [ ] Sensitive fields excluded from responses and logs.
- [ ] Dependencies reviewed; lockfile consistent; no known critical CVE.
- [ ] Approval gates respected for high-risk changes.
