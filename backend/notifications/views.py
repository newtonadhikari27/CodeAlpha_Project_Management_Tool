from rest_framework import status
from rest_framework.response import Response

from api.pagination import StandardPagination
from api.views import BaseAPIView
from notifications.models import Notification
from notifications.serializers import NotificationSerializer


class NotificationListView(BaseAPIView):
    """GET /api/notifications/ — paginated, newest first."""

    def get(self, request):
        notifications = request.user.notifications.select_related(
            'sender__profile', 'project', 'task'
        )

        unread = request.query_params.get('unread', '').lower()
        if unread in ('1', 'true', 'yes'):
            notifications = notifications.filter(is_read=False)

        notification_type = request.query_params.get('type', '').strip()
        if notification_type:
            notifications = notifications.filter(notification_type=notification_type)

        paginator = StandardPagination()
        page = paginator.paginate_queryset(notifications, request)
        return paginator.get_paginated_response(
            NotificationSerializer(page, many=True).data
        )


class NotificationReadView(BaseAPIView):
    """PUT /api/notifications/<id>/read/ — mark one as read."""

    def put(self, request, pk):
        notification = request.user.notifications.filter(pk=pk).first()
        if notification is None:
            return Response(
                {'detail': 'Notification not found.'}, status=status.HTTP_404_NOT_FOUND
            )
        if not notification.is_read:
            notification.is_read = True
            notification.save(update_fields=['is_read'])
        return Response(NotificationSerializer(notification).data)


class NotificationMarkAllReadView(BaseAPIView):
    """POST /api/notifications/mark-all-read/"""

    def post(self, request):
        updated = request.user.notifications.filter(is_read=False).update(is_read=True)
        return Response({'detail': f'{updated} notification(s) marked as read.'})


class UnreadCountView(BaseAPIView):
    """GET /api/notifications/unread-count/"""

    def get(self, request):
        return Response(
            {'unread': request.user.notifications.filter(is_read=False).count()}
        )
