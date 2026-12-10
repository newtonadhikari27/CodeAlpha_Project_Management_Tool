from django.contrib import admin

from tasks.models import Task


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = (
        'title', 'project', 'board', 'status', 'priority',
        'assigned_to', 'due_date', 'updated_at',
    )
    list_filter = ('status', 'priority', 'project')
    search_fields = ('title', 'description', 'assigned_to__username')
    date_hierarchy = 'created_at'
    raw_id_fields = ('project', 'board', 'assigned_to', 'created_by')
