"""WebSocket URL routing for TaskFlow."""
from django.urls import re_path

from api.consumers import (
    ActivityConsumer,
    BoardConsumer,
    CommentsConsumer,
    NotificationConsumer,
)

websocket_urlpatterns = [
    re_path(r'ws/projects/(?P<project_id>\d+)/board/$', BoardConsumer.as_asgi()),
    re_path(r'ws/projects/(?P<project_id>\d+)/comments/$', CommentsConsumer.as_asgi()),
    re_path(r'ws/projects/(?P<project_id>\d+)/activity/$', ActivityConsumer.as_asgi()),
    re_path(r'ws/notifications/$', NotificationConsumer.as_asgi()),
]
