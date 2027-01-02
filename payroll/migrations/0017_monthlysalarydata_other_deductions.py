from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("payroll", "0016_expense_remarks"),
    ]

    operations = [
        migrations.AddField(
            model_name="monthlysalarydata",
            name="other_deductions",
            field=models.JSONField(
                blank=True,
                default=list,
                help_text="Extra deductions with title and amount, shown on the payslip.",
                verbose_name="Other Deductions",
            ),
        ),
    ]
