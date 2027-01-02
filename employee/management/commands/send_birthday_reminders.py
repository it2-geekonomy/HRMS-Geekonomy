"""
Email HR the employees whose birthday is today.

Run: python manage.py send_birthday_reminders
Preview without sending: python manage.py send_birthday_reminders --dry-run
The scheduler also sends this every day at 9:00 AM.
"""

from django.core.management.base import BaseCommand

from employee.birthday_reminder import send_birthday_reminder_email


class Command(BaseCommand):
    help = "Email HR the employees whose birthday is today."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="List today's birthdays without sending email.",
        )

    def handle(self, *args, **options):
        employees, sent = send_birthday_reminder_email(dry_run=options["dry_run"])
        if not employees:
            self.stdout.write("No birthday reminder to send.")
            return
        for employee in employees:
            self.stdout.write(employee.get_full_name())
        if options["dry_run"]:
            self.stdout.write(
                self.style.WARNING(
                    f"Dry run: {len(employees)} birthday(s). No email sent."
                )
            )
        elif sent:
            self.stdout.write(
                self.style.SUCCESS(
                    f"Birthday reminder sent for {len(employees)} employee(s)."
                )
            )
        else:
            self.stdout.write(
                self.style.ERROR("Birthday reminder was not sent.")
            )
