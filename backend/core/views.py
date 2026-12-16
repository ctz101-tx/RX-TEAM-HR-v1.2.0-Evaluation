from django.db import transaction, connection
from django.db.utils import DatabaseError
from django.utils import timezone
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import FileResponse
from datetime import datetime, timedelta
from decimal import Decimal

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, generics
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from .models import (
    User,
    Company,
    CompanyMembership,
    Employee,
    AuditEvent,
    Branch,
    Department,
    AttendanceRecord,
    WorkShift,
    LeaveRequest,
    PayrollRecord,
    JobTitle,
    Conversation,
    ConversationParticipant,
    Message,
    MessageReadReceipt,
    Notification,
    Announcement,
    LeaveBalance,
    EmployeeDocument,
)
from .serializers import (
    UserSerializer,
    EmployeeSerializer,
    CompanyCreateSerializer,
    OrganizationUnitSerializer,
    BranchSerializer,
    DepartmentSerializer,
    AttendanceRecordSerializer,
    WorkShiftSerializer,
    LeaveRequestSerializer,
    LeaveReviewSerializer,
    PayrollRecordSerializer,
    EmployeeAccountCreateSerializer,
    AccountStatusSerializer,
    JobTitleSerializer,
    ConversationSerializer,
    MessageSerializer,
    NotificationSerializer,
    AnnouncementSerializer,
    LeaveBalanceSerializer,
    EmployeeDocumentSerializer,
    CompanySettingsSerializer,
)
from .permissions import (
    HasActiveCompany,
    CanManageEmployees,
    CanManageOrganization,
    CanManageAttendance,
    CanManageLeave,
    CanManagePayroll,
    membership_for,
    has_capability,
    CanManageUsers,
    CanManageMessages,
    CanManageAnnouncements,
)


class HealthView(APIView):
    """
    Health check for the RX-TEAM HR API.

    Checks the application process and performs a harmless read-only
    query against the configured database. It never exposes connection
    details or exception messages.
    """

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        database_status = "connected"

        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                result = cursor.fetchone()

            if not result or result[0] != 1:
                database_status = "unavailable"

        except DatabaseError:
            database_status = "unavailable"

        if database_status == "connected":
            return Response(
                {
                    "status": "ok",
                    "service": "RX-TEAM HR API",
                    "version": "1.1.0",
                    "checks": {
                        "application": "running",
                        "database": "connected",
                    },
                },
                status=status.HTTP_200_OK,
            )

        return Response(
            {
                "status": "degraded",
                "service": "RX-TEAM HR API",
                "version": "1.1.0",
                "checks": {
                    "application": "running",
                    "database": "unavailable",
                },
            },
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )


