from django.urls import path

from notifications import views

urlpatterns = [
    path('', views.NotificationListView.as_view(), name='notification-list'),
    path('<int:pk>/read/', views.NotificationReadView.as_view(), name='notification-read'),
    path('mark-all-read/', views.NotificationMarkAllReadView.as_view(), name='notification-mark-all'),
    path('unread-count/', views.UnreadCountView.as_view(), name='notification-unread-count'),
]
