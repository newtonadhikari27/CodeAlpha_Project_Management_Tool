"""Small shared serializers used across apps (users, etc.)."""
from django.contrib.auth import get_user_model
from rest_framework import serializers

User = get_user_model()


class UserLiteSerializer(serializers.Serializer):
    """Compact public representation of a user (nested in many payloads)."""

    id = serializers.IntegerField(read_only=True)
    username = serializers.CharField(read_only=True)
    email = serializers.EmailField(read_only=True)
    first_name = serializers.CharField(read_only=True)
    last_name = serializers.CharField(read_only=True)
    avatar = serializers.SerializerMethodField()
    initials = serializers.SerializerMethodField()

    def get_avatar(self, obj):
        profile = getattr(obj, 'profile', None)
        if profile and profile.avatar:
            try:
                return profile.avatar.url
            except (ValueError, AttributeError):
                return None
        return None

    def get_initials(self, obj):
        source = obj.get_full_name() or obj.username
        parts = [p for p in source.split() if p]
        if not parts:
            return '?'
        if len(parts) == 1:
            return parts[0][:2].upper()
        return (parts[0][0] + parts[-1][0]).upper()
