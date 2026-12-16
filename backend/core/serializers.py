from rest_framework import serializers
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from secrets import token_urlsafe

from .models import (
    User, Company, CompanyMembership, Employee, Branch, Department,
    AttendanceRecord, WorkShift, LeaveRequest, PayrollRecord, JobTitle,
    Conversation, ConversationParticipant, Message, MessageAttachment,
    MessageReadReceipt, Notification, Announcement, AuditEvent,
    LeaveBalance, EmployeeDocument,
)

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "username", "email", "full_name", "must_change_password", "is_account_suspended")
        read_only_fields = ("id", "must_change_password", "is_account_suspended")

class CompanySerializer(serializers.ModelSerializer):
    role = serializers.CharField(source="membership_role", read_only=True)
    class Meta:
        model = Company
        fields = ("id", "name", "legal_name", "role")

class EmployeeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Employee
        fields = ("id", "employee_number", "full_name", "email", "phone", "job_title",
                  "job_title_record", "manager", "profile_image", "address",
                  "employment_type", "employment_status", "emergency_contact_name",
                  "emergency_contact_phone", "hire_date", "branch", "department",
                  "shift", "is_active", "created_at")
        read_only_fields = ("id", "created_at")
    def validate_branch(self, value):
        company_id = self.context.get("company_id")
        if value and value.company_id != company_id:
            raise serializers.ValidationError("الفرع لا يتبع الشركة النشطة.")
        return value
    def validate_department(self, value):
        company_id = self.context.get("company_id")
        if value and value.company_id != company_id:
            raise serializers.ValidationError("القسم لا يتبع الشركة النشطة.")
        return value
    def validate_shift(self, value):
        company_id = self.context.get("company_id")
        if value and value.company_id != company_id:
            raise serializers.ValidationError("الوردية لا تتبع الشركة النشطة.")
        return value
    def validate_job_title_record(self, value):
        company_id = self.context.get("company_id")
        if value and value.company_id != company_id:
            raise serializers.ValidationError("المسمى الوظيفي لا يتبع الشركة النشطة.")
        return value
    def validate_manager(self, value):
        company_id = self.context.get("company_id")
        if value and value.company_id != company_id:
            raise serializers.ValidationError("مدير الموظف لا يتبع الشركة النشطة.")
        return value


class OrganizationUnitSerializer(serializers.ModelSerializer):
    class Meta:
        fields = ("id", "name", "code", "is_active")
        read_only_fields = ("id",)

    def validate_code(self, value):
        return value.strip().upper()

class BranchSerializer(OrganizationUnitSerializer):
    class Meta(OrganizationUnitSerializer.Meta):
        model = Branch

class DepartmentSerializer(OrganizationUnitSerializer):
    class Meta(OrganizationUnitSerializer.Meta):
        model = Department


class CompanyCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Company
        fields = ("id", "name", "legal_name")
        read_only_fields = ("id",)



class AttendanceRecordSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.full_name", read_only=True)
    employee_number = serializers.CharField(source="employee.employee_number", read_only=True)

    class Meta:
        model = AttendanceRecord
        fields = ("id", "employee", "employee_name", "employee_number", "work_date",
                  "check_in", "check_out", "status", "source", "notes", "created_at", "updated_at")
        read_only_fields = ("id", "created_at", "updated_at")

    def validate_employee(self, value):
        company_id = self.context.get("company_id")
        if value.company_id != company_id:
            raise serializers.ValidationError("الموظف لا يتبع الشركة النشطة.")
        return value

    def validate(self, attrs):
        check_in = attrs.get("check_in", getattr(self.instance, "check_in", None))
        check_out = attrs.get("check_out", getattr(self.instance, "check_out", None))
        if check_in and check_out and check_out <= check_in:
            raise serializers.ValidationError({"check_out": "يجب أن يكون وقت الانصراف بعد وقت الحضور."})
        return attrs


class WorkShiftSerializer(serializers.ModelSerializer):
    class Meta:
        model = WorkShift
        fields = ("id", "name", "start_time", "end_time", "grace_minutes", "break_minutes", "is_active", "created_at")
        read_only_fields = ("id", "created_at")

    def validate(self, attrs):
        start = attrs.get("start_time", getattr(self.instance, "start_time", None))
        end = attrs.get("end_time", getattr(self.instance, "end_time", None))
        if start is not None and end is not None and start == end:
            raise serializers.ValidationError("وقت بداية الوردية ونهايتها لا يمكن أن يكونا متطابقين.")
        return attrs

class LeaveRequestSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.full_name", read_only=True)
    reviewed_by_name = serializers.CharField(source="reviewed_by.username", read_only=True)
    class Meta:
        model = LeaveRequest
        fields = ("id", "employee", "employee_name", "leave_type", "start_date", "end_date", "reason", "status", "reviewed_by", "reviewed_by_name", "reviewed_at", "review_note", "created_at")
        read_only_fields = ("id", "status", "reviewed_by", "reviewed_at", "review_note", "created_at")
    def validate_employee(self, value):
        if value.company_id != self.context.get("company_id"):
            raise serializers.ValidationError("الموظف لا يتبع الشركة النشطة.")
        return value
    def validate(self, attrs):
        if self.instance and self.instance.status != LeaveRequest.Status.PENDING:
            raise serializers.ValidationError("لا يمكن تعديل طلب تمت مراجعته.")
        start = attrs.get("start_date", getattr(self.instance, "start_date", None))
        end = attrs.get("end_date", getattr(self.instance, "end_date", None))
        employee = attrs.get("employee", getattr(self.instance, "employee", None))
        if start and end and end < start:
            raise serializers.ValidationError({"end_date": "تاريخ النهاية يجب ألا يسبق تاريخ البداية."})
        if employee and start and end:
            overlaps = LeaveRequest.objects.filter(employee=employee, status__in=[LeaveRequest.Status.PENDING, LeaveRequest.Status.APPROVED], start_date__lte=end, end_date__gte=start)
            if self.instance:
                overlaps = overlaps.exclude(pk=self.instance.pk)
            if overlaps.exists():
                raise serializers.ValidationError("يوجد طلب إجازة آخر متداخل مع هذه الفترة.")
        return attrs

class LeaveReviewSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(choices=("approved", "rejected"))
    note = serializers.CharField(required=False, allow_blank=True, max_length=500)

class PayrollRecordSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.full_name", read_only=True)
    class Meta:
        model = PayrollRecord
        fields = ("id", "employee", "employee_name", "period_start", "period_end", "currency", "basic_salary", "allowances", "bonuses", "deductions", "net_salary", "status", "notes", "created_at", "updated_at")
        read_only_fields = ("id", "net_salary", "status", "created_at", "updated_at")
    def validate_employee(self, value):
        if value.company_id != self.context.get("company_id"):
            raise serializers.ValidationError("الموظف لا يتبع الشركة النشطة.")
        return value
    def validate(self, attrs):
        start = attrs.get("period_start", getattr(self.instance, "period_start", None))
        end = attrs.get("period_end", getattr(self.instance, "period_end", None))
        if start and end and end < start:
            raise serializers.ValidationError({"period_end": "نهاية الفترة يجب ألا تسبق بدايتها."})
        amounts = [attrs.get(k, getattr(self.instance, k, 0) if self.instance else 0) for k in ("basic_salary", "allowances", "bonuses", "deductions")]
        if any(v < 0 for v in amounts):
            raise serializers.ValidationError("لا يمكن إدخال مبالغ سالبة.")
        if amounts[3] > sum(amounts[:3]):
            raise serializers.ValidationError({"deductions": "الخصومات أكبر من إجمالي المستحقات."})
        if self.instance and self.instance.status != PayrollRecord.Status.DRAFT:
            raise serializers.ValidationError("لا يمكن تعديل مسير غير مسودة.")
        return attrs


class JobTitleSerializer(serializers.ModelSerializer):
    class Meta:
        model = JobTitle
        fields = ("id", "name", "code", "is_active", "created_at")
        read_only_fields = ("id", "created_at")


