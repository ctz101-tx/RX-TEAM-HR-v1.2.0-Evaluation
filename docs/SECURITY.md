# Security baseline
- Passwords use Django's password hashers; never store plaintext passwords.
- JWT access tokens are short-lived. Refresh rotation is enabled; add blacklist/session revocation before production.
- Employee queries are filtered by the active company membership on the server.
- Company switching checks active membership before storing active company in the server-side session.
- Production must use HTTPS, strong secrets, secure proxy/cookie settings, monitoring, encrypted backups, dependency scanning and external security review.
- Avoid storing sensitive biometric templates. Obtain legal review and informed consent for sensitive employee data processing.
