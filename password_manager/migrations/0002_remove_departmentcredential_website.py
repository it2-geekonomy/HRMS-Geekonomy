from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("password_manager", "0001_initial"),
    ]

    operations = [
        migrations.RemoveField(
            model_name="departmentcredential",
            name="website",
        ),
    ]
