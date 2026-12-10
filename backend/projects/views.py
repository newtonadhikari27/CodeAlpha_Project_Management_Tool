"""Project & membership API views."""
from django.contrib.auth import get_user_model
from django.db.models import Count, Q
from rest_framework import status
from rest_framework.response import Response

from activity.services import log_activity
from activity.models import Activity
from api.permissions import get_role, get_project_or_403, require_role
from api.utils import broadcast_board_event, broadcast_activity, client_id, push_notification
from api.pagination import StandardPagination
from api.views import BaseAPIView
from notifications.services import notify
from projects.models import Project, ProjectMember
from projects.serializers import (
    AddMemberSerializer,
    ProjectDetailSerializer,
    ProjectListSerializer,
    ProjectMemberSerializer,
    ProjectWriteSerializer,
)

User = get_user_model()

# statuses that count as "in progress" work on the dashboard
ACTIVE_STATUSES = ('planning', 'active', 'on_hold')


def _user_projects_queryset(user):
    """Every project the user owns or is a member of, with list annotations."""
    return (
        Project.objects.filter(Q(owner=user) | Q(members__user=user))
        .distinct()
        .select_related('owner')
        .annotate(
            member_count=Count('members', distinct=True),
            task_total=Count('tasks', distinct=True),
            task_completed=Count(
                'tasks', filter=Q(tasks__status='completed'), distinct=True
            ),
        )
    )


class ProjectListView(BaseAPIView):
    """GET /api/projects/ — search, filter and paginate the user's projects."""

    def get(self, request):
        projects = _user_projects_queryset(request.user)

        search = request.query_params.get('search', '').strip()
        if search:
            projects = projects.filter(
                Q(name__icontains=search) | Q(description__icontains=search)
            )

        status_param = request.query_params.get('status', '').strip()
        if status_param:
            projects = projects.filter(status=status_param)

        ordering = request.query_params.get('ordering', '-updated_at')
        if ordering not in ('-updated_at', 'updated_at', '-created_at', 'created_at', 'name', '-name', 'due_date', '-due_date'):
            ordering = '-updated_at'
        projects = projects.order_by(ordering)

        paginator = StandardPagination()
        page = paginator.paginate_queryset(projects, request)
        return paginator.get_paginated_response(
            ProjectListSerializer(page, many=True, context={'request': request}).data
        )


class ProjectCreateView(BaseAPIView):
    """POST /api/projects/create/ — create a project (+ owner membership + default boards)."""

    def post(self, request):
        serializer = ProjectWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        project = serializer.save(owner=request.user)

        ProjectMember.objects.create(
            project=project, user=request.user, role=ProjectMember.ROLE_OWNER
        )
        from boards.services import create_default_boards

        create_default_boards(project)

        activity = log_activity(
            project, request.user, Activity.ACTION_PROJECT_CREATED,
            f'created the project "{project.name}"',
        )
        broadcast_board_event(
            project.id, 'project.created',
            ProjectDetailSerializer(project, context={'request': request}).data,
            client_id(request),
        )
        if activity:
            broadcast_activity(project.id, activity)

        return Response(
            ProjectDetailSerializer(project, context={'request': request}).data,
            status=status.HTTP_201_CREATED,
        )


class ProjectDetailView(BaseAPIView):
    """GET /api/projects/<id>/ — full project workspace data."""

    def get(self, request, pk):
        project = get_project_or_403(pk, request.user)
        return Response(
            ProjectDetailSerializer(project, context={'request': request}).data
        )


