"""Dashboard endpoints: GET /api/dashboard/ and GET /api/dashboard/my-tasks/."""
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework.response import Response

from api.serializers import UserLiteSerializer
from api.views import BaseAPIView
from notifications.serializers import NotificationSerializer
from projects.models import Project
from projects.serializers import ProjectListSerializer
from tasks.models import Task
from tasks.serializers import TaskListSerializer

ACTIVE_STATUSES = ('planning', 'active', 'on_hold')


class DashboardView(BaseAPIView):
    """Aggregated dashboard payload for the logged-in user."""

    def get(self, request):
        user = request.user
        now = timezone.now()
        today = now.date()

        projects = (
            Project.objects.filter(Q(owner=user) | Q(members__user=user))
            .distinct()
            .annotate(
                member_count=Count('members', distinct=True),
                task_total=Count('tasks', distinct=True),
                task_completed=Count(
                    'tasks', filter=Q(tasks__status='completed'), distinct=True
                ),
            )
        )

        total_projects = projects.count()
        active_projects = projects.filter(status__in=ACTIVE_STATUSES).count()
        completed_projects = projects.filter(status='completed').count()

        my_pending_tasks = Task.objects.filter(
            assigned_to=user
        ).exclude(status='completed')
        pending_count = my_pending_tasks.count()

        my_tasks = (
            Task.objects.filter(assigned_to=user)
            .select_related('project', 'board', 'assigned_to', 'created_by')
            .order_by('-updated_at')[:8]
        )

        upcoming_deadlines = (
            Task.objects.filter(
                assigned_to=user,
                due_date__isnull=False,
                due_date__gte=today,
            )
            .exclude(status='completed')
            .select_related('project', 'board', 'assigned_to', 'created_by')
            .order_by('due_date')[:5]
        )

        recent_projects = projects.order_by('-updated_at')[:5]
        recent_notifications = user.notifications.select_related(
            'sender', 'project', 'task'
        )[:5]

        return Response(
            {
                'user': UserLiteSerializer(user).data,
                'stats': {
                    'total_projects': total_projects,
                    'active_projects': active_projects,
                    'completed_projects': completed_projects,
                    'pending_tasks': pending_count,
                },
                'my_tasks': TaskListSerializer(my_tasks, many=True).data,
                'upcoming_deadlines': TaskListSerializer(
                    upcoming_deadlines, many=True
                ).data,
                'recent_projects': ProjectListSerializer(
                    recent_projects, many=True, context={'request': request, 'user': user}
                ).data,
                'recent_notifications': NotificationSerializer(
                    recent_notifications, many=True
                ).data,
                'generated_at': now,
            }
        )


class MyTasksView(BaseAPIView):
    """Paginated list of every task assigned to the logged-in user."""

    def get(self, request):
        from django.db.models import DateField
        from django.db.models.functions import Cast

        from api.pagination import StandardPagination

        user = request.user
        tasks = (
            Task.objects.filter(assigned_to=user)
            .select_related('project', 'board', 'assigned_to', 'created_by')
            .annotate(due_date_iso=Cast('due_date', DateField()))
        )

        search = request.query_params.get('search', '').strip()
        if search:
            tasks = tasks.filter(Q(title__icontains=search) | Q(description__icontains=search))

        status_param = request.query_params.get('status', '').strip()
        if status_param:
            tasks = tasks.filter(status=status_param)

        priority_param = request.query_params.get('priority', '').strip()
        if priority_param:
            tasks = tasks.filter(priority=priority_param)

        ordering = request.query_params.get('ordering', '-created_at')
        allowed = {'created_at', '-created_at', 'due_date', '-due_date', 'priority', '-priority'}
        if ordering not in allowed:
            ordering = '-created_at'
        if 'due_date' in ordering:
            tasks = tasks.order_by(ordering.replace('due_date', 'due_date_iso'))
        else:
            tasks = tasks.order_by(ordering)

        paginator = StandardPagination()
        page = paginator.paginate_queryset(tasks, request)
        return paginator.get_paginated_response(
            TaskListSerializer(page, many=True).data
        )
