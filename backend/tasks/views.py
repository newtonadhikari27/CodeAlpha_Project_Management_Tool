"""Task CRUD + status/assign endpoints (with real-time broadcasts)."""
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.response import Response

from activity.models import Activity
from activity.services import log_activity
from api.permissions import get_role, get_project_or_403
from api.utils import broadcast_board_event, broadcast_activity, client_id
from api.pagination import StandardPagination
from api.views import BaseAPIView
from boards.models import Board
from boards.services import resequence_board
from notifications.services import notify
from tasks.models import Task
from tasks.serializers import TaskDetailSerializer, TaskListSerializer, TaskWriteSerializer
from tasks.services import can_delete_task, can_edit_task, next_position


def _get_task_or_403(task_id, user):
    task = Task.objects.select_related('project').filter(pk=task_id).first()
    if task is None:
        raise NotFound(detail='Task not found.')
    get_project_or_403(task.project_id, user)
    return task


def _base_task_queryset():
    return Task.objects.select_related(
        'project', 'board', 'assigned_to', 'created_by'
    ).annotate(
        comment_count=Count('comments', distinct=True),
        attachment_count=Count('attachments', distinct=True),
    )


class ProjectTasksView(BaseAPIView):
    """GET /api/projects/<project_id>/tasks/ — search/filter/sort the board's tasks."""

    def get(self, request, project_id):
        project = get_project_or_403(project_id, request.user)
        tasks = _base_task_queryset().filter(project=project)

        search = request.query_params.get('search', '').strip()
        if search:
            tasks = tasks.filter(
                Q(title__icontains=search) | Q(description__icontains=search)
            )

        assignee_param = request.query_params.get('assignee', '').strip()
        if assignee_param:
            if assignee_param.lower() == 'me':
                tasks = tasks.filter(assigned_to=request.user)
            elif assignee_param.lower() in ('unassigned', 'none'):
                tasks = tasks.filter(assigned_to__isnull=True)
            else:
                tasks = tasks.filter(assigned_to__username__iexact=assignee_param)

        priority_param = request.query_params.get('priority', '').strip()
        if priority_param:
            tasks = tasks.filter(priority=priority_param)

        status_param = request.query_params.get('status', '').strip()
        if status_param:
            tasks = tasks.filter(status=status_param)

        board_param = request.query_params.get('board', '').strip()
        if board_param.isdigit():
            tasks = tasks.filter(board_id=int(board_param))

        if request.query_params.get('overdue', '').lower() in ('1', 'true', 'yes'):
            tasks = tasks.filter(
                due_date__lt=timezone.now().date()
            ).exclude(status=Task.STATUS_COMPLETED)

        ordering = request.query_params.get('ordering', 'position')
        allowed = (
            'position', '-position', 'created_at', '-created_at',
            'due_date', '-due_date', 'priority', '-priority', 'title', '-title',
        )
        if ordering not in allowed:
            ordering = 'position'
        tasks = tasks.order_by(ordering, 'id')

        page_size = request.query_params.get('page_size')
        if page_size:  # board views request a big page to render all cards
            paginator = StandardPagination()
            page = paginator.paginate_queryset(tasks, request)
            return paginator.get_paginated_response(
                TaskListSerializer(page, many=True).data
            )
        return Response(TaskListSerializer(tasks, many=True).data)


