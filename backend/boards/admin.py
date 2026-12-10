from boards.models import Board
from django.contrib import admin


@admin.register(Board)
class BoardAdmin(admin.ModelAdmin):
    list_display = ('name', 'project', 'position', 'status_key', 'created_at')
    list_filter = ('project',)
    search_fields = ('name', 'project__name')
