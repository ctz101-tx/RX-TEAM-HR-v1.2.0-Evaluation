# Testing
Run Django checks with the configured test database:
```sh
cd backend
python manage.py check
python manage.py test
python manage.py makemigrations --check --dry-run
```

Run Flutter checks from `desktop`:
```sh
flutter pub get
flutter analyze
flutter test
flutter build web --release
```

The API client tests cover URI construction, login request targeting, in-memory JWT storage and health status. Backend tests cover refresh-token revocation and allowlisted CORS preflight behavior. Live production health, CORS and authentication checks require DNS/network access; do not test production authentication with real employee credentials.
Before release, test tenant isolation across every endpoint, role matrix, concurrent updates, backup restore, Windows 10/11 clean installs, upgrade/uninstall, accessibility and localization.
