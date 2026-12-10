"""
Django Channels WebSocket consumers for TaskFlow.

Endpoints (see api/routing.py):
  ws/projects/<project_id>/board/      real-time board / task updates
  ws/projects/<project_id>/comments/   real-time task discussions
  ws/projects/<project_id>/activity/   real-time project activity feed
  ws/notifications/                    real-time personal notifications

Authentication: Simple JWT access token passed as ``?token=<access>`` query
parameter (browsers cannot add headers to WebSocket connections).
Authorization: only authenticated project members may join project groups.
"""
import logging
from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.db import close_old_connections
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError

logger = logging.getLogger('taskflow.ws')

CLOSE_UNAUTHENTICATED = 4001
CLOSE_FORBIDDEN = 4003


def user_from_token(raw_token):
    """Validate a Simple JWT access token, return the user or None."""
    if not raw_token:
        return None
    try:
        jwt_auth = JWTAuthentication()
        validated = jwt_auth.get_validated_token(raw_token)
        return jwt_auth.get_user(validated)
    except (InvalidToken, TokenError):
        return None


def token_from_scope(scope):
    params = parse_qs(scope.get('query_string', b'').decode())
    return (params.get('token') or [None])[0]


class TaskFlowConsumerMixin:
    """Common JSON plumbing: ping/pong + safe handling of unknown types."""

    async def receive_json(self, content, **kwargs):
        msg_type = content.get('type')
        if msg_type == 'ping':
            await self.send_json({'type': 'pong'})
            return
        try:
            await self.handle_message(msg_type, content)
        except Exception:
            logger.exception('Error while processing WebSocket message')
            await self.send_json({'type': 'error', 'detail': 'Could not process message.'})

    async def handle_message(self, msg_type, content):
        if msg_type:
            await self.send_json({'type': 'error', 'detail': f'Unsupported message type: {msg_type}'})


class BaseProjectConsumer(TaskFlowConsumerMixin, AsyncJsonWebsocketConsumer):
    """Base for project-scoped consumers (auth + membership + group join)."""

    group_suffix = None

    async def connect(self):
        try:
            self.project_id = int(self.scope['url_route']['kwargs']['project_id'])
        except (KeyError, TypeError, ValueError):
            await self.close(code=CLOSE_UNAUTHENTICATED)
            return

        user = self.scope.get('user')
        if user is None or not getattr(user, 'is_authenticated', False):
            user = await database_sync_to_async(user_from_token)(
                token_from_scope(self.scope)
            )
        if user is None:
            await self.close(code=CLOSE_UNAUTHENTICATED)
            return

        self.user = user
        is_member = await self._is_member()  # method is already sync_to_async wrapped
        if not is_member:
            await self.close(code=CLOSE_FORBIDDEN)
            return

        self.group_name = f'project_{self.project_id}_{self.group_suffix}'
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()
        await self.send_json(
            {'type': 'connected', 'group': self.group_name, 'user': user.username}
        )

    @database_sync_to_async
    def _is_member(self):
        close_old_connections()
        from projects.models import Project

        return Project.objects.filter(
            pk=self.project_id, owner=self.user
        ).exists() or Project.objects.filter(pk=self.project_id, members__user=self.user).exists()

    async def disconnect(self, code):
        if hasattr(self, 'group_name'):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)


class BoardConsumer(BaseProjectConsumer):
    """Real-time Kanban board updates (also accepts validated task moves)."""

    group_suffix = 'board'

    async def board_event(self, event):
        """Relay broadcasts sent by REST views / other consumers."""
        await self.send_json(event)

    async def handle_message(self, msg_type, content):
        if msg_type == 'task.move':
            await self._handle_task_move(content)
            return
        await super().handle_message(msg_type, content)

    async def _handle_task_move(self, content):
        try:
            task_id = int(content.get('task_id'))
        except (TypeError, ValueError):
            await self.send_json({'type': 'error', 'detail': 'task_id must be an integer.'})
            return

        board_id = content.get('board') or content.get('board_id')
        position = content.get('position')
        if position is not None:
            try:
                position = int(position)
            except (TypeError, ValueError):
                await self.send_json({'type': 'error', 'detail': 'position must be an integer.'})
                return

        task, error = await self._apply_move(task_id, board_id, position)
        if error:
            await self.send_json({'type': 'error', 'detail': error})
            return

        # _apply_move already serialized the task inside a sync thread
        # (serializing here would hit the ORM from the async context).
        await self.channel_layer.group_send(
            self.group_name,
            {
                'type': 'board.event',
                'event': 'task.updated',
                'payload': task,
                'client_id': content.get('client_id'),
            },
        )

    @database_sync_to_async
    def _apply_move(self, task_id, board_id, position):
        """Apply the move and return the serialized card (sync context)."""
        close_old_connections()
        from boards.models import Board
        from tasks.models import Task
        from tasks.serializers import TaskListSerializer
        from tasks.services import apply_move

        task = Task.objects.filter(pk=task_id, project_id=self.project_id).first()
        if not task:
            return None, 'Task not found in this project.'
        board = task.board
        if board_id:
            board = Board.objects.filter(pk=board_id, project_id=self.project_id).first()
            if not board:
                return None, 'Invalid board for this project.'
        if board is None:
            return None, 'Task has no board column.'
        apply_move(task, board, position)
        task.refresh_from_db()
        return TaskListSerializer(task).data, None


class CommentsConsumer(BaseProjectConsumer):
    """Real-time task discussion updates."""

    group_suffix = 'comments'

    async def comment_event(self, event):
        await self.send_json(event)


class ActivityConsumer(BaseProjectConsumer):
    """Real-time project activity feed."""

    group_suffix = 'activity'

    async def activity_event(self, event):
        await self.send_json(event)


class NotificationConsumer(TaskFlowConsumerMixin, AsyncJsonWebsocketConsumer):
    """Real-time personal notifications (group: user_<id>_notifications)."""

    async def connect(self):
        user = self.scope.get('user')
        if user is None or not getattr(user, 'is_authenticated', False):
            user = await database_sync_to_async(user_from_token)(
                token_from_scope(self.scope)
            )
        if user is None:
            await self.close(code=CLOSE_UNAUTHENTICATED)
            return

        self.user = user
        self.group_name = f'user_{user.id}_notifications'
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()
        unread = await self._unread_count()  # already sync_to_async wrapped
        await self.send_json({'type': 'notification.state', 'unread': unread})

    @database_sync_to_async
    def _unread_count(self):
        close_old_connections()
        from notifications.models import Notification

        return Notification.objects.filter(recipient=self.user, is_read=False).count()

    async def disconnect(self, code):
        if hasattr(self, 'group_name'):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def notification_event(self, event):
        await self.send_json(event)
