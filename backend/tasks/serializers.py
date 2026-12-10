"""Serializers for Task (list cards + full detail + write validation)."""
from rest_framework import serializers

from api.permissions import get_role
from api.serializers import UserLiteSerializer
from tasks.models import Task


def _user_payload(obj):
    return UserLiteSerializer(obj).data if obj else None


class TaskListSerializer(serializers.ModelSerializer):
    """Compact card payload used by the Kanban board and task lists."""

    assignee = serializers.SerializerMethodField()
    creator = serializers.SerializerMethodField()
    board_name = serializers.CharField(source='board.name', read_only=True, default=None)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    priority_display = serializers.CharField(source='get_priority_display', read_only=True)
    labels = serializers.SerializerMethodField()
    is_overdue = serializers.BooleanField(read_only=True)
    comment_count = serializers.SerializerMethodField()
    attachment_count = serializers.SerializerMethodField()

    class Meta:
        model = Task
        fields = (
            'id', 'project', 'board', 'board_name', 'title', 'priority',
            'priority_display', 'status', 'status_display', 'assignee', 'creator',
            'due_date', 'is_overdue', 'labels', 'position',
            'comment_count', 'attachment_count', 'created_at', 'updated_at',
        )

    def get_assignee(self, obj):
        return _user_payload(obj.assigned_to)

    def get_creator(self, obj):
        return _user_payload(obj.created_by)

    def get_labels(self, obj):
        return obj.label_list

    def get_comment_count(self, obj):
        annotated = getattr(obj, 'comment_count', None)
        return annotated if annotated is not None else obj.comments.count()

    def get_attachment_count(self, obj):
        annotated = getattr(obj, 'attachment_count', None)
        return annotated if annotated is not None else obj.attachments.count()


class TaskDetailSerializer(TaskListSerializer):
    """Full task payload for the task-details page."""

    description = serializers.CharField(read_only=True)
    start_date = serializers.DateField(read_only=True)
    can_edit = serializers.SerializerMethodField()
    can_delete = serializers.SerializerMethodField()
    project_name = serializers.CharField(source='project.name', read_only=True)

    class Meta(TaskListSerializer.Meta):
        fields = TaskListSerializer.Meta.fields + (
            'description', 'start_date', 'created_by', 'can_edit', 'can_delete',
            'project_name',
        )

    def _role(self, obj):
        user = self.context.get('user') or (
            self.context.get('request').user if self.context.get('request') else None
        )
        return obj, user

    def get_can_edit(self, obj):
        from tasks.services import can_edit_task

        _, user = self._role(obj)
        return bool(user and user.is_authenticated and can_edit_task(obj, user))

    def get_can_delete(self, obj):
        from tasks.services import can_delete_task

        _, user = self._role(obj)
        return bool(user and user.is_authenticated and can_delete_task(obj, user))


class TaskWriteSerializer(serializers.ModelSerializer):
    """Create/update validation."""

    class Meta:
        model = Task
        fields = (
            'title', 'description', 'assigned_to', 'priority', 'status',
            'start_date', 'due_date', 'labels',
        )
        extra_kwargs = {'title': {'required': True}}

    def validate_title(self, value):
        if not (value or '').strip():
            raise serializers.ValidationError('Task title is required.')
        return value.strip()

    def validate_labels(self, value):
        return (value or '').strip()

    def validate(self, attrs):
        project = self.context.get('project')
        start = attrs.get('start_date', getattr(self.instance, 'start_date', None))
        due = attrs.get('due_date', getattr(self.instance, 'due_date', None))
        if start and due and due < start:
            raise serializers.ValidationError(
                {'due_date': 'The due date must be on or after the start date.'}
            )
        if project is not None:
            assignee = attrs.get('assigned_to')
            if assignee is not None:
                from api.permissions import get_role

                if get_role(project, assignee) is None:
                    raise serializers.ValidationError(
                        {'assigned_to': 'The assignee must be a member of this project.'}
                    )
        return attrs
