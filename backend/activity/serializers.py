from rest_framework import serializers

from activity.models import Activity
from api.serializers import UserLiteSerializer


class ActivitySerializer(serializers.ModelSerializer):
    user = serializers.SerializerMethodField()
    action_display = serializers.CharField(source='get_action_display', read_only=True)

    class Meta:
        model = Activity
        fields = ('id', 'project', 'user', 'action', 'action_display', 'description', 'created_at')

    def get_user(self, obj):
        return UserLiteSerializer(obj.user).data
