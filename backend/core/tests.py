from django.test import TestCase, override_settings
from django.urls import reverse
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from decimal import Decimal
from rest_framework.test import APIClient
from .models import (
    User, Company, CompanyMembership, Employee, Branch, Department,
    AttendanceRecord, WorkShift, LeaveRequest, PayrollRecord,
    Conversation, ConversationParticipant,
    LeaveBalance, EmployeeDocument,
)

class TenantIsolationTests(TestCase):
    def setUp(self):
        self.user_a = User.objects.create_user("a@example.com", "StrongPass!234", full_name="User A")
        self.user_b = User.objects.create_user("b@example.com", "StrongPass!234", full_name="User B")
        self.company_a = Company.objects.create(name="Company A")
        self.company_b = Company.objects.create(name="Company B")
        CompanyMembership.objects.create(user=self.user_a, company=self.company_a, role="owner")
        CompanyMembership.objects.create(user=self.user_b, company=self.company_b, role="owner")
        Employee.objects.create(company=self.company_b, employee_number="B-1", full_name="Private Employee")
        self.client = APIClient()
    def test_user_cannot_select_unrelated_company(self):
        self.client.force_authenticate(self.user_a)
        response = self.client.post("/api/auth/active-company/", {"company_id": self.company_b.id}, format="json")
        self.assertEqual(response.status_code, 403)
    def test_employee_api_requires_active_company(self):
        self.client.force_authenticate(self.user_a)
        response = self.client.get("/api/employees/")
        self.assertEqual(response.status_code, 403)
    def test_employee_queryset_is_company_scoped(self):
        self.client.force_authenticate(self.user_a)
        self.client.post("/api/auth/active-company/", {"company_id": self.company_a.id}, format="json")
        response = self.client.get("/api/employees/", HTTP_X_COMPANY_ID=str(self.company_a.id))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, [])


class OrganizationTenantTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("owner@example.com", "StrongPass!234", full_name="Owner")
        self.staff = User.objects.create_user("staff@example.com", "StrongPass!234", full_name="Staff")
        self.a = Company.objects.create(name="Tenant A")
        self.b = Company.objects.create(name="Tenant B")
        CompanyMembership.objects.create(user=self.owner, company=self.a, role="owner")
        CompanyMembership.objects.create(user=self.staff, company=self.a, role="employee")
        Branch.objects.create(company=self.b, name="Secret Branch", code="SECRET")
        self.client = APIClient()

    def test_branch_list_is_tenant_scoped(self):
        self.client.force_authenticate(self.owner)
        response = self.client.get("/api/branches/", HTTP_X_COMPANY_ID=str(self.a.id))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, [])

    def test_employee_role_cannot_create_department(self):
        self.client.force_authenticate(self.staff)
        response = self.client.post("/api/departments/", {"name": "Finance", "code": "FIN"},
                                    format="json", HTTP_X_COMPANY_ID=str(self.a.id))
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Department.objects.filter(company=self.a).exists())

    def test_owner_can_create_branch(self):
        self.client.force_authenticate(self.owner)
        response = self.client.post("/api/branches/", {"name": "Main", "code": "MAIN"},
                                    format="json", HTTP_X_COMPANY_ID=str(self.a.id))
        self.assertEqual(response.status_code, 201)
        self.assertTrue(Branch.objects.filter(company=self.a, code="MAIN").exists())

class OrganizationStructureTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("owner@example.com", "StrongPass!234", full_name="Owner")
        self.other = User.objects.create_user("other@example.com", "StrongPass!234", full_name="Other")
        self.company = Company.objects.create(name="Tenant One")
        self.other_company = Company.objects.create(name="Tenant Two")
        CompanyMembership.objects.create(user=self.owner, company=self.company, role="owner")
        CompanyMembership.objects.create(user=self.other, company=self.other_company, role="owner")
        self.client = APIClient()
        self.client.force_authenticate(self.owner)
        self.headers = {"HTTP_X_COMPANY_ID": str(self.company.pk)}

    def test_company_creation_grants_creator_owner_membership(self):
        response = self.client.post("/api/companies/create/", {"name": "New Co"}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertTrue(CompanyMembership.objects.filter(
            user=self.owner, company_id=response.data["id"], role="owner", is_active=True
        ).exists())

    def test_owner_can_create_branch_and_list_is_tenant_scoped(self):
        response = self.client.post("/api/branches/", {"name": "Main", "code": "HQ"},
                                    format="json", **self.headers)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["name"], "Main")
        self.assertEqual(response.data["id"], Branch.objects.get(company=self.company).pk)

    def test_user_cannot_access_other_tenant_branch(self):
        foreign = Branch.objects.create(company=self.other_company, name="Secret Branch", code="S")
        response = self.client.get(f"/api/branches/{foreign.pk}/", **self.headers)
        self.assertEqual(response.status_code, 404)

    def test_employee_role_cannot_create_department(self):
        CompanyMembership.objects.filter(user=self.owner, company=self.company).update(role="employee")
        response = self.client.post("/api/departments/", {"name": "Finance"},
                                    format="json", **self.headers)
        self.assertEqual(response.status_code, 403)


class AttendanceModuleTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("attendance-owner@example.com", "StrongPass!234", full_name="Owner")
        self.company = Company.objects.create(name="Attendance Tenant")
        CompanyMembership.objects.create(user=self.owner, company=self.company, role="owner")
        self.employee = Employee.objects.create(company=self.company, employee_number="E-001", full_name="Test Employee")
        self.other_company = Company.objects.create(name="Other Tenant")
        self.foreign_employee = Employee.objects.create(company=self.other_company, employee_number="X-1", full_name="Foreign")
        self.client = APIClient()
        self.client.force_authenticate(self.owner)
        self.headers = {"HTTP_X_COMPANY_ID": str(self.company.pk)}

    def test_owner_can_create_attendance(self):
        response = self.client.post("/api/attendance/", {
            "employee": self.employee.pk, "work_date": "2026-12-12",
            "check_in": "2026-12-12T08:00:00Z", "check_out": "2026-12-12T16:00:00Z"
        }, format="json", **self.headers)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(AttendanceRecord.objects.filter(company=self.company).count(), 1)

    def test_cannot_record_foreign_employee(self):
        response = self.client.post("/api/attendance/", {
            "employee": self.foreign_employee.pk, "work_date": "2026-12-12"
        }, format="json", **self.headers)
        self.assertEqual(response.status_code, 400)

    def test_checkout_must_be_after_checkin(self):
        response = self.client.post("/api/attendance/", {
            "employee": self.employee.pk, "work_date": "2026-12-12",
            "check_in": "2026-12-12T16:00:00Z", "check_out": "2026-12-12T08:00:00Z"
        }, format="json", **self.headers)
        self.assertEqual(response.status_code, 400)

    def test_employee_role_cannot_write_attendance(self):
        CompanyMembership.objects.filter(user=self.owner, company=self.company).update(role="employee")
        response = self.client.post("/api/attendance/", {
            "employee": self.employee.pk, "work_date": "2026-12-12"
        }, format="json", **self.headers)
        self.assertEqual(response.status_code, 403)

    def test_attendance_record_cannot_be_hard_deleted(self):
        record = AttendanceRecord.objects.create(
            company=self.company,
            employee=self.employee,
            work_date="2026-12-12",
        )
        response = self.client.delete(
            f"/api/attendance/{record.pk}/",
            **self.headers,
        )
        self.assertEqual(response.status_code, 400)
        self.assertTrue(AttendanceRecord.objects.filter(pk=record.pk).exists())


class HRWorkflowTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("workflow-owner", "StrongPass!234", full_name="Owner")
        self.company = Company.objects.create(name="Workflow Company")
        CompanyMembership.objects.create(user=self.owner, company=self.company, role="owner")
        self.employee = Employee.objects.create(company=self.company, employee_number="W-001", full_name="Worker")
        self.client = APIClient(); self.client.force_authenticate(self.owner)
        self.headers = {"HTTP_X_COMPANY_ID": str(self.company.pk)}

    def test_shift_is_company_scoped_and_created(self):
        response = self.client.post("/api/shifts/", {"name":"Morning", "start_time":"08:00", "end_time":"16:00", "grace_minutes":10}, format="json", **self.headers)
        self.assertEqual(response.status_code, 201)
        self.assertTrue(WorkShift.objects.filter(company=self.company, name="Morning").exists())

    def test_leave_requires_valid_date_range_and_can_be_reviewed(self):
        response = self.client.post("/api/leaves/", {"employee":self.employee.pk, "leave_type":"annual", "start_date":"2026-12-20", "end_date":"2026-12-22"}, format="json", **self.headers)
        self.assertEqual(response.status_code, 201)
        leave_id = response.data["id"]
        review = self.client.post(f"/api/leaves/{leave_id}/review/", {"decision":"approved", "note":"Approved"}, format="json", **self.headers)
        self.assertEqual(review.status_code, 200)
        self.assertEqual(review.data["status"], "approved")

    def test_payroll_net_is_calculated_and_workflow_moves_forward(self):
        response = self.client.post("/api/payroll/", {"employee":self.employee.pk, "period_start":"2026-12-01", "period_end":"2026-12-31", "currency":"YER", "basic_salary":"100000", "allowances":"10000", "bonuses":"5000", "deductions":"5000"}, format="json", **self.headers)
        self.assertEqual(response.status_code, 201)
        payroll_id = response.data["id"]
        self.assertEqual(str(response.data["net_salary"]), "110000.00")
        approved = self.client.post(f"/api/payroll/{payroll_id}/status/", {"status":"approved"}, format="json", **self.headers)
        self.assertEqual(approved.status_code, 200)
        paid = self.client.post(f"/api/payroll/{payroll_id}/status/", {"status":"paid"}, format="json", **self.headers)
        self.assertEqual(paid.status_code, 200)

    def test_payroll_rejects_foreign_employee(self):
        other_company = Company.objects.create(name="Foreign")
        foreign = Employee.objects.create(company=other_company, employee_number="F-1", full_name="Foreign")
        response = self.client.post("/api/payroll/", {"employee":foreign.pk, "period_start":"2026-12-01", "period_end":"2026-12-31"}, format="json", **self.headers)
        self.assertEqual(response.status_code, 400)

    def test_approved_payroll_cannot_be_deleted(self):
        record = PayrollRecord.objects.create(
            company=self.company,
            employee=self.employee,
            period_start="2026-12-01",
            period_end="2026-12-31",
            basic_salary=Decimal("100"),
            status=PayrollRecord.Status.APPROVED,
        )
        response = self.client.delete(
            f"/api/payroll/{record.pk}/",
            **self.headers,
        )
        self.assertEqual(response.status_code, 405)
        self.assertTrue(PayrollRecord.objects.filter(pk=record.pk).exists())


class AuthenticationAndCorsTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("auth-test", "TestOnly!Pass1234")
        self.client = APIClient()

    def test_health_endpoint_checks_application_and_database(self):
        response = self.client.get("/api/health/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "ok")
        self.assertEqual(response.data["checks"]["database"], "connected")

    def test_logout_blacklists_refresh_token(self):
        login = self.client.post(
            "/api/auth/token/",
            {"username": "auth-test", "password": "TestOnly!Pass1234"},
            format="json",
        )
        self.assertEqual(login.status_code, 200)

        logout = self.client.post(
            "/api/auth/token/logout/",
            {"refresh": login.data["refresh"]},
            format="json",
        )
        self.assertEqual(logout.status_code, 205)

        refresh = self.client.post(
            "/api/auth/token/refresh/",
            {"refresh": login.data["refresh"]},
            format="json",
        )
        self.assertEqual(refresh.status_code, 401)

    @override_settings(CORS_ALLOWED_ORIGINS=[
        "https://rx-team-hr-v1-2-0-evaluation.pages.dev",
        "https://hr.example.com",
    ])
    def test_cors_preflight_allows_production_and_project_preview_origins_only(self):
        project_origins = [
            "https://rx-team-hr-v1-2-0-evaluation.pages.dev",
            "https://feature-branch.rx-team-hr-v1-2-0-evaluation.pages.dev",
            "https://abc123.rx-team-hr-v1-2-0-evaluation.pages.dev",
        ]
        for origin in project_origins:
            with self.subTest(origin=origin):
                allowed = self.client.options(
                    "/api/auth/token/",
                    HTTP_ORIGIN=origin,
                    HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
                    HTTP_ACCESS_CONTROL_REQUEST_HEADERS="content-type,authorization,x-company-id",
                )
                self.assertEqual(allowed.status_code, 200)
                self.assertEqual(allowed["Access-Control-Allow-Origin"], origin)
                self.assertIn("POST", allowed["Access-Control-Allow-Methods"])
                self.assertIn("x-company-id", allowed["Access-Control-Allow-Headers"])

        rejected_origins = [
            "https://untrusted.example",
            "https://other-project.pages.dev",
            "https://rx-team-hr-v1-2-0-evaluation.pages.dev.attacker.example",
            "http://preview.rx-team-hr-v1-2-0-evaluation.pages.dev",
            "https://bad_label.rx-team-hr-v1-2-0-evaluation.pages.dev",
        ]
        for origin in rejected_origins:
            with self.subTest(origin=origin):
                denied = self.client.options(
                    "/api/auth/token/",
                    HTTP_ORIGIN=origin,
                    HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
                    HTTP_ACCESS_CONTROL_REQUEST_HEADERS="content-type",
                )
                self.assertNotIn("Access-Control-Allow-Origin", denied)


class HR2LifecycleTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="Lifecycle Tenant")
        self.owner = User.objects.create_user("lifecycle-owner", "StrongPass!234")
        CompanyMembership.objects.create(user=self.owner, company=self.company, role="owner")
        self.employee_user = User.objects.create_user("lifecycle-employee", "StrongPass!234")
        CompanyMembership.objects.create(user=self.employee_user, company=self.company, role="employee")
        self.employee = Employee.objects.create(
            company=self.company,
            user=self.employee_user,
            employee_number="LC-1",
            full_name="Lifecycle Employee",
        )
        self.owner_client = APIClient()
        self.owner_client.force_authenticate(self.owner)
        self.employee_client = APIClient()
        self.employee_client.force_authenticate(self.employee_user)
        self.headers = {"HTTP_X_COMPANY_ID": str(self.company.pk)}

    def test_employee_clock_in_and_out_uses_server_timestamp(self):
        clock_in = self.employee_client.post(
            "/api/employee/attendance/clock/",
            {"action": "clock_in"},
            format="json",
            **self.headers,
        )
        self.assertEqual(clock_in.status_code, 200)
        record = AttendanceRecord.objects.get(company=self.company, employee=self.employee)
        self.assertIsNotNone(record.check_in)
        clock_out = self.employee_client.post(
            "/api/employee/attendance/clock/",
            {"action": "clock_out"},
            format="json",
            **self.headers,
        )
        self.assertEqual(clock_out.status_code, 200)
        record.refresh_from_db()
        self.assertIsNotNone(record.check_out)

    def test_employee_cannot_clock_in_twice(self):
        first = self.employee_client.post("/api/employee/attendance/clock/", {"action": "clock_in"}, format="json", **self.headers)
        second = self.employee_client.post("/api/employee/attendance/clock/", {"action": "clock_in"}, format="json", **self.headers)
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 409)

    def test_leave_balance_is_employee_owned(self):
        balance = LeaveBalance.objects.create(
            company=self.company,
            employee=self.employee,
            leave_type="annual",
            year=timezone.localdate().year,
            entitled_days=21,
            used_days=3,
            adjusted_days=1,
        )
        response = self.employee_client.get("/api/employee/leave-balances/", **self.headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(str(response.data[0]["remaining_days"]), "19.00")

    def test_company_settings_requires_management_permission(self):
        response = self.employee_client.patch(
            "/api/company/settings/",
            {"time_zone": "UTC", "currency": "USD"},
            format="json",
            **self.headers,
        )
        self.assertEqual(response.status_code, 403)
        allowed = self.owner_client.patch(
            "/api/company/settings/",
            {"time_zone": "UTC", "currency": "USD"},
            format="json",
            **self.headers,
        )
        self.assertEqual(allowed.status_code, 200)
        self.company.refresh_from_db()
        self.assertEqual(self.company.time_zone, "UTC")
        self.assertEqual(self.company.currency, "USD")

    def test_employee_delete_archives_instead_of_hard_deleting(self):
        response = self.owner_client.delete(
            f"/api/employees/{self.employee.pk}/",
            **self.headers,
        )
        self.assertEqual(response.status_code, 204)
        self.employee.refresh_from_db()
        self.assertFalse(self.employee.is_active)
        self.assertEqual(self.employee.employment_status, "archived")
        self.employee.user.refresh_from_db()
        self.assertFalse(self.employee.user.is_active)

    def test_document_upload_validates_type_and_owner_can_read(self):
        invalid = self.owner_client.post(
            "/api/employee-documents/",
            {"employee": self.employee.pk, "title": "Contract", "file": SimpleUploadedFile("bad.exe", b"bad", content_type="application/x-msdownload")},
            format="multipart",
            **self.headers,
        )
        self.assertEqual(invalid.status_code, 400)
        valid = self.owner_client.post(
            "/api/employee-documents/",
            {"employee": self.employee.pk, "title": "Contract", "category": "contract", "file": SimpleUploadedFile("contract.pdf", b"%PDF-test", content_type="application/pdf")},
            format="multipart",
            **self.headers,
        )
        self.assertEqual(valid.status_code, 201)
        own = self.employee_client.get("/api/employee-documents/", **self.headers)
        self.assertEqual(own.status_code, 200)
        self.assertEqual(len(own.data), 1)
        document_id = own.data[0]["id"]
        download = self.employee_client.get(
            f"/api/employee-documents/{document_id}/download/",
            **self.headers,
        )
        self.assertEqual(download.status_code, 200)


class HR2SecureWorkflowTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="HR2 Tenant")
        self.other = Company.objects.create(name="Other Tenant")
        self.owner = User.objects.create_user("hr2-owner", "StrongPass!234", full_name="Owner")
        CompanyMembership.objects.create(user=self.owner, company=self.company, role="owner")
        self.owner_client = APIClient()
        self.owner_client.force_authenticate(self.owner)
        self.headers = {"HTTP_X_COMPANY_ID": str(self.company.pk)}

    def test_employee_account_created_transactionally_with_employee_role(self):
        response = self.owner_client.post("/api/employees/accounts/", {
            "employee_number": "NEW-001",
            "full_name": "New Employee",
            "email": "new.employee@example.com",
            "phone": "777777777",
        }, format="json", **self.headers)
        self.assertEqual(response.status_code, 201)
        employee = Employee.objects.get(employee_number="NEW-001", company=self.company)
        self.assertIsNotNone(employee.user)
        self.assertTrue(employee.user.must_change_password)
        membership = CompanyMembership.objects.get(user=employee.user, company=self.company)
        self.assertEqual(membership.role, "employee")
        self.assertIn("initial_password", response.data)

    def test_employee_portal_and_records_are_owned_by_authenticated_employee(self):
        employee_user = User.objects.create_user("portal-user", "StrongPass!234")
        CompanyMembership.objects.create(user=employee_user, company=self.company, role="employee")
        employee = Employee.objects.create(company=self.company, user=employee_user, employee_number="P-1", full_name="Portal User")
        private = Employee.objects.create(company=self.other, employee_number="P-SECRET", full_name="Secret")
        PayrollRecord.objects.create(company=self.company, employee=employee, period_start="2026-12-01", period_end="2026-12-31")
        PayrollRecord.objects.create(company=self.other, employee=private, period_start="2026-12-01", period_end="2026-12-31", basic_salary=999)
        client = APIClient()
        client.force_authenticate(employee_user)
        headers = {"HTTP_X_COMPANY_ID": str(self.company.pk)}
        portal = client.get("/api/employee/portal/", **headers)
        self.assertEqual(portal.status_code, 200)
        payroll = client.get("/api/employee/records/?resource=payroll", **headers)
        self.assertEqual(payroll.status_code, 200)
        self.assertEqual(len(payroll.data), 1)
        foreign_header = {"HTTP_X_COMPANY_ID": str(self.other.pk)}
        denied = client.get("/api/employee/portal/", **foreign_header)
        self.assertEqual(denied.status_code, 403)

    def test_employee_can_create_leave_and_admin_receives_dashboard_stats(self):
        employee_user = User.objects.create_user("leave-user", "StrongPass!234")
        CompanyMembership.objects.create(user=employee_user, company=self.company, role="employee")
        employee = Employee.objects.create(company=self.company, user=employee_user, employee_number="L-1", full_name="Leave User")
        client = APIClient()
        client.force_authenticate(employee_user)
        headers = {"HTTP_X_COMPANY_ID": str(self.company.pk)}
        response = client.post("/api/employee/leaves/", {
            "leave_type": "annual",
            "start_date": "2026-12-20",
            "end_date": "2026-12-22",
            "reason": "Family",
        }, format="json", **headers)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(LeaveRequest.objects.get(employee=employee).status, "pending")

        dashboard = self.owner_client.get("/api/dashboard/", **self.headers)
        self.assertEqual(dashboard.status_code, 200)
        self.assertEqual(dashboard.data["pending_leave_requests"], 1)

    def test_employee_account_rejects_cross_tenant_foreign_keys(self):
        foreign_branch = Branch.objects.create(company=self.other, name="Foreign", code="FOREIGN")
        response = self.owner_client.post("/api/employees/accounts/", {
            "employee_number": "CROSS-1",
            "full_name": "Cross Tenant",
            "email": "cross@example.com",
            "branch": foreign_branch.pk,
        }, format="json", **self.headers)
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Employee.objects.filter(employee_number="CROSS-1").exists())

    def test_conversation_reply_requires_can_reply_participant_flag(self):
        employee = User.objects.create_user("reply-user", "StrongPass!234")
        CompanyMembership.objects.create(user=employee, company=self.company, role="employee")
        conversation = Conversation.objects.create(
            company=self.company,
            subject="Restricted",
            kind=Conversation.Kind.SUPPORT,
            created_by=self.owner,
        )
        ConversationParticipant.objects.create(conversation=conversation, user=self.owner)
        ConversationParticipant.objects.create(conversation=conversation, user=employee, can_reply=False)
        client = APIClient()
        client.force_authenticate(employee)
        response = client.post(
            f"/api/conversations/{conversation.pk}/",
            {"body": "This reply must be rejected"},
            format="json",
            HTTP_X_COMPANY_ID=str(self.company.pk),
        )
        self.assertEqual(response.status_code, 403)

    def test_conversation_membership_prevents_cross_employee_access(self):
        admin = self.owner
        employee_a = User.objects.create_user("message-a", "StrongPass!234")
        employee_b = User.objects.create_user("message-b", "StrongPass!234")
        CompanyMembership.objects.create(user=employee_a, company=self.company, role="employee")
        CompanyMembership.objects.create(user=employee_b, company=self.company, role="employee")
        response = self.owner_client.post("/api/conversations/", {
            "subject": "Help request",
            "kind": "support",
            "priority": "high",
            "body": "I need help",
            "recipient_user_ids": [employee_a.pk],
        }, format="json", **self.headers)
        self.assertEqual(response.status_code, 201)
        conversation_id = response.data["id"]
        client_b = APIClient()
        client_b.force_authenticate(employee_b)
        denied = client_b.get(f"/api/conversations/{conversation_id}/", HTTP_X_COMPANY_ID=str(self.company.pk))
        self.assertEqual(denied.status_code, 404)
