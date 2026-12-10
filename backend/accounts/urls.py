from django.urls import path

from accounts import views

urlpatterns = [
    path('register/', views.RegisterView.as_view(), name='auth-register'),
    path('login/', views.LoginView.as_view(), name='auth-login'),
    path('logout/', views.LogoutView.as_view(), name='auth-logout'),
    path('profile/', views.ProfileView.as_view(), name='auth-profile'),
    path('profile/update/', views.ProfileUpdateView.as_view(), name='auth-profile-update'),
    path('password/change/', views.PasswordChangeView.as_view(), name='auth-password-change'),
    path('token/refresh/', views.TokenRefreshWithRotate.as_view(), name='auth-token-refresh'),
]
