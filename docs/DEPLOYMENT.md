# Deployment guide

## Flutter Web (Cloudflare Pages and Netlify)
The repository root `netlify.toml` pins Flutter 3.29.3 through `scripts/build-netlify.sh`, runs `flutter pub get`, tests, analysis and a release Web build, and publishes `desktop/build/web`. The resulting Flutter Web bundle can also be published through Cloudflare Pages. The API endpoint defaults to the production API and can be overridden for a developer build using `--dart-define=API_BASE_URL=https://api.example.com/api`; only HTTPS is accepted in release builds.

Set the backend's `CORS_ALLOWED_ORIGINS` to exact production origins (including `https://rx-team-hr-v1-2-0-evaluation.pages.dev`, Netlify, and any custom domains in use), with no path or trailing slash. Django separately allows HTTPS preview origins with a single valid subdomain under this project's `rx-team-hr-v1-2-0-evaluation.pages.dev` domain; unrelated `pages.dev` projects and lookalike domains are not allowed. This is a project-specific origin regex, not a global CORS wildcard. The tenant header `X-Company-ID` is explicitly allowed for preflight requests. `CSRF_TRUSTED_ORIGINS` remains explicitly configured for origins that need Django CSRF trust; CORS preview access does not broaden CSRF trust. Do not copy production credentials into Cloudflare Pages or the Flutter build.

## Docker (recommended for evaluation)
1. Copy `.env.example` to `.env`.
2. Set a unique long `DJANGO_SECRET_KEY`, strong `POSTGRES_PASSWORD`, `DJANGO_DEBUG=0`, `DJANGO_ALLOWED_HOSTS` and exact HTTPS origins. The production default forces HTTPS and enables HSTS; for local-only HTTP development, explicitly set `SECURE_SSL_REDIRECT=0` and `SECURE_HSTS_SECONDS=0`.
3. Run `docker compose --env-file .env -f infrastructure/docker-compose.yml up -d --build`.
4. Create admin: `docker compose --env-file .env -f infrastructure/docker-compose.yml exec api python manage.py bootstrap_admin --generate-password`.
5. API listens on `127.0.0.1:8000`; put a TLS reverse proxy in front before remote access.

The compose image generates the initial core migration during image build and applies committed migrations on startup. Review and commit generated migration files in the source repository before a controlled production release. The compose file intentionally does not publish PostgreSQL or Redis ports. Persist volumes and back them up.

## Windows development
Install Python 3.12 x64 and PostgreSQL 16. Edit `.env`, set `POSTGRES_HOST=127.0.0.1`, then run `scripts\setup-windows.ps1` and `scripts\run-api-windows.ps1`. This is a development server, not a public production server.
