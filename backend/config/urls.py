"""
Root URL configuration.

- /api/**      -> Django REST Framework endpoints (JWT protected)
- /admin/      -> Django admin
- /media/**    -> uploaded files (development only)
- everything else -> static frontend pages (index, login, dashboard, ...)
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.staticfiles.storage import staticfiles_storage
from django.urls import include, path, re_path
from django.views.generic import RedirectView, TemplateView

page = lambda template: TemplateView.as_view(template_name=template)

urlpatterns = [
    path('admin/', admin.site.urls),

    # ------------------------------------------------------------------ API
    path('api/auth/', include('accounts.urls')),
    path('api/dashboard/', include('api.urls')),
    path('api/', include('projects.urls')),
    path('api/', include('boards.urls')),
    path('api/', include('tasks.urls')),
    path('api/', include('comments.urls')),
    path('api/notifications/', include('notifications.urls')),
    path('api/', include('attachments.urls')),

    # ------------------------------------------------- Frontend (templates)
    path('', page('index.html'), name='landing'),
    path('index.html', RedirectView.as_view(pattern_name='landing', permanent=False)),
    path('login/', page('login.html'), name='login-page'),
    path('register/', page('register.html'), name='register-page'),
    path('dashboard/', page('dashboard.html'), name='dashboard-page'),
    path('projects/', page('projects.html'), name='projects-page'),
    path('project-details/', page('project-details.html'), name='project-details-page'),
    path('board/', page('board.html'), name='board-page'),
    path('task-details/', page('task-details.html'), name='task-details-page'),
    path('notifications/', page('notifications.html'), name='notifications-page'),
    path('profile/', page('profile.html'), name='profile-page'),

    # favicon without a 404
    re_path(
        r'^favicon\.ico$',
        RedirectView.as_view(url=staticfiles_storage.url('css/favicon.svg'), permanent=False),
    ),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATICFILES_DIRS[0])