class LogoutView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        refresh_token = request.data.get("refresh")
        if not isinstance(refresh_token, str) or not refresh_token:
            return Response(
                {"detail": "A refresh token is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            RefreshToken(refresh_token).blacklist()
        except TokenError:
            return Response(
                {"detail": "The refresh token is invalid or expired."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(status=status.HTTP_205_RESET_CONTENT)


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        membership = membership_for(request)
        return Response({
            "user": UserSerializer(request.user).data,
            "active_company": ({
                "id": membership.company_id,
                "name": membership.company.name,
                "role": membership.role,
            } if membership else None),
            "companies": list(CompanyMembership.objects.filter(
                user=request.user,
                is_active=True,
                company__is_active=True,
            ).values("company_id", "company__name", "role")),
        })


class CompanyListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        memberships = CompanyMembership.objects.filter(
            user=request.user,
            is_active=True,
            company__is_active=True,
        ).select_related("company")

        return Response([{
            "id": m.company_id,
            "name": m.company.name,
            "legal_name": m.company.legal_name,
            "role": m.role,
        } for m in memberships])


class ActiveCompanyView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        company_id = request.data.get("company_id")
        membership = CompanyMembership.objects.filter(
            user=request.user,
            company_id=company_id,
            is_active=True,
            company__is_active=True,
        ).select_related("company").first()

        if not membership:
            return Response(
                {"detail": "لا تملك عضوية نشطة في هذه الشركة."},
                status=status.HTTP_403_FORBIDDEN,
            )

        return Response({
            "active_company": {
                "id": membership.company_id,
                "name": membership.company.name,
                "role": membership.role,
            },
            "company_header": str(membership.company_id),
        })


class EmployeeListCreateView(generics.ListCreateAPIView):
    serializer_class = EmployeeSerializer
    permission_classes = [
        IsAuthenticated,
        HasActiveCompany,
        CanManageEmployees,
    ]

    def get_queryset(self):
        membership = membership_for(self.request)
        queryset = Employee.objects.filter(
            company_id=membership.company_id
        ).select_related("branch", "department")
        search = self.request.query_params.get("search")
        if search:
            queryset = queryset.filter(
                full_name__icontains=search
            ) | queryset.filter(
                employee_number__icontains=search
            ) | queryset.filter(
                email__icontains=search
            )
        department = self.request.query_params.get("department")
        if department:
            queryset = queryset.filter(department_id=department)
        branch = self.request.query_params.get("branch")
        if branch:
            queryset = queryset.filter(branch_id=branch)
        employment_status = self.request.query_params.get("employment_status")
        if employment_status:
            queryset = queryset.filter(employment_status=employment_status)
        return queryset

    def get_serializer_context(self):
        context = super().get_serializer_context()
        membership = membership_for(self.request)
        context["company_id"] = membership.company_id if membership else None
        return context

    @transaction.atomic
    def perform_create(self, serializer):
        membership = membership_for(self.request)
        employee = serializer.save(company_id=membership.company_id)
        AuditEvent.objects.create(
            company=membership.company,
            actor=self.request.user,
            action="employee.created",
            object_type="Employee",
            object_id=str(employee.pk),
            ip_address=self.request.META.get("REMOTE_ADDR"),
        )


class EmployeeDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = EmployeeSerializer
    permission_classes = [
        IsAuthenticated,
        HasActiveCompany,
        CanManageEmployees,
    ]

    def get_queryset(self):
        membership = membership_for(self.request)
        return Employee.objects.filter(company_id=membership.company_id)

    def get_serializer_context(self):
        context = super().get_serializer_context()
        membership = membership_for(self.request)
        context["company_id"] = membership.company_id if membership else None
        return context

    @transaction.atomic
    def perform_update(self, serializer):
        membership = membership_for(self.request)
        employee = serializer.save()
        AuditEvent.objects.create(
            company=membership.company,
            actor=self.request.user,
            action="employee.updated",
            object_type="Employee",
            object_id=str(employee.pk),
            ip_address=self.request.META.get("REMOTE_ADDR"),
        )

    @transaction.atomic
    def perform_destroy(self, instance):
        membership = membership_for(self.request)
        AuditEvent.objects.create(
            company=membership.company,
            actor=self.request.user,
            action="employee.archived",
            object_type="Employee",
            object_id=str(instance.pk),
            ip_address=self.request.META.get("REMOTE_ADDR"),
        )
        instance.is_active = False
        instance.employment_status = "archived"
        instance.save(update_fields=["is_active", "employment_status"])
        if instance.user_id:
            instance.user.is_active = False
            instance.user.is_account_suspended = True
            instance.user.save(update_fields=["is_active", "is_account_suspended"])


class TenantUnitListCreateView(generics.ListCreateAPIView):
    """Base endpoint for tenant-scoped branches and departments."""

    permission_classes = [
        IsAuthenticated,
        HasActiveCompany,
        CanManageOrganization,
    ]
    model = None
    serializer_class = None
    audit_label = ""

    def get_queryset(self):
        membership = membership_for(self.request)
        return self.model.objects.filter(
            company_id=membership.company_id
        ).order_by("name")

    @transaction.atomic
    def perform_create(self, serializer):
        membership = membership_for(self.request)
        obj = serializer.save(company=membership.company)
        AuditEvent.objects.create(
            company=membership.company,
            actor=self.request.user,
            action=f"{self.audit_label}.created",
            object_type=self.model.__name__,
            object_id=str(obj.pk),
            ip_address=self.request.META.get("REMOTE_ADDR"),
        )


class TenantUnitDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [
        IsAuthenticated,
        HasActiveCompany,
        CanManageOrganization,
    ]
    model = None
    serializer_class = None
    audit_label = ""

    def get_queryset(self):
        membership = membership_for(self.request)
        return self.model.objects.filter(company_id=membership.company_id)

    @transaction.atomic
    def perform_update(self, serializer):
        membership = membership_for(self.request)
        obj = serializer.save()
        AuditEvent.objects.create(
            company=membership.company,
            actor=self.request.user,
            action=f"{self.audit_label}.updated",
            object_type=self.model.__name__,
            object_id=str(obj.pk),
            ip_address=self.request.META.get("REMOTE_ADDR"),
        )

    @transaction.atomic
    def perform_destroy(self, instance):
        membership = membership_for(self.request)
        instance.is_active = False
        instance.save(update_fields=["is_active"])
        AuditEvent.objects.create(
            company=membership.company,
            actor=self.request.user,
            action=f"{self.audit_label}.deactivated",
            object_type=self.model.__name__,
            object_id=str(instance.pk),
            ip_address=self.request.META.get("REMOTE_ADDR"),
        )


class BranchListCreateView(TenantUnitListCreateView):
    model, serializer_class, audit_label = Branch, BranchSerializer, "branch"


class BranchDetailView(TenantUnitDetailView):
    model, serializer_class, audit_label = Branch, BranchSerializer, "branch"


class DepartmentListCreateView(TenantUnitListCreateView):
    model, serializer_class, audit_label = Department, DepartmentSerializer, "department"


class DepartmentDetailView(TenantUnitDetailView):
    model, serializer_class, audit_label = Department, DepartmentSerializer, "department"


class CompanyCreateView(generics.CreateAPIView):
    """Create a tenant and make the authenticated creator its owner atomically."""

    serializer_class = CompanyCreateSerializer
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def perform_create(self, serializer):
        company = serializer.save()
        CompanyMembership.objects.create(
            user=self.request.user,
            company=company,
            role=CompanyMembership.Role.OWNER,
        )
        AuditEvent.objects.create(
            company=company,
            actor=self.request.user,
            action="company.created",
            object_type="Company",
            object_id=str(company.pk),
            ip_address=self.request.META.get("REMOTE_ADDR"),
        )


class AttendanceListCreateView(generics.ListCreateAPIView):
    serializer_class = AttendanceRecordSerializer
    permission_classes = [
        IsAuthenticated,
        HasActiveCompany,
        CanManageAttendance,
    ]

    def get_queryset(self):
        membership = membership_for(self.request)
        queryset = AttendanceRecord.objects.filter(
            company_id=membership.company_id
        ).select_related("employee")

        work_date = self.request.query_params.get("date")
        employee_id = self.request.query_params.get("employee")

        if work_date:
            queryset = queryset.filter(work_date=work_date)
        if employee_id:
            queryset = queryset.filter(employee_id=employee_id)

        return queryset

    def get_serializer_context(self):
        context = super().get_serializer_context()
        membership = membership_for(self.request)
        context["company_id"] = membership.company_id if membership else None
        return context

    @transaction.atomic
    def perform_create(self, serializer):
        membership = membership_for(self.request)
        record = serializer.save(company=membership.company)
        AuditEvent.objects.create(
            company=membership.company,
            actor=self.request.user,
            action="attendance.created",
            object_type="AttendanceRecord",
            object_id=str(record.pk),
            ip_address=self.request.META.get("REMOTE_ADDR"),
        )


class AttendanceDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = AttendanceRecordSerializer
    permission_classes = [
        IsAuthenticated,
        HasActiveCompany,
        CanManageAttendance,
    ]

    def get_queryset(self):
        membership = membership_for(self.request)
        return AttendanceRecord.objects.filter(
            company_id=membership.company_id
        ).select_related("employee")

    def get_serializer_context(self):
        context = super().get_serializer_context()
        membership = membership_for(self.request)
        context["company_id"] = membership.company_id if membership else None
        return context

    @transaction.atomic
    def perform_update(self, serializer):
        membership = membership_for(self.request)
        record = serializer.save()
        AuditEvent.objects.create(
            company=membership.company,
            actor=self.request.user,
            action="attendance.updated",
            object_type="AttendanceRecord",
            object_id=str(record.pk),
            ip_address=self.request.META.get("REMOTE_ADDR"),
        )

    @transaction.atomic
    def perform_destroy(self, instance):
        membership = membership_for(self.request)
        AuditEvent.objects.create(
            company=membership.company,
            actor=self.request.user,
            action="attendance.correction_requested",
            object_type="AttendanceRecord",
            object_id=str(instance.pk),
            ip_address=self.request.META.get("REMOTE_ADDR"),
        )
        raise ValidationError({"detail": "لا يسمح بحذف سجلات الحضور؛ استخدم التصحيح أو الاعتماد."})


class TenantScopedListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticated, HasActiveCompany]
    model = None
    serializer_class = None
    capability_permission = None
    audit_label = ""

    def get_permissions(self):
        return (
            [permission() for permission in self.permission_classes]
            + [self.capability_permission()]
        )

    def get_queryset(self):
        membership = membership_for(self.request)
        if not membership:
            return self.model.objects.none()

        queryset = self.model.objects.filter(company_id=membership.company_id)
        if any(field.name == "employee" for field in self.model._meta.fields):
            queryset = queryset.select_related("employee")
        return queryset

    def get_serializer_context(self):
        context = super().get_serializer_context()
        membership = membership_for(self.request)
        context["company_id"] = membership.company_id if membership else None
        return context

    @transaction.atomic
    def perform_create(self, serializer):
        membership = membership_for(self.request)
        obj = serializer.save(company=membership.company)
        AuditEvent.objects.create(
            company=membership.company,
            actor=self.request.user,
            action=f"{self.audit_label}.created",
            object_type=self.model.__name__,
            object_id=str(obj.pk),
            ip_address=self.request.META.get("REMOTE_ADDR"),
        )


class TenantScopedDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [IsAuthenticated, HasActiveCompany]
    model = None
    serializer_class = None
    capability_permission = None
    audit_label = ""

    def get_permissions(self):
        return (
            [permission() for permission in self.permission_classes]
            + [self.capability_permission()]
        )

    def get_queryset(self):
        membership = membership_for(self.request)
        return (
            self.model.objects.filter(company_id=membership.company_id)
            if membership
            else self.model.objects.none()
        )

    def get_serializer_context(self):
        context = super().get_serializer_context()
        membership = membership_for(self.request)
        context["company_id"] = membership.company_id if membership else None
        return context

    @transaction.atomic
    def perform_update(self, serializer):
        membership = membership_for(self.request)
        obj = serializer.save()
        AuditEvent.objects.create(
            company=membership.company,
            actor=self.request.user,
            action=f"{self.audit_label}.updated",
            object_type=self.model.__name__,
            object_id=str(obj.pk),
            ip_address=self.request.META.get("REMOTE_ADDR"),
        )

    @transaction.atomic
    def perform_destroy(self, instance):
        membership = membership_for(self.request)
        if isinstance(instance, WorkShift):
            instance.is_active = False
            instance.save(update_fields=["is_active"])
            action = f"{self.audit_label}.deactivated"
        elif isinstance(instance, PayrollRecord):
            if instance.status != PayrollRecord.Status.DRAFT:
                raise ValidationError({"detail": "لا يمكن حذف مسير رواتب تمت مراجعته أو دفعه."})
            action = f"{self.audit_label}.deleted"
            instance.delete()
        else:
            action = f"{self.audit_label}.deleted"
            instance.delete()
        AuditEvent.objects.create(
            company=membership.company,
            actor=self.request.user,
            action=action,
            object_type=self.model.__name__,
            object_id=str(instance.pk),
            ip_address=self.request.META.get("REMOTE_ADDR"),
        )


class ShiftListCreateView(TenantScopedListCreateView):
    model, serializer_class, capability_permission, audit_label = (
        WorkShift, WorkShiftSerializer, CanManageOrganization, "shift"
    )


class ShiftDetailView(TenantScopedDetailView):
    model, serializer_class, capability_permission, audit_label = (
        WorkShift, WorkShiftSerializer, CanManageOrganization, "shift"
    )


class LeaveListCreateView(TenantScopedListCreateView):
    model, serializer_class, capability_permission, audit_label = (
        LeaveRequest, LeaveRequestSerializer, CanManageLeave, "leave"
    )

    def get_queryset(self):
        queryset = super().get_queryset()
        status_filter = self.request.query_params.get("status")
        return (
            queryset.filter(status=status_filter)
            if status_filter
            else queryset
        )


class LeaveDetailView(TenantScopedDetailView):
    model, serializer_class, capability_permission, audit_label = (
        LeaveRequest, LeaveRequestSerializer, CanManageLeave, "leave"
    )
    http_method_names = ["get", "patch", "head", "options"]


class LeaveReviewView(APIView):
    permission_classes = [
        IsAuthenticated,
        HasActiveCompany,
        CanManageLeave,
    ]

    @transaction.atomic
    def post(self, request, pk):
        membership = membership_for(request)
        leave = LeaveRequest.objects.select_for_update().filter(
            company_id=membership.company_id,
            pk=pk,
        ).first()

        if not leave:
            return Response({"detail": "الطلب غير موجود."}, status=404)

        if leave.status != LeaveRequest.Status.PENDING:
            return Response(
                {"detail": "تمت مراجعة هذا الطلب مسبقاً."},
                status=409,
            )

        serializer = LeaveReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        leave.status = serializer.validated_data["decision"]
        leave.review_note = serializer.validated_data.get("note", "")
        leave.reviewed_by = request.user
        leave.reviewed_at = timezone.now()
        leave.save(update_fields=[
            "status",
            "review_note",
            "reviewed_by",
            "reviewed_at",
        ])
        if leave.status == LeaveRequest.Status.APPROVED:
            balance = LeaveBalance.objects.select_for_update().filter(
                company=membership.company,
                employee=leave.employee,
                leave_type=leave.leave_type,
                year=leave.start_date.year,
            ).first()
            if balance:
                leave_days = Decimal(str((leave.end_date - leave.start_date).days + 1))
                balance.used_days = balance.used_days + leave_days
                balance.save(update_fields=["used_days", "updated_at"])

        AuditEvent.objects.create(
            company=membership.company,
            actor=request.user,
            action=f"leave.{leave.status}",
            object_type="LeaveRequest",
            object_id=str(leave.pk),
            ip_address=request.META.get("REMOTE_ADDR"),
        )

        return Response(LeaveRequestSerializer(leave).data)


class PayrollListCreateView(TenantScopedListCreateView):
    model, serializer_class, capability_permission, audit_label = (
        PayrollRecord, PayrollRecordSerializer, CanManagePayroll, "payroll"
    )

    def get_queryset(self):
        queryset = super().get_queryset()
        period = self.request.query_params.get("period_start")
        return (
            queryset.filter(period_start=period)
            if period
            else queryset
        )


class PayrollDetailView(TenantScopedDetailView):
    model, serializer_class, capability_permission, audit_label = (
        PayrollRecord, PayrollRecordSerializer, CanManagePayroll, "payroll"
    )
    http_method_names = ["get", "patch", "head", "options"]


class PayrollStatusView(APIView):
    permission_classes = [
        IsAuthenticated,
        HasActiveCompany,
        CanManagePayroll,
    ]

    @transaction.atomic
    def post(self, request, pk):
        membership = membership_for(request)
        record = PayrollRecord.objects.select_for_update().filter(
            company_id=membership.company_id,
            pk=pk,
        ).first()

        if not record:
            return Response({"detail": "المسير غير موجود."}, status=404)

        target = request.data.get("status")
        allowed_transitions = {
            "draft": {"approved", "void"},
            "approved": {"paid", "void"},
        }

        if target not in allowed_transitions.get(record.status, set()):
            return Response(
                {"detail": "انتقال حالة مسير الرواتب غير مسموح."},
                status=400,
            )

        record.status = target
        record.save(update_fields=["status", "updated_at"])

        AuditEvent.objects.create(
            company=membership.company,
            actor=request.user,
            action=f"payroll.{target}",
            object_type="PayrollRecord",
            object_id=str(record.pk),
            ip_address=request.META.get("REMOTE_ADDR"),
        )

        return Response(PayrollRecordSerializer(record).data)


class PasswordChangeView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        new_password = request.data.get("new_password")
        old_password = request.data.get("old_password")
        if not new_password:
            return Response({"detail": "كلمة المرور الجديدة مطلوبة."}, status=400)
        if request.user.must_change_password:
            pass
        elif not old_password or not request.user.check_password(old_password):
            return Response({"detail": "كلمة المرور الحالية غير صحيحة."}, status=400)
        try:
            validate_password(new_password, request.user)
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages}, status=400)
        request.user.set_password(new_password)
        request.user.must_change_password = False
        request.user.save(update_fields=["password", "must_change_password"])
        return Response({"detail": "تم تغيير كلمة المرور."})


class EmployeeAccountCreateView(APIView):
    permission_classes = [IsAuthenticated, HasActiveCompany, CanManageUsers]

    @transaction.atomic
    def post(self, request):
        membership = membership_for(request)
        serializer = EmployeeAccountCreateSerializer(
            data=request.data,
            context={
                "company_id": membership.company_id,
                "company": membership.company,
                "actor": request.user,
                "ip_address": request.META.get("REMOTE_ADDR"),
            },
        )
        serializer.is_valid(raise_exception=True)
        employee = serializer.save()
        return Response({
            "employee": EmployeeSerializer(employee, context={"company_id": membership.company_id}).data,
            "initial_password": employee.initial_password,
            "delivery": "one_time",
        }, status=201)


class EmployeeAccountStatusView(APIView):
    permission_classes = [IsAuthenticated, HasActiveCompany, CanManageUsers]

    def post(self, request, pk):
        membership = membership_for(request)
        employee = Employee.objects.select_related("user").filter(company_id=membership.company_id, pk=pk).first()
        if not employee or not employee.user_id:
            return Response({"detail": "الموظف أو حسابه غير موجود."}, status=404)
        serializer = AccountStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        active = serializer.validated_data["is_active"]
        employee.is_active = active
        employee.save(update_fields=["is_active"])
        employee.user.is_active = active
        employee.user.is_account_suspended = not active
        employee.user.save(update_fields=["is_active", "is_account_suspended"])
        AuditEvent.objects.create(
            company=membership.company,
            actor=request.user,
            action="employee.account.status_changed",
            object_type="Employee",
            object_id=str(employee.pk),
            ip_address=request.META.get("REMOTE_ADDR"),
        )
        return Response({"id": employee.pk, "is_active": active})


class JobTitleListCreateView(TenantScopedListCreateView):
    model, serializer_class, capability_permission, audit_label = (
        JobTitle, JobTitleSerializer, CanManageOrganization, "job_title"
    )


class JobTitleDetailView(TenantScopedDetailView):
    model, serializer_class, capability_permission, audit_label = (
        JobTitle, JobTitleSerializer, CanManageOrganization, "job_title"
    )


class AdminDashboardView(APIView):
    permission_classes = [IsAuthenticated, HasActiveCompany]

    def get(self, request):
        membership = membership_for(request)
        if not has_capability(request, "reports.read"):
            return Response({"detail": "لا تملك صلاحية عرض لوحة الإدارة."}, status=403)
        company = membership.company
        today = timezone.localdate()
        pending_leaves = LeaveRequest.objects.filter(company=company, status=LeaveRequest.Status.PENDING).count()
        unread_messages = Message.objects.filter(
            conversation__company=company,
            conversation__participant_links__user=request.user,
        ).exclude(read_receipts__user=request.user).distinct().count()
        return Response({
            "employees": {
                "total": Employee.objects.filter(company=company).count(),
                "active": Employee.objects.filter(company=company, is_active=True).count(),
                "inactive": Employee.objects.filter(company=company, is_active=False).count(),
            },
            "departments": Department.objects.filter(company=company).count(),
            "branches": Branch.objects.filter(company=company).count(),
            "attendance": {
                "today_present": AttendanceRecord.objects.filter(company=company, work_date=today, status=AttendanceRecord.Status.PRESENT).count(),
                "today_late": AttendanceRecord.objects.filter(company=company, work_date=today, status=AttendanceRecord.Status.LATE).count(),
            },
            "pending_leave_requests": pending_leaves,
            "payroll": {
                "draft": PayrollRecord.objects.filter(company=company, status=PayrollRecord.Status.DRAFT).count(),
                "approved": PayrollRecord.objects.filter(company=company, status=PayrollRecord.Status.APPROVED).count(),
                "paid": PayrollRecord.objects.filter(company=company, status=PayrollRecord.Status.PAID).count(),
            },
            "unread_messages": unread_messages,
            "open_support_requests": Conversation.objects.filter(company=company, kind=Conversation.Kind.SUPPORT, status__in=["open","pending"]).count(),
            "recent_activity": [
                {
                    "action": item.action,
                    "object_type": item.object_type,
                    "object_id": item.object_id,
                    "created_at": item.created_at,
                }
                for item in AuditEvent.objects.filter(company=company).select_related("actor")[:10]
            ],
        })


class EmployeePortalView(APIView):
    permission_classes = [IsAuthenticated, HasActiveCompany]

    def get(self, request):
        membership = membership_for(request)
        employee = Employee.objects.filter(company_id=membership.company_id, user=request.user).first()
        if not employee:
            return Response({"detail": "لا يوجد ملف موظف مرتبط بهذا الحساب."}, status=404)
        today = timezone.localdate()
        return Response({
            "profile": EmployeeSerializer(employee, context={"company_id": membership.company_id}).data,
            "attendance": {
                "month_present": AttendanceRecord.objects.filter(
                    company=membership.company,
                    employee=employee,
                    work_date__year=today.year,
                    work_date__month=today.month,
                    status__in=[AttendanceRecord.Status.PRESENT, AttendanceRecord.Status.LATE],
                ).count(),
                "month_late": AttendanceRecord.objects.filter(company=membership.company, employee=employee, work_date__year=today.year, work_date__month=today.month, status=AttendanceRecord.Status.LATE).count(),
            },
            "pending_leaves": LeaveRequest.objects.filter(company=membership.company, employee=employee, status=LeaveRequest.Status.PENDING).count(),
            "leave_balances": LeaveBalanceSerializer(
                LeaveBalance.objects.filter(company=membership.company, employee=employee, year=today.year),
                many=True,
            ).data,
            "announcements": AnnouncementSerializer(
                Announcement.objects.filter(company=membership.company),
                many=True,
            ).data[:5],
            "unread_notifications": Notification.objects.filter(company=membership.company, user=request.user, is_read=False).count(),
        })


class EmployeeSelfRecordsView(APIView):
    permission_classes = [IsAuthenticated, HasActiveCompany]

    def get(self, request):
        membership = membership_for(request)
        employee = Employee.objects.filter(company_id=membership.company_id, user=request.user).first()
        if not employee:
            return Response({"detail": "لا يوجد ملف موظف مرتبط بهذا الحساب."}, status=404)
        resource = request.query_params.get("resource", "profile")
        if resource == "attendance":
            data = AttendanceRecordSerializer(
                AttendanceRecord.objects.filter(company=membership.company, employee=employee).select_related("employee"),
                many=True,
            ).data
        elif resource == "leaves":
            data = LeaveRequestSerializer(
                LeaveRequest.objects.filter(company=membership.company, employee=employee),
                many=True,
            ).data
        elif resource == "payroll":
            data = PayrollRecordSerializer(
                PayrollRecord.objects.filter(company=membership.company, employee=employee),
                many=True,
            ).data
        else:
            data = EmployeeSerializer(employee, context={"company_id": membership.company_id}).data
        return Response(data)


class EmployeeClockView(APIView):
    permission_classes = [IsAuthenticated, HasActiveCompany]

    @transaction.atomic
    def post(self, request):
        membership = membership_for(request)
        employee = Employee.objects.select_related("shift").select_for_update().filter(
            company_id=membership.company_id,
            user=request.user,
            is_active=True,
        ).first()
        if not employee:
            return Response({"detail": "لا يوجد ملف موظف نشط مرتبط بهذا الحساب."}, status=404)

        action = str(request.data.get("action", "")).lower()
        if action not in {"clock_in", "clock_out"}:
            return Response({"detail": "الإجراء يجب أن يكون clock_in أو clock_out."}, status=400)

        now = timezone.now()
        today = timezone.localdate()
        record = AttendanceRecord.objects.select_for_update().filter(
            company=membership.company,
            employee=employee,
            work_date=today,
        ).first()

        if action == "clock_in":
            if record and record.check_in:
                return Response({"detail": "تم تسجيل الحضور لهذا اليوم بالفعل."}, status=409)
            status_value = AttendanceRecord.Status.PRESENT
            if employee.shift_id:
                local_now = timezone.localtime(now)
                scheduled = datetime.combine(today, employee.shift.start_time)
                if timezone.is_aware(local_now):
                    scheduled = timezone.make_aware(scheduled, timezone.get_current_timezone())
                grace_end = scheduled + timedelta(minutes=employee.shift.grace_minutes)
                if local_now > grace_end:
                    status_value = AttendanceRecord.Status.LATE
            record = record or AttendanceRecord(company=membership.company, employee=employee, work_date=today)
            record.check_in = now
            record.status = status_value
            record.source = AttendanceRecord.Source.QR
            record.save()
            AuditEvent.objects.create(
                company=membership.company,
                actor=request.user,
                action="attendance.clock_in",
                object_type="AttendanceRecord",
                object_id=str(record.pk),
                ip_address=request.META.get("REMOTE_ADDR"),
            )
        else:
            if not record or not record.check_in:
                return Response({"detail": "يجب تسجيل الحضور أولاً."}, status=409)
            if record.check_out:
                return Response({"detail": "تم تسجيل الانصراف لهذا اليوم بالفعل."}, status=409)
            record.check_out = now
            record.save(update_fields=["check_out", "updated_at"])
            AuditEvent.objects.create(
                company=membership.company,
                actor=request.user,
                action="attendance.clock_out",
                object_type="AttendanceRecord",
                object_id=str(record.pk),
                ip_address=request.META.get("REMOTE_ADDR"),
            )

        return Response(AttendanceRecordSerializer(record, context={"company_id": membership.company_id}).data)


class EmployeeLeaveBalanceView(APIView):
    permission_classes = [IsAuthenticated, HasActiveCompany]

    def get(self, request):
        membership = membership_for(request)
        employee = Employee.objects.filter(company_id=membership.company_id, user=request.user, is_active=True).first()
        if not employee:
            return Response({"detail": "لا يوجد ملف موظف نشط مرتبط بهذا الحساب."}, status=404)
        balances = LeaveBalance.objects.filter(company=membership.company, employee=employee, year=timezone.localdate().year)
        return Response(LeaveBalanceSerializer(balances, many=True).data)


class EmployeeLeaveCreateView(APIView):
    permission_classes = [IsAuthenticated, HasActiveCompany]

    @transaction.atomic
    def post(self, request):
        membership = membership_for(request)
        employee = Employee.objects.filter(company_id=membership.company_id, user=request.user).first()
        if not employee:
            return Response({"detail": "لا يوجد ملف موظف مرتبط بهذا الحساب."}, status=404)
        payload = dict(request.data)
        payload["employee"] = employee.pk
        serializer = LeaveRequestSerializer(
            data=payload,
            context={"company_id": membership.company_id},
        )
        serializer.is_valid(raise_exception=True)
        leave = serializer.save(company=membership.company)
        Notification.objects.create(
            company=membership.company,
            user=request.user,
            title="تم استلام طلب الإجازة",
            body="تم إرسال طلب الإجازة للمراجعة.",
            kind="leave",
        )
        return Response(LeaveRequestSerializer(leave).data, status=201)


class ConversationListCreateView(APIView):
    permission_classes = [IsAuthenticated, HasActiveCompany, CanManageMessages]

    def get(self, request):
        membership = membership_for(request)
        conversations = Conversation.objects.filter(
            company=membership.company,
            participant_links__user=request.user,
        ).distinct().prefetch_related("messages")
        return Response(ConversationSerializer(conversations, many=True, context={"request": request}).data)

    @transaction.atomic
    def post(self, request):
        membership = membership_for(request)
        kind = request.data.get("kind", "direct")
        subject = (request.data.get("subject") or "").strip()
        if not subject:
            return Response({"detail": "الموضوع مطلوب."}, status=400)
        department = None
        department_id = request.data.get("department_id")
        if department_id:
            department = Department.objects.filter(company=membership.company, pk=department_id).first()
            if not department:
                return Response({"detail": "القسم غير موجود."}, status=404)
        conversation = Conversation.objects.create(
            company=membership.company,
            subject=subject,
            kind=kind if kind in Conversation.Kind.values else Conversation.Kind.DIRECT,
            priority=request.data.get("priority", "normal"),
            status=Conversation.Status.OPEN,
            department=department,
            created_by=request.user,
        )
        ConversationParticipant.objects.create(conversation=conversation, user=request.user)

        recipient_ids = request.data.get("recipient_user_ids", [])
        if department_id:
            recipient_ids = list(Employee.objects.filter(company=membership.company, department=department, user__isnull=False).values_list("user_id", flat=True))
        elif request.data.get("company_wide"):
            recipient_ids = list(Employee.objects.filter(company=membership.company, user__isnull=False).values_list("user_id", flat=True))
        else:
            recipient_ids = [int(value) for value in recipient_ids if str(value).isdigit()]

        valid_ids = set(User.objects.filter(pk__in=recipient_ids).values_list("pk", flat=True))
        membership_ids = set(CompanyMembership.objects.filter(company=membership.company, user_id__in=valid_ids, is_active=True).values_list("user_id", flat=True))
        for user_id in membership_ids:
            if user_id != request.user.pk:
                ConversationParticipant.objects.get_or_create(conversation=conversation, user_id=user_id)
                Notification.objects.create(
                    company=membership.company,
                    user_id=user_id,
                    title="رسالة داخلية جديدة",
                    body=subject,
                    kind="message",
                )
        body = (request.data.get("body") or "").strip()
        if body:
            Message.objects.create(conversation=conversation, sender=request.user, body=body)
        return Response(ConversationSerializer(conversation, context={"request": request}).data, status=201)


class ConversationDetailView(APIView):
    permission_classes = [IsAuthenticated, HasActiveCompany, CanManageMessages]

    def get_conversation(self, request, pk):
        membership = membership_for(request)
        return Conversation.objects.filter(
            company=membership.company,
            pk=pk,
            participant_links__user=request.user,
        ).distinct().first()

    def get(self, request, pk):
        conversation = self.get_conversation(request, pk)
        if not conversation:
            return Response({"detail": "المحادثة غير موجودة."}, status=404)
        messages = list(conversation.messages.select_related("sender").prefetch_related("attachments"))
        for message in messages:
            MessageReadReceipt.objects.get_or_create(message=message, user=request.user)
        return Response({
            "conversation": ConversationSerializer(conversation, context={"request": request}).data,
            "messages": MessageSerializer(messages, many=True).data,
        })

    @transaction.atomic
    def post(self, request, pk):
        conversation = self.get_conversation(request, pk)
        if not conversation:
            return Response({"detail": "المحادثة غير موجودة."}, status=404)
        participant = ConversationParticipant.objects.filter(
            conversation=conversation,
            user=request.user,
            can_reply=True,
        ).first()
        if not participant:
            return Response({"detail": "ليست لديك صلاحية الرد في هذه المحادثة."}, status=403)
        body = (request.data.get("body") or "").strip()
        if not body:
            return Response({"detail": "نص الرسالة مطلوب."}, status=400)
        message = Message.objects.create(conversation=conversation, sender=request.user, body=body)
        for participant in conversation.participants.exclude(pk=request.user.pk):
            Notification.objects.create(
                company=conversation.company,
                user=participant,
                title="رد جديد في المحادثة",
                body=conversation.subject,
                kind="message",
            )
        conversation.save(update_fields=["updated_at"])
        return Response(MessageSerializer(message).data, status=201)

    def patch(self, request, pk):
        conversation = self.get_conversation(request, pk)
        if not conversation:
            return Response({"detail": "المحادثة غير موجودة."}, status=404)
        membership = membership_for(request)
        if membership.role not in {
            CompanyMembership.Role.OWNER,
            CompanyMembership.Role.ADMIN,
            CompanyMembership.Role.HR_MANAGER,
        }:
            return Response({"detail": "ليست لديك صلاحية تغيير حالة المحادثة."}, status=403)
        status_value = request.data.get("status")
        if status_value in Conversation.Status.values:
            conversation.status = status_value
            conversation.save(update_fields=["status", "updated_at"])
        return Response(ConversationSerializer(conversation, context={"request": request}).data)


class NotificationListView(APIView):
    permission_classes = [IsAuthenticated, HasActiveCompany]

    def get(self, request):
        membership = membership_for(request)
        notifications = Notification.objects.filter(company=membership.company, user=request.user)
        unread_only = request.query_params.get("unread") == "1"
        if unread_only:
            notifications = notifications.filter(is_read=False)
        return Response(NotificationSerializer(notifications, many=True).data)

    def post(self, request):
        membership = membership_for(request)
        Notification.objects.filter(company=membership.company, user=request.user).update(is_read=True)
        return Response({"detail": "تم تعليم الإشعارات كمقروءة."})


class NotificationDetailView(APIView):
    permission_classes = [IsAuthenticated, HasActiveCompany]

    def patch(self, request, pk):
        membership = membership_for(request)
        notification = Notification.objects.filter(company=membership.company, user=request.user, pk=pk).first()
        if not notification:
            return Response({"detail": "الإشعار غير موجود."}, status=404)
        notification.is_read = True
        notification.save(update_fields=["is_read"])
        return Response(NotificationSerializer(notification).data)


class CompanySettingsView(APIView):
    permission_classes = [IsAuthenticated, HasActiveCompany]

    def get(self, request):
        membership = membership_for(request)
        if not has_capability(request, "company.manage"):
            return Response({"detail": "لا تملك صلاحية عرض إعدادات الشركة."}, status=403)
        return Response(CompanySettingsSerializer(membership.company).data)

    def patch(self, request):
        membership = membership_for(request)
        if not has_capability(request, "company.manage"):
            return Response({"detail": "لا تملك صلاحية تعديل إعدادات الشركة."}, status=403)
        allowed_fields = {"name", "legal_name", "time_zone", "currency", "work_week_start"}
        serializer = CompanySettingsSerializer(
            membership.company,
            data={key: value for key, value in request.data.items() if key in allowed_fields},
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        company = serializer.save()
        AuditEvent.objects.create(
            company=company,
            actor=request.user,
            action="company.settings.updated",
            object_type="Company",
            object_id=str(company.pk),
            ip_address=request.META.get("REMOTE_ADDR"),
        )
        return Response(CompanySettingsSerializer(company).data)


class EmployeeDocumentView(APIView):
    permission_classes = [IsAuthenticated, HasActiveCompany]
    MAX_SIZE = 10 * 1024 * 1024
    ALLOWED_TYPES = {
        "application/pdf",
        "image/jpeg",
        "image/png",
        "application/msword",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    }

    def get(self, request):
        membership = membership_for(request)
        queryset = EmployeeDocument.objects.filter(company=membership.company, is_active=True)
        if has_capability(request, "employees.read"):
            employee_id = request.query_params.get("employee")
            if employee_id:
                queryset = queryset.filter(employee_id=employee_id)
        else:
            employee = Employee.objects.filter(company=membership.company, user=request.user).first()
            if not employee:
                return Response({"detail": "لا يوجد ملف موظف مرتبط بهذا الحساب."}, status=404)
            queryset = queryset.filter(employee=employee)
        return Response(EmployeeDocumentSerializer(queryset.select_related("employee"), many=True, context={"request": request}).data)

    @transaction.atomic
    def post(self, request):
        membership = membership_for(request)
        if not has_capability(request, "employees.write"):
            return Response({"detail": "لا تملك صلاحية رفع مستندات الموظفين."}, status=403)
        employee_id = request.data.get("employee")
        employee = Employee.objects.filter(company=membership.company, pk=employee_id).first()
        uploaded = request.FILES.get("file")
        if not employee:
            return Response({"detail": "الموظف غير موجود."}, status=404)
        if not uploaded:
            return Response({"detail": "الملف مطلوب."}, status=400)
        if uploaded.size > self.MAX_SIZE:
            return Response({"detail": "حجم الملف يتجاوز الحد المسموح 10 ميجابايت."}, status=400)
        content_type = getattr(uploaded, "content_type", "") or ""
        if content_type not in self.ALLOWED_TYPES:
            return Response({"detail": "نوع الملف غير مسموح."}, status=400)
        title = str(request.data.get("title", "")).strip()
        if not title:
            return Response({"detail": "عنوان المستند مطلوب."}, status=400)
        document = EmployeeDocument.objects.create(
            company=membership.company,
            employee=employee,
            uploaded_by=request.user,
            category=request.data.get("category", EmployeeDocument.Category.OTHER),
            title=title,
            file=uploaded,
            original_name=uploaded.name,
            content_type=content_type,
            size_bytes=uploaded.size,
        )
        AuditEvent.objects.create(
            company=membership.company,
            actor=request.user,
            action="employee_document.uploaded",
            object_type="EmployeeDocument",
            object_id=str(document.pk),
            ip_address=request.META.get("REMOTE_ADDR"),
        )
        return Response(EmployeeDocumentSerializer(document, context={"request": request}).data, status=201)


class EmployeeDocumentDownloadView(APIView):
    permission_classes = [IsAuthenticated, HasActiveCompany]

    def get(self, request, pk):
        membership = membership_for(request)
        document = EmployeeDocument.objects.select_related("employee").filter(
            company=membership.company,
            pk=pk,
            is_active=True,
        ).first()
        if not document:
            return Response({"detail": "المستند غير موجود."}, status=404)
        if not has_capability(request, "employees.read"):
            employee = Employee.objects.filter(company=membership.company, user=request.user).first()
            if not employee or document.employee_id != employee.pk:
                return Response({"detail": "لا تملك صلاحية الوصول إلى هذا المستند."}, status=403)
        return FileResponse(
            document.file.open("rb"),
            as_attachment=True,
            filename=document.original_name,
            content_type=document.content_type or "application/octet-stream",
        )


class AnnouncementListCreateView(TenantScopedListCreateView):
    model, serializer_class, capability_permission, audit_label = (
        Announcement, AnnouncementSerializer, CanManageAnnouncements, "announcement"
    )


class AnnouncementDetailView(TenantScopedDetailView):
    model, serializer_class, capability_permission, audit_label = (
        Announcement, AnnouncementSerializer, CanManageAnnouncements, "announcement"
    )
