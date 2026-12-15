# RX-TEAM HR 2.0 Implementation

## Backend additions

- Added employee account creation and first-password-change support.
- Added account suspension/reactivation for employee accounts.
- Added job titles and expanded employee employment/profile fields.
- Added persistent conversations, messages, read receipts, notifications, and announcements.
- Added employee-only portal, leave creation, and payroll/attendance record APIs.
- Added real administration dashboard statistics and recent audit activity.
- Preserved existing tenant membership verification and added explicit role capabilities.

## Security boundaries

- Every tenant-scoped API continues to require `X-Company-ID` and an active company membership.
- Employee portal records are queried only by `request.user` and the active company.
- Payroll and personal records are not returned by employee-supplied IDs.
- Conversation access requires participation in the active company conversation.
- Account creation is transactional and returns an initial password only once in the creation response.
- Password changes use Django password validators.

## Migration

Migration `core/0002_rx_team_hr_2.py` is additive. It adds fields and models only; it does not delete or reset existing records.

## Validation

- Django system check: passed.
- Migration drift check: passed.
- Django tests: 25 passed.
- Flutter toolchain was unavailable in this environment, so Flutter analysis, tests, and web build could not be executed.

## Deployment

- Run migrations before starting the upgraded API.
- Keep `DJANGO_SECRET_KEY`, database credentials, and CORS settings outside source control.
- Existing deployments remain compatible with SQLite or PostgreSQL configuration.
