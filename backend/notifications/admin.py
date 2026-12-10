from notifications.models import Notification
from django.contrib import admin


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('recipient', 'sender', 'notification_type', 'message', 'is_read', 'created_at')
    list_filter = ('notification_type', 'is_read')
    search_fields = ('message', 'recipient__username', 'sender__username')
    date_hierarchy = 'created_at'
