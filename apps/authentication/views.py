import os
from django.conf import settings
from django.contrib.auth import authenticate, login, logout, get_user_model
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, permissions, viewsets
from rest_framework.decorators import action
from rest_framework_simplejwt.tokens import RefreshToken
from authentication.models import SavedAddress
from authentication.serializers import (
    SavedAddressSerializer,
    UserProfileSerializer,
    GoogleAuthSerializer,
    RegisterSerializer,
    EmailLoginSerializer,
)

User = get_user_model()


def reconcile_guest_orders(user):
    """
    Auto-reconciles historical guest orders placed with the user's email address.
    """
    try:
        from orders.models import ApplicationOrder
        ApplicationOrder.objects.filter(
            customer_email__iexact=user.email,
            user__isnull=True
        ).update(user=user)
    except Exception:
        pass


def _issue_auth_payload(request, user):
    reconcile_guest_orders(user)
    refresh = RefreshToken.for_user(user)
    access_token = str(refresh.access_token)
    refresh_token = str(refresh)
    login(request, user)
    return {
        "success": True,
        "tokens": {
            "access": access_token,
            "refresh": refresh_token,
        },
        "access": access_token,
        "refresh": refresh_token,
        "user": UserProfileSerializer(user, context={"request": request}).data,
    }


class RegisterView(APIView):
    """
    Registers a customer via email + password, issues JWT tokens, and links guest orders.
    """
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        user = serializer.save()
        return Response(_issue_auth_payload(request, user), status=status.HTTP_201_CREATED)


class EmailLoginView(APIView):
    """
    Authenticates existing user via email + password and issues JWT tokens.
    """
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = EmailLoginSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        email = serializer.validated_data["email"].lower().strip()
        password = serializer.validated_data["password"]
        user = authenticate(request, email=email, password=password)
        if user is None or not user.is_active:
            return Response(
                {"error": "Invalid email address or password."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        return Response(_issue_auth_payload(request, user), status=status.HTTP_200_OK)


class GoogleAuthView(APIView):
    """
    Verifies Google ID token (or OAuth access token via userinfo), authenticates customer,
    issues SimpleJWT tokens, links historical guest orders, and establishes session.
    """
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = GoogleAuthSerializer(data=request.data)
        if not serializer.is_valid():
            id_token_str = (
                request.data.get("id_token")
                or request.data.get("access_token")
                or request.data.get("token")
            )
            if not id_token_str:
                return Response({"error": "Missing Google token."}, status=status.HTTP_400_BAD_REQUEST)
        else:
            id_token_str = serializer.validated_data["id_token"]

        email = None
        google_sub = None
        full_name = ""
        avatar_url = ""

        # Mock token accepted ONLY when explicit test flag ALLOW_MOCK_AUTH is True
        if id_token_str.startswith("mock_token_") and getattr(settings, "ALLOW_MOCK_AUTH", False):
            parts = id_token_str.split("_")
            email = parts[2] if len(parts) > 2 else "mockuser@example.com"
            google_sub = f"sub_{email}"
            full_name = "Mock User"
            avatar_url = "https://lh3.googleusercontent.com/mock-avatar.jpg"
        else:
            google_client_id = os.getenv("GOOGLE_CLIENT_ID")
            try:
                from google.oauth2 import id_token
                from google.auth.transport import requests as google_requests

                id_info = id_token.verify_oauth2_token(
                    id_token_str, google_requests.Request(), google_client_id
                )
                email = id_info.get("email")
                google_sub = id_info.get("sub")
                full_name = id_info.get("name", "")
                avatar_url = id_info.get("picture", "")
            except Exception as e:
                # Try Google OAuth userinfo endpoint if an OAuth access token was supplied
                try:
                    import requests as py_requests
                    resp = py_requests.get(
                        "https://www.googleapis.com/oauth2/v3/userinfo",
                        headers={"Authorization": f"Bearer {id_token_str}"},
                        timeout=5,
                    )
                    if resp.status_code == 200:
                        info = resp.json()
                        email = info.get("email")
                        google_sub = info.get("sub")
                        full_name = info.get("name", "")
                        avatar_url = info.get("picture", "")
                    else:
                        return Response(
                            {"error": f"Invalid Google authentication token: {str(e)}"},
                            status=status.HTTP_401_UNAUTHORIZED,
                        )
                except Exception:
                    return Response(
                        {"error": f"Invalid Google authentication token: {str(e)}"},
                        status=status.HTTP_401_UNAUTHORIZED,
                    )

        if not email:
            return Response(
                {"error": "Google account did not return a verified email address."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        email = email.lower().strip()
        user, created = User.objects.get_or_create(
            email=email,
            defaults={
                "full_name": full_name,
                "google_sub": google_sub,
                "avatar_url": avatar_url,
            },
        )

        if not created:
            updated = False
            if google_sub and not user.google_sub:
                user.google_sub = google_sub
                updated = True
            if avatar_url and not user.avatar_url:
                user.avatar_url = avatar_url
                updated = True
            if full_name and not user.full_name:
                user.full_name = full_name
                updated = True
            if updated:
                user.save()

        return Response(_issue_auth_payload(request, user), status=status.HTTP_200_OK)


class CurrentUserView(APIView):
    """
    Returns or updates the authenticated user's profile and saved addresses.
    """
    def get(self, request):
        if not request.user.is_authenticated:
            return Response({"authenticated": False})

        serializer = UserProfileSerializer(request.user, context={"request": request})
        return Response({
            "authenticated": True,
            "user": serializer.data,
        })

    def patch(self, request):
        if not request.user.is_authenticated:
            return Response({"error": "Authentication required."}, status=status.HTTP_401_UNAUTHORIZED)

        serializer = UserProfileSerializer(
            request.user,
            data=request.data,
            partial=True,
            context={"request": request},
        )
        if serializer.is_valid():
            serializer.save()
            return Response({"success": True, "user": serializer.data})
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class LogoutView(APIView):
    def post(self, request):
        logout(request)
        return Response({"success": True, "message": "Logged out successfully."})


class SavedAddressViewSet(viewsets.ModelViewSet):
    """
    CRUD API for delivery addresses (maximum 3 per user, never paginated).
    """
    serializer_class = SavedAddressSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        return SavedAddress.objects.filter(user=self.request.user)

    def perform_destroy(self, instance):
        was_default = instance.is_default
        user = instance.user
        instance.delete()

        if was_default:
            remaining = SavedAddress.objects.filter(user=user).order_by("-created_at").first()
            if remaining:
                remaining.is_default = True
                remaining.save()

    @action(detail=True, methods=["post"], url_path="set-default")
    def set_default(self, request, pk=None):
        addr = self.get_object()
        addr.is_default = True
        addr.save()
        return Response(SavedAddressSerializer(addr, context={"request": request}).data)
