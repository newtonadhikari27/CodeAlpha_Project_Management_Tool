"""
Create "deadline approaching" notifications for tasks due soon.

Usage (manually or via cron, e.g. every morning at 08:00):
    python manage.py check_deadlines

Cron example:
    0 8 * * *  cd /path/to/backend && python manage.py check_deadlines
"""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from notifications.models import Notification
from notifications.services import notify
from tasks.models import Task

User = get_user_model()


class Command(BaseCommand):
    help = 'Notify assignees about tasks due within the next 48 hours.'

    def add_arguments(self, parser):
        parser.add_argument('--days', type=int, default=2,
                            help='Look this many days ahead (default: 2).')

    def handle(self, *args, **options):
        days = options['days']
        today = timezone.now().date()
        horizon = today + timedelta(days=days)

        tasks = (
            Task.objects.filter(due_date__isnull=False, due_date__lte=horizon)
            .exclude(status=Task.STATUS_COMPLETED)
            .exclude(assigned_to=None)
            .select_related('project', 'assigned_to')
        )

        created = 0
        for task in tasks:
            already_notified = Notification.objects.filter(
                recipient=task.assigned_to,
                task=task,
                notification_type=Notification.TYPE_DEADLINE,
            ).exists()
            if already_notified:
                continue

            days_left = (task.due_date - today).days
            when = (
                'today' if days_left == 0
                else f'tomorrow' if days_left == 1
                else f'in {days_left} days'
            )
            notify(
                recipient=task.assigned_to,
                sender=None,
                message=f'Task "{task.title}" is due {when} ({task.due_date}).',
                notification_type=Notification.TYPE_DEADLINE,
                project=task.project,
                task=task,
            )
            created += 1

        self.stdout.write(self.style.SUCCESS(
            f'{created} deadline notification(s) created for tasks due by {horizon}.'
        ))
