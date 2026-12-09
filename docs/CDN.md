# CDN and Edge Caching (Cloudflare R2 + Cache Rules)

Static repository assets (`apps/web/public/`) are content-hashed into `apps/web/src/lib/asset-manifest.json` and served from a dedicated public Cloudflare R2 bucket when `NEXT_PUBLIC_ASSET_BASE_URL` is set. Artisan media stays in the existing private S3/R2 bucket and must never be made public.

## 1. Create the R2 bucket and custom domain

1. Create a new R2 bucket for repository static assets (for example `hastakshar-web-assets`).
2. Attach a custom domain to the bucket (for example `assets.example.com`). Do **not** use the `r2.dev` public URL in production: `r2.dev` is rate-limited and is not edge-cached by Cloudflare.
3. Create an R2 API token scoped to **Object Read & Write** on that bucket only.

## 2. Configure environment variables and sync

Set the variables in `.env` (and in the web build environment for `NEXT_PUBLIC_ASSET_BASE_URL`):

- `NEXT_PUBLIC_ASSET_BASE_URL=https://assets.example.com`
- `R2_ENDPOINT=https://<account-id>.r2.cloudflarestorage.com`
- `R2_ACCESS_KEY_ID=<token-access-key-id>`
- `R2_SECRET_ACCESS_KEY=<token-secret-access-key>`
- `R2_ASSETS_BUCKET=hastakshar-web-assets`

Upload hashed assets (already-uploaded keys are skipped; `--dry-run` checks locally without credentials):

```bash
make assets-sync
```

When `NEXT_PUBLIC_ASSET_BASE_URL` is unset, `assetUrl()` falls back to local `/...` paths served by Next.js.

## 3. Cloudflare Cache Rules

Origin responses already emit `Cache-Control` headers. Configure Cloudflare Cache Rules to respect origin headers while bypassing cache on all private, authenticated, and mutation traffic:

1. **Bypass cache** when any of the following match:
   - Request header `Authorization` is present or `Cookie` is present.
   - Web app private/dynamic routes: `/pieces*`, `/profile*`, `/sales*`, `/talk*`, `/admin*`, `/signin`, `/onboarding`, `/shop/*/checkout`.
   - Private API routes: `/api/v1/auth*`, `/api/v1/me*`, `/api/v1/pieces*`, `/api/v1/orders*`, `/api/v1/inquiries*`, `/api/v1/market*`, `/api/v1/turn*`, `/api/v1/admin*`, `/webhooks*`, `/healthz`.
2. **Eligible for cache (respect origin `Cache-Control`)** for:
   - Custom asset domain (`assets.example.com/*`): `public, max-age=31536000, immutable`.
   - Public marketing pages (`/`, `/about`, `/journal*`, `/privacy`, `/terms`, `/security`, `/cookies`): `public, max-age=0, s-maxage=3600, stale-while-revalidate=86400`.
   - Un-hashed files under `/brand/*`, `/illustrations/*`, `/photos/*`, `/videos/*`: `public, max-age=3600, s-maxage=86400, stale-while-revalidate=604800`.
   - Buyer pages built from published data (`/shop`, `/shop/*`, `/story/*`, `/inquiry`, `/verify`): `public, max-age=0, s-maxage=60, stale-while-revalidate=300`. An "unavailable" message can stay cached for that long after the API recovers.
   - Public read-only API `GET`s (`/api/v1/public/pieces*`, `/api/v1/public/story/*`, `/api/v1/public/provenance/key`): `public, max-age=60, s-maxage=300, stale-while-revalidate=600` (only when anonymous and `2xx`).

Keep the query string in the cache key: Next.js uses `?_rsc=` to separate page data from HTML.

After changing a file in `apps/web/public/`, run `npm run assets:manifest` in `apps/web`, then `make assets-sync`.

## 4. Proxy / real client IP

When the API runs behind Cloudflare or a reverse proxy, configure the ASGI server / proxy trust settings so the API sees the real client IP (e.g., `CF-Connecting-IP` / `X-Forwarded-For` with `--proxy-headers` and `--forwarded-allow-ips` restricted to the proxy). Otherwise, all buyers appear to share the proxy's IP and hit the same rate limit.
