"""Who can see and manage which department passwords."""

from django.db.models import Q

from base.models import Department
from password_manager.models import DepartmentCredential

ACTIONS = ("add", "change", "delete")


class Access:
    def __init__(self, user):
        self.user = user
        employee = getattr(user, "employee_get", None)
        self.employee = employee if employee is not None and employee.is_active else None
        self.department = self.employee.get_department() if self.employee else None

        self.all_actions = {
            action
            for action in ACTIONS
            if user.has_perm(f"password_manager.{action}_alldepartmentaccess")
        }
        self.all_view = bool(self.all_actions) or user.has_perm(
            "password_manager.view_alldepartmentaccess"
        )
        self.own_actions = set()
        if self.department is not None:
            self.own_actions = {
                action
                for action in ACTIONS
                if user.has_perm(f"password_manager.{action}_departmentcredential")
            }
            if user.has_perm("password_manager.view_departmentcredential"):
                self.own_manager = True
            else:
                self.own_manager = bool(self.own_actions)
        else:
            self.own_manager = False

    @property
    def can_open(self):
        return self.all_view or self.department is not None

    @property
    def can_add(self):
        return "add" in self.all_actions or "add" in self.own_actions

    @property
    def can_view_logs(self):
        return self.all_view or self.own_manager

    def visible_departments(self):
        if self.all_view:
            ids = list(Department.objects.all().values_list("pk", flat=True))
            if self.department is not None:
                ids.append(self.department.pk)
            return Department.objects.entire().filter(pk__in=ids).order_by("department")
        if self.department is None:
            return Department.objects.none()
        return Department.objects.entire().filter(pk=self.department.pk)

    def departments_for(self, action):
        if action in self.all_actions:
            return Department.objects.all().order_by("department")
        if action in self.own_actions:
            return Department.objects.entire().filter(pk=self.department.pk)
        return Department.objects.none()

    def queryset(self):
        qs = DepartmentCredential.objects.select_related("credential_type").prefetch_related(
            "departments", "allowed_employees"
        )
        if self.all_view:
            return qs.filter(
                departments__in=self.visible_departments().values("pk")
            ).distinct()
        if self.department is None:
            return qs.none()
        qs = qs.filter(departments=self.department)
        if self.own_manager:
            return qs.distinct()
        return qs.filter(
            Q(restricted=False) | Q(allowed_employees=self.employee)
        ).distinct()

    def can(self, action, credential):
        department_ids = set(credential.departments.values_list("pk", flat=True))
        if not department_ids:
            return False
        if action in self.all_actions:
            visible_ids = set(self.visible_departments().values_list("pk", flat=True))
            return bool(department_ids & visible_ids)
        return (
            action in self.own_actions
            and self.department is not None
            and department_ids == {self.department.pk}
        )
