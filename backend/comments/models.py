from django.conf import settings
from django.db import models

from tasks.models import Task


class Comment(models.Model):
    """A discussion entry attached to a task."""

    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name='comments')
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='comments'
    )
    content = models.TextField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['created_at']
        indexes = [models.Index(fields=['task', 'created_at'])]

    def __str__(self):
        return f'Comment by {self.user.username} on "{self.task.title}"'

    @property
    def is_edited(self):
        return self.updated_at and self.created_at and self.updated_at > self.created_at

    def mentioned_users(self):
        """Users @mentioned in the comment content (by username)."""
        import re

        from django.contrib.auth import get_user_model

        User = get_user_model()
        usernames = set(re.findall(r'@([\w.-]+)', self.content or ''))
        if not usernames:
            return User.objects.none()
        return User.objects.filter(username__in=usernames)
