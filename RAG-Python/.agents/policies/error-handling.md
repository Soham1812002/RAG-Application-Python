# Error Handling Policy

**Applies to:** every agent and every change. Consistent errors are a security
and operability requirement.

## 1. Principles

- Raise errors where the problem is detected; translate them at the HTTP
  boundary. Do not return sentinel values that hide failure.
- Fail fast on programmer errors and invalid configuration at startup.
- Fail closed on authorization, validation and integrity errors.
- Clients get a safe, stable, actionable message; operators get structured
  context; attackers get neither internals nor confirmation of sensitive state.
- Handle an error once. Do not log and re-raise at every layer.

## 2. Exception Taxonomy

Define a small domain hierarchy (names may follow the project):

```text
AppError
├── ValidationError        -> 400 / 422
├── AuthenticationError    -> 401
├── PermissionDeniedError  -> 403
├── NotFoundError          -> 404
├── ConflictError          -> 409
├── RateLimitedError       -> 429
├── UpstreamError          -> 502 / 503 / 504
└── InternalError          -> 500
```

Rules:

- Domain errors carry a stable `code`, a safe message and optional details.
- They must not carry SQL, stack traces, file paths, secrets or raw upstream
  bodies.
- Raise domain errors from services/repositories. Do **not** raise
  `HTTPException` in services; that couples business logic to FastAPI.
- The API layer registers exception handlers that map domain errors to responses.
- Unknown exceptions map to `500` and are logged with a correlation ID.

## 3. Response Shape

Use RFC 9457-style `application/problem+json` unless the project already has a
compatible error envelope:

```json
{
  "type": "https://example.com/problems/document-not-found",
  "title": "Document not found",
  "status": 404,
  "code": "document_not_found",
  "detail": "No document exists with the supplied identifier.",
  "instance": "/api/v1/documents/8f14e45f",
  "request_id": "01J..."
}
```

Rules:

- `code` is stable and machine-readable; clients must not parse `detail`.
- `detail` is safe for end users and does not confirm unauthorized existence.
- Validation errors include field locations and messages, not values that may be
  sensitive.
- Include `request_id` when the project has correlation IDs.
- Keep the shape consistent across all endpoints and versions.

## 4. Status Code Mapping

| Condition | Status |
| --- | --- |
| Malformed syntax / unparseable body | 400 |
| Missing or invalid credentials | 401 |
| Authenticated but not allowed | 403 |
| Resource absent (or hidden from caller) | 404 |
| Uniqueness / state conflict | 409 |
| Semantic validation failure | 422 |
| Rate limit exceeded | 429 |
| Unhandled server failure | 500 |
| Upstream unavailable / bad gateway / timeout | 502 / 503 / 504 |

Do not use `400` for missing authentication, `403` for unauthenticated requests,
or `500` for expected validation failures.

## 5. Validation Errors

- Normalize FastAPI `RequestValidationError` into the project error envelope.
- Do not echo raw input values for password, token, payment or PII fields.
- Keep field paths stable (`body.email`, `query.limit`).
- Bound error lists to avoid response amplification.
- Validate unknown fields explicitly if the contract is strict.
- Client-side validation is a convenience; the server remains authoritative.

## 6. Logging and Observability

- Log once, at the boundary that handles the error, with: timestamp, level,
  service, route/method, status, error code, request ID, duration and safe
  context.
- `5xx`: log with stack trace and internal context (server-side only).
- `4xx`: log at info/warning without full payloads; authorization failures may
  warrant a security signal.
- Never log passwords, tokens, cookies, authorization headers, full card numbers
  or unnecessary PII. Redact at the formatter boundary.
- Do not use `print`. Do not create a new logging configuration per module.
- Emit metrics for 5xx and upstream failures where the project has metrics.

## 7. Transactions and Data Integrity

- One transaction per unit of work. Commit only after all invariants hold.
- Roll back on any exception before mapping the response.
- Do not swallow an error after a partial write. If a side effect already
  occurred, report it and require reconciliation.
- Use unique constraints for race conditions; translate integrity violations to
  `409`, not `500`.
- Retry only idempotent operations, with bounded attempts and backoff.
- Make externally visible writes idempotent where clients may retry.

## 8. External Calls

- Every external call has connect and read timeouts and a response size limit.
- Retry only idempotent calls, with jittered backoff and a cap; never retry
  non-idempotent payments or writes blindly.
- Map upstream failures to `502/503/504` with a safe message; log the provider
  status and correlation ID, not the raw body.
- Validate upstream response schemas before use.
- Do not leak provider names, keys or internal URLs to clients.
- Long-running work belongs in a background worker with its own retry and
  dead-letter strategy; request handlers must not block indefinitely.

## 9. Background Tasks and Startup

- Background failures must be logged and observable; unhandled task exceptions
  must not disappear silently.
- Startup configuration errors fail fast with a clear message (never start with
  a missing secret or invalid database URL).
- Shutdown must close pools/connections and stop accepting new work.
- Scheduled jobs must be idempotent and safe to retry.

## 10. Anti-Patterns

- `except Exception: pass` or returning `None` on failure.
- Catching an exception only to re-raise a generic `Exception`.
- Using `HTTPException` deep in business logic.
- Returning stack traces, SQL or upstream bodies to clients.
- Logging secrets or request bodies by default.
- Using `500` for validation or `200` for failures.
- Retrying non-idempotent writes.
- Hiding failures to make tests pass.

## 11. Completion Checklist

- [ ] Domain errors are typed and mapped centrally.
- [ ] Status codes follow the table above.
- [ ] Error responses use the project envelope and stable codes.
- [ ] Validation errors are normalized without leaking values.
- [ ] No internals or secrets leak to clients or logs.
- [ ] Transactions roll back correctly; races map to `409`.
- [ ] External calls have timeouts and bounded retries.
- [ ] Error paths and authorization failures are tested.
