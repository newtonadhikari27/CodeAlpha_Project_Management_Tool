"""
Real-time broadcast helpers.

REST views call these after mutating data so every authorized member who is
connected through a WebSocket receives the change without refreshing.

Every send is wrapped in try/except: if the channel layer is unavailable
(e.g. Redis down in production), the REST API must keep working.
"""
import logging

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer

logger = logging.getLogger('taskflow')


def _send(group_name, message):
    try:
        layer = get_channel_layer()
        if layer is None:
            return
        async_to_sync(layer.group_send)(group_name, message)
    except Exception:  # pragma: no cover - depends on runtime infra
        logger.warning('Could not broadcast to channel group %s', group_name, exc_info=True)


def client_id(request):
    """Clients tag their own mutations with X-Client-Id to skip echo events."""
    if request is None:
        return None
    return request.headers.get('X-Client-Id')


def project_group(project_id, suffix):
    return f'project_{project_id}_{suffix}'


def user_group(user_id):
    return f'user_{user_id}_notifications'


def broadcast_board_event(project_id, event, payload, client_id=None):
    """task/board changes -> ws/projects/<id>/board/"""
    _send(
        project_group(project_id, 'board'),
        {'type': 'board.event', 'event': event, 'payload': payload, 'client_id': client_id},
    )


def broadcast_comment_event(project_id, event, payload, client_id=None):
    """comment changes -> ws/projects/<id>/comments/"""
    _send(
        project_group(project_id, 'comments'),
        {'type': 'comment.event', 'event': event, 'payload': payload, 'client_id': client_id},
    )


def broadcast_activity(project_id, activity):
    """activity feed -> ws/projects/<id>/activity/"""
    from activity.serializers import ActivitySerializer

    _send(
        project_group(project_id, 'activity'),
        {'type': 'activity.event', 'payload': ActivitySerializer(activity).data},
    )


def push_notification(notification):
    """personal notification -> ws/notifications/"""
    from notifications.serializers import NotificationSerializer

    _send(
        user_group(notification.recipient_id),
        {'type': 'notification.event', 'payload': NotificationSerializer(notification).data},
    )
