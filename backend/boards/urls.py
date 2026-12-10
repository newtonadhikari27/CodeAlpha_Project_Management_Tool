from django.urls import path

from boards import views

urlpatterns = [
    path('projects/<int:project_id>/boards/', views.ProjectBoardsView.as_view(), name='project-boards'),
    path('projects/<int:project_id>/boards/create/', views.BoardCreateView.as_view(), name='board-create'),
    path('boards/<int:pk>/update/', views.BoardUpdateView.as_view(), name='board-update'),
    path('boards/<int:pk>/delete/', views.BoardDeleteView.as_view(), name='board-delete'),
]
