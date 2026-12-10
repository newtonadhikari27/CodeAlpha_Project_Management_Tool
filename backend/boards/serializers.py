"""Serializers for Kanban board columns."""
from rest_framework import serializers

from boards.models import Board


class BoardSerializer(serializers.ModelSerializer):
    task_count = serializers.SerializerMethodField()
    status_key_display = serializers.CharField(
        source='get_status_key_display', read_only=True
    )

    class Meta:
        model = Board
        fields = (
            'id', 'project', 'name', 'position', 'status_key',
            'status_key_display', 'task_count', 'created_at',
        )
        read_only_fields = ('id', 'project', 'created_at')

    def get_task_count(self, obj):
        annotated = getattr(obj, 'task_count', None)
        return annotated if annotated is not None else obj.tasks.count()


class BoardWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Board
        fields = ('name', 'position', 'status_key')

    def validate_name(self, value):
        if not (value or '').strip():
            raise serializers.ValidationError('Board name is required.')
        return value.strip()
