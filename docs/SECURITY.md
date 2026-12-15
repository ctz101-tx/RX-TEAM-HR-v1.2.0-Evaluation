# Security baseline
- Passwords use Django's password hashers; never store plaintext passwords.
- JWT access tokens are short-lived; refresh rotation and blacklist-based logout are enabled. The Flutter client keeps both tokens in memory only, refreshes once after an unauthorized response, and clears local state at logout/session expiry.
- Employee queries are filtered by the active company membership on the server.
- Company switching checks active membership before storing active company in the server-side session.
- Production must use HTTPS, strong secrets, secure proxy/cookie settings, monitoring, encrypted backups, dependency scanning and external security review.
- Set `CORS_ALLOWED_ORIGINS` to exact production/custom origins and `CSRF_TRUSTED_ORIGINS` only to HTTPS origins that need Django CSRF trust. CORS additionally permits HTTPS preview subdomains only for this project's `rx-team-hr-v1-2-0-evaluation.pages.dev` host; it does not permit arbitrary Pages domains or change CSRF trust.
- Browser memory-only tokens reduce persistence exposure but do not protect against active same-origin script injection; maintain a strict content-security policy and audit frontend dependencies.
- Avoid storing sensitive biometric templates. Obtain legal review and informed consent for sensitive employee data processing.
