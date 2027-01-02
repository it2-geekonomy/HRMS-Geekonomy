"""
Email HR the employees whose birthday is today.
Uses settings.HR_EMAIL. Sends at most one email per day.
"""

import calendar
import logging

from django.conf import settings
from django.core.mail import EmailMessage
from django.db import IntegrityError
from django.utils import timezone
from django.utils.translation import gettext as _

from employee.models import BirthdayReminderLog, Employee

logger = logging.getLogger(__name__)


def employees_with_birthday_on(day):
    """Active employees whose birthday falls on this date."""
    employees = list(
        Employee.objects.entire()
        .filter(is_active=True, dob__isnull=False)
        .select_related("employee_work_info__department_id")
        .order_by("employee_first_name", "employee_last_name")
    )
    matched = []
    leap_day_observed = (
        day.month == 2 and day.day == 28 and not calendar.isleap(day.year)
    )
    for employee in employees:
        dob = employee.dob
        if dob.month == day.month and dob.day == day.day:
            matched.append(employee)
        elif leap_day_observed and dob.month == 2 and dob.day == 29:
            matched.append(employee)
    return matched


def _department_name(employee):
    department = employee.get_department()
    return str(department) if department else _("Not assigned")


def build_birthday_email(employees, day):
    date_str = day.strftime("%d %b %Y")
    if len(employees) == 1:
        subject = _("Birthday reminder: %(name)s's birthday is today") % {
            "name": employees[0].get_full_name()
        }
    else:
        subject = _("Birthday reminder: %(count)s employees have a birthday today") % {
            "count": len(employees)
        }

    lines = [
        _("Hello HR,"),
        "",
        _("Today's birthdays (%(date)s):") % {"date": date_str},
        "",
    ]
    for index, employee in enumerate(employees, start=1):
        lines.append(f"{index}. {employee.get_full_name()}")
        lines.append(
            _("   Department: %(department)s")
            % {"department": _department_name(employee)}
        )
        lines.append(
            _("   Date of birth: %(dob)s")
            % {"dob": employee.dob.strftime("%d %b")}
        )
        lines.append("")
    lines.extend([_("Regards,"), _("HRMS")])
    return subject, "\n".join(lines)


def send_birthday_reminder_email(dry_run=False):
    """
    Send today's birthday reminder to HR.
    Returns (employees, sent). Sends nothing when there is no birthday,
    HR_EMAIL is empty, or today's reminder was already sent.
    """
    today = timezone.localdate()
    if BirthdayReminderLog.objects.filter(sent_on=today).exists():
        return [], False

    employees = employees_with_birthday_on(today)
    if not employees:
        return [], False

    to_email = (getattr(settings, "HR_EMAIL", "") or "").strip()
    if not to_email:
        logger.warning("Birthday reminder skipped: HR_EMAIL is not set.")
        return employees, False

    if dry_run:
        return employees, False

    subject, body = build_birthday_email(employees, today)
    try:
        EmailMessage(subject=subject, body=body, to=[to_email]).send(
            fail_silently=False
        )
    except Exception:
        logger.exception("Birthday reminder email to HR failed.")
        return employees, False

    try:
        BirthdayReminderLog.objects.create(
            sent_on=today, employee_count=len(employees)
        )
    except IntegrityError:
        pass
    return employees, True
