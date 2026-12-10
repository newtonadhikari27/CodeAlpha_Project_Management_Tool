from rest_framework import serializers

from api.permissions import get_role
from api.serializers import UserLiteSerializer
from comments.models import Comment


class CommentSerializer(serializers.ModelSerializer):
    user = serializers.SerializerMethodField()
    is_edited = serializers.BooleanField(read_only=True)
    can_edit = serializers.SerializerMethodField()
    can_delete = serializers.SerializerMethodField()
    task = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = Comment
        fields = (
            'id', 'task', 'user', 'content', 'is_edited',
            'can_edit', 'can_delete', 'created_at', 'updated_at',
        )

    def get_user(self, obj):
        return UserLiteSerializer(obj.user).data

    def _user(self):
        user = self.context.get('user') or (
            self.context.get('request').user if self.context.get('request') else None
        )
        return user

    def get_can_edit(self, obj):
        user = self._user()
        return bool(user and user.is_authenticated and obj.user_id == user.id)

    def get_can_delete(self, obj):
        user = self._user()
        if not user or not user.is_authenticated:
            return False
        if obj.user_id == user.id:
            return True
        return get_role(obj.task.project, user) in ('owner', 'admin')
