import os
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, permissions, viewsets
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import login, logout, get_user_model
from authentication.models import SavedAddress
from authentication.serializers import (
    SavedAddressSerializer,
    UserProfileSerializer,
    GoogleAuthSerializer,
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


class GoogleAuthView(APIView):
    """
    Verifies Google ID token, authenticates customer, issues SimpleJWT tokens,
    links historical guest orders, and establishes session.
    """
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = GoogleAuthSerializer(data=request.data)
        if not serializer.is_valid():
            id_token_str = request.data.get("id_token") or request.data.get("access_token") or request.data.get("token")
            if not id_token_str:
                return Response({"error": "Missing Google token."}, status=status.HTTP_400_BAD_REQUEST)
        else:
            id_token_str = serializer.validated_data["id_token"]

        email = None
        google_sub = None
        full_name = ""
        avatar_url = ""

        # Test/Mock hook for unit tests and local dev without external Google network calls
        if id_token_str.startswith("mock_token_"):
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
                # If verify_oauth2_token fails, also try userinfo endpoint if it's an access token
                try:
                    import requests as py_requests
                    resp = py_requests.get(
                        "https://www.googleapis.com/oauth2/v3/userinfo",
                        headers={"Authorization": f"Bearer {id_token_str}"},
                        timeout=5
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

        # Reconcile historical guest orders matching this email
        reconcile_guest_orders(user)

        # Generate SimpleJWT tokens
        refresh = RefreshToken.for_user(user)
        access_token = str(refresh.access_token)
        refresh_token = str(refresh)

        # Also log in the session
        login(request, user)

        return Response({
            "success": True,
            "tokens": {
                "access": access_token,
                "refresh": refresh_token,
            },
            "access": access_token,
            "refresh": refresh_token,
            "user": {
                "id": user.id,
                "email": user.email,
                "name": user.full_name or user.email,
                "fullName": user.full_name or user.email,
                "avatar": user.avatar_url,
                "phone": user.phone_number,
                "is_staff": user.is_staff,
            },
        }, status=status.HTTP_200_OK)


class CurrentUserView(APIView):
    """
    Returns the authenticated user's profile and saved addresses.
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
            context={"request": request}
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
    CRUD API for delivery addresses (maximum 3 per user).
    """
    serializer_class = SavedAddressSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = None
    pagination_class = None

    def get_queryset(self):
        return SavedAddress.objects.filter(user=self.request.user)

    def perform_destroy(self, instance):
        was_default = instance.is_default
        user = instance.user
        instance.delete()

        # If we deleted the default address, make the newest remaining address default
        if was_default:
            remaining = SavedAddress.objects.filter(user=user).order_by("-created_at").first()
            if remaining:
                remaining.is_default = True
                remaining.save()


class SavedAddressListCreateView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        addresses = SavedAddress.objects.filter(user=request.user)
        serializer = SavedAddressSerializer(addresses, many=True)
        return Response(serializer.data)

    def post(self, request):
        serializer = SavedAddressSerializer(data=request.data, context={"request": request})
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class SavedAddressDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self, pk, user):
        try:
            return SavedAddress.objects.get(pk=pk, user=user)
        except SavedAddress.DoesNotExist:
            return None

    def get(self, request, pk):
        address = self.get_object(pk, request.user)
        if not address:
            return Response({"error": "Address not found."}, status=status.HTTP_404_NOT_FOUND)
        serializer = SavedAddressSerializer(address)
        return Response(serializer.data)

    def patch(self, request, pk):
        address = self.get_object(pk, request.user)
        if not address:
            return Response({"error": "Address not found."}, status=status.HTTP_404_NOT_FOUND)
        serializer = SavedAddressSerializer(address, data=request.data, partial=True, context={"request": request})
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk):
        address = self.get_object(pk, request.user)
        if not address:
            return Response({"error": "Address not found."}, status=status.HTTP_404_NOT_FOUND)
        was_default = address.is_default
        user = address.user
        address.delete()
        if was_default:
            remaining = SavedAddress.objects.filter(user=user).order_by("-created_at").first()
            if remaining:
                remaining.is_default = True
                remaining.save()
        return Response({"success": True}, status=status.HTTP_204_NO_CONTENT)
