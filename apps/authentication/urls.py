from django.urls import path
from authentication.views import GoogleAuthView, CurrentUserView, LogoutView

urlpatterns = [
    path("google/", GoogleAuthView.as_view(), name="auth-google"),
    path("me/", CurrentUserView.as_view(), name="auth-me"),
    path("logout/", LogoutView.as_view(), name="auth-logout"),
]
