# Deployment guide

## Docker (recommended for evaluation)
1. Copy `.env.example` to `.env`.
2. Set a unique long `DJANGO_SECRET_KEY`, strong `POSTGRES_PASSWORD`, `DJANGO_DEBUG=0`, `DJANGO_ALLOWED_HOSTS` and HTTPS origins.
3. Run `docker compose --env-file .env -f infrastructure/docker-compose.yml up -d --build`.
4. Create admin: `docker compose --env-file .env -f infrastructure/docker-compose.yml exec api python manage.py bootstrap_admin --generate-password`.
5. API listens on `127.0.0.1:8000`; put a TLS reverse proxy in front before remote access.

The compose image generates the initial core migration during image build and applies committed migrations on startup. Review and commit generated migration files in the source repository before a controlled production release. The compose file intentionally does not publish PostgreSQL or Redis ports. Persist volumes and back them up.

## Windows development
Install Python 3.12 x64 and PostgreSQL 16. Edit `.env`, set `POSTGRES_HOST=127.0.0.1`, then run `scripts\setup-windows.ps1` and `scripts\run-api-windows.ps1`. This is a development server, not a public production server.