class EmployeeAccountCreateSerializer(serializers.Serializer):
    employee_number = serializers.CharField(max_length=40)
    full_name = serializers.CharField(max_length=180)
    email = serializers.EmailField()
    phone = serializers.CharField(max_length=40, required=False, allow_blank=True)
    department = serializers.PrimaryKeyRelatedField(queryset=Department.objects.all(), required=False, allow_null=True)
    branch = serializers.PrimaryKeyRelatedField(queryset=Branch.objects.all(), required=False, allow_null=True)
    job_title_record = serializers.PrimaryKeyRelatedField(queryset=JobTitle.objects.all(), required=False, allow_null=True)
    manager = serializers.PrimaryKeyRelatedField(queryset=Employee.objects.all(), required=False, allow_null=True)
    hire_date = serializers.DateField(required=False, allow_null=True)
    employment_type = serializers.CharField(max_length=24, required=False, default="full_time")
    employment_status = serializers.CharField(max_length=24, required=False, default="active")
    address = serializers.CharField(max_length=500, required=False, allow_blank=True)
    emergency_contact_name = serializers.CharField(max_length=160, required=False, allow_blank=True)
    emergency_contact_phone = serializers.CharField(max_length=40, required=False, allow_blank=True)
    username = serializers.CharField(max_length=150, required=False)

    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("يوجد حساب مستخدم بهذا البريد الإلكتروني.")
        return value

    def validate_employee_number(self, value):
        company_id = self.context["company_id"]
        if Employee.objects.filter(company_id=company_id, employee_number=value.strip()).exists():
            raise serializers.ValidationError("رقم الموظف مستخدم بالفعل في هذه الشركة.")
        return value.strip()

    def validate_username(self, value):
        if value and User.objects.filter(username=value.strip()).exists():
            raise serializers.ValidationError("اسم المستخدم مستخدم بالفعل.")
        return value.strip() if value else ""

    def validate_department(self, value):
        if value and value.company_id != self.context["company_id"]:
            raise serializers.ValidationError("القسم لا يتبع الشركة النشطة.")
        return value

    def validate_branch(self, value):
        if value and value.company_id != self.context["company_id"]:
            raise serializers.ValidationError("الفرع لا يتبع الشركة النشطة.")
        return value

    def validate_job_title_record(self, value):
        if value and value.company_id != self.context["company_id"]:
            raise serializers.ValidationError("المسمى الوظيفي لا يتبع الشركة النشطة.")
        return value

    def validate_manager(self, value):
        if value and value.company_id != self.context["company_id"]:
            raise serializers.ValidationError("مدير الموظف لا يتبع الشركة النشطة.")
        return value

    @transaction.atomic
    def create(self, validated_data):
        company = self.context["company"]
        actor = self.context["actor"]
        email = validated_data["email"]
        username = validated_data.get("username") or email

        initial_password = token_urlsafe(18)
        user = User.objects.create_user(
            username=username,
            email=email,
            password=initial_password,
            full_name=validated_data["full_name"],
            must_change_password=True,
        )
        employee = Employee.objects.create(
            company=company,
            user=user,
            job_title=validated_data.pop("job_title_record").name if validated_data.get("job_title_record") else "",
            **validated_data,
        )
        CompanyMembership.objects.create(
            user=user,
            company=company,
            role=CompanyMembership.Role.EMPLOYEE,
        )
        AuditEvent.objects.create(
            company=company,
            actor=actor,
            action="employee.account.created",
            object_type="Employee",
            object_id=str(employee.pk),
            ip_address=self.context.get("ip_address"),
        )
        employee.initial_password = initial_password
        return employee


class AccountStatusSerializer(serializers.Serializer):
    is_active = serializers.BooleanField()


class ConversationSerializer(serializers.ModelSerializer):
    unread_count = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = ("id", "subject", "kind", "priority", "status", "department", "created_by",
                  "created_at", "updated_at", "unread_count")
        read_only_fields = ("id", "created_by", "created_at", "updated_at")

    def get_unread_count(self, obj):
        request = self.context.get("request")
        if not request:
            return 0
        return obj.messages.exclude(read_receipts__user=request.user).distinct().count()


class MessageSerializer(serializers.ModelSerializer):
    sender_name = serializers.CharField(source="sender.full_name", read_only=True)

    class Meta:
        model = Message
        fields = ("id", "conversation", "sender", "sender_name", "body", "created_at")
        read_only_fields = ("id", "conversation", "sender", "sender_name", "created_at")


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ("id", "title", "body", "kind", "is_read", "created_at")
        read_only_fields = ("id", "created_at")


class AnnouncementSerializer(serializers.ModelSerializer):
    class Meta:
        model = Announcement
        fields = ("id", "title", "body", "is_important", "published_by", "published_at", "expires_at")
        read_only_fields = ("id", "published_by", "published_at")


class LeaveBalanceSerializer(serializers.ModelSerializer):
    remaining_days = serializers.DecimalField(max_digits=6, decimal_places=2, read_only=True)

    class Meta:
        model = LeaveBalance
        fields = ("id", "leave_type", "year", "entitled_days", "used_days", "adjusted_days", "remaining_days", "updated_at")
        read_only_fields = ("id", "used_days", "updated_at")


class EmployeeDocumentSerializer(serializers.ModelSerializer):
    file_url = serializers.SerializerMethodField()

    class Meta:
        model = EmployeeDocument
        fields = ("id", "employee", "category", "title", "file", "file_url", "original_name",
                  "content_type", "size_bytes", "expires_at", "is_active", "created_at")
        read_only_fields = ("id", "employee", "uploaded_by", "original_name", "content_type",
                            "size_bytes", "is_active", "created_at", "file_url")

    def get_file_url(self, obj):
        request = self.context.get("request")
        if not obj.file:
            return None
        path = f"/api/employee-documents/{obj.pk}/download/"
        return request.build_absolute_uri(path) if request else path


class CompanySettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = Company
        fields = ("id", "name", "legal_name", "is_active", "time_zone", "currency", "work_week_start", "created_at")
        read_only_fields = ("id", "created_at")
