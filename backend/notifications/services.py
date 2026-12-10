"""Notification services: create + push over WebSocket."""
from api.utils import push_notification
from notifications.models import Notification


def notify(recipient, sender=None, message='', notification_type='task_updated',
           project=None, task=None):
    """Create a notification and push it to the recipient's WebSocket group.

    Notifications are never created for the actor themselves."""
    if recipient is None or recipient == sender:
        return None
    notification = Notification.objects.create(
        recipient=recipient,
        sender=sender,
        project=project,
        task=task,
        message=(message or '')[:255],
        notification_type=notification_type,
    )
    push_notification(notification)
    return notification
