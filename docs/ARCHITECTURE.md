# Architecture
Flutter Web/Windows client -> HTTPS REST API -> Django modular monolith -> PostgreSQL.
Redis is reserved for background jobs/cache. Keep business domains modular inside one deployable backend until operational scale justifies service extraction.
Tenant context is selected only after validating CompanyMembership on the server. Never trust a client-provided tenant identifier for data filtering.

The Flutter API client owns the production API endpoint and constructs request URIs from validated path segments. A developer can override it at build time with `--dart-define=API_BASE_URL=https://api.example.com/api`; release builds reject non-HTTPS endpoints. The client performs an unauthenticated health check, reports connection state, and keeps access/refresh JWTs in memory rather than browser local storage.
