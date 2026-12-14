# RX-TEAM HR 1.2.0 — Release Notes

## Delivered in this evaluation increment
- Corrected attendance serializer model binding and attendance view serializer binding.
- Added a functional first-pass Flutter desktop workspace with Arabic/English labels, company switching, module navigation, list views, create dialogs, leave review actions, and payroll status transitions.
- Added an Inno Setup installer definition for x64 Windows.
- Added RSA-signed offline perpetual license issue/verify utility.

## Important limitations
- Flutter/Django dependencies were not installed in the authoring runtime, so Flutter analyze/test/build and Django tests were not executed for this increment.
- No generated Django migration is included; create and review migrations in a dependency-enabled environment and commit them before deployment.
- Flutter token storage still uses SharedPreferences and is not suitable for production secrets. Replace with Windows Credential Manager / flutter_secure_storage and test refresh-token rotation.
- The license utility signs and verifies files but is not yet enforced by the running product.
- Installer is a template; build, sign, upgrade, rollback, uninstall, and clean-machine tests remain mandatory.
- No production payroll compliance claim: tax, overtime, leave accrual, and statutory rules must be configured for each jurisdiction.
