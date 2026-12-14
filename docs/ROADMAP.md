# RX-TEAM HR Roadmap

## v0.3 — Tenant onboarding and organization structure
- Company creation automatically grants the creator the Owner membership.
- Central role-capability policy for employees and organization structure.
- Branch and department APIs are scoped to the verified active-company membership.
- Organization records are deactivated rather than hard-deleted.
- Audit events are recorded for company, branch and department changes.

## Next
1. Invitation workflow, email verification and password reset.
2. Granular permission administration and employee self-service scoping.
3. Attendance, leave and payroll domain models/workflows.
4. Flutter screens wired to company, branch, department and employee APIs.
5. Automated CI, migrations, security review, deployment and Windows packaging.


## v0.3 completed development slice
- Tenant-scoped Branch and Department CRUD API endpoints.
- Role checks: employee read-only; HR manager can manage employee records; owner/admin can manage organization structure.
- Audit events for branch and department create/update/delete.
- JWT refresh rotation now blacklists rotated refresh tokens (requires migrations).
- Automated tests added for organization tenant isolation and role enforcement.


## v0.4 — Attendance foundation
- Tenant-scoped attendance records with one record per employee per workday.
- Manual/device/QR/NFC source labels; no biometric collection in this release.
- Check-in/check-out validation and audit events for create/update/delete.
- Date and employee filters.
- Remaining: shift calendars, holiday rules, overtime calculations, approval workflows, device adapters, and employee self-service.


## v1.1.0 — HR workflows evaluation build
- Added shift definitions, leave request/review workflow and payroll records with computed net pay and guarded status transitions.
- Commercial direction changed to one-time perpetual on-premises license; recurring subscriptions removed from product scope.
- Still pending: full Windows CRUD UI, statutory payroll rules per jurisdiction, MFA/account recovery, release signing and independent security review.
