from django import forms
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from employee.models import Employee
from password_manager.crypto import DecryptionError
from password_manager.models import CredentialType, DepartmentCredential


class CredentialForm(forms.Form):
    credential_type = forms.ModelChoiceField(
        queryset=CredentialType.objects.all(),
        required=False,
        empty_label="",
        label=_("Type"),
    )
    platform = forms.CharField(max_length=120, label=_("Platform"))
    username = forms.CharField(max_length=255, label=_("Username"))
    email = forms.EmailField(max_length=254, required=False, label=_("Email"))
    password = forms.CharField(
        max_length=500,
        strip=False,
        label=_("Password"),
        widget=forms.PasswordInput(render_value=False),
    )
    departments = forms.ModelMultipleChoiceField(
        queryset=None, label=_("Departments")
    )
    allowed_employees = forms.ModelMultipleChoiceField(
        queryset=Employee.objects.none(), required=False, label=_("Allowed employees")
    )
    notes = forms.CharField(
        max_length=2000,
        required=False,
        label=_("Notes"),
        widget=forms.Textarea(attrs={"rows": 3}),
    )

    def __init__(self, *args, departments, instance=None, **kwargs):
        self.instance = instance
        if instance is not None and "initial" not in kwargs:
            try:
                notes = instance.get_notes()
            except DecryptionError:
                notes = ""
            kwargs["initial"] = {
                "platform": instance.platform,
                "username": instance.username,
                "email": instance.email,
                "credential_type": instance.credential_type_id,
                "departments": list(instance.departments.values_list("pk", flat=True)),
                "allowed_employees": list(
                    instance.allowed_employees.values_list("pk", flat=True)
                ),
                "notes": notes,
            }
        super().__init__(*args, **kwargs)

        self.fields["departments"].queryset = departments
        if instance is None and departments.count() == 1:
            self.fields["departments"].initial = [departments.first().pk]
        eligible = Q(
            is_active=True,
            employee_work_info__department_id__in=departments.values("pk"),
        )
        if instance is not None:
            eligible |= Q(pk__in=instance.allowed_employees.values("pk"))
        self.fields["allowed_employees"].queryset = (
            Employee.objects.entire()
            .filter(eligible)
            .select_related("employee_work_info__department_id")
            .order_by("employee_first_name")
        )
        if instance is not None:
            self.fields["password"].required = False

        for name, field in self.fields.items():
            if isinstance(field.widget, (forms.Select, forms.SelectMultiple)):
                field.widget.attrs["class"] = "oh-select oh-select-2 w-100"
            else:
                field.widget.attrs["class"] = "oh-input w-100"
        self.fields["password"].widget.attrs["autocomplete"] = "new-password"
        self.fields["username"].widget.attrs["autocomplete"] = "off"
        self.fields["email"].widget.attrs["autocomplete"] = "off"

    def clean_email(self):
        return (self.cleaned_data.get("email") or "").strip()

    def employee_departments(self):
        return {
            str(emp.pk): str(getattr(emp.get_department(), "pk", ""))
            for emp in self.fields["allowed_employees"].queryset
        }

    def clean(self):
        cleaned = super().clean()
        departments = cleaned.get("departments")
        employees = cleaned.get("allowed_employees")
        if departments and employees:
            allowed_ids = {dept.pk for dept in departments}
            outside = [
                str(emp)
                for emp in employees
                if getattr(emp.get_department(), "pk", None) not in allowed_ids
            ]
            if outside:
                self.add_error(
                    "allowed_employees",
                    _("These employees are not in the selected departments: %(names)s")
                    % {"names": ", ".join(outside)},
                )
        return cleaned

    def save(self, user):
        data = self.cleaned_data
        credential = self.instance or DepartmentCredential(created_by=user)
        credential.platform = data["platform"]
        credential.username = data["username"]
        credential.email = data["email"]
        credential.credential_type = data["credential_type"]
        if data["password"]:
            credential.set_password(data["password"])
        credential.set_notes(data["notes"])
        employees = list(data["allowed_employees"])
        credential.restricted = bool(employees)
        credential.updated_by = user
        credential.save()
        credential.departments.set(data["departments"])
        credential.allowed_employees.set(employees)
        return credential
