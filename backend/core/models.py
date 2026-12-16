from django.conf import settings
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.utils import timezone
from decimal import Decimal

class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, username, password, **extra_fields):
        if not username:
            raise ValueError("اسم المستخدم مطلوب")
        username = self.model.normalize_username(username.strip())
        email = extra_fields.get("email")
        if email:
            extra_fields["email"] = self.normalize_email(email).lower()
        user = self.model(username=username, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, username, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(username, password, **extra_fields)

    def create_superuser(self, username, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        if extra_fields.get("is_staff") is not True or extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have staff and superuser enabled")
        return self._create_user(username, password, **extra_fields)


class User(AbstractUser):
    email = models.EmailField(blank=True, null=True, unique=True)
    full_name = models.CharField(max_length=160, blank=True)
    must_change_password = models.BooleanField(default=False)
    is_account_suspended = models.BooleanField(default=False)
    USERNAME_FIELD = "username"
    REQUIRED_FIELDS = []
    objects = UserManager()

    def __str__(self):
        return self.username

class Company(models.Model):
    name = models.CharField(max_length=180)
    legal_name = models.CharField(max_length=220, blank=True)
    is_active = models.BooleanField(default=True)
    time_zone = models.CharField(max_length=64, default="Asia/Aden")
    currency = models.CharField(max_length=3, default="YER")
    work_week_start = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(default=timezone.now)
    def __str__(self):
        return self.name

class CompanyMembership(models.Model):
    class Role(models.TextChoices):
        SYSTEM_SUPER_ADMIN = "system_super_admin", "System Super Admin"
        OWNER = "owner", "Owner"
        ADMIN = "admin", "Admin"
        HR_MANAGER = "hr_manager", "HR Manager"
        DEPARTMENT_MANAGER = "department_manager", "Department Manager"
        EMPLOYEE = "employee", "Employee"
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="company_memberships")
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="memberships")
    role = models.CharField(max_length=32, choices=Role.choices, default=Role.EMPLOYEE)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)
    class Meta:
        constraints = [models.UniqueConstraint(fields=("user", "company"), name="uniq_user_company_membership")]
    def __str__(self):
        return f"{self.user_id}:{self.company_id}:{self.role}"

class Branch(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="branches")
    name = models.CharField(max_length=160)
    code = models.CharField(max_length=40, blank=True)
    is_active = models.BooleanField(default=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=("company", "code"), condition=~models.Q(code=""), name="uniq_branch_code_per_company")]
    def __str__(self):
        return self.name

class Department(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="departments")
    name = models.CharField(max_length=160)
    code = models.CharField(max_length=40, blank=True)
    is_active = models.BooleanField(default=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=("company", "code"), condition=~models.Q(code=""), name="uniq_department_code_per_company")]
    def __str__(self):
        return self.name

class Employee(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="employees")
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.SET_NULL)
    department = models.ForeignKey(Department, null=True, blank=True, on_delete=models.SET_NULL)
    shift = models.ForeignKey("WorkShift", null=True, blank=True, on_delete=models.SET_NULL, related_name="employees")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="employee_profiles")
    employee_number = models.CharField(max_length=40)
    full_name = models.CharField(max_length=180)
    email = models.EmailField(blank=True)
    job_title = models.CharField(max_length=140, blank=True)
    job_title_record = models.ForeignKey("JobTitle", null=True, blank=True, on_delete=models.SET_NULL, related_name="employees")
    manager = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="direct_reports")
    profile_image = models.CharField(max_length=500, blank=True)
    address = models.CharField(max_length=500, blank=True)
    employment_type = models.CharField(max_length=24, default="full_time")
    employment_status = models.CharField(max_length=24, default="active")
    emergency_contact_name = models.CharField(max_length=160, blank=True)
    emergency_contact_phone = models.CharField(max_length=40, blank=True)
    phone = models.CharField(max_length=40, blank=True)
    hire_date = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)
    class Meta:
        constraints = [models.UniqueConstraint(fields=("company", "employee_number"), name="uniq_employee_number_per_company")]
        ordering = ["full_name"]
    def __str__(self):
        return f"{self.employee_number} - {self.full_name}"

