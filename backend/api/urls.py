from django.urls import path

from api.dashboard_views import DashboardView, MyTasksView

urlpatterns = [
    path('', DashboardView.as_view(), name='dashboard'),
    path('my-tasks/', MyTasksView.as_view(), name='my-tasks'),
]
