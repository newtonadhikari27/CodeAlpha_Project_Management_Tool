from django.conf import settings
from django.db import models
from django.utils import timezone


class Project(models.Model):
    """A collaborative project workspace owned by one user."""

    STATUS_PLANNING = 'planning'
    STATUS_ACTIVE = 'active'
    STATUS_ON_HOLD = 'on_hold'
    STATUS_COMPLETED = 'completed'
    STATUS_ARCHIVED = 'archived'

    STATUS_CHOICES = [
        (STATUS_PLANNING, 'Planning'),
        (STATUS_ACTIVE, 'Active'),
        (STATUS_ON_HOLD, 'On Hold'),
        (STATUS_COMPLETED, 'Completed'),
        (STATUS_ARCHIVED, 'Archived'),
    ]

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='owned_projects',
    )
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    start_date = models.DateField(null=True, blank=True)
    due_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default=STATUS_ACTIVE, db_index=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']
        indexes = [
            models.Index(fields=['owner', 'status']),
            models.Index(fields=['status', 'due_date']),
        ]

    def __str__(self):
        return self.name

    # ------------------------------------------------------------- helpers
    @property
    def is_overdue(self):
        return (
            self.due_date is not None
            and self.due_date < timezone.now().date()
            and self.status != self.STATUS_COMPLETED
        )

    def task_stats(self):
        """{'total': int, 'completed': int, 'progress': int(0..100)}"""
        from tasks.models import Task

        agg = Task.objects.filter(project=self).aggregate(
            total=models.Count('id'),
            completed=models.Count('id', filter=models.Q(status=Task.STATUS_COMPLETED)),
        )
        total, completed = agg['total'], agg['completed']
        progress = int(round(completed / total * 100)) if total else 0
        return {'total': total, 'completed': completed, 'progress': progress}

    @property
    def progress(self):
        return self.task_stats()['progress']

    def is_member(self, user):
        from api.permissions import get_role

        return get_role(self, user) is not None

    def get_role(self, user):
        from api.permissions import get_role

        return get_role(self, user)


class ProjectMember(models.Model):
    """Membership of a user in a project, with a role."""

    ROLE_OWNER = 'owner'
    ROLE_ADMIN = 'admin'
    ROLE_MEMBER = 'member'

    ROLE_CHOICES = [
        (ROLE_OWNER, 'Owner'),
        (ROLE_ADMIN, 'Admin'),
        (ROLE_MEMBER, 'Member'),
    ]

    project = models.ForeignKey(
        Project, on_delete=models.CASCADE, related_name='members'
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='project_memberships',
    )
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default=ROLE_MEMBER)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['joined_at']
        constraints = [
            models.UniqueConstraint(fields=['project', 'user'], name='unique_project_member'),
            models.CheckConstraint(
                check=models.Q(role__in=['owner', 'admin', 'member']),
                name='valid_project_member_role',
            ),
        ]
        indexes = [models.Index(fields=['user', 'project'])]

    def __str__(self):
        return f'{self.user.username} @ {self.project.name} ({self.role})'