class AuditEvent(models.Model):
    company = models.ForeignKey(Company, null=True, blank=True, on_delete=models.SET_NULL)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=100)
    object_type = models.CharField(max_length=100, blank=True)
    object_id = models.CharField(max_length=80, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    class Meta:
        ordering = ["-created_at"]


class AttendanceRecord(models.Model):
    class Status(models.TextChoices):
        PRESENT = "present", "Present"
        LATE = "late", "Late"
        ABSENT = "absent", "Absent"
        LEAVE = "leave", "Leave"
        HOLIDAY = "holiday", "Holiday"

    class Source(models.TextChoices):
        MANUAL = "manual", "Manual"
        DEVICE = "device", "Device"
        QR = "qr", "QR"
        NFC = "nfc", "NFC"

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="attendance_records")
    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="attendance_records")
    work_date = models.DateField()
    check_in = models.DateTimeField(null=True, blank=True)
    check_out = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PRESENT)
    source = models.CharField(max_length=16, choices=Source.choices, default=Source.MANUAL)
    notes = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-work_date", "employee__full_name"]
        constraints = [
            models.UniqueConstraint(fields=("company", "employee", "work_date"), name="uniq_attendance_per_employee_day"),
            models.CheckConstraint(condition=models.Q(check_out__isnull=True) | models.Q(check_in__isnull=True) | models.Q(check_out__gt=models.F("check_in")), name="attendance_checkout_after_checkin"),
        ]
        indexes = [models.Index(fields=("company", "work_date"), name="attendance_company_date_idx")]

    def __str__(self):
        return f"{self.employee} - {self.work_date}"


class WorkShift(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="work_shifts")
    name = models.CharField(max_length=120)
    start_time = models.TimeField()
    end_time = models.TimeField()
    grace_minutes = models.PositiveSmallIntegerField(default=0)
    break_minutes = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=("company", "name"), name="uniq_shift_name_per_company")]

    def __str__(self):
        return self.name


class LeaveRequest(models.Model):
    class LeaveType(models.TextChoices):
        ANNUAL = "annual", "Annual"
        SICK = "sick", "Sick"
        UNPAID = "unpaid", "Unpaid"
        EMERGENCY = "emergency", "Emergency"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        CANCELLED = "cancelled", "Cancelled"

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="leave_requests")
    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="leave_requests")
    leave_type = models.CharField(max_length=16, choices=LeaveType.choices, default=LeaveType.ANNUAL)
    start_date = models.DateField()
    end_date = models.DateField()
    reason = models.CharField(max_length=1000, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="reviewed_leave_requests")
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=("company", "status", "start_date"), name="leave_company_status_idx")]

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.end_date and self.start_date and self.end_date < self.start_date:
            raise ValidationError({"end_date": "تاريخ نهاية الإجازة يجب ألا يسبق تاريخ البداية."})
        if self.employee_id and self.company_id and self.employee.company_id != self.company_id:
            raise ValidationError({"employee": "الموظف لا يتبع الشركة المحددة."})

    def __str__(self):
        return f"{self.employee} - {self.start_date}"


class LeaveBalance(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="leave_balances")
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="leave_balances")
    leave_type = models.CharField(max_length=16, choices=LeaveRequest.LeaveType.choices)
    year = models.PositiveIntegerField()
    entitled_days = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    used_days = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    adjusted_days = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("company", "employee", "leave_type", "year"), name="uniq_leave_balance"),
        ]
        indexes = [models.Index(fields=("company", "employee", "year"), name="leave_balance_idx")]

    @property
    def remaining_days(self):
        return self.entitled_days + self.adjusted_days - self.used_days


class EmployeeDocument(models.Model):
    class Category(models.TextChoices):
        CONTRACT = "contract", "Contract"
        IDENTIFICATION = "identification", "Identification"
        CERTIFICATE = "certificate", "Certificate"
        ADMINISTRATIVE = "administrative", "Administrative"
        FINANCIAL = "financial", "Financial"
        OTHER = "other", "Other"

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="employee_documents")
    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="documents")
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="uploaded_employee_documents")
    category = models.CharField(max_length=24, choices=Category.choices, default=Category.OTHER)
    title = models.CharField(max_length=240)
    file = models.FileField(upload_to="employee-documents/")
    original_name = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100, blank=True)
    size_bytes = models.PositiveBigIntegerField(default=0)
    expires_at = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=("company", "employee", "category"), name="employee_document_idx")]


