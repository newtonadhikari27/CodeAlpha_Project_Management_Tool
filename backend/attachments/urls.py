from django.urls import path

from attachments import views

urlpatterns = [
    path('tasks/<int:task_id>/attachments/', views.TaskAttachmentsView.as_view(), name='task-attachments'),
    path('attachments/<int:pk>/', views.AttachmentDetailView.as_view(), name='attachment-detail'),
]
