"""Bulk password import from an Excel workbook."""

from io import BytesIO

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.utils.translation import gettext as _
from openpyxl import Workbook, load_workbook

from employee.models import Employee
from password_manager.models import CredentialAccessLog, CredentialType, DepartmentCredential

HEADERS = [
    "Type",
    "Platform",
    "Username",
    "Email",
    "Password",
    "Departments",
    "Allowed Employees",
    "Notes",
]
HEADER_KEYS = {
    "type": "type",
    "platform": "platform",
    "username": "username",
    "email": "email",
    "password": "password",
    "departments": "departments",
    "department": "departments",
    "allowed employees": "allowed_employees",
    "allowed employee": "allowed_employees",
    "notes": "notes",
}
MAX_ROWS = 500


def _cell(value):
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def template_response_bytes():
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Passwords"
    sheet.append(HEADERS)
    guide = workbook.create_sheet("Instructions")
    guide.append(["Column", "Required", "How to fill"])
    guide.append(["Type", "No", "Internal or Client"])
    guide.append(["Platform", "Yes", "Platform name"])
    guide.append(["Username", "Yes", "Login username"])
    guide.append(["Email", "No", "Login email, if any"])
    guide.append(["Password", "Yes", "Login password"])
    guide.append(["Departments", "Yes", "Department names, separated by commas"])
    guide.append(
        ["Allowed Employees", "No", "Badge ID, email, or full name, separated by commas"]
    )
    guide.append(["Notes", "No", "Optional notes"])
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def _header_map(row):
    mapping = {}
    for index, value in enumerate(row):
        key = HEADER_KEYS.get(_cell(value).lower())
        if key and key not in mapping:
            mapping[key] = index
    missing = [
        label
        for label, key in (
            ("Platform", "platform"),
            ("Username", "username"),
            ("Password", "password"),
            ("Departments", "departments"),
        )
        if key not in mapping
    ]
    return mapping, missing


def _split_names(value):
    return [part.strip() for part in value.split(",") if part.strip()]


def _find_employee(token, employees):
    token_lower = token.lower()
    matches = []
    for employee in employees:
        badge = (employee.badge_id or "").strip().lower()
        email = (employee.email or "").strip().lower()
        full_name = " ".join(employee.get_full_name().split()).lower()
        if token_lower in {badge, email, full_name}:
            matches.append(employee)
    if len(matches) == 1:
        return matches[0], None
    if len(matches) > 1:
        return None, _("More than one employee matches %(name)s.") % {"name": token}
    return None, _("Employee not found: %(name)s.") % {"name": token}


def _error(message, row=None):
    return {"row": row, "message": str(message)}


def read_rows(upload, access):
    """Return (rows, errors). errors are dicts with row and message."""
    try:
        workbook = load_workbook(upload, read_only=True, data_only=True)
    except Exception:
        return [], [_error(_("Upload an Excel file (.xlsx)."))]

    sheet = workbook["Passwords"] if "Passwords" in workbook.sheetnames else workbook.active
    rows_iter = sheet.iter_rows(values_only=True)
    try:
        header = next(rows_iter)
    except StopIteration:
        return [], [_error(_("The Excel file is empty."))]

    mapping, missing = _header_map(header)
    if missing:
        return [], [
            _error(_("Missing columns: %(columns)s.") % {"columns": ", ".join(missing)})
        ]

    allowed_departments = {
        dept.department.strip().lower(): dept
        for dept in access.departments_for("add")
    }
    default_department = None
    if len(allowed_departments) == 1:
        default_department = next(iter(allowed_departments.values()))

    types = {
        item.name.strip().lower(): item for item in CredentialType.objects.all()
    }
    employees = list(
        Employee.objects.entire()
        .filter(is_active=True)
        .select_related("employee_work_info__department_id")
    )

    prepared = []
    errors = []
    data_rows = 0
    for excel_row, values in enumerate(rows_iter, start=2):
        values = list(values or [])
        record = {
            key: _cell(values[index]) if index < len(values) else ""
            for key, index in mapping.items()
        }
        if not any(record.values()):
            continue
        data_rows += 1
        if data_rows > MAX_ROWS:
            errors.append(
                _error(_("Import is limited to %(count)s rows.") % {"count": MAX_ROWS})
            )
            break

        row_errors = []
        platform = record.get("platform", "")
        username = record.get("username", "")
        password = record.get("password", "")
        email = record.get("email", "")
        notes = record.get("notes", "")
        type_name = record.get("type", "")

        if not platform:
            row_errors.append(_("Platform is required."))
        elif len(platform) > 120:
            row_errors.append(_("Platform is too long."))
        if not username:
            row_errors.append(_("Username is required."))
        elif len(username) > 255:
            row_errors.append(_("Username is too long."))
        if not password:
            row_errors.append(_("Password is required."))
        elif len(password) > 500:
            row_errors.append(_("Password is too long."))
        if email:
            try:
                validate_email(email)
            except ValidationError:
                row_errors.append(_("Email is not valid."))
        if len(notes) > 2000:
            row_errors.append(_("Notes are too long."))

        credential_type = None
        if type_name:
            credential_type = types.get(type_name.lower())
            if credential_type is None:
                row_errors.append(_("Type must be Internal or Client."))

        department_names = _split_names(record.get("departments", ""))
        departments = []
        if not department_names and default_department is not None:
            departments = [default_department]
        elif not department_names:
            row_errors.append(_("Departments is required."))
        else:
            for name in department_names:
                department = allowed_departments.get(name.lower())
                if department is None:
                    row_errors.append(
                        _("You cannot add passwords for department %(name)s.")
                        % {"name": name}
                    )
                elif department not in departments:
                    departments.append(department)

        allowed = []
        department_ids = {dept.pk for dept in departments}
        for token in _split_names(record.get("allowed_employees", "")):
            employee, error = _find_employee(token, employees)
            if error:
                row_errors.append(error)
                continue
            employee_department = employee.get_department()
            if employee_department is None or employee_department.pk not in department_ids:
                row_errors.append(
                    _("%(name)s is not in the selected departments.")
                    % {"name": token}
                )
                continue
            if employee not in allowed:
                allowed.append(employee)

        if row_errors:
            for message in row_errors:
                errors.append(_error(message, excel_row))
            continue

        prepared.append(
            {
                "platform": platform,
                "username": username,
                "email": email,
                "password": password,
                "notes": notes,
                "credential_type": credential_type,
                "departments": departments,
                "allowed_employees": allowed,
            }
        )

    if not prepared and not errors:
        errors.append(_error(_("No password rows found in the Excel file.")))
    return prepared, errors


def save_rows(rows, user):
    created = []
    with transaction.atomic():
        for row in rows:
            credential = DepartmentCredential(
                platform=row["platform"],
                username=row["username"],
                email=row["email"],
                credential_type=row["credential_type"],
                created_by=user,
                updated_by=user,
                restricted=bool(row["allowed_employees"]),
            )
            credential.set_password(row["password"])
            credential.set_notes(row["notes"])
            credential.save()
            credential.departments.set(row["departments"])
            credential.allowed_employees.set(row["allowed_employees"])
            CredentialAccessLog.record(credential, user, "create")
            created.append(credential)
    return created
