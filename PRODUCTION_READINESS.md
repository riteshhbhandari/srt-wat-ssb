# Production Readiness Report

## Current status

The project is now **production-oriented and suitable for deployment after the
environment-specific checklist below is completed**. The application code has
been hardened, tested, and documented, but production still requires a real
domain, HTTPS certificate, deployment secrets, and the supported runtime
versions.

## Changes made

### Backend reliability and structure

- Split the Python backend into focused modules under `backend/`:
  - `server.py` — HTTP routing and server lifecycle
  - `config.py` — environment loading and runtime configuration
  - `gemini_client.py` — Gemini transport, timeout, retries, and JSON decoding
  - `analysis.py` — AI analysis and deterministic fallback scoring
  - `pdf_generator.py` — PDF generation
  - `prompts.py` — centralized prompt definitions
- Converted the backend into a Python package with `backend/__init__.py`.
- The supported launch command is now `python3 -m backend.server`.
- Fixed Gemini API-key loading so `GEMINI_API_KEY` is actually read by the
  Gemini client.
- Added configurable `GEMINI_MODEL` and `GEMINI_TIMEOUT_SECONDS` settings.
- Preserved the existing API routes and response formats.
- Kept deterministic analysis fallback behavior when Gemini is unavailable.

### Abuse and request protection

- Added rate limiting to all POST endpoints, including analysis and PDF routes.
- Added `Retry-After` to rate-limit responses.
- Added proxy-aware client IP detection using `X-Forwarded-For` and
  `X-Real-IP`, controlled by `TRUST_PROXY_HEADERS`.
- Kept request body size limits and invalid JSON handling.
- Kept API errors generic for clients while logging server-side diagnostics.

### Frontend and dependency reproducibility

- Replaced floating `latest` dependency ranges with exact versions in
  `package.json`.
- Added Node and npm engine requirements: Node `22.12+`, npm `10.9+`.
- Added `npm test`, `npm run typecheck`, and `npm run build` scripts.
- Updated the typecheck command to invoke TypeScript's JavaScript entrypoint
  directly, avoiding the extensionless CLI issue in older Node versions.

### Deployment hardening

- Added Nginx API rate limiting.
- Added security headers including CSP, frame protection, MIME sniffing
  protection, Referrer-Policy, and Permissions-Policy.
- Added proxy connection timeout configuration.
- Updated systemd to use a protected `EnvironmentFile` instead of putting the
  Gemini key in the service unit.
- Added systemd hardening options: `NoNewPrivileges`, `PrivateTmp`,
  `ProtectHome`, `ProtectSystem`, and restricted address families.
- Added `backend/.env.example` for local configuration guidance.
- Added [`render.yaml`](./render.yaml) with the Render web-service command,
  `HOST=0.0.0.0`, secret placeholders, and `/api/health` health check.
- Added a GitHub Actions workflow at `.github/workflows/ci.yml`.

### Tests and validation

- Added network-free backend tests for:
  - Gemini failure fallback analysis
  - word PDF generation
  - report PDF generation
- Backend tests passed: **3 tests, 3 passed** using Python 3.11.
- TypeScript typecheck passed.
- Workspace diagnostics report no errors for the current backend and frontend
  source files.
- The full Vite build was not completed on this machine because the installed
  Node version is `20.9.0`; Vite requires the declared Node `22.12+` runtime.

## Required production deployment steps

1. Install Python 3.11+ and Node 22.12+.
2. Run `npm ci` and verify the lockfile is accepted.
3. Run:

   ```bash
   npm test
   npm run typecheck
   npm run build
   ```

4. Copy the built `dist/` and `backend/` directory to the server, excluding
   `backend/.env` and `__pycache__/`.
5. Create `/etc/ssb-practice/backend.env` with mode `600`:

   ```env
   GEMINI_API_KEY=your-real-key
   GEMINI_MODEL=your-supported-model
   PORT=8787
   TRUST_PROXY_HEADERS=1
   ```

6. Replace `your-domain.com` in `nginx.conf`.
7. Install and enable the systemd service.
8. Configure HTTPS with Certbot and verify HTTP redirects to HTTPS.
9. Run smoke tests against:
   - `GET /api/health`
   - `POST /api/generate-srt`
   - `POST /api/generate-words`
   - `POST /api/analyze-srt`
   - `POST /api/word-pdf`
   - `POST /api/report-pdf`
10. Configure log collection, uptime monitoring, and Gemini quota/billing
    alerts before opening the site publicly.

For Render specifically, set the service Root Directory to the repository root
(`.`). Do not use `uvicorn backend.server:app`: this backend is not an ASGI
application and has no `app` object. Use `python3 -m backend.server` instead.

## Vercel + Render release workflow

The repository already proxies `/api/*` through [`vercel.json`](./vercel.json)
to the Render backend, so the browser can call `/api/...` on the Vercel domain
without a separate browser CORS request. Vercel documents external rewrites as
reverse-proxy routes, and Render requires public web services to bind to
`0.0.0.0` and can use an HTTP health-check path. See the official docs for
[Vercel rewrites](https://vercel.com/docs/routing/rewrites), [Vercel environment
variables](https://vercel.com/docs/environment-variables), and [Render health
checks](https://render.com/docs/health-checks).

For each release:

1. Create a feature branch and make the changes.
2. Push the branch and let GitHub Actions run the tests and typecheck.
3. Review the Vercel Preview deployment. Note that the current
   [`vercel.json`](./vercel.json) points preview traffic at the production
   Render URL; use a separate staging Render service if you need isolated AI
   testing.
4. Merge to the configured production branch only after the preview works.
5. Render deploys the connected production branch. Confirm its deploy logs,
   `/api/health`, and environment variables.
6. Vercel deploys the same production branch and updates the production domain.
7. Smoke-test the Vercel URL, not only the Render URL, because the Vercel
   rewrite is part of the production path.

## Remaining operational considerations

- The backend has no user authentication. This is acceptable only if the
  application is intentionally public and Gemini usage is protected by the
  configured rate limits and provider quotas.
- The backend uses Python's standard-library HTTP server behind Nginx. For
  high traffic, move to a production WSGI/ASGI server and multiple workers.
- The Nginx file is an HTTP template until Certbot adds the HTTPS server block.
  Do not treat an HTTP-only deployment as production-ready.
- The Gemini model name must be verified against the model access available to
  the deployment API key.
