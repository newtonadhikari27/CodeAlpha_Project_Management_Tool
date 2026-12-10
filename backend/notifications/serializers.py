from rest_framework import serializers

from api.serializers import UserLiteSerializer
from notifications.models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    sender = serializers.SerializerMethodField()
    project = serializers.SerializerMethodField()
    task = serializers.SerializerMethodField()
    type_display = serializers.CharField(source='get_notification_type_display', read_only=True)

    class Meta:
        model = Notification
        fields = (
            'id', 'recipient', 'sender', 'project', 'task', 'message',
            'notification_type', 'type_display', 'is_read', 'created_at',
        )

    def get_sender(self, obj):
        return UserLiteSerializer(obj.sender).data if obj.sender else None

    def get_project(self, obj):
        if not obj.project:
            return None
        return {'id': obj.project.id, 'name': obj.project.name}

    def get_task(self, obj):
        if not obj.task:
            return None
        return {'id': obj.task.id, 'title': obj.task.title}
