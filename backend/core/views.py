from django.db import transaction, connection
from django.db.utils import DatabaseError
from django.utils import timezone

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, generics
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from .models import (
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
)
from .permissions import (
    HasActiveCompany,
    CanManageEmployees,
    CanManageOrganization,
    CanManageAttendance,
    CanManageLeave,
    CanManagePayroll,
    membership_for,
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
        return Employee.objects.filter(
            company_id=membership.company_id
        ).select_related("branch", "department")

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
            action="employee.deleted",
            object_type="Employee",
            object_id=str(instance.pk),
            ip_address=self.request.META.get("REMOTE_ADDR"),
        )
        instance.delete()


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
            action="attendance.deleted",
            object_type="AttendanceRecord",
            object_id=str(instance.pk),
            ip_address=self.request.META.get("REMOTE_ADDR"),
        )
        instance.delete()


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
        AuditEvent.objects.create(
            company=membership.company,
            actor=self.request.user,
            action=f"{self.audit_label}.deleted",
            object_type=self.model.__name__,
            object_id=str(instance.pk),
            ip_address=self.request.META.get("REMOTE_ADDR"),
        )
        instance.delete()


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
