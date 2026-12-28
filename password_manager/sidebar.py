from django.urls import reverse_lazy
from django.utils.translation import gettext_lazy as _

from password_manager.access import Access

MENU = _("Password Manager")
IMG_SRC = "password_manager/lock.svg"
ACCESSIBILITY = "password_manager.sidebar.menu_accessibility"

SUBMENUS = [
    {
        "menu": _("Passwords"),
        "redirect": reverse_lazy("password-manager"),
    },
    {
        "menu": _("Access Log"),
        "redirect": reverse_lazy("password-manager-logs"),
        "accessibility": "password_manager.sidebar.logs_accessibility",
    },
]


def menu_accessibility(request, menu, user_perms, *args, **kwargs):
    return request.user.is_authenticated and Access(request.user).can_open


def logs_accessibility(request, menu, user_perms, *args, **kwargs):
    return request.user.is_authenticated and Access(request.user).can_view_logs
