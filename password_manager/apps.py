from django.apps import AppConfig


class PasswordManagerConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "password_manager"
    verbose_name = "Password Manager"

    def ready(self):
        from horilla.horilla_settings import APPS, NO_PERMISSION_MODALS

        APPS.append("password_manager")
        NO_PERMISSION_MODALS.append("credentialaccesslog")
        super().ready()
