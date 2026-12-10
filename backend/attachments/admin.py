from attachments.models import Attachment
from django.contrib import admin


@admin.register(Attachment)
class AttachmentAdmin(admin.ModelAdmin):
    list_display = ('file_name', 'task', 'uploaded_by', 'uploaded_at')
    search_fields = ('file_name', 'task__title', 'uploaded_by__username')
    raw_id_fields = ('task', 'uploaded_by')
    date_hierarchy = 'uploaded_at'
