from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from password_manager.crypto import decrypt, encrypt


class CredentialType(models.Model):
    """A password type, such as Internal or Client. New names can be added."""

    name = models.CharField(max_length=80, unique=True, verbose_name=_("Type"))

    class Meta:
        ordering = ["name"]
        verbose_name = _("Password type")
        verbose_name_plural = _("Password types")

    def __str__(self):
        return self.name


class DepartmentCredential(models.Model):
    """A platform login shared with one or more departments."""

    platform = models.CharField(max_length=120, verbose_name=_("Platform"))
    username = models.CharField(max_length=255, verbose_name=_("Username"))
    email = models.EmailField(blank=True, max_length=254, verbose_name=_("Email"))
    credential_type = models.ForeignKey(
        CredentialType,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="credentials",
        verbose_name=_("Type"),
    )
    encrypted_password = models.TextField(editable=False)
    encrypted_notes = models.TextField(blank=True, editable=False)
    departments = models.ManyToManyField(
        "base.Department",
        related_name="+",
        verbose_name=_("Departments"),
    )
    restricted = models.BooleanField(default=False, editable=False)
    allowed_employees = models.ManyToManyField(
        "employee.Employee",
        blank=True,
        related_name="+",
        verbose_name=_("Allowed employees"),
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.SET_NULL,
        related_name="+",
        editable=False,
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.SET_NULL,
        related_name="+",
        editable=False,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _("Own department passwords")
        verbose_name_plural = _("Own department passwords")
        ordering = ["platform", "username"]

    def __str__(self):
        return self.platform

    def department_names(self):
        return ", ".join(
            dept.department for dept in self.departments.all()
        )

    def set_password(self, raw):
        self.encrypted_password = encrypt(raw)

    def get_password(self):
        return decrypt(self.encrypted_password)

    def set_notes(self, raw):
        self.encrypted_notes = encrypt(raw)

    def get_notes(self):
        return decrypt(self.encrypted_notes)


class AllDepartmentAccess(models.Model):
    """Permission holder for managing passwords across every department."""

    class Meta:
        managed = False
        verbose_name = _("All departments passwords")
        verbose_name_plural = _("All departments passwords")

    def __str__(self):
        return "All departments passwords"


class CredentialAccessLog(models.Model):
    ACTIONS = [
        ("view", _("Viewed password")),
        ("copy", _("Copied password")),
        ("create", _("Created")),
        ("update", _("Updated")),
        ("delete", _("Deleted")),
    ]

    credential = models.ForeignKey(
        DepartmentCredential,
        null=True,
        on_delete=models.SET_NULL,
        related_name="access_logs",
    )
    platform = models.CharField(max_length=120)
    username = models.CharField(max_length=255)
    department = models.ForeignKey(
        "base.Department", null=True, on_delete=models.SET_NULL, related_name="+"
    )
    departments = models.ManyToManyField(
        "base.Department", blank=True, related_name="+"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    action = models.CharField(max_length=10, choices=ACTIONS)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        default_permissions = ()
        ordering = ["-created_at", "-id"]
        verbose_name = _("Password access log")
        verbose_name_plural = _("Password access logs")

    def __str__(self):
        return f"{self.action} {self.platform}"

    def department_names(self):
        names = [dept.department for dept in self.departments.all()]
        if names:
            return ", ".join(names)
        return str(self.department) if self.department_id else ""

    @classmethod
    def record(cls, credential, user, action):
        departments = list(credential.departments.all())
        log = cls.objects.create(
            credential=credential,
            platform=credential.platform,
            username=credential.username,
            department_id=departments[0].pk if departments else None,
            user=user,
            action=action,
        )
        if departments:
            log.departments.set(departments)
        return log
