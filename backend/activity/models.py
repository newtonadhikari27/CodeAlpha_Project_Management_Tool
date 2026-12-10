from django.conf import settings
from django.db import models

from projects.models import Project


class Activity(models.Model):
    """One entry in a project's chronological activity feed."""

    ACTION_PROJECT_CREATED = 'project_created'
    ACTION_PROJECT_UPDATED = 'project_updated'
    ACTION_MEMBER_ADDED = 'member_added'
    ACTION_MEMBER_REMOVED = 'member_removed'
    ACTION_MEMBER_ROLE_CHANGED = 'member_role_changed'
    ACTION_BOARD_CREATED = 'board_created'
    ACTION_BOARD_UPDATED = 'board_updated'
    ACTION_BOARD_DELETED = 'board_deleted'
    ACTION_TASK_CREATED = 'task_created'
    ACTION_TASK_UPDATED = 'task_updated'
    ACTION_TASK_ASSIGNED = 'task_assigned'
    ACTION_TASK_STATUS_CHANGED = 'task_status_changed'
    ACTION_TASK_DELETED = 'task_deleted'
    ACTION_COMMENT_ADDED = 'comment_added'
    ACTION_ATTACHMENT_ADDED = 'attachment_added'

    ACTION_CHOICES = [
        (ACTION_PROJECT_CREATED, 'Project created'),
        (ACTION_PROJECT_UPDATED, 'Project updated'),
        (ACTION_MEMBER_ADDED, 'Member added'),
        (ACTION_MEMBER_REMOVED, 'Member removed'),
        (ACTION_MEMBER_ROLE_CHANGED, 'Member role changed'),
        (ACTION_BOARD_CREATED, 'Column created'),
        (ACTION_BOARD_UPDATED, 'Column updated'),
        (ACTION_BOARD_DELETED, 'Column deleted'),
        (ACTION_TASK_CREATED, 'Task created'),
        (ACTION_TASK_UPDATED, 'Task updated'),
        (ACTION_TASK_ASSIGNED, 'Task assigned'),
        (ACTION_TASK_STATUS_CHANGED, 'Task status changed'),
        (ACTION_TASK_DELETED, 'Task deleted'),
        (ACTION_COMMENT_ADDED, 'Comment added'),
        (ACTION_ATTACHMENT_ADDED, 'Attachment added'),
    ]

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='activities')
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='activities'
    )
    action = models.CharField(max_length=30, choices=ACTION_CHOICES)
    description = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Activity'
        verbose_name_plural = 'Activities'
        indexes = [models.Index(fields=['project', '-created_at'])]

    def __str__(self):
        return f'{self.user.username} {self.description}'