class PayrollRecord(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        APPROVED = "approved", "Approved"
        PAID = "paid", "Paid"
        VOID = "void", "Void"

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="payroll_records")
    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="payroll_records")
    period_start = models.DateField()
    period_end = models.DateField()
    currency = models.CharField(max_length=3, default="YER")
    basic_salary = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    allowances = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    bonuses = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    deductions = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    net_salary = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    notes = models.CharField(max_length=1000, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-period_start", "employee__full_name"]
        constraints = [models.UniqueConstraint(fields=("company", "employee", "period_start", "period_end"), name="uniq_payroll_employee_period")]
        indexes = [models.Index(fields=("company", "period_start", "status"), name="payroll_company_period_idx")]

    def save(self, *args, **kwargs):
        for field in ("basic_salary", "allowances", "bonuses", "deductions"):
            setattr(self, field, Decimal(str(getattr(self, field))))
        self.net_salary = self.basic_salary + self.allowances + self.bonuses - self.deductions
        self.full_clean()
        super().save(*args, **kwargs)

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.period_end and self.period_start and self.period_end < self.period_start:
            raise ValidationError({"period_end": "نهاية الفترة يجب ألا تسبق بدايتها."})
        if self.employee_id and self.company_id and self.employee.company_id != self.company_id:
            raise ValidationError({"employee": "الموظف لا يتبع الشركة المحددة."})
        for field in ("basic_salary", "allowances", "bonuses", "deductions"):
            if getattr(self, field) < 0:
                raise ValidationError({field: "لا يمكن إدخال مبلغ سالب."})
        if self.deductions > self.basic_salary + self.allowances + self.bonuses:
            raise ValidationError({"deductions": "الخصومات أكبر من إجمالي المستحقات."})

    def __str__(self):
        return f"{self.employee} - {self.period_start}"


class JobTitle(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="job_titles")
    name = models.CharField(max_length=140)
    code = models.CharField(max_length=40, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=("company", "name"), name="uniq_job_title_per_company")]

    def __str__(self):
        return self.name


class Conversation(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Open"
        PENDING = "pending", "Pending"
        RESOLVED = "resolved", "Resolved"
        CLOSED = "closed", "Closed"

    class Kind(models.TextChoices):
        DIRECT = "direct", "Direct"
        DEPARTMENT = "department", "Department"
        COMPANY = "company", "Company"
        SUPPORT = "support", "Support"
        COMPLAINT = "complaint", "Complaint"

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="conversations")
    subject = models.CharField(max_length=240)
    kind = models.CharField(max_length=16, choices=Kind.choices, default=Kind.DIRECT)
    priority = models.CharField(max_length=16, choices=[("low","Low"),("normal","Normal"),("high","High"),("urgent","Urgent")], default="normal")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN)
    department = models.ForeignKey(Department, null=True, blank=True, on_delete=models.SET_NULL, related_name="conversations")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="created_conversations")
    participants = models.ManyToManyField(settings.AUTH_USER_MODEL, through="ConversationParticipant", related_name="conversations")
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        indexes = [models.Index(fields=("company", "status", "updated_at"), name="conv_company_status_idx")]


class ConversationParticipant(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="participant_links")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="conversation_participations")
    can_reply = models.BooleanField(default=True)
    joined_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [models.UniqueConstraint(fields=("conversation", "user"), name="uniq_conversation_participant")]


class Message(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sent_messages")
    body = models.TextField()
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["created_at"]
        indexes = [models.Index(fields=("conversation", "created_at"), name="message_conversation_time_idx")]


class MessageAttachment(models.Model):
    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name="attachments")
    original_name = models.CharField(max_length=255)
    file = models.FileField(upload_to="message-attachments/")
    uploaded_at = models.DateTimeField(default=timezone.now)


class MessageReadReceipt(models.Model):
    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name="read_receipts")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="message_read_receipts")
    read_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [models.UniqueConstraint(fields=("message", "user"), name="uniq_message_read_receipt")]


class Notification(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="notifications")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    title = models.CharField(max_length=240)
    body = models.CharField(max_length=1000)
    kind = models.CharField(max_length=32, default="general")
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=("user", "company", "is_read", "created_at"), name="notification_user_read_idx")]


class Announcement(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="announcements")
    title = models.CharField(max_length=240)
    body = models.TextField()
    is_important = models.BooleanField(default=False)
    published_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="announcements")
    published_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-published_at"]
