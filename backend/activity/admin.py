from activity.models import Activity
from django.contrib import admin


@admin.register(Activity)
class ActivityAdmin(admin.ModelAdmin):
    list_display = ('user', 'project', 'action', 'description', 'created_at')
    list_filter = ('action', 'project')
    search_fields = ('description', 'user__username', 'project__name')
    date_hierarchy = 'created_at'
