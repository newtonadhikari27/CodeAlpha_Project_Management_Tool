"""Attachment API views."""
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.response import Response

from activity.models import Activity
from activity.services import log_activity
from api.permissions import get_project_or_403, get_role
from api.utils import broadcast_board_event, broadcast_activity, client_id
from api.views import BaseAPIView
from attachments.models import Attachment
from attachments.serializers import AttachmentSerializer
from tasks.models import Task
from tasks.serializers import TaskListSerializer


def _get_task_or_403(task_id, user):
    task = Task.objects.select_related('project').filter(pk=task_id).first()
    if task is None:
        raise NotFound(detail='Task not found.')
    get_project_or_403(task.project_id, user)
    return task


class TaskAttachmentsView(BaseAPIView):
    """GET|POST /api/tasks/<task_id>/attachments/ (POST is multipart/form-data)."""

    def get(self, request, task_id):
        task = _get_task_or_403(task_id, request.user)
        return Response(
            AttachmentSerializer(task.attachments.all(), many=True).data
        )

    def post(self, request, task_id):
        task = _get_task_or_403(task_id, request.user)
        uploaded = request.FILES.get('file')
        if uploaded is None:
            return Response(
                {'detail': 'No file provided. Send multipart/form-data with a "file" field.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        attachment = Attachment(task=task, uploaded_by=request.user, file=uploaded)
        attachment.file_name = uploaded.name
        try:
            attachment.full_clean(exclude=['task', 'uploaded_by'])
        except Exception as exc:
            message = '; '.join(getattr(exc, 'messages', [str(exc)]))
            return Response({'detail': message}, status=status.HTTP_400_BAD_REQUEST)
        attachment.save()

        activity = log_activity(
            task.project, request.user, Activity.ACTION_ATTACHMENT_ADDED,
            f'attached "{attachment.file_name}" to task "{task.title}"',
        )
        broadcast_board_event(
            task.project_id, 'task.updated',
            TaskListSerializer(
                Task.objects.get(pk=task.id)
            ).data,
            client_id(request),
        )
        if activity:
            broadcast_activity(task.project_id, activity)
        return Response(
            AttachmentSerializer(attachment).data, status=status.HTTP_201_CREATED
        )


class AttachmentDetailView(BaseAPIView):
    """DELETE /api/attachments/<id>/ — uploader or project owner/admin."""

    def delete(self, request, pk):
        attachment = (
            Attachment.objects.select_related('task__project', 'uploaded_by')
            .filter(pk=pk)
            .first()
        )
        if attachment is None:
            return Response(
                {'detail': 'Attachment not found.'}, status=status.HTTP_404_NOT_FOUND
            )
        task = attachment.task
        get_project_or_403(task.project_id, request.user)
        allowed = (
            attachment.uploaded_by_id == request.user.id
            or get_role(task.project, request.user) in ('owner', 'admin')
        )
        if not allowed:
            return Response(
                {'detail': 'You do not have permission to delete this attachment.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        file_name = attachment.file_name
        attachment.file.delete(save=False)
        attachment.delete()

        activity = log_activity(
            task.project, request.user, Activity.ACTION_ATTACHMENT_ADDED,
            f'removed the attachment "{file_name}" from task "{task.title}"',
        )
        broadcast_board_event(
            task.project_id, 'task.updated',
            TaskListSerializer(Task.objects.get(pk=task.id)).data,
            client_id(request),
        )
        if activity:
            broadcast_activity(task.project_id, activity)
        return Response(
            {'detail': f'Attachment "{file_name}" deleted.'}, status=status.HTTP_200_OK
        )
