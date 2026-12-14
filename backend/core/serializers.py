from rest_framework import serializers
from .models import User, Company, CompanyMembership, Employee, Branch, Department, AttendanceRecord, WorkShift, LeaveRequest, PayrollRecord

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "username", "email", "full_name")

class CompanySerializer(serializers.ModelSerializer):
    role = serializers.CharField(source="membership_role", read_only=True)
    class Meta:
        model = Company
        fields = ("id", "name", "legal_name", "role")

class EmployeeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Employee
        fields = ("id", "employee_number", "full_name", "email", "phone", "job_title",
                  "hire_date", "branch", "department", "shift", "is_active", "created_at")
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
