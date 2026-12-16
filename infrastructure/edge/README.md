# Edge configuration

The `Caddyfile` here is the recommended reverse-proxy configuration. It:

- terminates TLS (automatic Let's Encrypt on first start),
- forwards the main domain to the command centre (`pentagon-web:3000`) and the
  `api` subdomain to the FastAPI service (`pentagon-api:8000`),
- sets security response headers,
- includes a commented rate-limit block for the Caddy `ratelimit` module.

## Alternatives

- **nginx + certbot** — equivalent functionality; add `limit_req` zones for rate
  limiting and mirror the same security headers.
- **Cloudflare / CDN** — terminate TLS at the edge and restrict origin access to
  Cloudflare IP ranges, then set `trusted_proxy_cidrs` accordingly in the API.

## WAF

For an added layer, front Caddy with ModSecurity (via a Caddy/nginx module) or
use a managed WAF. Run in **monitor mode first**, then switch to block after a
week without false positives.

## Trusted proxies

The API honours `TRUSTED_PROXY_CIDRS`. If a proxy other than the default
loopback forwards requests, set that CIDR range so `X-Forwarded-*` headers are
only trusted from the edge, never from the public internet.
