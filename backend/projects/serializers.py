"""Serializers for Project and ProjectMember."""
from rest_framework import serializers

from api.serializers import UserLiteSerializer
from projects.models import Project, ProjectMember


class ProjectMemberSerializer(serializers.ModelSerializer):
    user = serializers.SerializerMethodField()

    class Meta:
        model = ProjectMember
        fields = ('id', 'user', 'role', 'joined_at')

    def get_user(self, obj):
        return UserLiteSerializer(obj.user).data


class ProjectWriteSerializer(serializers.ModelSerializer):
    """Create/update validation for projects."""

    class Meta:
        model = Project
        fields = ('name', 'description', 'start_date', 'due_date', 'status')

    def validate_name(self, value):
        if not (value or '').strip():
            raise serializers.ValidationError('Project name is required.')
        return value.strip()

    def validate(self, attrs):
        start = attrs.get('start_date', getattr(self.instance, 'start_date', None))
        due = attrs.get('due_date', getattr(self.instance, 'due_date', None))
        if start and due and due < start:
            raise serializers.ValidationError(
                {'due_date': 'The deadline must be on or after the start date.'}
            )
        return attrs


class ProjectListSerializer(serializers.ModelSerializer):
    owner = serializers.SerializerMethodField()
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    progress = serializers.SerializerMethodField()
    member_count = serializers.SerializerMethodField()
    task_total = serializers.SerializerMethodField()
    task_completed = serializers.SerializerMethodField()
    is_overdue = serializers.BooleanField(read_only=True)
    my_role = serializers.SerializerMethodField()

    class Meta:
        model = Project
        fields = (
            'id', 'name', 'description', 'status', 'status_display',
            'owner', 'start_date', 'due_date', 'is_overdue', 'progress',
            'member_count', 'task_total', 'task_completed', 'my_role',
            'created_at', 'updated_at',
        )

    def get_owner(self, obj):
        return UserLiteSerializer(obj.owner).data

    def _stats(self, obj):
        # prefer query annotations (list views) over extra queries (detail views)
        if hasattr(obj, 'task_total') and obj.task_total is not None:
            return {
                'total': obj.task_total,
                'completed': getattr(obj, 'task_completed', 0) or 0,
            }
        return obj.task_stats()

    def get_progress(self, obj):
        stats = self._stats(obj)
        total = stats['total']
        return int(round(stats['completed'] / total * 100)) if total else 0

    def get_member_count(self, obj):
        return obj.member_count if hasattr(obj, 'member_count') else obj.members.count()

    def get_task_total(self, obj):
        return self._stats(obj)['total']

    def get_task_completed(self, obj):
        return self._stats(obj)['completed']

    def get_my_role(self, obj):
        user = self.context.get('user') or (
            self.context.get('request').user if self.context.get('request') else None
        )
        if not user:
            return None
        role = obj.get_role(user)
        return role


class ProjectDetailSerializer(ProjectListSerializer):
    members = serializers.SerializerMethodField()
    boards_count = serializers.SerializerMethodField()

    class Meta(ProjectListSerializer.Meta):
        fields = ProjectListSerializer.Meta.fields + ('members', 'boards_count')

    def get_members(self, obj):
        return ProjectMemberSerializer(obj.members.all(), many=True).data

    def get_boards_count(self, obj):
        if hasattr(obj, 'boards_count'):
            return obj.boards_count
        return obj.boards.count()


class AddMemberSerializer(serializers.Serializer):
    """Add a member by username or email, with an optional role."""

    username = serializers.CharField(required=False, allow_blank=True)
    email = serializers.EmailField(required=False, allow_blank=True)
    role = serializers.ChoiceField(
        choices=[ProjectMember.ROLE_ADMIN, ProjectMember.ROLE_MEMBER],
        default=ProjectMember.ROLE_MEMBER,
    )

    def validate(self, attrs):
        username = (attrs.get('username') or '').strip()
        email = (attrs.get('email') or '').strip()
        if not username and not email:
            raise serializers.ValidationError(
                'Provide a "username" or an "email" to invite.'
            )
        if username and email:
            raise serializers.ValidationError('Provide either username or email, not both.')

        from django.contrib.auth import get_user_model

        User = get_user_model()
        user = User.objects.filter(username__iexact=username).first()
        if user is None and email:
            user = User.objects.filter(email__iexact=email).first()
        if user is None:
            raise serializers.ValidationError(
                {'username': 'No registered user matches this username/email.'}
            )
        attrs['target_user'] = user
        return attrs
