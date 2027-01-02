from django.db import migrations, models
import django.db.models.deletion


def seed_types(apps, schema_editor):
    CredentialType = apps.get_model("password_manager", "CredentialType")
    for name in ("Internal", "Client"):
        CredentialType.objects.get_or_create(name=name)


class Migration(migrations.Migration):

    dependencies = [
        ("password_manager", "0003_departmentcredential_departments"),
    ]

    operations = [
        migrations.CreateModel(
            name="CredentialType",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "name",
                    models.CharField(max_length=80, unique=True, verbose_name="Type"),
                ),
            ],
            options={
                "verbose_name": "Password type",
                "verbose_name_plural": "Password types",
                "ordering": ["name"],
            },
        ),
        migrations.AddField(
            model_name="departmentcredential",
            name="email",
            field=models.EmailField(
                blank=True, max_length=254, verbose_name="Email"
            ),
        ),
        migrations.AddField(
            model_name="departmentcredential",
            name="credential_type",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="credentials",
                to="password_manager.credentialtype",
                verbose_name="Type",
            ),
        ),
        migrations.RunPython(seed_types, migrations.RunPython.noop),
    ]
