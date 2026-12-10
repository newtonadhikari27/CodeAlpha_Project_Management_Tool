from django.urls import path

from tasks import views

urlpatterns = [
    path('projects/<int:project_id>/tasks/', views.ProjectTasksView.as_view(), name='project-tasks'),
    path('tasks/create/', views.TaskCreateView.as_view(), name='task-create'),
    path('tasks/<int:pk>/', views.TaskDetailView.as_view(), name='task-detail'),
    path('tasks/<int:pk>/update/', views.TaskUpdateView.as_view(), name='task-update'),
    path('tasks/<int:pk>/delete/', views.TaskDeleteView.as_view(), name='task-delete'),
    path('tasks/<int:pk>/status/', views.TaskStatusView.as_view(), name='task-status'),
    path('tasks/<int:pk>/assign/', views.TaskAssignView.as_view(), name='task-assign'),
]
