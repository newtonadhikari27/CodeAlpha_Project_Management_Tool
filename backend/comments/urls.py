from django.urls import path

from comments import views

urlpatterns = [
    path('tasks/<int:task_id>/comments/', views.TaskCommentsView.as_view(), name='task-comments'),
    path('comments/<int:pk>/', views.CommentDetailView.as_view(), name='comment-detail'),
]
