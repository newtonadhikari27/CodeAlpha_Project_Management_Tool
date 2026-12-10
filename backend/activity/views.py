from rest_framework.response import Response

from activity.models import Activity
from activity.serializers import ActivitySerializer
from api.pagination import StandardPagination
from api.permissions import get_project_or_403
from api.views import BaseAPIView


class ProjectActivityView(BaseAPIView):
    """GET /api/projects/<pk>/activity/ — chronological activity feed."""

    def get(self, request, pk):
        project = get_project_or_403(pk, request.user)
        activities = project.activities.select_related('user__profile')

        action = request.query_params.get('action', '').strip()
        if action:
            activities = activities.filter(action=action)

        paginator = StandardPagination()
        page = paginator.paginate_queryset(activities, request)
        return paginator.get_paginated_response(ActivitySerializer(page, many=True).data)
