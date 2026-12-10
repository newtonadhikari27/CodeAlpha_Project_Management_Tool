from django.db import models

from projects.models import Project


class Board(models.Model):
    """A column on the project's Kanban board (To Do / In Progress / ...)."""

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='boards')
    name = models.CharField(max_length=100)
    position = models.PositiveIntegerField(default=0)
    # Maps a column to a Task status (e.g. "Completed" -> completed) so that
    # dropping a card updates its status automatically. Custom columns may
    # leave this empty.
    status_key = models.CharField(
        max_length=20,
        blank=True,
        choices=[
            ('todo', 'To Do'),
            ('in_progress', 'In Progress'),
            ('review', 'Review'),
            ('completed', 'Completed'),
        ],
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['position', 'id']
        constraints = [
            models.UniqueConstraint(
                fields=['project', 'name'], name='unique_board_name_per_project'
            )
        ]
        indexes = [models.Index(fields=['project', 'position'])]

    def __str__(self):
        return f'{self.project.name} / {self.name}'
