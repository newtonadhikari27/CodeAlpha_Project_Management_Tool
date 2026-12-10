from django.conf import settings
from django.db import models


class Notification(models.Model):
    """A personal notification pushed to a user (list + real-time socket)."""

    TYPE_TASK_ASSIGNED = 'task_assigned'
    TYPE_TASK_UPDATED = 'task_updated'
    TYPE_TASK_STATUS_CHANGED = 'task_status_changed'
    TYPE_COMMENT_ADDED = 'comment_added'
    TYPE_MENTION = 'mention'
    TYPE_PROJECT_ADDED = 'project_added'
    TYPE_PROJECT_REMOVED = 'project_removed'
    TYPE_PROJECT_UPDATED = 'project_updated'
    TYPE_DEADLINE = 'deadline'

    NOTIFICATION_TYPES = [
        (TYPE_TASK_ASSIGNED, 'Task assigned'),
        (TYPE_TASK_UPDATED, 'Task updated'),
        (TYPE_TASK_STATUS_CHANGED, 'Task status changed'),
        (TYPE_COMMENT_ADDED, 'New comment'),
        (TYPE_MENTION, 'Mention'),
        (TYPE_PROJECT_ADDED, 'Added to project'),
        (TYPE_PROJECT_REMOVED, 'Removed from project'),
        (TYPE_PROJECT_UPDATED, 'Project updated'),
        (TYPE_DEADLINE, 'Deadline approaching'),
    ]

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='notifications',
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sent_notifications',
    )
    project = models.ForeignKey(
        'projects.Project', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='notifications',
    )
    task = models.ForeignKey(
        'tasks.Task', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='notifications',
    )
    message = models.CharField(max_length=255)
    notification_type = models.CharField(
        max_length=30, choices=NOTIFICATION_TYPES, default=TYPE_TASK_UPDATED
    )
    is_read = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['recipient', 'is_read']),
            models.Index(fields=['recipient', '-created_at']),
        ]

    def __str__(self):
        return f'{self.notification_type} -> {self.recipient.username}: {self.message}'
