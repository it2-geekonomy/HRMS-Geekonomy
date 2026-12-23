from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("attendance", "0007_workrecords_late_login_type"),
    ]

    operations = [
        migrations.AddField(
            model_name="attendance",
            name="late_login_excused",
            field=models.BooleanField(
                default=False,
                help_text=(
                    "Set when an LH (Late Login Half Day) attendance request is approved "
                    "with >= 8 hours worked, allowing WorkRecords to mark Present (P)."
                ),
                verbose_name="Late login excused",
            ),
        ),
        migrations.AddField(
            model_name="historicalattendance",
            name="late_login_excused",
            field=models.BooleanField(
                default=False,
                help_text=(
                    "Set when an LH (Late Login Half Day) attendance request is approved "
                    "with >= 8 hours worked, allowing WorkRecords to mark Present (P)."
                ),
                verbose_name="Late login excused",
            ),
        ),
        migrations.AddField(
            model_name="attendancerequestlog",
            name="approval_note",
            field=models.TextField(
                blank=True,
                help_text="Reason entered by manager/HR when approving (e.g. for LH requests).",
                verbose_name="Approval note",
            ),
        ),
    ]
