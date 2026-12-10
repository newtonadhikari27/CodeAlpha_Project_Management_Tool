from django.urls import path

from activity.views import ProjectActivityView
from projects import views

urlpatterns = [
    path('projects/', views.ProjectListView.as_view(), name='project-list'),
    path('projects/create/', views.ProjectCreateView.as_view(), name='project-create'),
    path('projects/<int:pk>/', views.ProjectDetailView.as_view(), name='project-detail'),
    path('projects/<int:pk>/update/', views.ProjectUpdateView.as_view(), name='project-update'),
    path('projects/<int:pk>/delete/', views.ProjectDeleteView.as_view(), name='project-delete'),

    path('projects/<int:pk>/members/', views.ProjectMembersView.as_view(), name='project-members'),
    path('projects/<int:pk>/members/add/', views.ProjectMemberAddView.as_view(), name='project-member-add'),
    path('projects/<int:pk>/members/<int:user_id>/', views.ProjectMemberRemoveView.as_view(), name='project-member-remove'),
    path('projects/<int:pk>/members/<int:user_id>/role/', views.ProjectMemberRoleView.as_view(), name='project-member-role'),

    path('projects/<int:pk>/activity/', ProjectActivityView.as_view(), name='project-activity'),
]
