import secrets
import string
from getpass import getpass
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from core.models import Company, CompanyMembership

class Command(BaseCommand):
    help = "Create the initial RX-TEAM HR administrator securely (username: admin)."

    def add_arguments(self, parser):
        parser.add_argument("--generate-password", action="store_true", help="Generate and display a one-time strong password")
        parser.add_argument("--email", default="", help="Optional administrator email")
        parser.add_argument("--company-name", default="الشركة الرئيسية", help="Initial company name")

    def handle(self, *args, **options):
        User = get_user_model()
        username = "admin"
        existing = User.objects.filter(username=username).first()
        if existing and existing.is_superuser:
            self.stdout.write(self.style.WARNING("Administrator 'admin' already exists; no password was changed."))
            return
        if existing:
            raise CommandError("Username 'admin' already exists but is not a superuser. Review it manually first.")
        if options["generate_password"]:
            alphabet = string.ascii_letters + string.digits + "!@#$%^&*_-+="
            password = "".join(secrets.choice(alphabet) for _ in range(24))
        else:
            password = getpass("Set password for admin (12+ characters): ")
            confirm = getpass("Confirm password: ")
            if password != confirm:
                raise CommandError("Passwords do not match.")
            if len(password) < 12:
                raise CommandError("Password must contain at least 12 characters.")
        candidate = User(username=username, email=options["email"] or None, full_name="RX-TEAM HR Administrator")
        try:
            validate_password(password, user=candidate)
        except Exception as exc:
            raise CommandError(str(exc))
        user = User.objects.create_superuser(username=username, password=password, email=options["email"] or None, full_name="RX-TEAM HR Administrator")
        company = Company.objects.order_by("id").first()
        if company is None:
            company = Company.objects.create(name=options["company_name"])
        CompanyMembership.objects.get_or_create(user=user, company=company, defaults={"role": CompanyMembership.Role.OWNER, "is_active": True})
        self.stdout.write(self.style.SUCCESS("Initial administrator created."))
        self.stdout.write(f"Initial company: {company.name} (ID: {company.pk})")
        self.stdout.write("Username: admin")
        if options["generate_password"]:
            self.stdout.write(self.style.WARNING("One-time password (store it in a password manager now):"))
            self.stdout.write(password)
        else:
            self.stdout.write("Password: accepted securely; it is not displayed or stored in project files.")
        self.stdout.write("Admin URL: /admin/")
