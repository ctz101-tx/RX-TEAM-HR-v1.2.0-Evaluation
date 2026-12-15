from rest_framework.permissions import BasePermission, SAFE_METHODS
from .models import CompanyMembership

# Central role policy. Expand this map as modules are introduced.
ROLE_CAPABILITIES = {
    CompanyMembership.Role.SYSTEM_SUPER_ADMIN: {"company.manage", "users.manage", "employees.read", "employees.write", "org.read", "org.write", "attendance.read", "attendance.write", "leave.read", "leave.write", "payroll.read", "payroll.write", "messages.read", "messages.write", "reports.read", "system.manage"},
    CompanyMembership.Role.OWNER: {"company.manage", "users.manage", "employees.read", "employees.write", "org.read", "org.write", "attendance.read", "attendance.write", "leave.read", "leave.write", "payroll.read", "payroll.write", "messages.read", "messages.write", "reports.read"},
    CompanyMembership.Role.ADMIN: {"company.manage", "users.manage", "employees.read", "employees.write", "org.read", "org.write", "attendance.read", "attendance.write", "leave.read", "leave.write", "payroll.read", "payroll.write", "messages.read", "messages.write", "reports.read"},
    CompanyMembership.Role.HR_MANAGER: {"users.manage", "employees.read", "employees.write", "org.read", "org.write", "attendance.read", "attendance.write", "leave.read", "leave.write", "payroll.read", "payroll.write", "messages.read", "messages.write", "reports.read"},
    CompanyMembership.Role.DEPARTMENT_MANAGER: {"employees.read", "org.read", "attendance.read", "leave.read", "messages.read", "messages.write"},
    CompanyMembership.Role.EMPLOYEE: {"employees.read_self", "attendance.read_self", "leave.read_self", "leave.write", "payroll.read_self", "messages.read", "messages.write"},
}

def active_company_id(request):
    # A client-supplied selector is never proof of access. Membership is rechecked.
    return request.headers.get("X-Company-ID")

def membership_for(request):
    company_id = active_company_id(request)
    if not company_id or not request.user.is_authenticated:
        return None
    return CompanyMembership.objects.filter(
        user=request.user, company_id=company_id, is_active=True, company__is_active=True
    ).select_related("company").first()

def has_capability(request, capability):
    membership = membership_for(request)
    return bool(membership and capability in ROLE_CAPABILITIES.get(membership.role, set()))

class HasActiveCompany(BasePermission):
    def has_permission(self, request, view):
        return membership_for(request) is not None

class CanManageEmployees(BasePermission):
    def has_permission(self, request, view):
        capability = "employees.read" if request.method in SAFE_METHODS else "employees.write"
        return has_capability(request, capability)

class CanManageOrganization(BasePermission):
    def has_permission(self, request, view):
        capability = "org.read" if request.method in SAFE_METHODS else "org.write"
        return has_capability(request, capability)


class CanManageAttendance(BasePermission):
    def has_permission(self, request, view):
        capability = "attendance.read" if request.method in SAFE_METHODS else "attendance.write"
        return has_capability(request, capability)


class CanManageLeave(BasePermission):
    def has_permission(self, request, view):
        capability = "leave.read" if request.method in SAFE_METHODS else "leave.write"
        return has_capability(request, capability)

class CanManagePayroll(BasePermission):
    def has_permission(self, request, view):
        capability = "payroll.read" if request.method in SAFE_METHODS else "payroll.write"
        return has_capability(request, capability)


class CanManageUsers(BasePermission):
    def has_permission(self, request, view):
        return has_capability(request, "users.manage")


class CanManageMessages(BasePermission):
    def has_permission(self, request, view):
        capability = "messages.read" if request.method in SAFE_METHODS else "messages.write"
        return has_capability(request, capability)


class CanManageAnnouncements(BasePermission):
    def has_permission(self, request, view):
        return has_capability(request, "company.manage")