class TaskCreateView(BaseAPIView):
    """POST /api/tasks/create/"""

    def post(self, request):
        project_id = request.data.get('project')
        if not project_id:
            return Response(
                {'detail': 'The "project" field is required.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        project = get_project_or_403(project_id, request.user)

        serializer = TaskWriteSerializer(data=request.data, context={'project': project})
        serializer.is_valid(raise_exception=True)

        board = None
        board_id = request.data.get('board')
        if board_id:
            board = Board.objects.filter(pk=board_id, project=project).first()
            if board is None:
                return Response(
                    {'detail': 'Invalid board for this project.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        if board is None:
            board = project.boards.order_by('position', 'id').first()

        task = serializer.save(
            project=project,
            board=board,
            created_by=request.user,
            # keep task status in sync with the column it lands in
            status=(board.status_key or Task.STATUS_TODO) if board else Task.STATUS_TODO,
            position=next_position(board) if board else 0,
        )

        activity = log_activity(
            project, request.user, Activity.ACTION_TASK_CREATED,
            f'created task "{task.title}"',
        )
        broadcast_board_event(
            project.id, 'task.created',
            TaskListSerializer(task).data, client_id(request),
        )
        if activity:
            broadcast_activity(project.id, activity)

        if task.assigned_to and task.assigned_to != request.user:
            notify(
                recipient=task.assigned_to,
                sender=request.user,
                message=f'{request.user.username} assigned you a new task: "{task.title}".',
                notification_type='task_assigned',
                project=project,
                task=task,
            )
            assign_activity = log_activity(
                project, request.user, Activity.ACTION_TASK_ASSIGNED,
                f'assigned task "{task.title}" to {task.assigned_to.username}',
            )
            if assign_activity:
                broadcast_activity(project.id, assign_activity)

        return Response(
            TaskDetailSerializer(task, context={'request': request}).data,
            status=status.HTTP_201_CREATED,
        )


class TaskDetailView(BaseAPIView):
    """GET /api/tasks/<id>/"""

    def get(self, request, pk):
        task = _get_task_or_403(pk, request.user)
        return Response(
            TaskDetailSerializer(task, context={'request': request}).data
        )


class TaskUpdateView(BaseAPIView):
    """PUT|PATCH /api/tasks/<id>/update/ — role-based permission."""

    def put(self, request, pk):
        return self._update(request, pk)

    def patch(self, request, pk):
        return self._update(request, pk)

    def _update(self, request, pk):
        task = _get_task_or_403(pk, request.user)
        if not can_edit_task(task, request.user):
            return Response(
                {'detail': 'You do not have permission to edit this task.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        project = task.project
        old_status, old_priority = task.status, task.priority
        old_assignee = task.assigned_to
        old_due = task.due_date

        serializer = TaskWriteSerializer(task, data=request.data, partial=True, context={'project': project})
        serializer.is_valid(raise_exception=True)
        task = serializer.save()

        # board re-assignment on update (optional)
        board_id = request.data.get('board')
        if board_id:
            board = Board.objects.filter(pk=board_id, project=project).first()
            if board is None:
                return Response(
                    {'detail': 'Invalid board for this project.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            task.board = board
            if board.status_key:
                task.status = board.status_key
            task.save(update_fields=['board', 'status', 'updated_at'])

        changes = []
        if task.status != old_status:
            changes.append(f'status {old_status} → {task.status}')
        if task.priority != old_priority:
            changes.append(f'priority {old_priority} → {task.priority}')
        if task.due_date != old_due:
            changes.append('deadline')

        if changes:
            activity = log_activity(
                project, request.user, Activity.ACTION_TASK_UPDATED,
                f'updated task "{task.title}" ({", ".join(changes)})',
            )
            if activity:
                broadcast_activity(project.id, activity)
            if task.status != old_status:
                status_activity = log_activity(
                    project, request.user, Activity.ACTION_TASK_STATUS_CHANGED,
                    f'moved task "{task.title}" to {task.get_status_display()}',
                )
                if status_activity:
                    broadcast_activity(project.id, status_activity)
                # notify creator + assignee about the status change
                for recipient in {task.created_by, task.assigned_to}:
                    if recipient and recipient != request.user:
                        notify(
                            recipient=recipient,
                            sender=request.user,
                            message=(
                                f'{request.user.username} moved task "{task.title}" '
                                f'to {task.get_status_display()}.'
                            ),
                            notification_type='task_status_changed',
                            project=project,
                            task=task,
                        )
        elif task.assigned_to == old_assignee:
            activity = log_activity(
                project, request.user, Activity.ACTION_TASK_UPDATED,
                f'updated task "{task.title}"',
            )
            if activity:
                broadcast_activity(project.id, activity)

        # (re)assignment through the generic update endpoint
        if task.assigned_to_id != (old_assignee.id if old_assignee else None):
            self._notify_assignment(project, task, request.user, old_assignee)

        broadcast_board_event(
            project.id, 'task.updated',
            TaskListSerializer(task).data, client_id(request),
        )
        return Response(TaskDetailSerializer(task, context={'request': request}).data)

    @staticmethod
    def _notify_assignment(project, task, actor, old_assignee):
        activity = log_activity(
            project, actor, Activity.ACTION_TASK_ASSIGNED,
            f'assigned task "{task.title}" to '
            + (task.assigned_to.username if task.assigned_to else 'nobody'),
        )
        if activity:
            broadcast_activity(project.id, activity)
        if task.assigned_to and task.assigned_to != actor:
            notify(
                recipient=task.assigned_to,
                sender=actor,
                message=f'{actor.username} assigned you a task: "{task.title}".',
                notification_type='task_assigned',
                project=project,
                task=task,
            )


class TaskDeleteView(BaseAPIView):
    """DELETE /api/tasks/<id>/delete/ — creator or owner/admin."""

    def delete(self, request, pk):
        task = _get_task_or_403(pk, request.user)
        if not can_delete_task(task, request.user):
            return Response(
                {'detail': 'You do not have permission to delete this task.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        project, title = task.project, task.title
        task.delete()
        if task.board_id:
            board = Board.objects.filter(pk=task.board_id).first()
            if board:
                resequence_board(board)

        activity = log_activity(
            project, request.user, Activity.ACTION_TASK_DELETED,
            f'deleted task "{title}"',
        )
        broadcast_board_event(
            project.id, 'task.deleted', {'task_id': int(pk)}, client_id(request),
        )
        if activity:
            broadcast_activity(project.id, activity)
        return Response(
            {'detail': f'Task "{title}" was deleted.'}, status=status.HTTP_200_OK
        )


class TaskStatusView(BaseAPIView):
    """PATCH /api/tasks/<id>/status/ — move a card (status / column / position)."""

    def patch(self, request, pk):
        task = _get_task_or_403(pk, request.user)
        project = task.project

        new_status = request.data.get('status')
        if new_status is not None:
            if new_status not in dict(Task.STATUS_CHOICES):
                return Response(
                    {'detail': f'"status" must be one of: {", ".join(dict(Task.STATUS_CHOICES))}.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        board_id = request.data.get('board')
        board = task.board
        if board_id is not None:
            if not str(board_id).isdigit():
                return Response(
                    {'detail': '"board" must be a board id.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            board = Board.objects.filter(pk=int(board_id), project=project).first()
            if board is None:
                return Response(
                    {'detail': 'Invalid board for this project.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        if board is None:
            board = project.boards.order_by('position', 'id').first()

        position = request.data.get('position')
        if position is not None:
            try:
                position = int(position)
            except (TypeError, ValueError):
                return Response(
                    {'detail': '"position" must be an integer.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        old_status, old_board = task.status, task.board_id

        from tasks.services import apply_move

        task = apply_move(task, board, position)
        if new_status and not board.status_key:
            # custom column without status mapping -> use the explicit status
            task.status = new_status
            task.save(update_fields=['status', 'updated_at'])
        task = _base_task_queryset().get(pk=task.pk)

        if task.status != old_status:
            activity = log_activity(
                project, request.user, Activity.ACTION_TASK_STATUS_CHANGED,
                f'moved task "{task.title}" to {task.get_status_display()}',
            )
            if activity:
                broadcast_activity(project.id, activity)
            for recipient in {task.created_by, task.assigned_to}:
                if recipient and recipient != request.user:
                    notify(
                        recipient=recipient,
                        sender=request.user,
                        message=(
                            f'{request.user.username} moved task "{task.title}" '
                            f'to {task.get_status_display()}.'
                        ),
                        notification_type='task_status_changed',
                        project=project,
                        task=task,
                    )

        broadcast_board_event(
            project.id, 'task.updated',
            {
                'task': TaskListSerializer(task).data,
                'previous_status': old_status,
                'moved_between_boards': old_board != task.board_id,
            },
            client_id(request),
        )
        return Response(TaskDetailSerializer(task, context={'request': request}).data)


class TaskAssignView(BaseAPIView):
    """PATCH /api/tasks/<id>/assign/ — set or clear the assignee."""

    def patch(self, request, pk):
        task = _get_task_or_403(pk, request.user)
        if not can_edit_task(task, request.user):
            return Response(
                {'detail': 'You do not have permission to assign this task.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        project = task.project

        if 'assignee' not in request.data:
            return Response(
                {'detail': 'Provide "assignee" (username, id or null to unassign).'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        assignee_value = request.data.get('assignee')
        old_assignee = task.assigned_to
        if assignee_value in (None, '', 'null', 'none'):
            new_assignee = None
        else:
            target = None
            if str(assignee_value).isdigit():
                target = project.members.filter(user_id=int(assignee_value)).select_related('user').first()
            else:
                target = project.members.filter(
                    user__username__iexact=str(assignee_value)
                ).select_related('user').first()
            if target is None:
                return Response(
                    {'detail': 'The assignee must be a member of this project.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            new_assignee = target.user

        task.assigned_to = new_assignee
        task.save(update_fields=['assigned_to', 'updated_at'])
        task = _base_task_queryset().get(pk=task.pk)

        TaskUpdateView._notify_assignment(project, task, request.user, old_assignee)
        broadcast_board_event(
            project.id, 'task.updated',
            TaskListSerializer(task).data, client_id(request),
        )
        return Response(TaskDetailSerializer(task, context={'request': request}).data)
