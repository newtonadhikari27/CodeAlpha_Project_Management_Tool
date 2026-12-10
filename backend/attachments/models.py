import os

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from tasks.models import Task

# whitelisted upload extensions
ALLOWED_EXTENSIONS = (
    '.pdf', '.doc', '.docx', '.txt', '.md', '.csv', '.xlsx', '.pptx',
    '.png', '.jpg', '.jpeg', '.gif', '.webp', '.zip',
)
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 MB


def validate_attachment_file(file):
    ext = os.path.splitext(file.name or '')[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValidationError(
            f'File type "{ext or "unknown"}" is not allowed. '
            f'Allowed: {", ".join(ALLOWED_EXTENSIONS)}'
        )
    if file.size > MAX_FILE_SIZE:
        raise ValidationError('File is too large (max 5 MB).')


def attachment_upload_path(instance, filename):
    return f'attachments/task_{instance.task_id}/{filename}'


class Attachment(models.Model):
    """A file attached to a task (stored under MEDIA_ROOT)."""

    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name='attachments')
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='attachments'
    )
    file = models.FileField(upload_to=attachment_upload_path, validators=[validate_attachment_file])
    file_name = models.CharField(max_length=255)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-uploaded_at']
        indexes = [models.Index(fields=['task', '-uploaded_at'])]

    def __str__(self):
        return f'{self.file_name} (task {self.task_id})'

    def save(self, *args, **kwargs):
        # keep the original client-side name for display/download
        if not self.file_name and self.file:
            self.file_name = os.path.basename(self.file.name)
        super().save(*args, **kwargs)
