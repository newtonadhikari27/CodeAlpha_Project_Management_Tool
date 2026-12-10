"""Comment API views (task discussions)."""
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.response import Response

from activity.models import Activity
from activity.services import log_activity
from api.permissions import get_project_or_403, get_role
from api.utils import broadcast_comment_event, broadcast_activity, client_id
from api.views import BaseAPIView
from comments.models import Comment
from comments.serializers import CommentSerializer
from notifications.services import notify
from tasks.models import Task


def _get_task_or_403(task_id, user):
    task = Task.objects.select_related('project').filter(pk=task_id).first()
    if task is None:
        raise NotFound(detail='Task not found.')
    get_project_or_403(task.project_id, user)
    return task


class TaskCommentsView(BaseAPIView):
    """GET|POST /api/tasks/<task_id>/comments/"""

    def get(self, request, task_id):
        task = _get_task_or_403(task_id, request.user)
        comments = task.comments.select_related('user__profile')
        serializer = CommentSerializer(
            comments, many=True, context={'request': request}
        )
        return Response(serializer.data)

    def post(self, request, task_id):
        task = _get_task_or_403(task_id, request.user)
        content = (request.data.get('content') or '').strip()
        if not content:
            return Response(
                {'detail': 'Comment content cannot be empty.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if len(content) > 2000:
            return Response(
                {'detail': 'Comment is too long (max 2000 characters).'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        comment = Comment.objects.create(task=task, user=request.user, content=content)

        activity = log_activity(
            task.project, request.user, Activity.ACTION_COMMENT_ADDED,
            f'commented on task "{task.title}"',
        )
        broadcast_comment_event(
            task.project_id, 'comment.created',
            CommentSerializer(comment, context={'request': request}).data,
            client_id(request),
        )
        if activity:
            broadcast_activity(task.project_id, activity)

        # notify task creator + assignee (never the author) and @mentions
        recipients = set()
        if task.created_by and task.created_by != request.user:
            recipients.add(task.created_by)
        if task.assigned_to and task.assigned_to != request.user:
            recipients.add(task.assigned_to)
        for mentioned in comment.mentioned_users():
            if (
                mentioned != request.user
                and get_role(task.project, mentioned) is not None
            ):
                recipients.add(mentioned)

        for recipient in recipients:
            is_mention = f'@{recipient.username}' in content
            notify(
                recipient=recipient,
                sender=request.user,
                message=(
                    f'{request.user.username} mentioned you on "{task.title}".'
                    if is_mention
                    else f'{request.user.username} commented on your task "{task.title}".'
                ),
                notification_type='mention' if is_mention else 'comment_added',
                project=task.project,
                task=task,
            )

        return Response(
            CommentSerializer(comment, context={'request': request}).data,
            status=status.HTTP_201_CREATED,
        )


class CommentDetailView(BaseAPIView):
    """PUT|DELETE /api/comments/<id>/"""

    def _get_comment_or_403(self, comment_id, user):
        comment = Comment.objects.select_related('task__project', 'user').filter(
            pk=comment_id
        ).first()
        if comment is None:
            raise NotFound(detail='Comment not found.')
        get_project_or_403(comment.task.project_id, user)
        return comment

    def put(self, request, pk):
        comment = self._get_comment_or_403(pk, request.user)
        if comment.user_id != request.user.id:
            return Response(
                {'detail': 'You can only edit your own comments.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        content = (request.data.get('content') or '').strip()
        if not content:
            return Response(
                {'detail': 'Comment content cannot be empty.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        comment.content = content
        comment.save(update_fields=['content', 'updated_at'])

        broadcast_comment_event(
            comment.task.project_id, 'comment.updated',
            CommentSerializer(comment, context={'request': request}).data,
            client_id(request),
        )
        return Response(CommentSerializer(comment, context={'request': request}).data)

    def delete(self, request, pk):
        comment = self._get_comment_or_403(pk, request.user)
        is_author = comment.user_id == request.user.id
        is_moderator = get_role(comment.task.project, request.user) in ('owner', 'admin')
        if not (is_author or is_moderator):
            return Response(
                {'detail': 'You can only delete your own comments.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        task, comment_id = comment.task, comment.id
        comment.delete()
        broadcast_comment_event(
            task.project_id, 'comment.deleted',
            {'id': comment_id, 'task': task.id}, client_id(request),
        )
        return Response(status=status.HTTP_204_NO_CONTENT)
