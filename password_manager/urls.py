from django.urls import path

from password_manager import views

urlpatterns = [
    path("", views.credential_list, name="password-manager"),
    path("create/", views.credential_create, name="password-manager-create"),
    path("import/", views.credential_import, name="password-manager-import"),
    path("import/template/", views.credential_import_template, name="password-manager-import-template"),
    path("<int:pk>/detail/", views.credential_detail, name="password-manager-detail"),
    path("<int:pk>/update/", views.credential_update, name="password-manager-update"),
    path("<int:pk>/delete/", views.credential_delete, name="password-manager-delete"),
    path("<int:pk>/reveal/", views.credential_reveal, name="password-manager-reveal"),
    path("logs/", views.access_logs, name="password-manager-logs"),
]
