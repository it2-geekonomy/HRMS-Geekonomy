from django.contrib import messages
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse, HttpResponseForbidden, HttpResponseNotFound, JsonResponse
from django.shortcuts import render
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables
from django.views.decorators.http import require_POST

from base.methods import paginator_qry
from horilla.decorators import hx_request_required, login_required
from password_manager.access import Access
from password_manager.crypto import DecryptionError
from password_manager.forms import CredentialForm
from password_manager.import_excel import read_rows, save_rows, template_response_bytes
from password_manager.models import CredentialAccessLog, CredentialType

RELOAD = "<script>window.location.reload();</script>"


def _forbidden():
    return HttpResponseForbidden(_("You do not have access to this."))


def _filter_params(request):
    params = request.GET.copy()
    params.pop("page", None)
    return params.urlencode()


@login_required
@never_cache
def credential_list(request):
    access = Access(request.user)
    if not access.can_open:
        return _forbidden()

    credentials = access.queryset()
    search = request.GET.get("search", "").strip()
    department = request.GET.get("department", "")
    credential_type = request.GET.get("type", "")
    if search:
        credentials = credentials.filter(
            Q(platform__icontains=search)
            | Q(username__icontains=search)
            | Q(email__icontains=search)
            | Q(credential_type__name__icontains=search)
        )
    if access.all_view and department.isdigit():
        credentials = credentials.filter(departments=int(department)).distinct()
    if credential_type.isdigit():
        credentials = credentials.filter(credential_type_id=int(credential_type))

    page = paginator_qry(credentials, request.GET.get("page"))
    for credential in page:
        credential.can_edit = access.can("change", credential)
        credential.can_delete = access.can("delete", credential)

    context = {
        "credentials": page,
        "access": access,
        "departments": access.visible_departments(),
        "search": search,
        "selected_department": department,
        "selected_type": credential_type,
        "credential_types": CredentialType.objects.all(),
        "pd": _filter_params(request),
    }
    if request.headers.get("HX-Request"):
        return render(request, "password_manager/credential_table.html", context)
    return render(request, "password_manager/credential_list.html", context)


def _form_view(request, access, action, credential=None):
    departments = access.departments_for(action)
    if credential is not None:
        current_ids = set(credential.departments.values_list("pk", flat=True))
        managed_ids = set(departments.values_list("pk", flat=True))
        if not current_ids.issubset(managed_ids):
            departments = access.visible_departments().filter(pk__in=current_ids)
    form = CredentialForm(
        request.POST or None, departments=departments, instance=credential
    )
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            saved = form.save(request.user)
            CredentialAccessLog.record(
                saved, request.user, "update" if credential else "create"
            )
        messages.success(request, _("Password saved."))
        return HttpResponse(RELOAD)
    return render(
        request,
        "password_manager/credential_form.html",
        {
            "form": form,
            "credential": credential,
            "employee_departments": form.employee_departments(),
        },
    )


@login_required
@hx_request_required
@never_cache
@sensitive_post_parameters("password", "notes")
def credential_create(request):
    access = Access(request.user)
    if not access.can_add:
        return _forbidden()
    return _form_view(request, access, "add")


@login_required
@hx_request_required
@never_cache
@sensitive_post_parameters("password", "notes")
def credential_update(request, pk):
    access = Access(request.user)
    credential = access.queryset().filter(pk=pk).first()
    if credential is None:
        return HttpResponseNotFound()
    if not access.can("change", credential):
        return _forbidden()
    return _form_view(request, access, "change", credential)


def _import_modal(request, errors=None):
    return render(
        request,
        "password_manager/credential_import.html",
        {"errors": errors or []},
    )


@login_required
@never_cache
def credential_import_template(request):
    access = Access(request.user)
    if not access.can_add:
        return _forbidden()
    response = HttpResponse(
        template_response_bytes(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = 'attachment; filename="password_import_template.xlsx"'
    return response


@login_required
@never_cache
def credential_import(request):
    access = Access(request.user)
    if not access.can_add:
        return _forbidden()
    if request.method != "POST":
        return _import_modal(request)

    upload = request.FILES.get("password_import")
    if upload is None:
        return _import_modal(
            request, [{"row": None, "message": _("Choose an Excel file to import.")}]
        )
    if not upload.name.lower().endswith(".xlsx"):
        return _import_modal(
            request, [{"row": None, "message": _("Upload an Excel file (.xlsx).")}]
        )
    if upload.size > 2 * 1024 * 1024:
        return _import_modal(
            request,
            [{"row": None, "message": _("The Excel file must be 2 MB or smaller.")}],
        )

    try:
        rows, errors = read_rows(upload, access)
    except Exception:
        return _import_modal(
            request,
            [{"row": None, "message": _("The Excel file could not be read.")}],
        )
    if errors:
        return _import_modal(request, errors)
    try:
        created = save_rows(rows, request.user)
    except Exception:
        return _import_modal(
            request,
            [{"row": None, "message": _("The passwords could not be imported.")}],
        )
    messages.success(
        request,
        _("Imported %(count)s passwords.") % {"count": len(created)},
    )
    return HttpResponse(RELOAD)


@login_required
@require_POST
def credential_delete(request, pk):
    access = Access(request.user)
    credential = access.queryset().filter(pk=pk).first()
    if credential is None:
        return HttpResponseNotFound()
    if not access.can("delete", credential):
        return _forbidden()
    with transaction.atomic():
        CredentialAccessLog.record(credential, request.user, "delete")
        credential.delete()
    messages.success(request, _("Password deleted."))
    return HttpResponse(status=204, headers={"HX-Refresh": "true"})


@login_required
@hx_request_required
@never_cache
def credential_detail(request, pk):
    access = Access(request.user)
    credential = access.queryset().filter(pk=pk).first()
    if credential is None:
        return HttpResponseNotFound()
    try:
        notes = credential.get_notes()
    except DecryptionError:
        notes = ""
    return render(
        request,
        "password_manager/credential_detail.html",
        {
            "credential": credential,
            "notes": notes,
            "can_edit": access.can("change", credential),
        },
    )


@login_required
@require_POST
@never_cache
@sensitive_variables("password")
def credential_reveal(request, pk):
    access = Access(request.user)
    credential = access.queryset().filter(pk=pk).first()
    if credential is None:
        return HttpResponseNotFound()
    try:
        password = credential.get_password()
    except DecryptionError:
        return JsonResponse(
            {"error": _("This password could not be decrypted.")}, status=500
        )
    action = "copy" if request.POST.get("action") == "copy" else "view"
    CredentialAccessLog.record(credential, request.user, action)
    response = JsonResponse({"password": password})
    response["Cache-Control"] = "no-store"
    return response


@login_required
@never_cache
def access_logs(request):
    access = Access(request.user)
    if not access.can_view_logs:
        return _forbidden()
    visible = access.visible_departments().values("pk")
    logs = (
        CredentialAccessLog.objects.select_related("department", "user__employee_get")
        .prefetch_related("departments")
        .filter(Q(department__in=visible) | Q(departments__in=visible))
        .distinct()
    )
    return render(
        request,
        "password_manager/access_logs.html",
        {"logs": paginator_qry(logs, request.GET.get("page"))},
    )
