import datetime
import sys
from datetime import timedelta

from apscheduler.schedulers.background import BackgroundScheduler
from django.conf import settings


def update_experience():
    from employee.models import EmployeeWorkInformation

    """
    This scheduled task to trigger the experience calculator
    to update the employee work experience
    """
    queryset = EmployeeWorkInformation.objects.filter(employee_id__is_active=True)
    for instance in queryset:
        instance.experience_calculator()
    return


def block_unblock_disciplinary():
    """
    This scheduled task to trigger the Disciplinary action and take the suspens
    """
    from base.models import EmployeeShiftSchedule
    from employee.models import DisciplinaryAction
    from employee.policies import employee_account_block_unblock

    dis_action = DisciplinaryAction.objects.all()
    for dis in dis_action:

        if dis.action.block_option:
            if dis.action.action_type == "suspension":
                if dis.days:
                    day = dis.days
                    end_date = dis.start_date + timedelta(days=day)
                    if (
                        datetime.date.today() >= dis.start_date
                        or datetime.date.today() >= end_date
                    ):
                        if datetime.date.today() >= dis.start_date:
                            r = False
                        if datetime.date.today() >= end_date:
                            r = True

                        employees = dis.employee_id.all()
                        for emp in employees:
                            employee_account_block_unblock(emp_id=emp.id, result=r)

                if dis.hours:
                    hour_str = dis.hours + ":00"
                    if hour_str > "00:00:00":

                        # Checking the date of action date.
                        if datetime.date.today() >= dis.start_date:

                            employees = dis.employee_id.all()
                            for emp in employees:

                                # Taking the shift of employee for taking the work start time
                                shift = emp.employee_work_info.shift_id
                                shift_detail = EmployeeShiftSchedule.objects.filter(
                                    shift_id=shift
                                )
                                for shi in shift_detail:
                                    today = datetime.datetime.today()
                                    day_of_week = today.weekday()

                                    # List of weekday names
                                    weekday_names = [
                                        "monday",
                                        "tuesday",
                                        "wednesday",
                                        "thursday",
                                        "friday",
                                        "saturday",
                                        "sunday",
                                    ]
                                    if weekday_names[day_of_week] == shi.day.day:

                                        st_time = shi.start_time

                                        hour_time = datetime.datetime.strptime(
                                            hour_str, "%H:%M:%S"
                                        ).time()

                                        time1 = st_time
                                        time2 = hour_time

                                        # Convert them to datetime objects
                                        datetime1 = datetime.datetime.combine(
                                            datetime.date.today(), time1
                                        )
                                        datetime2 = datetime.datetime.combine(
                                            datetime.date.today(), time2
                                        )

                                        # Add the datetime objects
                                        result_datetime = (
                                            datetime1
                                            + datetime.timedelta(
                                                hours=datetime2.hour,
                                                minutes=datetime2.minute,
                                                seconds=datetime2.second,
                                            )
                                        )

                                        # Extract the time component from the result
                                        result_time = result_datetime.time()

                                        # Get the current time
                                        current_time = datetime.datetime.now().time()

                                        # Check if the current time matches st_time
                                        if current_time >= st_time:
                                            r = False
                                        if current_time >= result_time:
                                            r = True

                                    employee_account_block_unblock(
                                        emp_id=emp.id, result=r
                                    )

            if dis.action.action_type == "dismissal":
                if datetime.date.today() >= dis.start_date:
                    if datetime.date.today() >= dis.start_date:
                        r = False
                    employees = dis.employee_id.all()
                    for emp in employees:
                        employee_account_block_unblock(emp_id=emp.id, result=r)

    return


def _run_probation_reminder():
    """Probation reminders: managers 7 days before, HR 1 day before completion."""
    from employee.probation_reminder import send_probation_reminder_emails

    send_probation_reminder_emails()


def _run_birthday_reminder():
    """Email HR the employees whose birthday is today."""
    from employee.birthday_reminder import send_birthday_reminder_email

    send_birthday_reminder_email()


if not any(
    cmd in sys.argv
    for cmd in ["makemigrations", "migrate", "compilemessages", "flush", "shell"]
):
    """
    Initializes and starts background tasks using APScheduler when the server is running.
    """
    from employee.slack_presence import sync_slack_presence, sync_slack_users
    from employee.teams_presence import (
        sync_teams_presence,
        sync_teams_users,
        teams_configured,
    )
    scheduler = BackgroundScheduler()
    scheduler.add_job(update_experience, "interval", hours=4)
    scheduler.add_job(block_unblock_disciplinary, "interval", seconds=25)
    scheduler.add_job(
        _run_probation_reminder,
        "interval",
        days=1,
        id="probation_reminder",
        replace_existing=True,
        misfire_grace_time=3600,
    )
    scheduler.add_job(
        _run_birthday_reminder,
        "cron",
        hour=9,
        minute=0,
        timezone=settings.TIME_ZONE,
        id="birthday_reminder",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
        misfire_grace_time=3600 * 4,
    )
      # Prefer Teams presence when Azure app credentials are configured
    if teams_configured():
        scheduler.add_job(
            sync_teams_presence,
            "interval",
            minutes=3,
            id="sync_teams_presence",
            replace_existing=True,
            misfire_grace_time=120,
        )
        scheduler.add_job(
            sync_teams_users,
            "interval",
            hours=24,
            id="sync_teams_users",
            replace_existing=True,
        )
        try:
            sync_teams_users()
            sync_teams_presence()
        except Exception:
            pass
    elif getattr(settings, "SLACK_BOT_TOKEN", None):
        scheduler.add_job(
            sync_slack_presence,
            "interval",
            minutes=3,
            id="sync_slack_presence",
            replace_existing=True,
            misfire_grace_time=120,  # allow run up to 2 min late if previous run was slow
        )
        
        scheduler.add_job(sync_slack_users, "interval", hours=24)  # nightly: re-link by email
        # Run once at startup so it works without manual commands
        try:
            sync_slack_users()
            sync_slack_presence()
        except Exception:
            pass
    scheduler.start()
