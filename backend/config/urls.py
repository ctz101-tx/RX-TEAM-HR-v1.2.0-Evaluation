from django.contrib import admin
from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from core.views import (
    LogoutView,
    HealthView, MeView, CompanyListView, CompanyCreateView, ActiveCompanyView,
    EmployeeListCreateView, EmployeeDetailView, BranchListCreateView, BranchDetailView,
    DepartmentListCreateView, DepartmentDetailView, AttendanceListCreateView, AttendanceDetailView, ShiftListCreateView, ShiftDetailView, LeaveListCreateView, LeaveDetailView, LeaveReviewView, PayrollListCreateView, PayrollDetailView, PayrollStatusView,
)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", HealthView.as_view(), name="health"),
    path("api/auth/token/", TokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("api/auth/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("api/auth/token/logout/", LogoutView.as_view(), name="token_logout"),
    path("api/auth/active-company/", ActiveCompanyView.as_view(), name="active_company"),
    path("api/me/", MeView.as_view(), name="me"),
    path("api/companies/", CompanyListView.as_view(), name="companies"),
    path("api/companies/create/", CompanyCreateView.as_view(), name="company_create"),
    path("api/branches/", BranchListCreateView.as_view(), name="branches"),
    path("api/branches/<int:pk>/", BranchDetailView.as_view(), name="branch_detail"),
    path("api/departments/", DepartmentListCreateView.as_view(), name="departments"),
    path("api/departments/<int:pk>/", DepartmentDetailView.as_view(), name="department_detail"),
    path("api/shifts/", ShiftListCreateView.as_view(), name="shifts"),
    path("api/shifts/<int:pk>/", ShiftDetailView.as_view(), name="shift_detail"),
    path("api/leaves/", LeaveListCreateView.as_view(), name="leaves"),
    path("api/leaves/<int:pk>/", LeaveDetailView.as_view(), name="leave_detail"),
    path("api/leaves/<int:pk>/review/", LeaveReviewView.as_view(), name="leave_review"),
    path("api/payroll/", PayrollListCreateView.as_view(), name="payroll"),
    path("api/payroll/<int:pk>/", PayrollDetailView.as_view(), name="payroll_detail"),
    path("api/payroll/<int:pk>/status/", PayrollStatusView.as_view(), name="payroll_status"),
    path("api/attendance/", AttendanceListCreateView.as_view(), name="attendance"),
    path("api/attendance/<int:pk>/", AttendanceDetailView.as_view(), name="attendance_detail"),
    path("api/employees/", EmployeeListCreateView.as_view(), name="employees"),
    path("api/employees/<int:pk>/", EmployeeDetailView.as_view(), name="employee_detail"),
]
