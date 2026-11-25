from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView
from authentication.views import (
    GoogleAuthView,
    CurrentUserView,
    LogoutView,
    SavedAddressViewSet,
)

router = DefaultRouter()
router.register(r"addresses", SavedAddressViewSet, basename="saved-address")

urlpatterns = [
    path("google/", GoogleAuthView.as_view(), name="auth-google"),
    path("me/", CurrentUserView.as_view(), name="auth-me"),
    path("profile/", CurrentUserView.as_view(), name="auth-profile"),
    path("logout/", LogoutView.as_view(), name="auth-logout"),
    path("token/refresh/", TokenRefreshView.as_view(), name="token-refresh"),
    path("", include(router.urls)),
]
