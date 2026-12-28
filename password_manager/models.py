from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from password_manager.crypto import decrypt, encrypt


class DepartmentCredential(models.Model):
    """A platform login shared within one department."""

    platform = models.CharField(max_length=120, verbose_name=_("Platform"))
    username = models.CharField(max_length=255, verbose_name=_("Username"))
    encrypted_password = models.TextField(editable=False)
    encrypted_notes = models.TextField(blank=True, editable=False)
    department = models.ForeignKey(
        "base.Department",
        on_delete=models.PROTECT,
        related_name="+",
        verbose_name=_("Department"),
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

    @classmethod
    def record(cls, credential, user, action):
        return cls.objects.create(
            credential=credential,
            platform=credential.platform,
            username=credential.username,
            department_id=credential.department_id,
            user=user,
            action=action,
        )