class ProjectUpdateView(BaseAPIView):
    """PUT|PATCH /api/projects/<id>/update/ — owner/admin only."""

    def put(self, request, pk):
        return self._update(request, pk)

    def patch(self, request, pk):
        return self._update(request, pk)

    def _update(self, request, pk):
        project = get_project_or_403(pk, request.user)
        require_role(request.user, project, 'admin')
        serializer = ProjectWriteSerializer(project, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()

        activity = log_activity(
            project, request.user, Activity.ACTION_PROJECT_UPDATED,
            f'updated the project details of "{project.name}"',
        )
        broadcast_board_event(
            project.id, 'project.updated',
            ProjectDetailSerializer(project, context={'request': request}).data,
            client_id(request),
        )
        if activity:
            broadcast_activity(project.id, activity)
        return Response(
            ProjectDetailSerializer(project, context={'request': request}).data
        )


class ProjectDeleteView(BaseAPIView):
    """DELETE /api/projects/<id>/delete/ — owner only."""

    def delete(self, request, pk):
        project = get_project_or_403(pk, request.user)
        require_role(request.user, project, 'owner')
        project_id, name = project.id, project.name
        project.delete()
        return Response(
            {'detail': f'Project "{name}" was deleted.'},
            status=status.HTTP_200_OK,
        )


class ProjectMembersView(BaseAPIView):
    """GET /api/projects/<id>/members/"""

    def get(self, request, pk):
        project = get_project_or_403(pk, request.user)
        members = project.members.select_related('user__profile')
        return Response(ProjectMemberSerializer(members, many=True).data)


class ProjectMemberAddView(BaseAPIView):
    """POST /api/projects/<id>/members/add/ — owner/admin only."""

    def post(self, request, pk):
        project = get_project_or_403(pk, request.user)
        require_role(request.user, project, 'admin')

        serializer = AddMemberSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        target = serializer.validated_data['target_user']
        role = serializer.validated_data['role']

        if ProjectMember.objects.filter(project=project, user=target).exists():
            return Response(
                {'detail': f'{target.username} is already a member of this project.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        membership = ProjectMember.objects.create(project=project, user=target, role=role)

        activity = log_activity(
            project, request.user, Activity.ACTION_MEMBER_ADDED,
            f'added {target.username} to the project as {role}',
        )
        notify(
            recipient=target,
            sender=request.user,
            message=f'{request.user.username} added you to the project "{project.name}".',
            notification_type='project_added',
            project=project,
        )
        if activity:
            broadcast_activity(project.id, activity)
        broadcast_board_event(
            project.id, 'members.updated',
            {'project_id': project.id}, client_id(request),
        )

        return Response(
            ProjectMemberSerializer(membership).data, status=status.HTTP_201_CREATED
        )


class ProjectMemberRemoveView(BaseAPIView):
    """DELETE /api/projects/<id>/members/<user_id>/"""

    def delete(self, request, pk, user_id):
        project = get_project_or_403(pk, request.user)
        target_membership = project.members.filter(user_id=user_id).first()
        if not target_membership:
            return Response(
                {'detail': 'This user is not a member of the project.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        if target_membership.role == ProjectMember.ROLE_OWNER:
            return Response(
                {'detail': 'The project owner cannot be removed.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        my_role = get_role(project, request.user)
        from api.permissions import ROLE_WEIGHT

        is_self = request.user.id == int(user_id)
        if not is_self and ROLE_WEIGHT.get(my_role, -1) <= ROLE_WEIGHT[target_membership.role]:
            require_role(request.user, project, 'owner')  # raises 403 with clear message

        target_username = target_membership.user.username
        target_membership.delete()

        activity = log_activity(
            project, request.user, Activity.ACTION_MEMBER_REMOVED,
            (f'left the project' if is_self else f'removed {target_username} from the project'),
        )
        if not is_self:
            notify(
                recipient=target_membership.user,
                sender=request.user,
                message=f'{request.user.username} removed you from the project "{project.name}".',
                notification_type='project_removed',
                project=project,
            )
        if activity:
            broadcast_activity(project.id, activity)
        broadcast_board_event(
            project.id, 'members.updated',
            {'project_id': project.id}, client_id(request),
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProjectMemberRoleView(BaseAPIView):
    """PATCH /api/projects/<id>/members/<user_id>/role/ — owner only."""

    def patch(self, request, pk, user_id):
        project = get_project_or_403(pk, request.user)
        require_role(request.user, project, 'owner')

        membership = project.members.filter(user_id=user_id).first()
        if not membership:
            return Response({'detail': 'Member not found.'}, status=status.HTTP_404_NOT_FOUND)
        if membership.role == ProjectMember.ROLE_OWNER:
            return Response(
                {'detail': 'The project owner role cannot be changed.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        new_role = request.data.get('role')
        if new_role not in (ProjectMember.ROLE_ADMIN, ProjectMember.ROLE_MEMBER):
            return Response(
                {'detail': 'Role must be "admin" or "member".'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        membership.role = new_role
        membership.save(update_fields=['role'])

        notify(
            recipient=membership.user,
            sender=request.user,
            message=f'{request.user.username} set your role to {new_role} in "{project.name}".',
            notification_type='project_updated',
            project=project,
        )
        activity = log_activity(
            project, request.user, Activity.ACTION_MEMBER_ROLE_CHANGED,
            f'changed the role of {membership.user.username} to {new_role}',
        )
        if activity:
            broadcast_activity(project.id, activity)
        return Response(ProjectMemberSerializer(membership).data)
