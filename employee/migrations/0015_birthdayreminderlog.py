from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("employee", "0014_employeeworkinformation_probation_start_date"),
    ]

    operations = [
        migrations.CreateModel(
            name="BirthdayReminderLog",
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
                ("sent_on", models.DateField(unique=True)),
                ("employee_count", models.PositiveIntegerField(default=0)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={
                "verbose_name": "Birthday reminder log",
                "verbose_name_plural": "Birthday reminder logs",
                "ordering": ["-sent_on"],
            },
        ),
    ]
