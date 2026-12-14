# Architecture
Flutter Windows desktop client -> HTTPS REST API -> Django modular monolith -> PostgreSQL.
Redis is reserved for background jobs/cache. Keep business domains modular inside one deployable backend until operational scale justifies service extraction.
Tenant context is selected only after validating CompanyMembership on the server. Never trust a client-provided tenant identifier for data filtering.
