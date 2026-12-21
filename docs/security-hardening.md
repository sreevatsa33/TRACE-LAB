# TRACE-LAB Security Hardening

## Request protection

TRACE-LAB applies ASGI middleware that:

- Generates a unique request ID for each HTTP request.
- Returns the request ID in the `X-Request-ID` response header.
- Rejects malformed Content-Length headers.
- Rejects declared request bodies larger than the configured limit.
- Adds security-related HTTP response headers.

The default declared request body limit is 1 MiB.

Configure it with:

`TRACE_LAB_MAX_REQUEST_BYTES`

This middleware checks declared Content-Length. It does not independently enforce limits on chunked request bodies without a Content-Length header. Deployments should also enforce request-size limits at the reverse proxy or ingress layer.

## Response headers

- `X-Content-Type-Options: nosniff`
- `X-Frame-Options: DENY`
- `Referrer-Policy: no-referrer`
- `Permissions-Policy: camera=(), microphone=(), geolocation=()`
- `X-Request-ID`: generated request identifier.

## Secrets management

- Never commit `.env` files, API keys, credentials, or private keys.
- Keep provider credentials in environment variables or a secret manager.
- Rotate credentials immediately if they are accidentally committed.
- Review Git history before publishing a repository.
- The repository scanner checks common accidental secret patterns. It is not a replacement for a dedicated secret-scanning service.

## AI and telemetry privacy

- Do not attach prompts, model outputs, repository contents, tool arguments, or tool results to Sentry spans or attributes.
- Store only the minimum metadata needed for debugging and measurement.
- Do not fabricate token usage, costs, or reliability metrics.
- Keep error reporting limited to sanitized error categories.

## Deployment recommendations

- Terminate HTTPS at a trusted reverse proxy.
- Configure CORS using explicit trusted origins.
- Apply request-size and rate limits at the ingress layer.
- Restrict database and Ollama network access.
- Keep dependencies updated.
- Review logs for accidental credentials and personal information.

## Known limitations

The middleware's Content-Length check does not fully protect chunked request bodies.
The repository scanner is heuristic and can produce false positives or miss unknown credential formats.
Request IDs are correlation identifiers, not authentication tokens.
The security headers do not replace authentication, authorization, CSRF protections where applicable, or deployment-level network controls.
