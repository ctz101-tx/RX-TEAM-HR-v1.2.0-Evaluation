from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import User, Company, CompanyMembership, Branch, Department, Employee, AuditEvent, AttendanceRecord, WorkShift, LeaveRequest, PayrollRecord

admin.site.site_header = "RX-TEAM HR | إدارة النظام"
admin.site.site_title = "RX-TEAM HR Admin"
admin.site.index_title = "مركز إدارة الموارد البشرية"

@admin.register(User)
class UserAdmin(BaseUserAdmin):
    ordering = ("username",)
    list_display = ("username", "email", "full_name", "is_staff", "is_active")
    fieldsets = ((None, {"fields": ("username", "password")}),
                 ("Personal info", {"fields": ("email", "full_name", "first_name", "last_name")}),
                 ("Permissions", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
                 ("Important dates", {"fields": ("last_login", "date_joined")}))
    add_fieldsets = ((None, {"classes": ("wide",), "fields": ("username", "password1", "password2")}),)
    search_fields = ("username", "email", "full_name")
    filter_horizontal = ("groups", "user_permissions")

@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ("name", "legal_name", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("name", "legal_name")

@admin.register(CompanyMembership)
class MembershipAdmin(admin.ModelAdmin):
    list_display = ("user", "company", "role", "is_active", "created_at")
    list_filter = ("role", "is_active", "company")
    search_fields = ("user__username", "company__name")

@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = ("employee_number", "full_name", "company", "department", "is_active")
    list_filter = ("company", "is_active", "department")
    search_fields = ("employee_number", "full_name", "email", "phone")

@admin.register(AttendanceRecord)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ("employee", "company", "work_date", "check_in", "check_out", "status")
    list_filter = ("company", "status", "work_date")
    search_fields = ("employee__full_name", "employee__employee_number")

@admin.register(WorkShift)
class WorkShiftAdmin(admin.ModelAdmin):
    list_display = ("name", "company", "start_time", "end_time", "is_active")
    list_filter = ("company", "is_active")

@admin.register(LeaveRequest)
class LeaveRequestAdmin(admin.ModelAdmin):
    list_display = ("employee", "company", "leave_type", "start_date", "end_date", "status")
    list_filter = ("company", "status", "leave_type")
    search_fields = ("employee__full_name", "employee__employee_number")

@admin.register(PayrollRecord)
class PayrollRecordAdmin(admin.ModelAdmin):
    list_display = ("employee", "company", "period_start", "period_end", "net_salary", "currency", "status")
    list_filter = ("company", "status", "currency")
    search_fields = ("employee__full_name", "employee__employee_number")

@admin.register(AuditEvent)
class AuditEventAdmin(admin.ModelAdmin):
    list_display = ("created_at", "company", "actor", "action", "object_type", "object_id", "ip_address")
    list_filter = ("company", "action", "created_at")
    search_fields = ("actor__username", "action", "object_type", "object_id")
    readonly_fields = tuple(field.name for field in AuditEvent._meta.fields)

admin.site.register([Branch, Department])
