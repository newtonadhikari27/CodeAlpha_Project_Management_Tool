"""Board CRUD API views."""
from django.db.models import Count
from rest_framework import status
from rest_framework.response import Response

from activity.models import Activity
from activity.services import log_activity
from api.permissions import get_project_or_403, require_role
from api.utils import broadcast_board_event, client_id
from api.views import BaseAPIView
from boards.models import Board
from boards.serializers import BoardSerializer, BoardWriteSerializer
from boards.services import reassign_board_tasks
from tasks.serializers import TaskListSerializer


class ProjectBoardsView(BaseAPIView):
    """GET /api/projects/<project_id>/boards/"""

    def get(self, request, project_id):
        project = get_project_or_403(project_id, request.user)
        boards = project.boards.annotate(task_count=Count('tasks', distinct=True))
        return Response(BoardSerializer(boards, many=True).data)


class BoardCreateView(BaseAPIView):
    """POST /api/projects/<project_id>/boards/create/"""

    def post(self, request, project_id):
        project = get_project_or_403(project_id, request.user)
        serializer = BoardWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        name = serializer.validated_data['name']
        if project.boards.filter(name__iexact=name).exists():
            return Response(
                {'detail': f'A column named "{name}" already exists on this board.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        next_position = project.boards.count()

        board = Board.objects.create(
            project=project,
            name=name,
            position=serializer.validated_data.get('position', next_position),
            status_key=serializer.validated_data.get('status_key', ''),
        )
        activity = log_activity(
            project, request.user, Activity.ACTION_BOARD_CREATED,
            f'created the board column "{board.name}"',
        )
        broadcast_board_event(
            project.id, 'board.created',
            BoardSerializer(board).data, client_id(request),
        )
        if activity:
            from api.utils import broadcast_activity

            broadcast_activity(project.id, activity)
        return Response(BoardSerializer(board).data, status=status.HTTP_201_CREATED)


class BoardDetailViewMixin(BaseAPIView):
    """Shared board fetch for update/delete views."""

    def _get_board(self, board_id, user):
        board = Board.objects.select_related('project').filter(pk=board_id).first()
        if board is None:
            from rest_framework.exceptions import NotFound

            raise NotFound(detail='Board not found.')
        # membership check on the related project (403 for non-members)
        get_project_or_403(board.project_id, user)
        return board


class BoardUpdateView(BoardDetailViewMixin):
    """PUT|PATCH /api/boards/<id>/update/"""

    def put(self, request, pk):
        return self._update(request, pk)

    def patch(self, request, pk):
        return self._update(request, pk)

    def _update(self, request, pk):
        board = self._get_board(pk, request.user)
        serializer = BoardWriteSerializer(board, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        new_name = serializer.validated_data.get('name')
        if new_name and board.project.boards.filter(name__iexact=new_name).exclude(pk=board.pk).exists():
            return Response(
                {'detail': f'A column named "{new_name}" already exists on this board.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        board = serializer.save()
        # Renaming/re-mapping a column may change the status of its tasks:
        # if status_key changed, sync tasks' statuses to keep progress accurate.
        if 'status_key' in serializer.validated_data:
            status_key = board.status_key
            if status_key:
                board.tasks.exclude(status=status_key).update(status=status_key)

        activity = log_activity(
            board.project, request.user, Activity.ACTION_BOARD_UPDATED,
            f'updated the board column "{board.name}"',
        )
        broadcast_board_event(
            board.project_id, 'board.updated',
            BoardSerializer(board).data, client_id(request),
        )
        if activity:
            from api.utils import broadcast_activity

            broadcast_activity(board.project_id, activity)
        return Response(BoardSerializer(board).data)


class BoardDeleteView(BoardDetailViewMixin):
    """DELETE /api/boards/<id>/delete/ — owner/admin; tasks are reassigned."""

    def delete(self, request, pk):
        board = self._get_board(pk, request.user)
        project = board.project
        require_role(request.user, project, 'admin')

        if project.boards.count() <= 1:
            return Response(
                {'detail': 'A project must keep at least one board column.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        moved = reassign_board_tasks(board)
        project_id, name = project.id, board.name
        board.delete()

        activity = log_activity(
            project, request.user, Activity.ACTION_BOARD_DELETED,
            f'deleted the board column "{name}"',
        )
        broadcast_board_event(
            project_id, 'board.deleted',
            {'board_id': int(pk), 'moved_tasks': moved}, client_id(request),
        )
        if activity:
            from api.utils import broadcast_activity

            broadcast_activity(project_id, activity)

        # let clients refresh moved task cards
        from tasks.models import Task

        refreshed = Task.objects.filter(project_id=project_id).order_by('-updated_at')[:20]
        broadcast_board_event(
            project_id, 'tasks.refreshed',
            {'tasks': TaskListSerializer(refreshed, many=True).data}, client_id(request),
        )
        return Response(
            {'detail': f'Column "{name}" deleted; {moved} task(s) reassigned.'},
            status=status.HTTP_200_OK,
        )
