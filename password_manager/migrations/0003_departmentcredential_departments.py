from django.db import migrations, models


def copy_department_to_departments(apps, schema_editor):
    DepartmentCredential = apps.get_model("password_manager", "DepartmentCredential")
    CredentialAccessLog = apps.get_model("password_manager", "CredentialAccessLog")
    for credential in DepartmentCredential.objects.all():
        if credential.department_id:
            credential.departments.add(credential.department_id)
    for log in CredentialAccessLog.objects.all():
        if log.department_id:
            log.departments.add(log.department_id)


def restore_department_from_departments(apps, schema_editor):
    DepartmentCredential = apps.get_model("password_manager", "DepartmentCredential")
    for credential in DepartmentCredential.objects.all():
        first = credential.departments.order_by("id").first()
        credential.department_id = first.pk if first else None
        credential.save(update_fields=["department"])


class Migration(migrations.Migration):

    dependencies = [
        ("password_manager", "0002_remove_departmentcredential_website"),
    ]

    operations = [
        migrations.AddField(
            model_name="departmentcredential",
            name="departments",
            field=models.ManyToManyField(
                related_name="+",
                to="base.department",
                verbose_name="Departments",
            ),
        ),
        migrations.AddField(
            model_name="credentialaccesslog",
            name="departments",
            field=models.ManyToManyField(
                blank=True, related_name="+", to="base.department"
            ),
        ),
        migrations.RunPython(
            copy_department_to_departments, restore_department_from_departments
        ),
        migrations.RemoveField(
            model_name="departmentcredential",
            name="department",
        ),
    ]
