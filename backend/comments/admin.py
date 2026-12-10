from comments.models import Comment
from django.contrib import admin


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ('task', 'user', 'short_content', 'created_at', 'updated_at')
    search_fields = ('content', 'user__username', 'task__title')
    raw_id_fields = ('task', 'user')
    date_hierarchy = 'created_at'

    @admin.display(description='Content')
    def short_content(self, obj):
        return (obj.content[:80] + '…') if len(obj.content) > 80 else obj.content
