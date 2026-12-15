import os
from getpass import getpass

from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password

from core.models import Company, CompanyMembership


class Command(BaseCommand):
    help = "Create the initial RX-TEAM HR administrator securely."

    def add_arguments(self, parser):
        parser.add_argument(
            "--email",
            default="",
            help="Optional administrator email"
        )
        parser.add_argument(
            "--company-name",
            default="الشركة الرئيسية",
            help="Initial company name"
        )

    def handle(self, *args, **options):
        User = get_user_model()
        username = "admin"

        existing = User.objects.filter(username=username).first()

        if existing and existing.is_superuser:
            self.stdout.write(
                self.style.WARNING(
                    "Administrator 'admin' already exists. Password unchanged."
                )
            )
            return

        if existing:
            raise CommandError(
                "Username 'admin' already exists but is not a superuser."
            )

        # Read password from GitHub Secrets
        password = os.getenv("RXTEAM_ADMIN_PASSWORD")

        # Secure manual fallback
        if not password:
            password = getpass(
                "Set password for admin (12+ characters): "
            )
            confirm = getpass("Confirm password: ")

            if password != confirm:
                raise CommandError("Passwords do not match.")

        if len(password) < 12:
            raise CommandError(
                "Password must contain at least 12 characters."
            )

        email = options["email"] or None

        candidate = User(
            username=username,
            email=email,
            full_name="RX-TEAM HR Administrator"
        )

        try:
            validate_password(password, user=candidate)
        except Exception as exc:
            raise CommandError(str(exc))

        User.objects.create_superuser(
            username=username,
            password=password,
            email=email,
            full_name="RX-TEAM HR Administrator"
        )

        company = Company.objects.order_by("id").first()

        if company is None:
            company = Company.objects.create(
                name=options["company_name"]
            )

        admin_user = User.objects.get(username=username)

        CompanyMembership.objects.get_or_create(
            user=admin_user,
            company=company,
            defaults={
                "role": CompanyMembership.Role.OWNER,
                "is_active": True
            }
        )

        self.stdout.write(
            self.style.SUCCESS("Initial administrator created.")
        )

        self.stdout.write(
            f"Initial company: {company.name} (ID: {company.pk})"
        )

        self.stdout.write("Username: admin")
        self.stdout.write("Password: configured securely.")
        self.stdout.write("Admin URL: /admin/")
